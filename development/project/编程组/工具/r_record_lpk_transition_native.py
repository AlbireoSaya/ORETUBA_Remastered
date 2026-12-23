#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""r_record_lpk_transition_native.py - ISSUE-20261011-02 original-CPU record transition verifier.

Scope
-----
Runs the real original x86 SCRIPT.LPK archive factory 0x490850 (original CRT init
0x50A11A mode 1, pre-opened read-only handle plus lpk_media aux key registry) and
keeps the original reader object/vtable (0x51A92C, slot +0x18 = 0x491360) that the
factory produced in this very run.  Per manifest record and per source mode the
verifier loads the source with the real original 0x430910 (list) followed by
0x4ACF80 (select of the entry already in the list) for mode 0, or with the real
original 0x4ACF80 (dynamic load into the vector) for mode 1, checks the whole
source image and the record slice against the manifest, then really invokes the
original record entry 0x42FB50 with the argument (source raw + record_start + 1).
The record path itself - parser, low 8 handler, the 0x4AD0A0 jump, the 0x4ACF80
selection, the 0x4AC960 loader, the resource open 0x47E4C0, the original provider
virtual 0x51A3A0 + 8 = 0x492450 which routes to 0x492370 (archive open by name),
0x491360 (reader), 0x4F9A20 (trie match), 0x491430 (read) and 0x4912A0 /
compressed 0x4B0C80, the 0x4AC0E0 header caller and, for mode 1, the original pop
0x4ACD20 that releases the source - is executed as original code, never stubbed.
After the record returns the target object is checked against the whole target
image, the case context is torn down with the real original pop / delete and the
case-scoped context vector storage is freed.  The two 0x70000000 / 0x70000001
sentinel entries are never released as objects and the standalone teardown is not
the application destructor.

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
import ctypes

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

PARAM_ARENA = 0x05000000
PARAM_ARENA_SIZE = 0x2000
CTX_CLEAR_SIZE = 0x8000
RECORD_ENTRY = 0x42FB50
RECORD_JUMP = 0x4AD0A0
SELECT_ENTRY = 0x4ACF80
SOURCE_LIST_ENTRY = 0x430910
# Real original record-context vtable inside the read-only PE image.  The context
# object carries this pointer at ctx+0; the slots are read back from the loaded
# image at startup, so the table is never stubbed or rewritten.
CTX_VTABLE = 0x518F44
CTX_VTABLE_EXPECTED = ((0x0C, SOURCE_LIST_ENTRY), (0x14, 0x4AD010),
                       (0x18, RECORD_JUMP), (0x1C, 0x4AD120))
POP_ENTRY = 0x4ACD20
DELETE_ENTRY = 0x4ACE30
VECTOR_STORAGE_SIZE = 0x1000
VECTOR_SENTINEL_0 = 0x70000000
VECTOR_SENTINEL_1 = 0x70000001
TRANSITION_SCHEMA = 'r_record_lpk_transitions/1'
MANIFEST_FIELDS = ('id', 'source_name', 'target_name', 'source_sha256', 'target_sha256',
                   'record_start', 'record_end', 'record_sha256', 'inline_offset', 'inline_size',
                   'source_body_offset', 'target_body_offset')
_HOST_LSTRCMPIA = None
TOB_MAGIC_0 = 0x30424F54
TOB_MAGIC_1 = 0x31424F54

CHAIN = (0x42FB50, 0x4AD0A0, 0x430910, 0x4ACF80, 0x4AC960, 0x47E4C0, 0x492450, 0x492370, 0x491360,
         0x4F9A20, 0x491430, 0x4912A0, 0x4B0C80, 0x4AC0E0, 0x47E8D0, 0x487880, 0x4ACD20, 0x4ACE30)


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


def rel_to_root(path):
    resolved = Path(path).resolve(strict=False)
    try:
        return resolved.relative_to(ROOT.resolve(strict=False)).as_posix()
    except ValueError:
        return str(resolved)


def ensure_region(uc, addr, size):
    page = addr & ~0xFFF
    span = (addr + size - page + 0xFFF) & ~0xFFF
    try:
        uc.mem_map(page, span)
    except Exception:
        # the region is already provided by the PE / arena mapping; the caller only
        # needs the pages to exist, so an overlapping mapping is not an error here.
        pass


def ensure_original_pe_site(pe, ra):
    if not (pe.image_base <= ra < pe.image_base + pe.size_image):
        raise RuntimeError('callsite return address %#x is outside the original PE image [%#x,%#x)'
                           % (ra, pe.image_base, pe.image_base + pe.size_image))


def verify_ctx_vtable(u):
    """Read back the real original context vtable from the loaded PE image.

    The case context must carry the original table pointer at ctx+0; every slot
    this verifier depends on is read from the original image, so a missing,
    stubbed or wrong table fails here instead of turning into an
    invalid-instruction guest fault at EIP 0.
    """
    slots = {}
    for slot, expected in sorted(CTX_VTABLE_EXPECTED):
        actual = read_u32(u, CTX_VTABLE + slot)
        if actual != expected:
            raise RuntimeError('original ctx vtable %#x slot +%#x is %#x, expected %#x'
                               % (CTX_VTABLE, slot, actual, expected))
        slots['%#x' % slot] = '%#x' % actual
    return {'address': '%#x' % CTX_VTABLE, 'slots': slots}


def host_lstrcmpi_a(a, b):
    global _HOST_LSTRCMPIA
    if _HOST_LSTRCMPIA is None:
        fn = ctypes.WinDLL('kernel32', use_last_error=False).lstrcmpiA
        fn.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        fn.restype = ctypes.c_int
        _HOST_LSTRCMPIA = fn
    return int(_HOST_LSTRCMPIA(bytes(a), bytes(b))) & 0xFFFFFFFF


def header_state(data):
    if len(data) < 8:
        raise RuntimeError('TOB header too short (%d bytes)' % len(data))
    magic = struct.unpack_from('<I', data, 0)[0]
    if magic != TOB_MAGIC_0 and magic != TOB_MAGIC_1:
        raise RuntimeError('invalid TOB magic %#x' % magic)
    first = struct.unpack_from('<I', data, 4)[0]
    second = 4 + first
    if second + 8 > len(data):
        raise RuntimeError('TOB second header %#x is out of bounds' % second)
    length, count = struct.unpack_from('<II', data, second)
    body = first + 4 + length
    if body > len(data):
        raise RuntimeError('TOB body %#x is out of bounds (%d bytes)' % (body, len(data)))
    aux = body - count * 4 if magic == TOB_MAGIC_1 else 0
    if aux < 0:
        raise RuntimeError('TOB aux offset %#x is negative' % aux)
    return {'magic': '%#x' % magic, 'first': first, 'second': second, 'length': length,
            'count': count, 'body': body, 'aux': aux}


