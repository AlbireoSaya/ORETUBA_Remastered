"""Build Android-only Vorbis banks from an authorized, verified local beta1 install.

Call convert before script tokenization. The outer packer must refresh fast/pins.gd
after all table edits. No external input is used. WINGLESS_FFMPEG selects ffmpeg.
"""
from collections import Counter, deque
from concurrent.futures import CancelledError, ThreadPoolExecutor
from compression import zstd
from contextlib import ExitStack
import binascii
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
from threading import Lock

MAGIC = b'WFO-AUDIO-01'
BANKS = tuple(f'WinglessSound{i}.wdb' for i in range(8))
BASE = 64 + 2 * 65537
ROW = struct.Struct('<32sIIIHH16s')
# First 64 bytes retain the format of fast/sound.gd. Extra bytes distinguish the
# original length used in manifests and the hash of the stored playback stream.
MOBILE = struct.Struct('<32sIIIHH16sI32s')
LIMIT = 32 * 1024 * 1024
PENDING_BYTES = 16 * 1024 * 1024
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
REVERSE = bytes(int(f'{i:08b}'[::-1], 2) for i in range(256))


class KeepOriginal(Exception):
    """A verified original is usable but this variant should not replace it."""


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _page(data, start):
    if start + 27 > len(data) or data[start:start+5] != b'OggS\0':
        raise KeepOriginal('opaque_layout')
    pos = start + 27 + data[start + 26]
    laces = data[start + 27:pos]
    end = pos + sum(laces)
    if not laces or end > len(data):
        raise KeepOriginal('opaque_layout')
    # Ogg CRC32 is non-reflected with no final xor. Reflect each byte to use
    # the standard library's fast reflected implementation.
    page = bytearray(data[start:end])
    page[22:26] = bytes(4)
    crc = binascii.crc32(page.translate(REVERSE), 0xffffffff) ^ 0xffffffff
    if struct.pack('>I', crc).translate(REVERSE) != data[start + 22:start + 26]:
        raise KeepOriginal('page_checksum')
    return pos, end, laces


def _inspect(data):
    """Return (channels, sample rate, EOS samples). Leave tags and chains alone."""
    start = 0
    serial = data[14:18]
    seq = 0
    while start < len(data):
        pos, end, laces = _page(data, start)
        flags = data[start + 5]
        if (data[start+14:start+18] != serial or
                struct.unpack_from('<I', data, start + 18)[0] != seq):
            raise KeepOriginal('opaque_layout')
        if seq == 0:
            if flags != 2 or end - pos != 30 or data[pos:pos+11] != b'\x01vorbis\0\0\0\0':
                raise KeepOriginal('opaque_layout')
            channels, rate = struct.unpack_from('<BI', data, pos + 11)
            if channels not in (1, 2) or rate not in (22050, 44100, 48000):
                raise KeepOriginal('audio_format')
        elif seq == 1:
            # Keep all user metadata, including loop tags, by retaining the
            # entire original when it contains anything beyond encoder tags.
            stops = [i for i, n in enumerate(laces) if n < 255]
            # Some 44.1 kHz sources continue the setup packet on page 3.
            ends = 1 if laces[-1] == 255 else 2
            if (flags or len(stops) != ends or data[pos:pos+7] != b'\x03vorbis'):
                raise KeepOriginal('opaque_layout')
            limit = pos + sum(laces[:stops[0]+1])
            if limit - pos < 16 or data[limit:limit+7] != b'\x05vorbis':
                raise KeepOriginal('opaque_layout')
            at = pos + 11 + int.from_bytes(data[pos+7:pos+11], 'little')
            if at + 4 > limit:
                raise KeepOriginal('opaque_layout')
            entries = int.from_bytes(data[at:at+4], 'little')
            at += 4
            for _ in range(entries):
                if at + 4 > limit:
                    raise KeepOriginal('opaque_layout')
                size = int.from_bytes(data[at:at+4], 'little')
                at += 4
                if at + size > limit or not data[at:at+size].lower().startswith(b'encoder='):
                    raise KeepOriginal('metadata')
                at += size
            if at + 1 != limit or data[at] != 1:
                raise KeepOriginal('opaque_layout')
        elif flags & 4:
            samples = struct.unpack_from('<q', data, start + 6)[0]
            if end != len(data) or samples <= 0 or laces[-1] == 255:
                raise KeepOriginal('opaque_tail')
            return channels, rate, samples
        seq += 1
        start = end
    raise KeepOriginal('missing_eos')


