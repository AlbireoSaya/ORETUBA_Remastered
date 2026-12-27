"""Build a sparse, original-size Android art overlay for a verified beta1.

Requires Python 3.14 and a current system libwebp (tested with 1.5.0).
Set WINGLESS_LIBWEBP to the absolute library path if discovery fails.
On Windows use a matching-architecture shared libwebp with encoder and decoder.
Use before script tokenization and refresh fast/pins.gd after conversion.
"""
from compression import zstd
from itertools import batched
import ctypes as ct
import ctypes.util
import hashlib
import json
import os
from pathlib import Path
import re
import struct

from portable_data import checked_source


_INDEX = 'fast/art.idx'
_PAINT = 'fast/paint.gd'
_FOLDERS = ('image-library', 'gallery-catalog', 'portrait-reuse')
_TITLE = 'formal_data/prelude-image-admission/title-logo-shared-view.json'
_ALIASES = 'formal_data/image-library/restore-aliases.json'


class _WebP:
    """Use the simple libwebp API. All buffers passed to C have bounded dimensions."""

    def __init__(self):
        path = os.environ.get('WINGLESS_LIBWEBP')
        if path and not Path(path).is_absolute():
            raise ValueError('WINGLESS_LIBWEBP must be an absolute path')
        path = path or ctypes.util.find_library('webp')
        if not path:
            raise OSError('Install libwebp or set WINGLESS_LIBWEBP to its full path')
        lib = self.lib = ct.CDLL(path)
        for symbol in ('WebPGetEncoderVersion', 'WebPFree', 'WebPGetInfo',
                       'WebPDecodeRGBInto', 'WebPDecodeRGBAInto', 'WebPEncodeRGB', 'WebPEncodeRGBA'):
            if not hasattr(lib, symbol):
                raise OSError(f'Incomplete libwebp: missing {symbol} in {path}')
        ptr, size, num = ct.c_void_p, ct.c_size_t, ct.c_int
        lib.WebPGetEncoderVersion.argtypes = []
        lib.WebPGetEncoderVersion.restype = num
        version = lib.WebPGetEncoderVersion()
        self.version = '.'.join(str((version >> n) & 255) for n in (16, 8, 0))
        lib.WebPFree.argtypes = [ptr]
        lib.WebPFree.restype = None
        lib.WebPGetInfo.argtypes = [ct.c_char_p, size, ct.POINTER(num), ct.POINTER(num)]
        lib.WebPGetInfo.restype = num
        for mode in ('RGB', 'RGBA'):
            decode = getattr(lib, 'WebPDecode' + mode + 'Into')
            decode.argtypes = [ct.c_char_p, size, ptr, size, num]
            decode.restype = ptr
            encode = getattr(lib, 'WebPEncode' + mode)
            encode.argtypes = [ptr, num, num, num, ct.c_float, ct.POINTER(ptr)]
            encode.restype = size

    def decode(self, data, pixels, offset, w, h, channels):
        width, height = ct.c_int(), ct.c_int()
        count = w * h * channels
        if (channels not in (3, 4) or offset < 0 or offset + count > len(pixels)
                or not self.lib.WebPGetInfo(data, len(data), ct.byref(width), ct.byref(height))
                or (width.value, height.value) != (w, h)):
            raise ValueError('Invalid WebP dimensions')
        dst = ct.c_ubyte.from_buffer(pixels, offset)
        decode = self.lib.WebPDecodeRGBAInto if channels == 4 else self.lib.WebPDecodeRGBInto
        if not decode(data, len(data), ct.byref(dst), count, w * channels):
            raise ValueError('WebP decode failed')

    def encode(self, pixels, w, h, channels, quality):
        if channels not in (3, 4) or len(pixels) != w * h * channels or min(w, h) < 1:
            raise ValueError('Invalid WebP input')
        encode = self.lib.WebPEncodeRGBA if channels == 4 else self.lib.WebPEncodeRGB
        dst = ct.c_void_p()
        try:
            length = encode(ct.byref(ct.c_ubyte.from_buffer(pixels)), w, h, w * channels,
                            quality, ct.byref(dst))
            if not length or not dst:
                raise ValueError('WebP encode failed')
            return ct.string_at(dst, length)
        finally:
            self.lib.WebPFree(dst)


