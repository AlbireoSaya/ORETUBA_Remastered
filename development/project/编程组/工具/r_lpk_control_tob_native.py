#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""r_lpk_full_tob_native.py - ISSUE-20261011-02 full TOB native load/release verifier.

Scope
-----
Runs the real original x86 SCRIPT.LPK archive factory 0x490850 (original CRT init
0x50A11A mode 1, pre-opened read-only handle plus lpk_media aux key registry) and
keeps the original reader object/vtable (0x51A92C, slot +0x18 = 0x491360) that the
factory produced in this very run.  Then, per selected *.tob entry and per mode,
runs the real 0x4AC960 TOB loader with the original resource open 0x47E4C0 and the
original provider virtual 0x51A3A0 + 8 = 0x492450, which routes to 0x492370
(archive open by name), 0x491360 (reader), 0x4F9A20 (trie match), 0x491430 (read)
and 0x4912A0 / compressed 0x4B0C80.  Release is the original 0x4ACE30 (mode 0,
delete index 0) or 0x4ACD20 (mode 1, pop).

No archivecall / LPK stand-in is used: the archive body is served by the reader
object the original factory built from the pre-opened read-only SCRIPT.LPK handle.
Every new/delete still goes through the original CRT (0x50577F malloc / 0x44B6B0
free -> real HeapAlloc/HeapFree bridged to real host heap memory).

The original EXE is only executed as a Unicorn x86 guest.  It is never launched by
the OS and no original DLL is loaded.  Nothing is written outside the workspace and
the stage never receives payload bytes, script text or index keys: results carry
numeric fields, path names, hashes and observation fields only.