def _split(data):
    """Normalize the first two pages just like the original audiodb.py."""
    _, second, _ = _page(data, 0)
    _, end, _ = _page(data, second)
    if end >= len(data) or end > 65535:
        raise KeepOriginal('header_size')
    head = bytearray(data[:end])
    patch = bytearray()
    for pos in (14, 22, second+14, second+22):
        patch.extend(head[pos:pos+4])
        head[pos:pos+4] = bytes(4)
    return bytes(head), second, bytes(patch), data[end:]


def _restore(head, second, patch, body):
    buf = bytearray(head)
    for i, pos in enumerate((14, 22, second+14, second+22)):
        buf[pos:pos+4] = patch[4*i:4*i+4]
    return bytes(buf) + body


class _Encoders:
    """Reap active encoders on failure, before waiting for worker shutdown."""
    def __init__(self, exe):
        self.exe = exe
        self.lock = Lock()
        self.live = set()
        self.stopped = False

    def __enter__(self):
        return self

    def __exit__(self, *_):
        with self.lock:
            self.stopped = True
            for child in self.live:
                child.kill()

    def run(self, args, src):
        with self.lock:
            if self.stopped:
                raise CancelledError()
            child = subprocess.Popen([self.exe, *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, creationflags=NO_WINDOW)
            self.live.add(child)
        try:
            with child:
                try:
                    audio, errors = child.communicate(src, timeout=300)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.communicate()
                    raise KeepOriginal('encoder_timeout') from None
                except BaseException:
                    child.kill()
                    raise
                if child.returncode or errors.strip() or not audio:
                    raise KeepOriginal('encoder_error')
                return audio
        finally:
            with self.lock:
                self.live.remove(child)


def _encode(encoders, src, samples, kbps):
    # The demuxer may expose encoder padding on short single-page clips. Never
    # synthesize missing samples. Set one time-base tick per sample and use
    # integer counts directly. N/SR/TB can truncate the last tick by one.
    args = ['-nostdin', '-v', 'error', '-xerror', '-threads', '1',
            '-filter_threads', '1', '-protocol_whitelist', 'pipe', '-f', 'ogg',
            '-i', 'pipe:0', '-map', '0:a:0', '-map_metadata', '-1',
            '-af', f'atrim=end_sample={samples},asettb=1/sr,asetpts=N',
            '-c:a', 'libvorbis', '-b:a', f'{kbps}k', '-threads', '1',
            '-flags:a', '+bitexact', '-fflags', '+bitexact',
            '-fs', str(len(src) + 65536), '-f', 'ogg', 'pipe:1']
    return encoders.run(args, src)


def _candidate(encoders, original, old_body, voice, rates):
    meta = _inspect(original)
    channels, hz, samples = meta
    if channels == 2 and rates[1] == 0:
        # Preserve the entire stereo packet, including all original BGM.
        raise KeepOriginal('stereo_passthrough')
    if voice and (voice[3] != hz or abs(voice[2] - samples) > 1):
        raise KeepOriginal('voice_timing')
    new = _encode(encoders, original, samples, rates[channels - 1])
    try:
        if _inspect(new) != meta:
            raise KeepOriginal('timing_or_format')
        head, second, patch, body = _split(new)
    except KeepOriginal as exc:
        raise KeepOriginal('output_' + str(exc)) from None
    if len(body) >= len(old_body) or len(new) >= len(original):
        raise KeepOriginal('not_smaller')
    _check(_restore(head, second, patch, body) == new, 'encoded header round trip')
    return head, second, patch, body, hashlib.sha256(new).digest()


def _directory(members):
    original = members['fast/sound.idx']
    script = members['fast/sound_identity.gd'].decode()
    _check(len(original) >= BASE and original[:12] == MAGIC, 'unrecognized sound directory')
    count = struct.unpack_from('<I', original, 12)[0]
    _check(0 < count <= 65535 and len(original) > BASE + count * ROW.size,
           'invalid sound count')
    for field, value in [('COUNT', str(count)), ('SIZE', str(len(original))), ('SHA', '"' + _sha(original) + '"')]:
        _check(re.search(rf'(?m)^const {field} := {value}\s*$', script), 'bad sound index ' + field)
    starts = struct.unpack_from('<65537H', original, 64)
    _check(starts[0] == 0 and starts[-1] == count and all(a <= b for a, b in zip(starts, starts[1:])),
           'invalid prefix directory')
    prev = b''
    groups = [[] for _ in BANKS]
    for i in range(count):
        row = ROW.unpack_from(original, BASE + i * ROW.size)
        key, offset, size, flag, header_size, second, patch = row
        prefix = int.from_bytes(key[:2], 'big')
        head = flag & 0xffffff
        _check(key > prev and starts[prefix] <= i < starts[prefix+1] and flag >> 24 <= 2,
               f'invalid sound key at {i}')
        _check(BASE + count * ROW.size <= head and head + header_size <= len(original)
               and 27 <= second <= header_size - 27 and header_size < size <= LIMIT,
               f'invalid sound header at {i}')
        prev = key
        groups[key[0] >> 5].append((i, row))
    return original, count, groups


def _reader(script):
    # Keep the original address space and all SHA checks. The physical playback
    # hash is an independent field in a directory itself pinned in the PCK.
    replacements = (
        (b'const WIDTH := 64', b'const WIDTH := 100'),
        (b'return _directory.decode_u32(at+36)', b'return _directory.decode_u32(at+64)'),
        (b'if Verify.digest(buf)!=expected:',
         b'var physical:=_directory.slice(at+68,at+100).hex_encode()\n'
         b'\tvar identity:=physical if _directory[at+43]==2 else _directory.slice(at,at+32).hex_encode()\n'
         b'\tif identity!=expected or Verify.digest(buf)!=physical:'),
    )
    for old, new in replacements:
        _check(script.count(old) == 1, 'unexpected fast/sound.gd template')
        script = script.replace(old, new)
    return script


def _verify_bank(path, bank, group, directory, voices):
    """Reopen the emitted bank using only the new rows for physical reads."""
    digest = hashlib.sha256()
    with path.open('rb') as f:
        prefix = f.read(16)
        _check(prefix == MAGIC + struct.pack('<I', bank), 'wrong bank number')
        digest.update(prefix)
        for i, original in group:
            key, offset, size, flag, n, second, patch, logical, pin = MOBILE.unpack_from(
                directory, BASE + MOBILE.size * i)
            head = flag & 0xffffff
            _check(key == original[0] and logical == original[2] and flag >> 24 == original[3] >> 24
                   and offset == f.tell() and 27 <= second <= n - 27 and n < size <= LIMIT,
                   f'bad output record {i}')
            body = f.read(size - n)
            restored = _restore(directory[head:head + n], second, patch, body)
            _check(len(restored) == size and hashlib.sha256(restored).digest() == pin,
                   f'bad output stream {i}')
            if flag >> 24 == 2:
                _check(voices[key.hex()][:2] == [size, pin.hex()], 'converted voice mismatch')
            digest.update(body)
        total = f.tell()
        _check(not f.read(1) and total == struct.unpack_from('<I', directory, 16 + 4 * bank)[0],
               'output bank size mismatch')
    return [total, digest.hexdigest()]


def _ordered(pool, workers, group, stream, digest, prepare):
    # All disk I/O stays on the calling thread. Only submit bounded input.
    # A single larger clip runs alone, still subject to the 32 MiB format limit.
    pending = deque()
    reserved = 0
    for i, row in group:
        size = row[2]
        while pending and (len(pending) >= workers or reserved + size > PENDING_BYTES):
            length, future = pending.popleft()
            reserved -= length
            yield future.result()
        _check(row[1] == stream.tell(), f'invalid source offset {i}')
        body = stream.read(size - row[4])
        digest.update(body)
        pending.append((size, pool.submit(prepare, i, row, body)))
        reserved += size
    while pending:
        yield pending.popleft()[1].result()


def convert(source: Path, output: Path, members: dict[str, bytes], files: dict[str, list],
            *, mono_kbps: int = 40, stereo_kbps: int = 128, workers: int = 2) -> dict:
    """Write only smaller banks. Commit member and inventory changes after validation."""
    _check(type(workers) is int and 1 <= workers <= 4, 'workers must be 1 to 4')
    rates = (mono_kbps, stereo_kbps)
    _check(type(mono_kbps) is int and 1 <= mono_kbps <= 512
           and type(stereo_kbps) is int and 0 <= stereo_kbps <= 512, 'invalid Vorbis rates')
    source, output = source.resolve(), output.resolve()
    _check(not output.is_relative_to(source), 'audio output must be outside source')
    _check(all(not (output / f).exists() and not (output / f).is_symlink() for f in BANKS),
           'existing output sound bank')
    original, count, groups = _directory(members)
    reader = _reader(members['fast/sound.gd'])
    voices = json.loads(zstd.decompress(members['fast/voices.idx']))
    _check({r[0].hex() for g in groups for _, r in g if r[3] >> 24 == 2} == voices.keys(),
           'mismatched converted voice set')
    # Seven guide clips explicitly require the physical packet length.
    guide = members.get('flowchart/flow_guide_voice_source.gd', b'')
    fixed = set(re.findall(rb'"sha256"\s*:\s*"([a-f0-9]{64})"', guide))
    exe = os.environ.get('WINGLESS_FFMPEG', 'ffmpeg')
    available = subprocess.check_output([exe, '-v', 'error', '-encoders'], timeout=20,
                                        creationflags=NO_WINDOW)
    _check(re.search(rb'\blibvorbis\b', available), 'ffmpeg needs the libvorbis encoder')
    directory = bytearray(original[:BASE]) + bytearray(count * MOBILE.size)
    shared = {}
    before = sum(files[f][0] for f in BANKS)
    changes = {}
    reasons = Counter()
    changed = 0
    voice_changes = 0
    output.mkdir(parents=True, exist_ok=True)

    def progress(done):
        print(f'Android Vorbis {done}/{count} converted={changed} kept={done - changed}'
              f' reasons={dict(reasons)}', file=sys.stderr, flush=True)

    def prepare(i, row, body):
        key, _, logical, flag, n, second, patch = row
        head_pos, kind = flag & 0xffffff, flag >> 24
        head = original[head_pos:head_pos + n]
        raw = _restore(head, second, patch, body)
        voice = voices.get(key.hex())
        actual = hashlib.sha256(raw).digest()
        _check(len(raw) == logical and (voice[:2] == [logical, actual.hex()]
               if kind == 2 else actual == key), f'invalid original SHA or length {i}')
        try:
            if key.hex().encode() in fixed:
                raise KeepOriginal('flow_guide')
            packet = _candidate(encoders, raw, body, voice, rates)
        except KeepOriginal as exc:
            return i, row, (head, second, patch, body, actual), str(exc)
        return i, row, packet, None

    with ExitStack() as cleanup, ThreadPoolExecutor(workers) as pool, _Encoders(exe) as encoders:
        for bank, (name, group) in enumerate(zip(BANKS, groups)):
            src, dest = source / name, output / name
            size, pin = files[name]
            _check(src.is_file() and not src.is_symlink() and src.stat().st_size == size
                   and struct.unpack_from('<I', original, 16 + 4 * bank)[0] == size,
                   'invalid source size ' + name)
            digest = hashlib.sha256()
            with src.open('rb') as f, dest.open('xb') as out:
                cleanup.callback(dest.unlink, missing_ok=True)
                prefix = f.read(16)
                _check(prefix == MAGIC + struct.pack('<I', bank), 'invalid source header ' + name)
                digest.update(prefix)
                out.write(prefix)
                for i, row, packet, reason in _ordered(pool, workers, group, f, digest, prepare):
                    key, logical, kind = row[0], row[2], row[3] >> 24
                    head, second, patch, body, actual = packet
                    if reason:
                        reasons[reason] += 1
                    else:
                        changed += 1
                        if kind == 2:
                            voices[key.hex()][:2] = [len(head) + len(body), actual.hex()]
                            voice_changes += 1
                    if head not in shared:
                        _check(len(directory) + len(head) <= 1 << 24, 'sound header pool overflow')
                        shared[head] = len(directory)
                        directory.extend(head)
                    MOBILE.pack_into(directory, BASE + i * MOBILE.size, key, out.tell(),
                                     len(head) + len(body), shared[head] | kind << 24,
                                     len(head), second, patch, logical, actual)
                    out.write(body)
                    if (i + 1) % 500 == 0 or i + 1 == count:
                        progress(i + 1)
                _check(not f.read(1) and digest.hexdigest() == pin, 'invalid source bank ' + name)
                struct.pack_into('<I', directory, 16 + 4 * bank, out.tell())
            result = _verify_bank(dest, bank, group, directory, voices)
            if result == [size, pin]:
                dest.unlink()
            else:
                _check(result[0] < size, 'audio bank grew ' + name)
                changes[name] = result
        updates = {}
        if changes:
            updates['fast/sound.idx'] = bytes(directory)
            updates['fast/sound.gd'] = reader
            updates['fast/sound_identity.gd'] = (
                f'extends RefCounted\nconst SIZE := {len(directory)}\nconst COUNT := {count}\n'
                f'const SHA := "{_sha(directory)}"\n').encode()
            if voice_changes:
                plain = json.dumps(voices, sort_keys=True, separators=(',', ':')).encode()
                updates['fast/voices.idx'] = zstd.compress(plain, level=9)
        _check(sum(reasons.values()) + changed == count, 'unaccounted sound entries')
        files.update(changes)
        members.update(updates)
        cleanup.pop_all()
    after = sum(files[f][0] for f in BANKS)
    return dict(count=count, converted=changed, kept=count-changed, before=before, after=after,
                saved=before-after, mono_kbps=mono_kbps, stereo_kbps=stereo_kbps,
                reasons=dict(reasons), converted_voices=voice_changes, banks=len(changes),
                index_delta=len(members['fast/sound.idx']) - len(original))