def parse_args(argv):
    stage = None
    limit = 1
    start_index = 0
    records = None
    i = 0
    while i < len(argv):
        if argv[i] == '--limit':
            if i + 1 >= len(argv):
                raise SystemExit('--limit needs a value')
            limit = int(argv[i + 1])
            i += 2
        elif argv[i] == '--start-index':
            if i + 1 >= len(argv):
                raise SystemExit('--start-index needs a value')
            start_index = int(argv[i + 1])
            i += 2
        elif argv[i] == '--records':
            if i + 1 >= len(argv):
                raise SystemExit('--records needs a path')
            records = argv[i + 1]
            i += 2
        elif stage is None:
            stage = argv[i]
            i += 1
        else:
            raise SystemExit('usage: r_record_lpk_transition_native.py <new-stage-dir> '
                             '--records <manifest.json> [--limit N] [--start-index N]')
    usage = ('usage: r_record_lpk_transition_native.py <new-stage-dir> '
             '--records <manifest.json> [--limit N] [--start-index N]')
    if stage is None:
        raise SystemExit(usage)
    if records is None:
        raise SystemExit(usage)
    if limit < 0:
        raise SystemExit('--limit must be >= 0')
    if start_index < 0:
        raise SystemExit('--start-index must be >= 0')
    return Path(stage), Path(records), limit, start_index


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


def load_manifest(path):
    path = Path(path)
    if not path.is_absolute():
        path = (ROOT / path).resolve(strict=False)
    if not path.is_file():
        raise RuntimeError('missing records manifest: %s' % path)
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or data.get('schema') != TRANSITION_SCHEMA:
        raise RuntimeError('manifest schema must be %r' % TRANSITION_SCHEMA)
    records = data.get('records')
    if not isinstance(records, list) or not records:
        raise RuntimeError('manifest has no records list')
    seen = set()
    out = []
    for raw in records:
        if not isinstance(raw, dict):
            raise RuntimeError('manifest record is not an object')
        missing = [f for f in MANIFEST_FIELDS if f not in raw]
        if missing:
            raise RuntimeError('manifest record %r misses fields %s' % (raw.get('id'), missing))
        entry = {}
        for name in ('id', 'source_name', 'target_name', 'source_sha256', 'target_sha256',
                     'record_sha256'):
            value = raw[name]
            if not isinstance(value, str) or not value:
                raise RuntimeError('manifest field %s of %r is not a non-empty string'
                                   % (name, raw.get('id')))
            entry[name] = value
        for name in ('record_start', 'record_end', 'inline_offset', 'inline_size',
                     'source_body_offset', 'target_body_offset'):
            value = raw[name]
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise RuntimeError('manifest field %s of %r is not a non-negative integer'
                                   % (name, raw.get('id')))
            entry[name] = value
        if not entry['id'].isascii() or any(ch.isspace() for ch in entry['id']):
            raise RuntimeError('record id %r must be ASCII without whitespace' % entry['id'])
        for name in ('source_name', 'target_name'):
            value = entry[name]
            if not value.endswith('.tob') or value != value.lower() or Path(value).name != value:
                raise RuntimeError('record id %r %s %r must be a lowercase bare .tob basename'
                                   % (entry['id'], name, value))
        for name in ('source_sha256', 'target_sha256', 'record_sha256'):
            value = entry[name]
            if len(value) != 64 or any(ch not in '0123456789abcdef' for ch in value):
                raise RuntimeError('record id %r %s is not a lowercase sha256 hex string'
                                   % (entry['id'], name))
        if entry['record_end'] <= entry['record_start']:
            raise RuntimeError('record id %r has an empty or inverted record range' % entry['id'])
        if entry['inline_offset'] + entry['inline_size'] > 0xFFFFFFFF:
            raise RuntimeError('record id %r inline range overflows a u32 offset' % entry['id'])
        if entry['id'] in seen:
            raise RuntimeError('duplicate record id %r' % entry['id'])
        seen.add(entry['id'])
        out.append(entry)
    return {'schema': TRANSITION_SCHEMA, 'path': path, 'sha256': sha256_bytes(path.read_bytes()),
            'records': out}


def main(argv=None):
    stage_arg, records_arg, limit, start_index = parse_args(sys.argv[1:] if argv is None else argv)
    stage = guard_stage(stage_arg)
    stage.mkdir(exist_ok=False)
    state = {'last_api': None, 'eip': None}
    try:
        summary = run(stage, records_arg, limit, start_index, state)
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