Facts this tool needs but cannot invent are read from the original code / already
validated SDK helpers.  A missing or unknown fact raises; nothing is stubbed.
"""
from pathlib import Path
import sys
import json
import hashlib
import struct
import collections
import traceback

def _find_workspace_root():
    _here = Path(__file__).resolve().parent
    for _candidate in (_here, *_here.parents):
        if (_candidate / "AGENTS.md").is_file() and (_candidate / "Galgame.md").is_file():
            return _candidate
    raise RuntimeError(
        "workspace root not found: no ancestor of %s contains AGENTS.md and Galgame.md" % _here
    )


ROOT = _find_workspace_root()
PROJECT = '我们没有翅膀——格雷塔迦露德与柳木原'
GROUP = ROOT / '工程' / PROJECT / '编程组'
sys.path[:0] = [
    str(ROOT / '工具' / 'unicorn-2.1.4-py314'),
    str(ROOT / '工程' / '我们没有翅膀R' / '工具'),
    str(GROUP / '工具'),
    str(GROUP / '逆向引擎'),
]

from pe_min import PE
from lucifen_vm_micro import map_pe
from lucifen_thiscall_probe import invoke_thiscall_args
from lucifen_cdecl_probe import invoke_cdecl
from lucifen_host_memory import HostMemory
from lucifen_guest_memory_bridge import GuestMemoryBlocks
from lucifen_readonly_io_bridge import ReadOnlyFiles
from lucifen_readonly_io_guest import bridge_ReadFile, bridge_SetFilePointer, bridge_CloseHandle
from lucifen_host_string_bridge import bridge_lstrcpyA, read_z
from lucifen_host_path_bridge import bridge_lstrlenA
from lucifen_host_version import host_version_ex_a, host_upper_ascii_z
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX, UC_X86_REG_ESP, UC_X86_REG_EIP
import lpk_media as M

EXE_SHA256 = 'b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'
PATH_CAP = 260

# Proven native return-address sets.  Heap API checks stay strict; anything else is
# recorded as unverified instead of being silently accepted as a proven site.
RA_HEAPCREATE = {0x50A131}
RA_HEAPALLOC = {0x507630}
RA_HEAPFREE = {0x506668}
RA_GLOBALALLOC = {0x491E44}
RA_GLOBALFREE = {0x491E62, 0x4F8687, 0x4AC10A, 0x4ACEE7, 0x4ACD58}
RA_GETVERSION = {0x509FF7}
RA_READFILE = {0x49151F, 0x491580, 0x4908EC, 0x490A6B}
RA_SETFILEPOINTER = {0x49133F}
RA_LSTRCPY = {0x49424F, 0x4943DA}
RA_LSTRLEN = {0x490965, 0x490ED5}
RA_CHARUPPER = {0x490958}

FRAME = 0x2007000
B = 0x2008000 - 0x254
RESOURCE = B + 0x2C
OBJECT_SLOT = B + 0x24
CTX = 0x1002000
VBUF = 0x1060000
SCRIPT_HEAD = 0x1061000
PROVIDER = 0x1010000
NAME_BUF = 0x1020000
OUT_BUF = 0x1021000
STRING_BUF = 0x1025000
HEAD = 0x102F000
NODE = 0x1030000
ENTRY = 0x1034000
CWD = b'Q:\\LPK\\SCRIPT\\'

CHAIN = (0x430910, 0x4ACF80, 0x4AC960, 0x47E4C0, 0x492450, 0x492370, 0x491360, 0x4F9A20, 0x491430,
         0x4912A0, 0x4B0C80, 0x4AC0E0, 0x47E8D0, 0x487880, 0x4ACD20, 0x4ACE30)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def read_u32(uc, addr):
    return struct.unpack('<I', bytes(uc.mem_read(addr, 4)))[0]


def read_z_guest(uc, addr, limit):
    out = bytearray()
    for i in range(limit):
        b = bytes(uc.mem_read(addr + i, 1))[0]
        if b == 0:
            return bytes(out)
        out.append(b)
    raise RuntimeError('unterminated string at %#x' % addr)


def parse_args(argv):
    stage = None
    limit = 1
    i = 0
    while i < len(argv):
        if argv[i] == '--limit':
            if i + 1 >= len(argv):
                raise SystemExit('--limit needs a value')
            limit = int(argv[i + 1])
            i += 2
        elif stage is None:
            stage = argv[i]
            i += 1
        else:
            raise SystemExit('usage: r_lpk_full_tob_native.py <new-stage-dir> [--limit N]')
    if stage is None:
        raise SystemExit('usage: r_lpk_full_tob_native.py <new-stage-dir> [--limit N]')
    if limit < 0:
        raise SystemExit('--limit must be >= 0')
    return Path(stage), limit


def guard_stage(literal):
    if not literal.is_absolute():
        raise SystemExit('stage must be an absolute path')
    stage = literal.resolve(strict=False)
    workspace = ROOT.resolve(strict=False)
    allowed = [workspace / '临时', workspace / '子代理工作区']

    def under(p, b):
        try:
            p.relative_to(b)
            return True
        except ValueError:
            return False

    if not any(under(stage, b) for b in allowed):
        raise SystemExit('stage must be under 临时/ or 子代理工作区/')
    probe = literal
    while True:
        try:
            attrs = probe.lstat().st_file_attributes
        except OSError:
            pass
        else:
            if attrs & 0x400:
                raise SystemExit('stage path contains a reparse point: %s' % probe)
        if probe == probe.parent:
            break
        probe = probe.parent
    if stage.exists():
        raise SystemExit('stage already exists: %s' % stage)
    if not stage.parent.is_dir():
        raise SystemExit('stage parent must exist: %s' % stage.parent)
    return stage


def main(argv=None):
    stage_arg, limit = parse_args(sys.argv[1:] if argv is None else argv)
    stage = guard_stage(stage_arg)
    stage.mkdir(exist_ok=False)
    state = {'last_api': None, 'eip': None}
    try:
        summary = run(stage, limit, state)
    except BaseException as exc:
        failure = {
            'stage': str(stage),
            'error': '%s: %s' % (type(exc).__name__, exc),
            'eip': None if state.get('eip') is None else hex(state['eip']),
            'last_api': state.get('last_api'),
            'traceback': traceback.format_exc()[-4000:],
        }
        (stage / 'failure.json').write_text(json.dumps(failure, ensure_ascii=False, indent=2), encoding='utf-8')
        print(json.dumps(failure, ensure_ascii=False), flush=True)
        return 1
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0


def run(stage, limit, state):
    exe = ROOT / '备份' / '我们没有翅膀R-安装介质' / 'SET_UP' / 'ORETUBAR.EXE'
    script_lpk = ROOT / '备份' / '我们没有翅膀R-安装介质' / 'SET_UP' / 'SCRIPT.LPK'
    source_dir = ROOT / '工程' / '我们没有翅膀R' / '语料' / 'R版SCRIPT'
    for path in (exe, script_lpk):
        if not path.is_file():
            raise RuntimeError('missing required read-only input: %s' % path)
    if not source_dir.is_dir():
        raise RuntimeError('missing immutable R SCRIPT source dir: %s' % source_dir)
    pe = PE(str(exe))
    digest = sha256_bytes(pe.data)
    if digest != EXE_SHA256:
        raise RuntimeError('ORETUBAR.EXE sha256 mismatch: %s' % digest)

    lp = M.load(str(script_lpk))
    hx = struct.unpack_from('<I', lp['mm'], 4)[0] ^ lp['k2']
    flags = hx >> 24
    ts = hx & 0xFFFFFF
    if flags & 1:
        ts = (ts << 11) - 8
    index = bytearray(lp['mm'][8:8 + ts])
    M.X.decrypt_table(index, lp['k2'], M.X.ROTATE_PATTERN)
    index_sha = sha256_bytes(bytes(index))
    plen = index[4]
    idx_mode = int(index[5 + plen] != 0)
    trie_start = 10 + plen
    trie_bytes = struct.unpack_from('<I', index, 6 + plen)[0]
    entry_start = trie_start + trie_bytes
    esize = 13 if (flags & 8) else 9
    traversed = list(M.X.traverse_index(index, trie_start, 4 if idx_mode else 2, entry_start, esize))
    if len(traversed) != len(lp['ents']):
        raise RuntimeError('traversed %d index entries but lpk_media reports %d'
                           % (len(traversed), len(lp['ents'])))

    src_map = {}
    for path in source_dir.iterdir():
        if path.is_file():
            src_map[path.name.lower()] = path

    cases = []
    for off, name in traversed:
        if not name.lower().endswith('.tob'):
            continue
        key = name.lower()
        if key not in lp['ents']:
            raise RuntimeError('no lpk_media entry for %s' % name)
        if key not in src_map:
            raise RuntimeError('no immutable R SCRIPT source for %s' % name)
        ent = lp['ents'][key]
        dec = ent['so'] or ent['sc']
        sto = ent['sc']
        if not (1 <= dec <= (1 << 20)):
            continue
        cases.append({'name': name, 'stem': Path(name).stem,
                      'index': (off - entry_start) // esize,
                      'decoded_size': dec, 'stored_size': sto,
                      'source': src_map[key]})
    cases.sort(key=lambda c: (c['decoded_size'], c['name']))
    if not cases:
        raise RuntimeError('no *.tob entries found in the SCRIPT index')
    if limit:
        cases = cases[:limit]

    u = map_pe(pe)
    u.mem_map(0, 4096)
    u.mem_map(0x1FE0000, 0x20000)
    # FRAME is already mapped by map_pe (stack region); do not map again.
    u.mem_write(0, b'\xff' * 4)
    aux = M.aux_for(str(script_lpk)) or (0, 0)
    u.mem_write(0x5357F0, struct.pack('<I', aux[0]))
    u.mem_write(0x5357F8, struct.pack('<I', aux[1]))
    u.mem_write(0x5357F4, b'\0')

    proxy = {
        0x200E200: ('HeapCreate', 0x518104, 12),
        0x200E210: ('HeapDestroy', 0x518108, 4),
        0x200E220: ('HeapAlloc', 0x51814C, 12),
        0x200E230: ('HeapFree', 0x518168, 12),
        0x200E240: ('GlobalAlloc', 0x5181CC, 8),
        0x200E250: ('GlobalFree', 0x518194, 4),
        0x200E260: ('GetVersionExA', 0x518278, 4),
        0x200E270: ('ReadFile', 0x518248, 20),
        0x200E280: ('SetFilePointer', 0x518244, 16),
        0x200E290: ('lstrcpyA', 0x5181DC, 8),
        0x200E2A0: ('lstrlenA', 0x5181C4, 4),
        0x200E2B0: ('CharUpperA', 0x5182EC, 4),
        0x200E2C0: ('CloseHandle', 0x5181BC, 4),
        0x200E2D0: ('CreateFileA', 0x51824C, 28),
        0x200E2E0: ('GetFileSize', 0x518250, 8),
        0x200E2F0: ('lstrcatA', 0x5181C8, 8),
        0x200E300: ('CharLowerA', 0x5182E8, 4),
    }
    for addr, (n, iat, argc) in proxy.items():
        u.mem_write(iat, struct.pack('<I', addr))
        u.mem_write(addr, b'\xc2' + struct.pack('<H', argc))

    heap_handles = {}
    versions = []
    total_counts = collections.Counter()
    total_ra = collections.Counter()
    current = {'trace': [], 'events': [], 'counts': collections.Counter(),
               'ra': collections.Counter(), 'unverified': []}

    with HostMemory() as memory, ReadOnlyFiles([script_lpk]) as files:
        mirror = GuestMemoryBlocks(u, memory)
        token, err = files.open(script_lpk)
        if err != 0:
            raise RuntimeError('cannot open SCRIPT.LPK read-only (err %d)' % err)

        def on_chain(uc, addr, size, user):
            current['trace'].append(addr)

        def api_hook(uc, addr, size, user):
            name, iat, argc = proxy[addr]
            esp = uc.reg_read(UC_X86_REG_ESP)
            ra = struct.unpack('<I', bytes(uc.mem_read(esp, 4)))[0]
            args = list(struct.unpack('<%dI' % (argc // 4), bytes(uc.mem_read(esp + 4, argc))))
            rd = lambda q, k: bytes(uc.mem_read(q, k))
            wr = lambda q, b: uc.mem_write(q, b)
            current['counts'][name] += 1
            current['ra'][(name, ra)] += 1
            state['last_api'] = {'api': name, 'args': [int(x) for x in args],
                                 'native_return_address': ra}
            event = {'api': name, 'args': [int(x) for x in args], 'ra': ra}
            value = 0
            if name == 'HeapCreate':
                if ra not in RA_HEAPCREATE:
                    raise RuntimeError('HeapCreate ra %#x' % ra)
                actual = memory.heap_create(*args)
                if actual == 0:
                    raise RuntimeError('HeapCreate failed')
                value = 0x68000000 + len(heap_handles)
                heap_handles[value] = actual
            elif name == 'HeapDestroy':
                if args[0] not in heap_handles:
                    raise RuntimeError('HeapDestroy unknown heap %#x' % args[0])
                value = int(memory.heap_destroy(heap_handles.pop(args[0])))
                if value != 1:
                    raise RuntimeError('HeapDestroy failed')
            elif name == 'HeapAlloc':
                if ra not in RA_HEAPALLOC:
                    raise RuntimeError('HeapAlloc ra %#x' % ra)
                if args[0] not in heap_handles:
                    raise RuntimeError('HeapAlloc unknown heap %#x' % args[0])
                actual = memory.heap_alloc(heap_handles[args[0]], args[1], args[2])
                if actual == 0:
                    raise RuntimeError('HeapAlloc failed')
                value = mirror.bind(actual)
                event['rounded_allocation_size'] = memory.size(actual)
            elif name == 'HeapFree':
                if ra not in RA_HEAPFREE:
                    raise RuntimeError('HeapFree ra %#x' % ra)
                if args[2] not in mirror._by_guest:
                    raise RuntimeError('HeapFree unregistered guest block %#x' % args[2])
                mirror.sync(args[2])
                actual = mirror.host_pointer(args[2])
                value = int(memory.heap_free(heap_handles[args[0]], args[1], actual))
                if value != 1:
                    raise RuntimeError('HeapFree failed')
                mirror.unmap(args[2])
            elif name == 'GlobalAlloc':
                if ra not in RA_GLOBALALLOC:
                    raise RuntimeError('GlobalAlloc ra %#x' % ra)
                actual = memory.global_alloc(*args)
                if actual == 0:
                    raise RuntimeError('GlobalAlloc failed')
                value = mirror.bind(actual)
                event['allocation_size'] = memory.size(actual)
            elif name == 'GlobalFree':
                if args[0] == 0:
                    value = 0
                else:
                    if ra not in RA_GLOBALFREE:
                        raise RuntimeError('GlobalFree ra %#x' % ra)
                    if args[0] not in mirror._by_guest:
                        raise RuntimeError('GlobalFree unregistered guest block %#x' % args[0])
                    mirror.sync(args[0])
                    if memory.global_free(mirror.host_pointer(args[0])) != 0:
                        raise RuntimeError('GlobalFree failed')
                    mirror.unmap(args[0])
                    value = 0
            elif name == 'GetVersionExA':
                if ra not in RA_GETVERSION:
                    raise RuntimeError('GetVersionExA ra %#x' % ra)
                ok, data, err = host_version_ex_a(rd(args[0], 148))
                if not ok or err != 0:
                    raise RuntimeError('GetVersionExA failed')
                wr(args[0], data)
                value = int(ok)
                versions.append(list(struct.unpack('<5I', data[:20])))
                event['observed_version'] = versions[-1]
            elif name == 'ReadFile':
                if args[0] == token:
                    if ra not in RA_READFILE:
                        current['unverified'].append('ReadFile@%#x' % ra)
                    v, err = bridge_ReadFile(files, rd, wr, *args)
                    if v != 1 or err != 0:
                        raise RuntimeError('ReadFile failed err %d' % err)
                    got = struct.unpack('<I', bytes(uc.mem_read(args[3], 4)))[0]
                    if got != args[2]:
                        raise RuntimeError('ReadFile short read %d != %d' % (got, args[2]))
                    event['actual_bytes_read'] = got
                    if ra != 0x4908EC and args[2] != 0:
                        blocks = [k for k, vv in mirror._by_guest.items()
                                  if k <= args[1] and args[1] + args[2] <= k + vv[3]]
                        if len(blocks) != 1:
                            raise RuntimeError('ReadFile buffer %#x+%d not in a unique mirror block'
                                               % (args[1], args[2]))
                        mirror.sync(blocks[0])
                    value = 1
                else:
                    event['rejected_handle'] = hex(args[0])
                    value = 0
            elif name == 'SetFilePointer':
                if args[0] == token:
                    if ra not in RA_SETFILEPOINTER:
                        current['unverified'].append('SetFilePointer@%#x' % ra)
                    v, err = bridge_SetFilePointer(files, rd, wr, *args)
                    if err != 0 or v != args[1]:
                        raise RuntimeError('SetFilePointer failed err %d value %d' % (err, v))
                    value = v
                else:
                    event['rejected_handle'] = hex(args[0])
                    value = 0xFFFFFFFF
            elif name == 'CloseHandle':
                if args[0] == token:
                    v, err = bridge_CloseHandle(files, args[0])
                    if v != 1 or err != 0:
                        raise RuntimeError('CloseHandle failed err %d' % err)
                    value = 1
                else:
                    event['rejected_handle'] = hex(args[0])
                    value = 0
            elif name == 'CreateFileA':
                path = read_z(rd, args[0], PATH_CAP)
                event['path'] = path.decode('latin-1')
                event['request'] = [int(x) for x in args[1:]]
                low = path.lower()
                if not (low.startswith(b'q:\\') or low.startswith(b'q:/')):
                    raise RuntimeError('CreateFileA outside the virtual Q: root: %r' % path)
                value = 0xFFFFFFFF
            elif name == 'GetFileSize':
                if args[0] == token:
                    value = script_lpk.stat().st_size & 0xFFFFFFFF
                else:
                    event['rejected_handle'] = hex(args[0])
                    value = 0xFFFFFFFF
            elif name == 'lstrcpyA':
                if ra not in RA_LSTRCPY:
                    current['unverified'].append('lstrcpyA@%#x' % ra)
                value = bridge_lstrcpyA(rd, wr, args[0], args[1], PATH_CAP)
            elif name == 'lstrlenA':
                if ra not in RA_LSTRLEN:
                    current['unverified'].append('lstrlenA@%#x' % ra)
                value = bridge_lstrlenA(rd, args[0], PATH_CAP)
            elif name == 'lstrcatA':
                current['unverified'].append('lstrcatA@%#x' % ra)
                dest, src = args[0], args[1]
                if dest == 0 or src == 0:
                    raise RuntimeError('lstrcatA null argument')
                base = bytearray(uc.mem_read(dest, PATH_CAP))
                merged = read_z(rd, dest, PATH_CAP) + read_z(rd, src, PATH_CAP)
                if len(merged) + 1 > PATH_CAP:
                    raise RuntimeError('lstrcatA overflow')
                base[:len(merged)] = merged
                base[len(merged)] = 0
                wr(dest, bytes(base))
                value = dest
            elif name == 'CharLowerA':
                current['unverified'].append('CharLowerA@%#x' % ra)
                payload = read_z(rd, args[0], PATH_CAP)
                if any(b > 0x7F for b in payload):
                    raise RuntimeError('CharLowerA non-ASCII payload')
                wr(args[0], bytes((b + 32) if 65 <= b <= 90 else b for b in payload) + b'\0')
                value = args[0]
            elif name == 'CharUpperA':
                if ra not in RA_CHARUPPER:
                    raise RuntimeError('CharUpperA ra %#x' % ra)
                payload = read_z(rd, args[0], PATH_CAP)
                wr(args[0], host_upper_ascii_z(payload) + b'\0')
                value = args[0]
            else:
                raise RuntimeError('unhandled proxy api %r' % name)
            event['result'] = value & 0xFFFFFFFF
            current['events'].append(event)
            uc.reg_write(UC_X86_REG_EAX, value & 0xFFFFFFFF)

        proxy_hook = u.hook_add(UC_HOOK_CODE, api_hook, begin=0x200E200, end=0x200E3FF)
        trace_hooks = [u.hook_add(UC_HOOK_CODE, on_chain, begin=a, end=a) for a in CHAIN]

        def guarded(fn):
            try:
                return fn()
            except BaseException:
                try:
                    state['eip'] = u.reg_read(UC_X86_REG_EIP)
                except Exception:
                    pass
                raise

        seh = bytes(u.mem_read(0, 4))
        if guarded(lambda: invoke_cdecl(u, 0x50A11A, [1], timeout=0)) != 1:
            raise RuntimeError('original CRT init 0x50A11A mode 1 failed')
        if bytes(u.mem_read(0, 4)) != seh:
            raise RuntimeError('FS:[0] head changed during CRT init')
        if read_u32(u, 0x568408) != 1:
            raise RuntimeError('original CRT heap mode is not 1')

        u.mem_write(0x100C000, b'SCRIPT.LPK\0')
        u.mem_write(0x100C800, b'\xd5' * 4)
        reader = guarded(lambda: invoke_thiscall_args(u, 0x490850, 0, [0x100C000, token, 0x100C800],
                                                      timeout=0, count=ts * 12 + 1000000))
        if not reader:
            raise RuntimeError('original factory 0x490850 returned no reader')
        if read_u32(u, 0x100C800) != 0:
            raise RuntimeError('original factory status slot is not 0')
        if mirror.live_count != 3:
            raise RuntimeError('factory live blocks %d != 3 (object/index/name)' % mirror.live_count)
        raw = mirror.sync(reader)
        if struct.unpack_from('<I', raw, 0)[0] != 0x51A92C:
            raise RuntimeError('reader vtable mismatch')
        if struct.unpack_from('<I', raw, 8)[0] != token:
            raise RuntimeError('reader handle field mismatch')
        if raw[12:17] != bytes((flags >> i) & 1 for i in range(5)):
            raise RuntimeError('reader flag bytes mismatch')
        if struct.unpack_from('<I', raw, 20)[0] != lp['k1']:
            raise RuntimeError('reader key field mismatch')
        if struct.unpack_from('<I', raw, 24)[0] != len(traversed):
            raise RuntimeError('reader entry count mismatch')
        index_ptr, trie_ptr = struct.unpack_from('<II', raw, 28)
        if mirror.sync(index_ptr)[:ts] != bytes(index):
            raise RuntimeError('reader index bytes differ from the independent cross-check')
        if raw[36:38] != bytes([idx_mode, plen]):
            raise RuntimeError('reader trie mode/prefix bytes mismatch')
        if trie_ptr != index_ptr + trie_start:
            raise RuntimeError('reader trie pointer mismatch')
        prefix_ptr, entries_ptr, reader_name_ptr = struct.unpack_from('<III', raw, 40)
        if prefix_ptr != index_ptr + 5 or entries_ptr != index_ptr + entry_start:
            raise RuntimeError('reader prefix/entry pointers mismatch')
        if mirror.sync(reader_name_ptr)[:11] != b'SCRIPT.LPK\0':
            raise RuntimeError('reader name bytes mismatch')
        if raw[52:60] != b'\0' * 8:
            raise RuntimeError('reader padding mismatch')
        factory_raw_sha = sha256_bytes(raw)
        prefix_sha = sha256_bytes(bytes(u.mem_read(prefix_ptr, plen)))
        u.mem_write(0x5357CC, struct.pack('<I', PROVIDER))
        u.mem_write(0x5357FC, CWD + b'\0')
        source_image = bytes(u.mem_read(pe.image_base, pe.size_image))

        def reset_case(mode, stem):
            u.mem_write(FRAME, bytes(0x2000))
            u.mem_write(CTX, bytes(0x400))
            u.mem_write(PROVIDER, bytes(0x100))
            u.mem_write(NAME_BUF, bytes(0x100))
            u.mem_write(OUT_BUF, bytes(0x100))
            u.mem_write(STRING_BUF, bytes(0x200))
            u.mem_write(HEAD, bytes(0x100))
            u.mem_write(NODE, bytes(0x100))
            u.mem_write(ENTRY, bytes(0x100))
            u.mem_write(VBUF, bytes(0x1000))
            u.mem_write(SCRIPT_HEAD, bytes(0x1000))
            if mode:
                alloc = guarded(lambda: invoke_cdecl(u, 0x50577f, [8], timeout=0))
                if not alloc or alloc == 0:
                    raise RuntimeError('mode1 context vector allocation failed')
                begin = alloc
                end = begin + 8
            else:
                begin = 0
                end = 0
            seeds = {CTX + 8: begin, CTX + 0xC: end, CTX + 0x10: end if begin else 0,
                     CTX + 0x18: SCRIPT_HEAD, CTX + 0x1C: 0, CTX + 0x20: 0,
                     CTX + 0x24: 0xFFFFFFFF, CTX + 0x428: CTX + 0x28, CTX + 0x43C: 418,
                     CTX + 0x440: 0, CTX + 0x444: 0, CTX + 0x448: 0,
                     SCRIPT_HEAD: SCRIPT_HEAD, SCRIPT_HEAD + 4: SCRIPT_HEAD,
                     0x5357CC: PROVIDER}
            for addr, value in seeds.items():
                u.mem_write(addr, struct.pack('<I', value & 0xFFFFFFFF))
            if mode:
                u.mem_write(begin, struct.pack('<I', 0x70000000))
                u.mem_write(begin + 4, struct.pack('<I', 0x70000001))
            u.mem_write(0x5357FC, CWD + b'\0')
            u.mem_write(PROVIDER, struct.pack('<I', 0x51A3A0))
            u.mem_write(PROVIDER + 8, struct.pack('<I', HEAD + 0x100))
            u.mem_write(PROVIDER + 12, struct.pack('<I', 0))
            u.mem_write(PROVIDER + 0x24, struct.pack('<I', HEAD))
            u.mem_write(HEAD, struct.pack('<I', NODE))
            u.mem_write(NODE, struct.pack('<I', HEAD))
            u.mem_write(NODE + 8, struct.pack('<I', ENTRY))
            u.mem_write(ENTRY, struct.pack('<I', reader))
            u.mem_write(ENTRY + 4, struct.pack('<I', STRING_BUF))
            u.mem_write(ENTRY + 12, struct.pack('<I', 0))
            u.mem_write(HEAD + 0x100, struct.pack('<I', HEAD + 0x100))
            u.mem_write(STRING_BUF, CWD.lower() + b'\0')
            u.mem_write(NAME_BUF, stem.encode('ascii') + b'\0')
            u.mem_write(OUT_BUF, b'\xd5' * 8)

        def object_state(obj):
            st = {'object': obj, 'raw_pointer': None, 'name': None, 'name_pointer': None,
                  'index': None, 'body_offset': None, 'aux_pointer': None,
                  'raw_sha256': None}
            if not obj or obj not in mirror._by_guest:
                return st
            raw_obj = bytes(u.mem_read(obj, 0x14))
            st['raw_sha256'] = sha256_bytes(raw_obj)
            st['raw_pointer'] = struct.unpack_from('<I', raw_obj, 0)[0]
            st['name_pointer'] = struct.unpack_from('<I', raw_obj, 4)[0]
            st['index'] = struct.unpack_from('<I', raw_obj, 8)[0]
            st['body_offset'] = struct.unpack_from('<I', raw_obj, 0xC)[0]
            st['aux_pointer'] = struct.unpack_from('<I', raw_obj, 0x10)[0]
            if st['name_pointer']:
                try:
                    st['name'] = read_z_guest(u, st['name_pointer'], PATH_CAP).decode('latin-1')
                except Exception:
                    st['name'] = None
            return st



        rows = []
        try:
            for case in cases:
                expected = case['source'].read_bytes()
                if len(expected) != case['decoded_size']:
                    raise RuntimeError('source size %d != index decoded size %d for %s'
                                       % (len(expected), case['decoded_size'], case['name']))
                expected_sha = sha256_bytes(expected)
                for mode in (0, 1):
                    reset_case(mode, case['stem'])
                    current['trace'] = []
                    current['events'] = []
                    current['counts'] = collections.Counter()
                    current['ra'] = collections.Counter()
                    current['unverified'] = []
                    live_before = mirror.live_count
                    entry_addr = 0x4ACF80 if mode else 0x430910
                    budget = case['decoded_size'] * 400 + 800000
                    rc = guarded(lambda: invoke_thiscall_args(u, entry_addr, CTX, [NAME_BUF],
                                                              timeout=0, count=budget))
                    if mode == 0:
                        if rc != 0:
                            raise RuntimeError('0x430910 returned %d for %s mode %d' % (rc, case['name'], mode))
                    else:
                        if rc == 0:
                            raise RuntimeError('0x4ACF80 returned 0 for %s mode %d' % (rc, case['name'], mode))
                    live_after_load = mirror.live_count
                    if mode:
                        begin = read_u32(u, CTX + 8)
                        end = read_u32(u, CTX + 0xC)
                        count_load = (end - begin) // 4 if end >= begin else 0
                        container = {'vector_begin': begin, 'vector_end': end,
                                     'cap_hint': read_u32(u, CTX + 0x10)}
                    else:
                        count_load = read_u32(u, CTX + 0x1C)
                        container = {'list_head': read_u32(u, CTX + 0x18)}
                    if mode == 0:
                        head = read_u32(u, CTX + 0x18)
                        node = read_u32(u, head)
                        obj = read_u32(u, node + 8)
                    else:
                        end = read_u32(u, CTX + 0xC)
                        obj = read_u32(u, end - 4)
                    if mode and rc != obj:
                        raise RuntimeError('0x4ACF80 returned %#x but publication object %#x for %s mode %d' % (rc, obj, case['name'], mode))
                    obj_state = object_state(obj)
                    raw_ptr = obj_state.get('raw_pointer')
                    if not raw_ptr or raw_ptr not in mirror._by_guest:
                        raise RuntimeError('object raw pointer %r is not a valid guest allocation for %s mode %d'
                                           % (raw_ptr, case['name'], mode))
                    if mirror._by_guest[raw_ptr][3] < len(expected):
                        raise RuntimeError('object raw allocation too small for %s mode %d: %d < %d'
                                           % (case['name'], mode, mirror._by_guest[raw_ptr][3], len(expected)))
                    blob = bytes(u.mem_read(raw_ptr, len(expected)))
                    if blob != expected:
                        raise RuntimeError('object payload mismatch for %s mode %d' % (case['name'], mode))
                    if not obj_state.get('name') or obj_state['name'].lower() != case['stem'].lower():
                        raise RuntimeError('object name %r != %r for %s mode %d'
                                           % (obj_state.get('name'), case['stem'], case['name'], mode))
                    if obj_state.get('index') != 0xFFFFFFFF:
                        raise RuntimeError('object index %#x != 0xFFFFFFFF for %s mode %d'
                                           % (obj_state.get('index'), case['name'], mode))
                    if len(expected) < 8:
                        raise RuntimeError('TOB header too short for %s mode %d' % (case['name'], mode))
                    magic = struct.unpack_from('<I', expected, 0)[0]
                    if magic != 0x30424f54 and magic != 0x31424f54:
                        raise RuntimeError('invalid TOB magic %#x for %s mode %d' % (magic, case['name'], mode))
                    first = struct.unpack_from('<I', expected, 4)[0]
                    second = 4 + first
                    if second + 8 > len(expected):
                        raise RuntimeError('TOB second header out of bounds for %s mode %d' % (case['name'], mode))
                    length, count = struct.unpack_from('<II', expected, second)
                    body = first + 4 + length
                    if body > len(expected):
                        raise RuntimeError('TOB body out of bounds for %s mode %d' % (case['name'], mode))
                    if magic == 0x31424f54:
                        auxoff = body - count * 4
                    else:
                        auxoff = 0
                    if auxoff < 0:
                        raise RuntimeError('TOB aux offset negative for %s mode %d' % (case['name'], mode))
                    if obj_state.get('body_offset') != body:
                        raise RuntimeError('body_offset %r != %#x for %s mode %d' % (obj_state.get('body_offset'), body, case['name'], mode))
                    if obj_state.get('aux_pointer') != (raw_ptr + auxoff if auxoff != 0 else 0):
                        raise RuntimeError('aux_pointer %r mismatch for %s mode %d' % (obj_state.get('aux_pointer'), case['name'], mode))
                    rel = guarded(lambda: invoke_thiscall_args(
                        u, 0x4ACD20 if mode else 0x4ACE30, CTX, [] if mode else [0],
                        timeout=0, count=200000))
                    if rel != 0:
                        raise RuntimeError('release returned %d for %s mode %d' % (rel, case['name'], mode))
                    if mode:
                        begin = read_u32(u, CTX + 8)
                        end = read_u32(u, CTX + 0xC)
                        count_release = (end - begin) // 4 if end >= begin else 0
                    else:
                        count_release = read_u32(u, CTX + 0x1C)
                    live_after_release_before_context_teardown = mirror.live_count
                    if mode:
                        if live_after_release_before_context_teardown != live_before:
                            raise RuntimeError('live blocks %d -> %d after release before context teardown of %s mode %d'
                                               % (live_before, live_after_release_before_context_teardown, case['name'], mode))
                        if end - begin != 8:
                            raise RuntimeError('owned test container end-begin %d != 8 for %s mode %d'
                                               % (end - begin, case['name'], mode))
                        if read_u32(u, begin) != 0x70000000 or read_u32(u, begin + 4) != 0x70000001:
                            raise RuntimeError('owned test sentinels mismatch for %s mode %d'
                                               % (case['name'], mode))
                        vec_ptr = read_u32(u, CTX + 8)
                        if vec_ptr:
                            guarded(lambda: invoke_cdecl(u, 0x44b6b0, [vec_ptr], timeout=0))
                        u.mem_write(CTX + 8, struct.pack('<I', 0))
                        u.mem_write(CTX + 0xC, struct.pack('<I', 0))
                        u.mem_write(CTX + 0x10, struct.pack('<I', 0))
                        current['events'].append({'api': 'owned_test_context_capacity_teardown', 'note': 'explicit test-only context capacity release'})
                        live_after_release = mirror.live_count
                        expected_base = live_before - 1
                        if live_after_release != expected_base:
                            raise RuntimeError('live blocks %d -> %d after context capacity teardown of %s mode %d; expected base %d'
                                               % (live_before, live_after_release, case['name'], mode, expected_base))
                    else:
                        live_after_release = live_after_release_before_context_teardown
                        if live_after_release != live_before:
                            raise RuntimeError('live blocks %d -> %d after release of %s mode %d'
                                               % (live_before, live_after_release, case['name'], mode))
                        if read_u32(u, CTX + 0x1C) != 0:
                            raise RuntimeError('ctx+1c %#x != 0 for %s mode %d'
                                               % (read_u32(u, CTX + 0x1C), case['name'], mode))
                        if read_u32(u, SCRIPT_HEAD) != SCRIPT_HEAD or read_u32(u, SCRIPT_HEAD + 4) != SCRIPT_HEAD:
                            raise RuntimeError('SCRIPT_HEAD next/prev not self-loop for %s mode %d'
                                               % (case['name'], mode))
                    raw2 = mirror.sync(reader)
                    if (struct.unpack_from('<I', raw2, 0x1C)[0] != index_ptr or
                            struct.unpack_from('<I', raw2, 0x28)[0] != prefix_ptr):
                        raise RuntimeError('reader core pointers changed during %s mode %d'
                                           % (case['name'], mode))
                    if mirror.sync(index_ptr)[:ts] != bytes(index):
                        raise RuntimeError('reader index changed during %s mode %d' % (case['name'], mode))
                    if bytes(u.mem_read(pe.image_base, pe.size_image)) != source_image:
                        raise RuntimeError('PE guest image changed during %s mode %d'
                                           % (case['name'], mode))
                    trace = current['trace']
                    required_seq = [entry_addr, 0x4AC960, 0x47E4C0, 0x492450, 0x492370, 0x491360, 0x4F9A20, 0x491430, 0x4912A0]
                    if case['stored_size'] != case['decoded_size']:
                        required_seq.append(0x4B0C80)
                    required_seq.append(0x4AC0E0)
                    pos = 0
                    for addr in trace:
                        if addr == required_seq[pos]:
                            pos += 1
                            if pos == len(required_seq):
                                break
                    if pos != len(required_seq):
                        raise RuntimeError('trace missing required sequence for %s mode %d: got %s, need %s'
                                           % (case['name'], mode, [hex(a) for a in trace], [hex(a) for a in required_seq]))
                    release_addr = 0x4ACD20 if mode else 0x4ACE30
                    if release_addr not in trace:
                        raise RuntimeError('release call address %#x not entered for %s mode %d'
                                           % (release_addr, case['name'], mode))
                    events = list(current['events'])
                    row = {
                        'case_id': '%s@%d' % (case['name'], mode),
                        'name': case['name'], 'mode': mode,
                        'index': case['index'],
                        'decoded_size': case['decoded_size'], 'stored_size': case['stored_size'],
                        'entry_target': entry_addr, 'entry_return': rc,
                        'publication_and_payload_validated': True,
                        'release': 'pop' if mode else 'delete',
                        'release_return': rel,
                        'entry_trace': ['%#x' % a for a in current['trace']],
                        'container_count_after_load': count_load,
                        'container_count_after_release': count_release,
                        'container': container,
                        'object_slot': obj, 'object': obj_state,
                        'payload_equal': True,
                        'decoded_sha256': expected_sha, 'source_sha256': expected_sha,
                        'source_path': case['source'].relative_to(ROOT).as_posix(),
                        'live_before_load': live_before,
                        'live_after_load': live_after_load,
                        'live_after_release': live_after_release,
                        'api_counts': dict(current['counts']),
                        'api_return_addresses': {'%s@%#x' % k: v for k, v in current['ra'].items()},
                        'io_head': [e['api'] for e in events[:80]],
                        'io_event_count': len(events),
                        'io_truncated': len(events) > 80,
                        'unverified': sorted(set(current['unverified'])),
                        'context_teardown_note': ('explicit standalone release of this case context; '
                                                  'it is not the full application destructor'),
                    }
                    row['live_after_release_before_context_teardown'] = live_after_release_before_context_teardown
                    row['owned_test_context_capacity_teardown'] = bool(mode)
                    rows.append(row)
                    total_counts.update(current['counts'])
                    total_ra.update(current['ra'])
        except BaseException:
            try:
                state['eip'] = u.reg_read(UC_X86_REG_EIP)
            except Exception:
                pass
            raise

        current['events'] = []
        current['counts'] = collections.Counter()
        current['trace'] = []
        destroy = guarded(lambda: invoke_thiscall_args(u, 0x490BA0, reader, [1], timeout=0))
        if destroy != reader:
            raise RuntimeError('factory destructor 0x490BA0 returned %r' % destroy)
        destructor_events = [e['api'] for e in current['events']]
        if memory._blocks:
            raise RuntimeError('host memory blocks left after the factory destructor: %d' % len(memory._blocks))
        if mirror.live_count != 0:
            raise RuntimeError('guest mirror blocks left after the factory destructor: %d' % mirror.live_count)
        if bytes(u.mem_read(0, 4)) != seh:
            raise RuntimeError('FS:[0] head changed during the run')
        if bytes(u.mem_read(pe.image_base, pe.size_image)) != source_image:
            raise RuntimeError('PE guest image changed during the run')
        u.hook_del(proxy_hook)
        for hook in trace_hooks:
            u.hook_del(hook)

    summary = {
        'schema': 'r_lpk_full_tob_native/1',
        'issue': 'ISSUE-20261011-02-original-fidelity',
        'original_exe_sha256': digest,
        'crt_mode': 1,
        'factory': {
            'entry': '0x490850', 'reader': '%#x' % reader, 'vtable': '0x51A92C',
            'reader_plus18': '0x491360',
            'index_bytes': ts, 'index_sha256': index_sha,
            'cross_check_index_equal': True,
            'reader_raw_sha256': factory_raw_sha, 'prefix_sha256': prefix_sha,
            'live_blocks': 3,
        },
        'selected_cases': len(cases),
        'modes_per_case': 2,
        'case_records': len(rows),
        'passed': len(rows) == len(cases) * 2,
        'source_dir': source_dir.relative_to(ROOT).as_posix(),
        'host_version': versions[0] if versions else None,
        'actual_guest_API_counts': {k: int(v) for k, v in total_counts.items()},
        'api_return_addresses': {'%s@%#x' % k: v for k, v in total_ra.items()},
        'factory_destructor': {'entry': '0x490BA0', 'api_sequence': destructor_events,
                               'owned_blocks_after': 0, 'owned_files_after': 0},
        'pe_image_stable': True,
        'release_scope_note': ('mode 0 uses delete(index 0) 0x4ACE30; mode 1 uses pop 0x4ACD20; '
                               'teardown is an explicit standalone release and does not stand for '
                               'the full application destructor'),
        'unverified': [
            'the original EXE/DLL were never launched or loaded by the OS; only the read-only x86 PE image was executed as a Unicorn guest',
            'the suffix the loader appends before resource open is inferred from the validated full_file run, not re-proven here',
            'Win7/Win10, audio, rendering and the four-version fidelity goal remain unverified',
        ],
    }
    (stage / 'native-results.json').write_text(
        json.dumps({'schema': 'r_lpk_full_tob_native/results/1', 'cases': rows},
                   ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (stage / 'native-summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    return summary


if __name__ == '__main__':
    sys.exit(main())