def _convert_packet(codec, packet, row, quality):
    # Mirror fast/art.gd Scanlines. A packet may contain just a patch atlas.
    if len(packet) < 20:
        raise ValueError('Short WFI header')
    magic, w, h, channels, bands = struct.unpack_from('<4s4H', packet)
    if (magic != b'WFB1' or row[9] != [w, h, bands] or channels != 3 + row[3]
            or not 2 <= bands <= 8 or not 1 <= w <= 16383 or not bands < h <= 16383
            or w * h > 16_000_000 or len(packet) < 12 + 4 * bands):
        raise ValueError('Invalid WFI header or layout')
    sizes = struct.unpack_from(f'<{bands}I', packet, 12)
    pos = 12 + 4 * bands
    if pos + sum(sizes) != len(packet):
        raise ValueError('Invalid WFI band lengths')
    pixels = bytearray(w * h * channels)
    for i, size in enumerate(sizes):
        data = packet[pos:pos + size]
        if (size < 26 or data[:4] != b'RIFF' or data[8:16] != b'WEBPVP8L'
                or data[20] != 47 or struct.unpack_from('<I', data, 4)[0] != size - 8):
            raise ValueError('Invalid WFI lossless WebP band')
        y = h * i // bands
        codec.decode(data, pixels, y * w * channels, w, h * (i + 1) // bands - y, channels)
        pos += size

    result = codec.encode(pixels, w, h, channels, quality)
    if len(result) >= len(packet):
        return None
    # Do not rely on the system encoder's alpha defaults. Check the entire result.
    alpha = pixels[3::4] if channels == 4 else None
    codec.decode(result, pixels, 0, w, h, channels)
    if alpha is not None and pixels[3::4] != alpha:
        raise ValueError('WebP changed alpha')
    return result


def _read(root, name, pin):
    buf = checked_source(root, name, pin[0]).read_bytes()
    if [len(buf), hashlib.sha256(buf).hexdigest()] != pin:
        raise ValueError('Unexpected source data: ' + name)
    return buf


def _preserve(source, files, art):
    # The transition adapter checks the exact R8 indices of 800x600 masks.
    # Keep all such image-library canvases. Gallery-only images are unrelated.
    keep = {key for key, row in art.items() if row[8] == 0 and row[1:3] == [800, 600]}
    if _TITLE in files:
        title = json.loads(_read(source, _TITLE, files[_TITLE]))
        keep.update(b['part']['sha256'] for b in title['bindings'].values())
    if _ALIASES in files:
        aliases = json.loads(_read(source, _ALIASES, files[_ALIASES]))
        for section in ('aliases', 'pending_exact_scoped_aliases', 'held'):
            keep.update(a['target_sha256'] for a in aliases.get(section, [])
                        if a.get('relation') == 'pixel_equal')
    # Reconstructing any of the above must use the original donor as well.
    keep.update({art[key][6] for key in keep if key in art and art[key][6]})
    return keep


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('Duplicate art key')
    return obj


def _read_index(data, files):
    decoder = zstd.ZstdDecompressor()
    raw = decoder.decompress(data, max_length=8388608)
    if not decoder.eof or decoder.unused_data or len(raw) >= 8388608:
        raise ValueError('Invalid or oversized art index')
    art = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(art, dict):
        raise ValueError('Invalid art index')
    sources = {}
    for key, row in art.items():
        if (not re.fullmatch('[0-9a-f]{64}', key) or not isinstance(row, list)
                or len(row) not in (9, 10) or row[8] not in (0, 1, 2) or row[3] not in (0, 1)
                or any(type(row[i]) is not int for i in (0, 1, 2, 3, 4, 8))
                or min(row[:3]) < 1 or not 0 < row[4] <= 64 * 1024 * 1024
                or not isinstance(row[6], str) or not isinstance(row[7], list)
                or bool(row[6]) != bool(row[7]) or len(row[7]) % 6):
            raise ValueError('Invalid art row: ' + key)
        stem = f'formal_data/{_FOLDERS[row[8]]}/objects/{key[:2]}/{key}'
        name = stem + ('.wfi' if len(row) == 10 else '.webp')
        if files.get(name) != row[4:6]:
            raise ValueError('Art index disagrees with inventory: ' + name)
        if len(row) == 10:
            if stem + '.webp' in files:
                raise ValueError('Conflicting WebP destination: ' + stem)
            sources[key] = name
    for key, row in art.items():
        w, h = row[1:3]
        if row[6]:
            parent = art.get(row[6])
            if not parent or parent[6] or parent[8] != row[8] or parent[1:4] != row[1:4]:
                raise ValueError('Invalid patch donor: ' + key)
            w = h = 0
            for u, v, dx, dy, x, y in batched(row[7], 6):
                if (min(u, v, x, y) < 0 or min(dx, dy) < 1
                        or x + dx > row[1] or y + dy > row[2]):
                    raise ValueError('Invalid patch rectangle: ' + key)
                w, h = max(w, u + dx), max(h, v + dy)
        if len(row) == 10 and (not isinstance(row[9], list) or row[9][:2] != [w, h]):
            raise ValueError('Invalid WFI atlas: ' + key)
    if set(sources.values()) != {n for n in files if n.endswith('.wfi')}:
        raise ValueError('Unindexed WFI files')
    return art, sources


def _update_index(members, art):
    raw = json.dumps(art, separators=(',', ':')).encode()
    packed = zstd.compress(raw, level=9)
    updates = {_INDEX: packed}
    if _PAINT in members:
        # Paint still checks the reader, access code, live files and original
        # var_to_bytes([row, donor]) receipt before accepting a shortcut.
        # Only point it at this index. Never issue new pixel receipts.
        def table_pin(data):
            return b'const TABLE:="' + hashlib.sha256(data).hexdigest().encode() + b'"'

        old = table_pin(members[_INDEX])
        script = members[_PAINT]
        if script.count(old) != 1:
            raise ValueError('Paint reader does not match the source art index')
        updates[_PAINT] = script.replace(old, table_pin(packed), 1)
    members.update(updates)


def convert(source: Path, output: Path, members: dict[str, bytes], files: dict[str, list],
            *, quality: int = 80) -> dict:
    """Replace smaller WFI encodings only. The caller verifies the source inventory.

    Updates files, fast/art.idx and the optional fast/paint.gd table pin.
    If that reader is absent its old pin disables the shortcut. The report counts WFI
    sources only. Kept includes protected files. The caller refreshes fast/pins.gd.
    """
    if type(quality) is not int or not 0 <= quality <= 100:
        raise ValueError('WebP quality must be an integer from 0 to 100')
    source, output = source.resolve(), output.resolve()
    if output.is_relative_to(source) or source.is_relative_to(output):
        raise ValueError('Source and output must be disjoint')
    art, sources = _read_index(members[_INDEX], files)
    keep = _preserve(source, files, art) & sources.keys()
    before = sum(art[key][4] for key in sources)
    codec = _WebP() if len(keep) < len(sources) else None
    replacements = {}
    created = []
    saved = 0
    try:
        for key, old in sources.items():
            if key in keep:
                continue
            row = art[key]
            packet = _read(source, old, row[4:6])
            try:
                result = _convert_packet(codec, packet, row, quality)
            except ValueError as error:
                raise ValueError(f'{old}: {error}') from error
            if result is None:
                continue
            new = old[:-4] + '.webp'
            target = output / new
            if not target.parent.resolve().is_relative_to(output):
                raise ValueError('Linked output path: ' + new)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                created.append(target)
                stream.write(result)
            pin = [len(result), hashlib.sha256(result).hexdigest()]
            # Keep the source PNG identity and logical byte count, dimensions,
            # mode, donor, slot coordinates and folder. Nine fields select WebP.
            art[key] = row[:4] + pin + row[6:9]
            replacements[old] = (new, pin)
            saved += row[4] - len(result)
        if replacements:
            _update_index(members, art)
    except BaseException:
        for target in created:
            target.unlink(missing_ok=True)
        raise
    for old, (new, pin) in replacements.items():
        del files[old]
        files[new] = pin
    return dict(converted=len(replacements), kept=len(sources) - len(replacements),
                protected=len(keep), before=before, after=before - saved, saved=saved,
                quality=quality, libwebp=codec.version if codec else None)