def run(stage, records_path, limit, start_index, state):
    exe = ROOT / '备份' / '我们没有翅膀R-安装介质' / 'SET_UP' / 'ORETUBAR.EXE'
    script_lpk = ROOT / '备份' / '我们没有翅膀R-安装介质' / 'SET_UP' / 'SCRIPT.LPK'
    source_dir = ROOT / '工程' / '我们没有翅膀R' / '语料' / 'R版SCRIPT'
    for path in (exe, script_lpk):
        if not path.is_file():
            raise RuntimeError('missing required read-only input: %s' % path)
    if not source_dir.is_dir():
        raise RuntimeError('missing immutable R SCRIPT source dir: %s' % source_dir)
    manifest = load_manifest(records_path)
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

    index_map = {}
    for off, name in traversed:
        index_map[name.lower()] = (off - entry_start) // esize

    cases = []
    for rec in manifest['records']:
        case = {'id': rec['id']}
        for role in ('source', 'target'):
            name = rec[role + '_name']
            if name not in index_map:
                raise RuntimeError('record %s %s %r is not present in the SCRIPT index'
                                   % (rec['id'], role, name))
            if name not in src_map:
                raise RuntimeError('record %s %s %r has no immutable local script'
                                   % (rec['id'], role, name))
            ent = lp['ents'].get(name)
            if ent is None:
                raise RuntimeError('record %s %s %r has no lpk_media entry'
                                   % (rec['id'], role, name))
            dec = ent['so'] or ent['sc']
            sto = ent['sc']
            if not (1 <= dec <= (1 << 20)):
                raise RuntimeError('record %s %s %r decoded size %d is out of range'
                                   % (rec['id'], role, name, dec))
            data = src_map[name].read_bytes()
            if len(data) != dec:
                raise RuntimeError('record %s %s %r local size %d != index decoded size %d'
                                   % (rec['id'], role, name, len(data), dec))
            digest_rel = sha256_bytes(data)
            if digest_rel != rec[role + '_sha256']:
                raise RuntimeError('record %s %s %r sha256 mismatch: %s != %s'
                                   % (rec['id'], role, name, digest_rel, rec[role + '_sha256']))
            case[role + '_name'] = name
            case[role + '_stem'] = Path(name).stem
            case[role + '_bytes'] = data
            case[role + '_sha256'] = digest_rel
            case[role + '_index'] = index_map[name]
            case[role + '_decoded_size'] = dec
            case[role + '_stored_size'] = sto
            case[role + '_path'] = rel_to_root(src_map[name])
        if rec['record_end'] > len(case['source_bytes']):
            raise RuntimeError('record %s range %d..%d is outside the source (%d bytes)'
                               % (rec['id'], rec['record_start'], rec['record_end'],
                                  len(case['source_bytes'])))
        record_sha = sha256_bytes(case['source_bytes'][rec['record_start']:rec['record_end']])
        if record_sha != rec['record_sha256']:
            raise RuntimeError('record %s record sha256 mismatch: %s != %s'
                               % (rec['id'], record_sha, rec['record_sha256']))
        if rec['inline_offset'] + rec['inline_size'] > len(case['source_bytes']):
            raise RuntimeError('record %s inline range %d+%d is outside the source (%d bytes)'
                               % (rec['id'], rec['inline_offset'], rec['inline_size'],
                                  len(case['source_bytes'])))
        if rec['source_body_offset'] >= len(case['source_bytes']):
            raise RuntimeError('record %s source_body_offset %d is outside the source'
                               % (rec['id'], rec['source_body_offset']))
        if rec['target_body_offset'] >= len(case['target_bytes']):
            raise RuntimeError('record %s target_body_offset %d is outside the target'
                               % (rec['id'], rec['target_body_offset']))
        import lucifen_tob_dynamic_structure as tob_parser
        expected_id = case['source_name'] + '#' + str(rec['record_start']) + '->' + case['target_name']
        if rec['id'] != expected_id:
            raise RuntimeError('record %s id mismatch: expected %s' % (rec['id'], expected_id))
        parsed = tob_parser.parse_record(case['source_bytes'], rec['record_start'])
        if parsed['start'] != rec['record_start'] or parsed['end'] != rec['record_end']:
            raise RuntimeError('record %s parsed range %d..%d != manifest %d..%d'
                               % (rec['id'], parsed['start'], parsed['end'],
                                  rec['record_start'], rec['record_end']))
        if parsed['opcode'] != 8:
            raise RuntimeError('record %s parsed opcode %r != 8' % (rec['id'], parsed['opcode']))
        if parsed['condition']['kind'] != 'always':
            raise RuntimeError('record %s parsed condition.kind %r != always'
                               % (rec['id'], parsed['condition']['kind']))
        if len(parsed['items']) != 2:
            raise RuntimeError('record %s parsed items count %d != 2'
                               % (rec['id'], len(parsed['items'])))
        item0 = parsed['items'][0]
        if item0['kind'] != 'empty' or item0['flags'] != 0 or item0['value'] != 0:
            raise RuntimeError('record %s item0 kind=%r flags=%r value=%r != empty/0/0'
                               % (rec['id'], item0['kind'], item0['flags'], item0['value']))
        item1 = parsed['items'][1]
        if item1['kind'] != 'inline' or item1['flags'] != 3:
            raise RuntimeError('record %s item1 kind=%r flags=%r != inline/3'
                               % (rec['id'], item1['kind'], item1['flags']))
        if item1['data_offset'] != rec['inline_offset'] or item1['data_size'] != rec['inline_size']:
            raise RuntimeError('record %s item1 data %d+%d != inline %d+%d'
                               % (rec['id'], item1['data_offset'], item1['data_size'],
                                  rec['inline_offset'], rec['inline_size']))
        inline_start = rec['inline_offset']
        inline_end = inline_start + rec['inline_size']
        if not (parsed['start'] <= inline_start and inline_end <= parsed['end']):
            raise RuntimeError('record %s inline range %d..%d outside parsed record %d..%d'
                               % (rec['id'], inline_start, inline_end,
                                  parsed['start'], parsed['end']))
        inline = case['source_bytes'][inline_start:inline_end]
        if len(inline) != rec['inline_size']:
            raise RuntimeError('record %s inline length %d != %d'
                               % (rec['id'], len(inline), rec['inline_size']))
        if not inline or inline[-1] != 0:
            raise RuntimeError('record %s inline is not NUL-terminated' % rec['id'])
        if 0 in inline[:-1]:
            raise RuntimeError('record %s inline contains embedded NUL' % rec['id'])
        try:
            stem = inline[:-1].decode('ascii').lower()
        except UnicodeDecodeError:
            raise RuntimeError('record %s inline is not ASCII' % rec['id'])
        if stem != case['target_stem']:
            raise RuntimeError('record %s inline stem %r != target_stem %r'
                               % (rec['id'], stem, case['target_stem']))
        for role in ('source', 'target'):
            hdr = header_state(case[role + '_bytes'])
            if rec[role + '_body_offset'] != hdr['body']:
                raise RuntimeError('record %s %s_body_offset %d != header body %d'
                                   % (rec['id'], role, rec[role + '_body_offset'], hdr['body']))
        case.update({'record_start': rec['record_start'], 'record_end': rec['record_end'],
                     'record_sha256': record_sha,
                     'inline_offset': rec['inline_offset'], 'inline_size': rec['inline_size'],
                     'source_body_offset': rec['source_body_offset'],
                     'target_body_offset': rec['target_body_offset']})
        cases.append(case)
    manifest_case_count = len(cases)
    if start_index:
        cases = cases[start_index:]
    if limit:
        cases = cases[:limit]
    if not cases:
        raise RuntimeError('no record cases selected from the manifest')
    selection = {'start_index': start_index, 'limit': limit,
                 'manifest_case_count': manifest_case_count,
                 'selected_case_count': len(cases),
                 'selected_range': '[%d,%d)' % (start_index, start_index + len(cases))}

    u = map_pe(pe)
    u.mem_map(0, 4096)
    u.mem_map(0x1FE0000, 0x20000)
    ensure_region(u, PARAM_ARENA, PARAM_ARENA_SIZE)
    # FRAME is already mapped by map_pe (stack region); do not map again.
    u.mem_write(0, b'\xff' * 4)
    ensure_original_pe_site(pe, CTX_VTABLE)
    ctx_vtable = verify_ctx_vtable(u)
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
        0x200E310: ('lstrcmpiA', 0x518180, 8),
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
            elif name == 'lstrcmpiA':
                ensure_original_pe_site(pe, ra)
                left = read_z(rd, args[0], PATH_CAP)
                right = read_z(rd, args[1], PATH_CAP)
                event['left_length'] = len(left)
                event['right_length'] = len(right)
                event['callsite_in_original_pe'] = True
                value = host_lstrcmpi_a(left, right)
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
            u.mem_write(CTX, bytes(CTX_CLEAR_SIZE))
            u.mem_write(PARAM_ARENA, bytes(PARAM_ARENA_SIZE))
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
                alloc = guarded(lambda: invoke_cdecl(u, 0x50577f, [VECTOR_STORAGE_SIZE], timeout=0))
                if not alloc or alloc == 0:
                    raise RuntimeError('mode1 context vector storage allocation failed')
                begin = alloc
                end = begin + 8
                cap = begin + VECTOR_STORAGE_SIZE
            else:
                begin = 0
                end = 0
                cap = 0
            seeds = {CTX: CTX_VTABLE,
                     CTX + 8: begin, CTX + 0xC: end, CTX + 0x10: cap,
                     CTX + 0x18: SCRIPT_HEAD, CTX + 0x1C: 0, CTX + 0x20: 0,
                     CTX + 0x24: 0xFFFFFFFF, CTX + 0x428: CTX + 0x28, CTX + 0x42C: 0,
                     CTX + 0x434: PARAM_ARENA, CTX + 0x43C: 418,
                     CTX + 0x440: 0, CTX + 0x444: 0, CTX + 0x448: 0,
                     CTX + 0x488: 0, CTX + 0x6548: 0, CTX + 0x7558: 0, CTX + 0x755C: 0,
                     SCRIPT_HEAD: SCRIPT_HEAD, SCRIPT_HEAD + 4: SCRIPT_HEAD,
                     0x5357CC: PROVIDER}
            for addr, value in seeds.items():
                u.mem_write(addr, struct.pack('<I', value & 0xFFFFFFFF))
            if mode:
                u.mem_write(begin, struct.pack('<I', VECTOR_SENTINEL_0))
                u.mem_write(begin + 4, struct.pack('<I', VECTOR_SENTINEL_1))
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
                source_bytes = case['source_bytes']
                target_bytes = case['target_bytes']
                same_file = case['source_name'] == case['target_name']
                if len(source_bytes) != case['source_decoded_size']:
                    raise RuntimeError('source size %d != index decoded size %d for %s'
                                       % (len(source_bytes), case['source_decoded_size'], case['id']))
                if len(target_bytes) != case['target_decoded_size']:
                    raise RuntimeError('target size %d != index decoded size %d for %s'
                                       % (len(target_bytes), case['target_decoded_size'], case['id']))
                source_header = header_state(source_bytes)
                target_header = header_state(target_bytes)
                if source_header['body'] != case['source_body_offset']:
                    raise RuntimeError('manifest source_body_offset %#x != header body %#x for %s'
                                       % (case['source_body_offset'], source_header['body'], case['id']))
                if target_header['body'] != case['target_body_offset']:
                    raise RuntimeError('manifest target_body_offset %#x != header body %#x for %s'
                                       % (case['target_body_offset'], target_header['body'], case['id']))
                inline_slice = source_bytes[case['inline_offset']:case['inline_offset'] + case['inline_size']]
                inline_matches_target_stem = (inline_slice.rstrip(bytes((0,))).decode('latin-1').lower()
                                              == case['target_stem'].lower())
                for mode in (0, 1):
                    live_before = mirror.live_count
                    reset_case(mode, case['source_stem'])
                    live_after_reset = mirror.live_count
                    baseline_setup_owned = live_after_reset - live_before
                    expected_setup_owned = 1 if mode else 0
                    if baseline_setup_owned != expected_setup_owned:
                        raise RuntimeError('reset_case setup owns %d live block(s), expected %d for %s mode %d'
                                           % (baseline_setup_owned, expected_setup_owned, case['id'], mode))
                    current['trace'] = []
                    current['events'] = []
                    current['counts'] = collections.Counter()
                    current['ra'] = collections.Counter()
                    current['unverified'] = []
                    budget = case['source_decoded_size'] * 400 + 800000
                    load_rc = 0
                    if mode == 0:
                        load_rc = guarded(lambda: invoke_thiscall_args(u, SOURCE_LIST_ENTRY, CTX, [NAME_BUF],
                                                                       timeout=0, count=budget))
                        if load_rc != 0:
                            raise RuntimeError('0x430910 returned %d for %s mode %d'
                                               % (load_rc, case['id'], mode))
                    select_rc = guarded(lambda: invoke_thiscall_args(u, SELECT_ENTRY, CTX, [NAME_BUF],
                                                                     timeout=0, count=budget)) & 0xFFFFFFFF
                    if select_rc == 0:
                        raise RuntimeError('0x4ACF80 returned 0 for %s mode %d' % (case['id'], mode))
                    live_after_load = mirror.live_count
                    source_obj = select_rc
                    ctx20_after_load = read_u32(u, CTX + 0x20)
                    if ctx20_after_load != source_obj:
                        raise RuntimeError('ctx+0x20 %#x != selected source object %#x for %s mode %d'
                                           % (ctx20_after_load, source_obj, case['id'], mode))
                    begin = read_u32(u, CTX + 8)
                    end = read_u32(u, CTX + 0xC)
                    head = read_u32(u, CTX + 0x18)
                    list_count_load = read_u32(u, CTX + 0x1C)
                    vector_count_load = (end - begin) // 4 if end >= begin else 0
                    count_load = vector_count_load if mode else list_count_load
                    if list_count_load:
                        list_object_load = read_u32(u, read_u32(u, head) + 8)
                    else:
                        list_object_load = 0
                    container_load = {'list_head': head, 'list_count': list_count_load,
                                      'list_object': list_object_load,
                                      'vector_begin': begin, 'vector_end': end,
                                      'vector_count': vector_count_load,
                                      'capacity_hint': read_u32(u, CTX + 0x10)}
                    obj_state = object_state(source_obj)
                    raw_ptr = obj_state.get('raw_pointer')
                    if not raw_ptr or raw_ptr not in mirror._by_guest:
                        raise RuntimeError('source raw pointer %r is not a valid guest allocation for %s mode %d'
                                           % (raw_ptr, case['id'], mode))
                    if mirror._by_guest[raw_ptr][3] < len(source_bytes):
                        raise RuntimeError('source raw allocation too small for %s mode %d: %d < %d'
                                           % (case['id'], mode, mirror._by_guest[raw_ptr][3], len(source_bytes)))
                    blob = bytes(u.mem_read(raw_ptr, len(source_bytes)))
                    if blob != source_bytes:
                        raise RuntimeError('source payload mismatch for %s mode %d' % (case['id'], mode))
                    if not obj_state.get('name') or obj_state['name'].lower() != case['source_stem'].lower():
                        raise RuntimeError('source object name %r != %r for %s mode %d'
                                           % (obj_state.get('name'), case['source_stem'], case['id'], mode))
                    if obj_state.get('index') != 0xFFFFFFFF:
                        raise RuntimeError('source object index %#x != 0xFFFFFFFF for %s mode %d'
                                           % (obj_state.get('index'), case['id'], mode))
                    if obj_state.get('body_offset') != source_header['body']:
                        raise RuntimeError('source body_offset %r != %#x for %s mode %d'
                                           % (obj_state.get('body_offset'), source_header['body'], case['id'], mode))
                    source_aux = raw_ptr + source_header['aux'] if source_header['aux'] else 0
                    if obj_state.get('aux_pointer') != source_aux:
                        raise RuntimeError('source aux_pointer %r != %#x for %s mode %d'
                                           % (obj_state.get('aux_pointer'), source_aux, case['id'], mode))
                    source_raw = raw_ptr
                    u.mem_write(CTX + 0x42C, struct.pack('<I', (source_raw + case['record_start']) & 0xFFFFFFFF))
                    u.mem_write(CTX + 0x434, struct.pack('<I', PARAM_ARENA))
                    guard_setup = {'ctx_20': read_u32(u, CTX + 0x20),
                                   'ctx_24': read_u32(u, CTX + 0x24),
                                   'ctx_42c': read_u32(u, CTX + 0x42C),
                                   'ctx_42c_relative_to_source_raw': case['record_start'],
                                   'ctx_434': read_u32(u, CTX + 0x434),
                                   'ctx_488': read_u32(u, CTX + 0x488),
                                   'ctx_6548': read_u32(u, CTX + 0x6548),
                                   'ctx_7558': read_u32(u, CTX + 0x7558),
                                   'ctx_755c': read_u32(u, CTX + 0x755C)}
                    record_arg = (source_raw + case['record_start'] + 1) & 0xFFFFFFFF
                    record_rc = guarded(lambda: invoke_thiscall_args(u, RECORD_ENTRY, CTX, [record_arg],
                                                                     timeout=0, count=budget)) & 0xFFFFFFFF
                    entry_stop_eip = u.reg_read(UC_X86_REG_EIP)
                    record_trace = list(current['trace'])
                    ctx_after_record = {'ctx_20': read_u32(u, CTX + 0x20),
                                        'ctx_24': read_u32(u, CTX + 0x24),
                                        'ctx_42c': read_u32(u, CTX + 0x42C),
                                        'ctx_434': read_u32(u, CTX + 0x434),
                                        'ctx_488': read_u32(u, CTX + 0x488),
                                        'ctx_6548': read_u32(u, CTX + 0x6548),
                                        'ctx_7558': read_u32(u, CTX + 0x7558),
                                        'ctx_755c': read_u32(u, CTX + 0x755C)}
                    live_after_record = mirror.live_count
                    source_slot_registered_after_record = source_obj in mirror._by_guest
                    source_free_events = [
                        {'api': e['api'], 'ra': '%#x' % e['ra'], 'args': e['args']}
                        for e in current['events']
                        if (e['api'] == 'GlobalFree' and e['args'][0] == source_raw)
                        or (e['api'] == 'HeapFree' and len(e['args']) > 2
                            and e['args'][2] == source_raw)]
                    # The original CRT reuses freed guest addresses, so the absence of the
                    # slot alone is not proof of the release; the real original free events
                    # that name this source allocation are the evidence.
                    source_released = bool(source_free_events)
                    target_obj = ctx_after_record['ctx_20']
                    target_state = object_state(target_obj)
                    target_raw = target_state.get('raw_pointer')
                    if not target_raw or target_raw not in mirror._by_guest:
                        raise RuntimeError('target raw pointer %r is not a valid guest allocation for %s mode %d'
                                           % (target_raw, case['id'], mode))
                    if mirror._by_guest[target_raw][3] < len(target_bytes):
                        raise RuntimeError('target raw allocation too small for %s mode %d: %d < %d'
                                           % (case['id'], mode, mirror._by_guest[target_raw][3], len(target_bytes)))
                    target_blob = bytes(u.mem_read(target_raw, len(target_bytes)))
                    if target_blob != target_bytes:
                        raise RuntimeError('target payload mismatch for %s mode %d' % (case['id'], mode))
                    if not target_state.get('name') or target_state['name'].lower() != case['target_stem'].lower():
                        raise RuntimeError('target object name %r != %r for %s mode %d'
                                           % (target_state.get('name'), case['target_stem'], case['id'], mode))
                    if target_state.get('index') != 0xFFFFFFFF:
                        raise RuntimeError('target object index %#x != 0xFFFFFFFF for %s mode %d'
                                           % (target_state.get('index'), case['id'], mode))
                    if target_state.get('body_offset') != target_header['body']:
                        raise RuntimeError('target body_offset %r != %#x for %s mode %d'
                                           % (target_state.get('body_offset'), target_header['body'], case['id'], mode))
                    target_aux = target_raw + target_header['aux'] if target_header['aux'] else 0
                    if target_state.get('aux_pointer') != target_aux:
                        raise RuntimeError('target aux_pointer %r != %#x for %s mode %d'
                                           % (target_state.get('aux_pointer'), target_aux, case['id'], mode))
                    expected_record_return = (target_raw + target_state['body_offset']) & 0xFFFFFFFF
                    if record_rc != expected_record_return:
                        raise RuntimeError('the record returned %#x but target raw+body is %#x for %s mode %d'
                                           % (record_rc, expected_record_return, case['id'], mode))
                    if ctx_after_record['ctx_434'] != PARAM_ARENA:
                        raise RuntimeError('ctx+0x434 %#x did not return to the param arena %#x for %s mode %d'
                                           % (ctx_after_record['ctx_434'], PARAM_ARENA, case['id'], mode))
                    begin_r = read_u32(u, CTX + 8)
                    end_r = read_u32(u, CTX + 0xC)
                    list_count_after_record = read_u32(u, CTX + 0x1C)
                    vector_count_after_record = (end_r - begin_r) // 4 if end_r >= begin_r else 0
                    count_after_record = vector_count_after_record if mode else list_count_after_record
                    container_after_record = {'list_head': read_u32(u, CTX + 0x18),
                                              'list_count': list_count_after_record,
                                              'vector_begin': begin_r, 'vector_end': end_r,
                                              'vector_count': vector_count_after_record,
                                              'capacity_hint': read_u32(u, CTX + 0x10)}
                    # Observation snapshot taken before any test-only mutation of this
                    # context, so the comparison side sees the untouched post-record state.
                    def vector_count():
                        vb = read_u32(u, CTX + 8)
                        ve = read_u32(u, CTX + 0xC)
                        if ve < vb or (ve - vb) % 4:
                            raise RuntimeError('context vector %#x..%#x is not word aligned for %s mode %d'
                                               % (vb, ve, case['id'], mode))
                        return (ve - vb) // 4

                    param_words = [read_u32(u, PARAM_ARENA + 4 * i) for i in range(8)]
                    pre_teardown = {
                        'ctx_20': read_u32(u, CTX + 0x20),
                        'ctx_24': read_u32(u, CTX + 0x24),
                        'list_count': read_u32(u, CTX + 0x1C),
                        'vector_count': vector_count(),
                        'vector_begin': read_u32(u, CTX + 8),
                        'vector_end': read_u32(u, CTX + 0xC),
                        'vector_capacity': read_u32(u, CTX + 0x10),
                        'param_arena': PARAM_ARENA,
                        'param_words': param_words,
                        'param0_flag': param_words[0],
                        'param0_value': param_words[1],
                        'param1_flag': param_words[2],
                        'param_inline_pointer_not_dereferenced': True,
                        'ctx_434': read_u32(u, CTX + 0x434),
                        'ctx_488': read_u32(u, CTX + 0x488),
                        'ctx_6548': read_u32(u, CTX + 0x6548),
                        'entry_return': ctx_after_record['ctx_42c'],
                        'source_object_slot': source_obj,
                        'source_object_slot_registered': source_slot_registered_after_record,
                        'source_raw_free_events': list(source_free_events),
                    }
                    u.mem_write(CTX + 0x20, struct.pack('<I', 0))
                    u.mem_write(CTX + 0x24, struct.pack('<I', 0xFFFFFFFF))
                    current['events'].append({'api': 'owned_test_context_current_cleared',
                                              'note': 'test-only clearing of ctx+0x20 and ctx+0x24 so the original delete-busy check can not block the standalone teardown'})
                    released_objects = []
                    popped_object_slots = []
                    list_delete_steps = []
                    # 1) real original pop on the context vector down to the seeded sentinel
                    #    baseline (mode 0 was never seeded, mode 1 keeps its two sentinels).
                    vector_baseline = 2 if mode else 0
                    guard_loop = 0
                    while True:
                        guard_loop += 1
                        if guard_loop > 16:
                            raise RuntimeError('the context vector teardown did not converge for %s mode %d'
                                               % (case['id'], mode))
                        if vector_count() <= vector_baseline:
                            break
                        popped_object_slots.append(read_u32(u, read_u32(u, CTX + 0xC) - 4))
                        rel = guarded(lambda: invoke_thiscall_args(u, POP_ENTRY, CTX, [],
                                                                   timeout=0, count=200000))
                        if rel != 0:
                            raise RuntimeError('the original pop %#x returned %d for %s mode %d'
                                               % (POP_ENTRY, rel, case['id'], mode))
                        released_objects.append(rel)
                    if vector_count() < vector_baseline:
                        raise RuntimeError('the context vector holds %d entries, below the %d seeded sentinels for %s mode %d'
                                           % (vector_count(), vector_baseline, case['id'], mode))
                    if mode:
                        begin_vec = read_u32(u, CTX + 8)
                        if (read_u32(u, begin_vec) != VECTOR_SENTINEL_0
                                or read_u32(u, begin_vec + 4) != VECTOR_SENTINEL_1):
                            raise RuntimeError('the owned test sentinels changed for %s mode %d'
                                               % (case['id'], mode))
                    # 2) real original delete on the context list until the count field is 0.
                    guard_loop = 0
                    while True:
                        guard_loop += 1
                        if guard_loop > 16:
                            raise RuntimeError('the context list teardown did not converge for %s mode %d'
                                               % (case['id'], mode))
                        remaining = read_u32(u, CTX + 0x1C)
                        if remaining == 0:
                            break
                        rel = guarded(lambda: invoke_thiscall_args(u, DELETE_ENTRY, CTX, [0],
                                                                   timeout=0, count=200000))
                        if rel != 0:
                            raise RuntimeError('the original delete %#x returned %d for %s mode %d'
                                               % (DELETE_ENTRY, rel, case['id'], mode))
                        list_delete_steps.append({'list_count_before': remaining, 'rc': rel})
                        released_objects.append(rel)
                    # 3) container state after the real releases, before the capacity free.
                    count_release = read_u32(u, CTX + 0x1C)
                    vector_count_release = vector_count()
                    vector_begin_release = read_u32(u, CTX + 8)
                    vector_end_release = read_u32(u, CTX + 0xC)
                    if count_release != 0:
                        raise RuntimeError('ctx+1c %#x != 0 for %s mode %d'
                                           % (count_release, case['id'], mode))
                    if vector_count_release != vector_baseline:
                        raise RuntimeError('context vector count %d != the %d seeded sentinels after the pop teardown for %s mode %d'
                                           % (vector_count_release, vector_baseline, case['id'], mode))
                    if read_u32(u, SCRIPT_HEAD) != SCRIPT_HEAD or read_u32(u, SCRIPT_HEAD + 4) != SCRIPT_HEAD:
                        raise RuntimeError('SCRIPT_HEAD next/prev is not the self loop for %s mode %d'
                                           % (case['id'], mode))
                    # 4) test-only release of the case-scoped vector capacity and fields.
                    vec_ptr = read_u32(u, CTX + 8)
                    if vec_ptr:
                        guarded(lambda: invoke_cdecl(u, 0x44b6b0, [vec_ptr], timeout=0))
                        current['events'].append({'api': 'owned_test_context_capacity_teardown',
                                                  'args': [vec_ptr],
                                                  'note': 'test-only release of the case-scoped context vector storage; the 0x70000000 and 0x70000001 sentinel entries are never released as objects'})
                    u.mem_write(CTX + 8, struct.pack('<I', 0))
                    u.mem_write(CTX + 0xC, struct.pack('<I', 0))
                    u.mem_write(CTX + 0x10, struct.pack('<I', 0))
                    live_after_release = mirror.live_count
                    expected_final_live = live_before
                    if live_after_release != expected_final_live:
                        raise RuntimeError('live blocks %d -> %d after the standalone teardown of %s mode %d '
                                           '(pre-reset baseline %d, reset_case setup owned %d)'
                                           % (live_after_reset, live_after_release, case['id'], mode, expected_final_live, baseline_setup_owned))
                    raw2 = mirror.sync(reader)
                    if (struct.unpack_from('<I', raw2, 0x1C)[0] != index_ptr or
                            struct.unpack_from('<I', raw2, 0x28)[0] != prefix_ptr):
                        raise RuntimeError('reader core pointers changed during %s mode %d'
                                           % (case['id'], mode))
                    if mirror.sync(index_ptr)[:ts] != bytes(index):
                        raise RuntimeError('reader index changed during %s mode %d' % (case['id'], mode))
                    if bytes(u.mem_read(pe.image_base, pe.size_image)) != source_image:
                        raise RuntimeError('PE guest image changed during %s mode %d'
                                           % (case['id'], mode))
                    try:
                        record_pos = record_trace.index(RECORD_ENTRY)
                    except ValueError:
                        raise RuntimeError('the record entry %#x was never entered for %s mode %d'
                                           % (RECORD_ENTRY, case['id'], mode))
                    tail = record_trace[record_pos:]
                    for addr in (RECORD_JUMP, SELECT_ENTRY):
                        if addr not in tail:
                            raise RuntimeError('the record path never entered %#x for %s mode %d'
                                               % (addr, case['id'], mode))
                    record_loaded_target = 0x4AC960 in tail
                    if record_loaded_target:
                        required_order = [0x47E4C0, 0x492450, 0x492370, 0x491360, 0x4F9A20,
                                          0x491430, 0x4912A0]
                        if case['target_stored_size'] != case['target_decoded_size']:
                            required_order.append(0x4B0C80)
                        required_order.append(0x4AC0E0)
                        pos = 0
                        for addr in tail:
                            if addr == required_order[pos]:
                                pos += 1
                                if pos == len(required_order):
                                    break
                        if pos != len(required_order):
                            raise RuntimeError('the record trace misses the target read chain for %s mode %d: got %s, need %s'
                                               % (case['id'], mode, [hex(a) for a in tail],
                                                  [hex(a) for a in required_order]))
                        if mode and POP_ENTRY not in tail:
                            raise RuntimeError('mode 1 never entered the original pop %#x that releases the source for %s'
                                               % (POP_ENTRY, case['id']))
                    else:
                        if not (same_file and mode == 0):
                            raise RuntimeError('the record path skipped the target load for %s mode %d'
                                               % (case['id'], mode))
                    if read_u32(u, CTX + 0x434) != PARAM_ARENA:
                        raise RuntimeError('ctx+0x434 %#x is not the param arena %#x after the teardown for %s mode %d'
                                           % (read_u32(u, CTX + 0x434), PARAM_ARENA, case['id'], mode))
                    events = list(current['events'])
                    row = {
                        'case_id': '%s@%d' % (case['id'], mode),
                        'id': case['id'],
                        'mode': mode,
                        'source_mode': mode,
                        'source_name': case['source_name'],
                        'target_name': case['target_name'],
                        'source_index': case['source_index'],
                        'target_index': case['target_index'],
                        'source_body_offset': case['source_body_offset'],
                        'target_body_offset': case['target_body_offset'],
                        'record_start': case['record_start'],
                        'record_end': case['record_end'],
                        'record_sha256': case['record_sha256'],
                        'inline_offset': case['inline_offset'],
                        'inline_size': case['inline_size'],
                        'inline_item_matches_target_stem': inline_matches_target_stem,
                        'source_decoded_size': case['source_decoded_size'],
                        'source_stored_size': case['source_stored_size'],
                        'target_decoded_size': case['target_decoded_size'],
                        'target_stored_size': case['target_stored_size'],
                        'source_sha256': case['source_sha256'],
                        'target_sha256': case['target_sha256'],
                        'source_path': case['source_path'],
                        'target_path': case['target_path'],
                        'same_file': same_file,
                        'load_entry_target': SOURCE_LIST_ENTRY if mode == 0 else SELECT_ENTRY,
                        'load_entry_return_value': load_rc if mode == 0 else select_rc,
                        'select_entry': SELECT_ENTRY,
                        'select_return': select_rc,
                        'record_entry': RECORD_ENTRY,
                        'record_entry_argument': record_arg,
                        'record_return': record_rc,
                        'expected_record_return': expected_record_return,
                        'record_loaded_target_in_record': record_loaded_target,
                        'record_self_list_hit': not record_loaded_target,
                        'entry_return': ctx_after_record['ctx_42c'],
                        'entry_return_kind': 'the real original ctx+0x42C byte pointer after the record entry, not a loader return code',
                        'entry_return_relative_to_source_raw':
                            (ctx_after_record['ctx_42c'] - source_raw) & 0xFFFFFFFF,
                        'entry_stop_eip': entry_stop_eip,
                        'entry_stop_eip_in_original_pe':
                            pe.image_base <= entry_stop_eip < pe.image_base + pe.size_image,
                        'source_object': obj_state,
                        'source_object_slot': source_obj,
                        'source_object_released_after_record': source_released,
                        'source_object_slot_registered_after_record': source_slot_registered_after_record,
                        'source_raw_free_events_after_record': list(source_free_events),
                        'source_released_evidence_kind': ('real original free events naming the source '
                                                          'raw allocation, not the absence of the source slot'),
                        'source_release_pop_in_record_trace': POP_ENTRY in tail,
                        'source_payload_equal': True,
                        'target_object': target_state,
                        'target_object_slot': target_obj,
                        'target_payload_equal': True,
                        'target_header': target_header,
                        'source_header': source_header,
                        'guard_setup': guard_setup,
                        'ctx_after_record': ctx_after_record,
                        'ctx_20_is_target_object': ctx_after_record['ctx_20'] == target_obj,
                        'ctx_434_restored_param_arena': ctx_after_record['ctx_434'] == PARAM_ARENA,
                        'container_before_record': container_load,
                        'container_count_after_load': count_load,
                        'container_after_record': container_after_record,
                        'container_count_after_record': count_after_record,
                        'container_count_after_release': count_release,
                        'list_count_after_load': list_count_load,
                        'vector_count_after_load': vector_count_load,
                        'list_count_after_record': list_count_after_record,
                        'vector_count_after_record': vector_count_after_record,
                        'list_count_after_release': count_release,
                        'vector_count_after_release': vector_count_release,
                        'vector_begin_after_release': vector_begin_release,
                        'vector_end_after_release': vector_end_release,
                        'vector_sentinel_baseline': vector_baseline,
                        'released_object_slots': released_objects,
                        'popped_object_slots': popped_object_slots,
                        'list_delete_steps': list_delete_steps,
                        'release_order': ('real original pop 0x4ACD20 on the context vector down to '
                                          'the seeded sentinel baseline, then real original delete '
                                          '0x4ACE30 on the context list down to count 0, then the '
                                          'test-only capacity free'),
                        'pre_teardown': pre_teardown,
                        'entry_trace': ['%#x' % a for a in current['trace']],
                        'live_before_load': live_before,
                        'live_after_load': live_after_load,
                        'live_after_record': live_after_record,
                        'live_after_release': live_after_release,
                        'api_counts': dict(current['counts']),
                        'api_return_addresses': {'%s@%#x' % k: v for k, v in current['ra'].items()},
                        'io_head': [e['api'] for e in events[:80]],
                        'io_event_count': len(events),
                        'io_truncated': len(events) > 80,
                        'unverified': sorted(set(current['unverified'])),
                        'context_teardown_note': ('explicit standalone test teardown of this case context; '
                                                  'it is not the application destructor'),
                        'full_application_destructor_ran': False,
                    }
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
        if mirror.live_count != 3:
            raise RuntimeError('guest blocks before the factory destructor %d != 3 (object/index/name)'
                               % mirror.live_count)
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
        'schema': 'r_record_lpk_transition_native/1',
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
        'records_manifest': rel_to_root(manifest['path']),
        'records_manifest_sha256': manifest['sha256'],
        'manifest_schema': manifest['schema'],
        'selection': selection,
        'context_vtable': ctx_vtable,
        'selected_cases': len(cases),
        'modes_per_case': 2,
        'case_records': len(rows),
        'case_ids': [row['case_id'] for row in rows],
        'passed': len(rows) == len(cases) * 2,
        'source_dir': source_dir.relative_to(ROOT).as_posix(),
        'host_version': versions[0] if versions else None,
        'actual_guest_API_counts': {k: int(v) for k, v in total_counts.items()},
        'api_return_addresses': {'%s@%#x' % k: v for k, v in total_ra.items()},
        'factory_destructor': {'entry': '0x490BA0', 'api_sequence': destructor_events,
                               'owned_blocks_after': 0, 'owned_files_after': 0},
        'pe_image_stable': True,
        'release_scope_note': ('after the record returns, the case context is torn down with an '
                               'explicit test-only teardown: ctx+0x20 is cleared and ctx+0x24 is set to '
                               '0xFFFFFFFF so the original delete-busy check cannot block the release, '
                               'then the context vector is popped with the real original 0x4ACD20 down '
                               'to its seeded sentinel baseline (0 for mode 0, 2 for mode 1, so the '
                               '0x70000000 / 0x70000001 sentinel entries are never popped), then the '
                               'context list is deleted down to count 0 with the real original '
                               '0x4ACE30, and finally the case-scoped vector capacity is freed and the '
                               'container fields are cleared.  This is not the application destructor; '
                               'the three factory blocks stay live until 0x490BA0.'),
        'unverified': [
            'the original EXE/DLL were never launched or loaded by the OS; only the read-only x86 PE image was executed as a Unicorn guest',
            'only the records selected by the manifest selection rule were exercised; records outside the selection stay explicitly uncovered',
            'this run covers only the manifest records selected by selection.start_index and selection.limit; case_records and case_ids describe the observed two-mode cases, not complete original routes or audiovisual fidelity',
            'the other string bridges keep the previously proven return-address sets; only the new lstrcmpiA IAT 0x518180 callsite is range-checked against the original PE image',
            'the array/expression condition domain and the remaining conditional branches are not covered by this verifier',
            'param0_flag/param0_value/param1_flag are the first three raw words of the ctx+0x434 param arena snapshot; no param block field is dereferenced, so the mode 1 inline source pointer is never followed after it was freed',
            'Win7/Win10, audio, rendering and the four-version fidelity goal remain unverified',
        ],
    }
    (stage / 'native-results.json').write_text(
        json.dumps({'schema': 'r_record_lpk_transition_native/1',
                    'manifest_schema': manifest['schema'],
                    'manifest_sha256': manifest['sha256'],
                    'cases': rows},
                   ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    (stage / 'native-summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    return summary


if __name__ == '__main__':
    sys.exit(main())
