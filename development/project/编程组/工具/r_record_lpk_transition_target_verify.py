#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''r_record_lpk_transition_target_verify.py - ISSUE-20261011-02 record/LPK transition driver.

Module D of the record-LPK transition chain: target-side dual-arch replay of the C4
fixture over a records manifest. This driver never runs the original CPU chain and
never launches the original EXE or its DLLs, so a pass here is a target-only
statement - not a native, full picture-audio or four-version-100 claim. The A side
(original x86 CPU) stays separate evidence.

Reused verbatim, never re-implemented:
  * r_full_tob_lpk_target_verify: load_provider / resolve_input / provenance /
    read_source_map / attach_expected / build_job, plus the workspace guard, the fresh
    run directory, the exact-case-id cross check, the exit codes and the cleanup path
    already wired into build_job.
  * r_provider_lpk_verify: load_base / emit_payload / tjs / sha256_bytes / sha256_file.
The driver assigns driver.TARGET_MAIN in this process only; the installed module file
is never touched.

Payload contract, emitted with prov.emit_payload plus prov.tjs, never spliced by hand:
  global.C1Payload       - source and target LPK entries de-duplicated by index, the
                           original stored / index / expected bytes kept as-is
  global.C4Transitions   - one record per edge: id / source_index / target_index /
                           record_start / record_end / source_stem_bytes
  global.C4ModeBytes     - [0, 1] per edge, the two source modes behind the case id
  global.C4ExpectedCases - 2 * edge count, authoritative whenever the de-duplicated
                           C1Payload.expected_cases differs from 2 * edge count

Every manifest check is local: each basename is located in the SCRIPT.LPK index
(case-insensitive, ambiguous matches fail), and every source / target / record
sha256, every offset and every inline span is re-checked against the immutable plain
sources read from disk. inline_offset is the absolute file offset of the inline item
data (pack_ir.items.data_offset), not a record-relative offset. The receipt records
that basis and whether the inline item stem equals the target stem. No payload or
source text leaves the workspace.
'''

import argparse
import concurrent.futures
import importlib.util
import json
import re
import sys
import traceback
from pathlib import Path

PROJECT = '我们没有翅膀——格雷塔迦露德与柳木原'
PROGRAM_GROUP = ('工程', PROJECT, '编程组')
DRIVER_TOOL_REL = PROGRAM_GROUP + ('工具', 'r_full_tob_lpk_target_verify.py')
TOB_MODULE_REL = PROGRAM_GROUP + ('工具', 'lucifen_tob_dynamic_structure.py')
RECORD_SDK_NAME = 'r_record_file_lpk_invoke.tjs'
C4_TARGET_MAIN = 'RRecordLPKTransitionFixtureMain'
MANIFEST_SCHEMA = 'r_record_lpk_transitions/1'
DEFAULT_ADAPTER_NAME = 'r_provider_lpk_adapter.tjs'
DEFAULT_C3_FIXTURE_REL = PROGRAM_GROUP + (
    '演出链路', 'R_TJS完整TOB装载与控制消费链证据_20261019', 'fixtures',
    'r_full_tob_lpk_control_fixture.tjs')
TOB_SUFFIX = '.tob'
MAX_JOBS = 2
EXIT_OK = 0
EXIT_FAIL = 1
SAFE_NAME = re.compile('^[A-Za-z0-9_.-]+$')
SAFE_ID = re.compile('^[!-~]{1,160}$')
REQUIRED_FIELDS = ('id', 'source_name', 'target_name', 'source_sha256', 'target_sha256',
                   'record_start', 'record_end', 'record_sha256', 'inline_offset',
                   'inline_size', 'source_body_offset', 'target_body_offset')


class DriverError(Exception):
    '''Bad invocation, manifest or workspace precondition.'''


def log(message):
    print(message, file=sys.stderr, flush=True)


def fail(message):
    raise DriverError(message)


def find_workspace_root():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / 'AGENTS.md').is_file() and (parent / 'Galgame.md').is_file():
            return parent
    fail('workspace root (AGENTS.md + Galgame.md) not found above %s' % here)


def load_module(path, name):
    if not Path(path).is_file():
        fail('missing module: %s' % path)
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        fail('cannot import module: %s' % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def resolve_input(driver, prov, base, root, raw, label):
    path = Path(raw)
    if not path.is_absolute():
        path = root / path
    if not path.is_file():
        fail('missing %s: %s' % (label, path))
    return driver.resolve_input(prov, base, root, path, label)


def resolve_dir(base, root, raw, label):
    path = Path(raw)
    if not path.is_absolute():
        path = root / path
    resolved = path.resolve()
    if not resolved.is_dir():
        fail('missing %s: %s' % (label, resolved))
    if not base.is_inside(resolved, root):
        fail('%s outside the workspace: %s' % (label, resolved))
    base.reject_reparse_ancestors(root, resolved)
    return resolved


def load_manifest(path):
    doc = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(doc, dict):
        fail('records manifest must be a JSON object: %s' % path)
    if doc.get('schema') != MANIFEST_SCHEMA:
        fail('records manifest schema %r is not %r' % (doc.get('schema'), MANIFEST_SCHEMA))
    records = doc.get('records')
    if not isinstance(records, list) or not records:
        fail('records manifest carries no records list: %s' % path)
    return records


def build_copy_plan(driver, prov, sdk_dir, sdk_sources, adapter, c1_fixture, c3_fixture,
                    c4_fixture):
    plan = []
    seen = {}

    def add(name, path):
        if name in (driver.PAYLOAD_NAME, driver.STARTUP_NAME):
            fail('copy plan name collides with a driver artefact: %s' % name)
        if Path(name).name != name or not SAFE_NAME.match(name):
            fail('copy plan name is not a safe ASCII basename: %r' % name)
        resolved = Path(path).resolve()
        prior = seen.get(name)
        if prior is not None:
            if prior != resolved:
                fail('copy plan name conflict for %s: %s != %s' % (name, prior, resolved))
            return
        seen[name] = resolved
        plan.append((name, resolved))

    for name, path in sdk_sources:
        add(name, path)
    for item in prov.SDK_FILES:
        add(Path(item).name, sdk_dir / item)
    add(RECORD_SDK_NAME, sdk_dir / RECORD_SDK_NAME)
    add(adapter.name, adapter)
    add(c1_fixture.name, c1_fixture)
    add(c3_fixture.name, c3_fixture)
    add(c4_fixture.name, c4_fixture)
    for name, path in plan:
        if not Path(path).is_file():
            fail('missing copy plan source for %s: %s' % (name, path))
    return plan


def validate_record(prov, tob, raw, pos, by_name):
    if not isinstance(raw, dict):
        fail('record %d is not an object' % pos)
    missing = [key for key in REQUIRED_FIELDS if key not in raw]
    if missing:
        fail('record %d misses fields: %s' % (pos, ','.join(missing)))
    rid = str(raw['id'])
    if not SAFE_ID.match(rid):
        fail('record %d id must be printable ASCII without whitespace: %r' % (pos, rid))
    picked = {}
    for key, sha_key in (('source_name', 'source_sha256'), ('target_name', 'target_sha256')):
        name = str(raw[key])
        if name != name.lower() or Path(name).name != name or not SAFE_NAME.match(name):
            fail('record %d %s must be a lowercase .tob basename: %r' % (pos, key, name))
        if not name.endswith(TOB_SUFFIX):
            fail('record %d %s must end with %s: %r' % (pos, key, TOB_SUFFIX, name))
        entry = by_name.get(name)
        if entry is None:
            fail('record %d %s is not in the SCRIPT index: %s' % (pos, key, name))
        if 'expected' not in entry or 'stem' not in entry:
            fail('record %d %s has no local expected bytes' % (pos, key))
        digest = prov.sha256_bytes(entry['expected'])
        want = str(raw[sha_key]).lower()
        if digest != want:
            fail('record %d %s mismatch: local %s != manifest %s' % (pos, sha_key, digest, want))
        picked[key] = (name, entry)

    source_name, source_entry = picked['source_name']
    target_name, target_entry = picked['target_name']
    data = source_entry['expected']
    tdata = target_entry['expected']
    start = int(raw['record_start'])
    end = int(raw['record_end'])
    if start < 0 or end <= start or end > len(data):
        fail('record %d record span %d..%d is not a valid exclusive span of the %d byte source'
             % (pos, start, end, len(data)))
    expected_id = '%s#%d->%s' % (source_name, start, target_name)
    if rid != expected_id:
        fail('record %d id %r != %r' % (pos, rid, expected_id))
    span = data[start:end]
    want_sha = str(raw['record_sha256']).lower()
    if prov.sha256_bytes(span) != want_sha:
        fail('record %d record_sha256 mismatch over %d..%d (%d bytes)'
             % (pos, start, end, len(span)))

    try:
        src_ir = tob.pack_ir(data)
        tgt_ir = tob.pack_ir(tdata)
    except Exception as exc:
        fail('record %d pack_ir failed: %s: %s' % (pos, type(exc).__name__, exc))
    if not src_ir.get('parts') or src_ir['parts'][0].get('kind') != 'header':
        fail('record %d source TOB has no header part' % pos)
    if int(src_ir['parts'][0]['end']) != int(raw['source_body_offset']):
        fail('record %d source_body_offset %s != source header end %s'
             % (pos, raw['source_body_offset'], src_ir['parts'][0]['end']))
    if not tgt_ir.get('parts') or tgt_ir['parts'][0].get('kind') != 'header':
        fail('record %d target TOB has no header part' % pos)
    if int(tgt_ir['parts'][0]['end']) != int(raw['target_body_offset']):
        fail('record %d target_body_offset %s != target header end %s'
             % (pos, raw['target_body_offset'], tgt_ir['parts'][0]['end']))

    rec_part = None
    for part in src_ir['parts']:
        if part.get('kind') == 'record' and int(part.get('start', -1)) == start:
            rec_part = part
            break
    if rec_part is None:
        fail('record %d start %d is not a pack_ir record' % (pos, start))
    if int(rec_part.get('end', -1)) != end:
        fail('record %d pack_ir record end %s != manifest end %d'
             % (pos, rec_part.get('end'), end))

    try:
        rec = tob.parse_record(data, start)
    except Exception as exc:
        fail('record %d parse_record failed: %s: %s' % (pos, type(exc).__name__, exc))
    if int(rec.get('start', -1)) != start or int(rec.get('end', -1)) != end:
        fail('record %d parse_record span %s..%s != manifest %d..%d'
             % (pos, rec.get('start'), rec.get('end'), start, end))
    if int(rec.get('opcode', -1)) != 8:
        fail('record %d opcode %r != 8' % (pos, rec.get('opcode')))
    condition = rec.get('condition') or {}
    if condition.get('kind') != 'always':
        fail('record %d condition kind %r is not always' % (pos, condition.get('kind')))
    items = rec.get('items')
    if not isinstance(items, list) or len(items) != 2:
        fail('record %d must have exactly two items, got %r' % (pos, items))
    item0 = items[0]
    if (item0.get('tag'), item0.get('kind'), item0.get('flags'), item0.get('value')) != (0, 'empty', 0, 0):
        fail('record %d item0 is not empty(flag0,value0): %r' % (pos, item0))
    item1 = items[1]
    if item1.get('kind') != 'inline':
        fail('record %d item1 is not inline: %r' % (pos, item1))

    inline_offset = int(raw['inline_offset'])
    inline_size = int(raw['inline_size'])
    if inline_offset < 0 or inline_size <= 0:
        fail('record %d inline_offset/inline_size must be positive' % pos)
    if int(item1.get('data_offset', -1)) != inline_offset:
        fail('record %d inline item data_offset %s != manifest inline_offset %d'
             % (pos, item1.get('data_offset'), inline_offset))
    if int(item1.get('data_size', -1)) != inline_size:
        fail('record %d inline item data_size %s != manifest inline_size %d'
             % (pos, item1.get('data_size'), inline_size))
    if inline_offset < start or inline_offset + inline_size > end:
        fail('record %d inline span %d+%d is not inside record %d..%d'
             % (pos, inline_offset, inline_size, start, end))
    inline = data[inline_offset:inline_offset + inline_size]
    if len(inline) != inline_size:
        fail('record %d inline span is truncated' % pos)
    if not inline or inline[-1] != 0:
        fail('record %d inline item does not end with NUL' % pos)
    body = inline[:-1]
    if not body or any(not (0x21 <= byte <= 0x7E) for byte in body):
        fail('record %d inline stem is not printable ASCII: %r' % (pos, body))
    inline_stem = body.decode('ascii').lower()
    target_stem = target_name[:-len(TOB_SUFFIX)]
    if inline_stem != target_stem:
        fail('record %d inline stem %r != target stem %r' % (pos, inline_stem, target_stem))
    if inline_size != len(target_stem) + 1:
        fail('record %d inline size %d != target stem length + 1 (%d)'
             % (pos, inline_size, len(target_stem) + 1))

    return {
        'id': rid,
        'source_name': source_name,
        'target_name': target_name,
        'source_entry': source_entry,
        'target_entry': target_entry,
        'source_index': int(source_entry['index']),
        'target_index': int(target_entry['index']),
        'source_stem': source_name[:-len(TOB_SUFFIX)],
        'target_stem': target_stem,
        'record_start': start,
        'record_end': end,
        'record_bytes': len(span),
        'record_sha256': prov.sha256_bytes(span),
        'inline_offset': inline_offset,
        'inline_size': inline_size,
        'inline_offset_basis': 'file_absolute',
        'inline_stem': inline_stem,
        'inline_stem_matches_target': True,
        'source_body_offset': int(raw['source_body_offset']),
        'target_body_offset': int(raw['target_body_offset']),
        'source_sha256': prov.sha256_bytes(data),
        'target_sha256': prov.sha256_bytes(tdata),
    }


def build_edges(prov, tob, chosen, by_name):
    edges = []
    ids = set()
    for pos, raw in enumerate(chosen):
        edge = validate_record(prov, tob, raw, pos, by_name)
        if edge['id'] in ids:
            fail('duplicate record id in the selection: %s' % edge['id'])
        ids.add(edge['id'])
        edges.append(edge)
    return edges


def edge_detail(edge):
    return {
        'id': edge['id'],
        'source_name': edge['source_name'],
        'target_name': edge['target_name'],
        'source_index': edge['source_index'],
        'target_index': edge['target_index'],
        'source_sha256': edge['source_sha256'],
        'target_sha256': edge['target_sha256'],
        'record_start': edge['record_start'],
        'record_end': edge['record_end'],
        'record_bytes': edge['record_bytes'],
        'record_sha256': edge['record_sha256'],
        'inline_offset': edge['inline_offset'],
        'inline_size': edge['inline_size'],
        'inline_offset_basis': edge['inline_offset_basis'],
        'inline_stem': edge['inline_stem'],
        'inline_stem_matches_target': edge['inline_stem_matches_target'],
        'source_body_offset': edge['source_body_offset'],
        'target_body_offset': edge['target_body_offset'],
    }


def group_edges(edges, chunk_size, quota, sizes):
    groups = []
    current = []
    indices = set()
    used = 0
    for edge in edges:
        cost = 0
        probe = set(indices)
        for index in (edge['source_index'], edge['target_index']):
            if index not in probe:
                probe.add(index)
                cost += sizes[index]
        if current and (len(current) >= chunk_size or used + cost > quota):
            groups.append({'edges': current, 'indices': set(indices), 'bytes': used})
            current = []
            indices = set()
            used = 0
            cost = 0
            probe = set()
            for index in (edge['source_index'], edge['target_index']):
                if index not in probe:
                    probe.add(index)
                    cost += sizes[index]
        current.append(edge)
        indices.add(edge['source_index'])
        indices.add(edge['target_index'])
        used += cost
    if current:
        groups.append({'edges': current, 'indices': set(indices), 'bytes': used})
    return groups


def build_group_payload(prov, meta, edges):
    entries = []
    seen = set()
    for edge in edges:
        for entry in (edge['source_entry'], edge['target_entry']):
            index = int(entry['index'])
            if index in seen:
                continue
            seen.add(index)
            entries.append(entry)
    transitions = []
    for edge in edges:
        transitions.append({
            'id': edge['id'],
            'source_index': edge['source_index'],
            'target_index': edge['target_index'],
            'record_start': edge['record_start'],
            'record_end': edge['record_end'],
            'source_stem_bytes': [byte for byte in edge['source_stem'].encode('ascii')],
        })
    modes = [[0, 1] for _ in edges]
    lines = [
        'global.C4Transitions = ' + prov.tjs(transitions) + ';',
        'global.C4ModeBytes = ' + prov.tjs(modes) + ';',
        'global.C4ExpectedCases = ' + str(2 * len(edges)) + ';',
    ]
    return prov.emit_payload(meta, entries) + chr(10).join(lines) + chr(10)


def write_receipt(run_dir, summary):
    path = Path(run_dir) / 'receipt.json'
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    log('receipt: %s' % path)


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog='r_record_lpk_transition_target_verify.py',
        description='ISSUE-20261011-02 record/LPK transition target dual-arch driver')
    parser.add_argument('--run-dir', required=True,
                        help='fresh directory under the temporary / sub-agent area; must not exist')
    parser.add_argument('--records', required=True,
                        help='r_record_lpk_transitions/1 manifest of source/target records')
    parser.add_argument('--fixture', required=True,
                        help='C4 fixture defining %s' % C4_TARGET_MAIN)
    parser.add_argument('--adapter', default=None,
                        help='LPK adapter module (default: <driver dir>/%s; required if absent)'
                             % DEFAULT_ADAPTER_NAME)
    parser.add_argument('--c1-fixture', default=None,
                        help='C1 provider fixture (default: next to the installed provider tool)')
    parser.add_argument('--c3-fixture', default=None,
                        help='C3 record-file fixture carrying the C2 helpers (explicit or the actual existing default path)')
    parser.add_argument('--source-map', default=None, help='runtime-source-map.json')
    parser.add_argument('--script-lpk', default=None)
    parser.add_argument('--source-dir', default=None)
    parser.add_argument('--engine32', default=None)
    parser.add_argument('--engine64', default=None)
    parser.add_argument('--limit', type=int, default=1,
                        help='0 = every remaining record, n = the first n remaining records')
    parser.add_argument('--start-index', type=int, default=0,
                        help='0-based record start index into the manifest')
    parser.add_argument('--jobs', type=int, default=1, help='1..%d concurrent jobs' % MAX_JOBS)
    parser.add_argument('--chunk-size', type=int, default=4, help='maximum edges per job')
    parser.add_argument('--max-decoded-bytes', type=int, default=131072,
                        help='per-job cap over the de-duplicated source/target decoded bytes')
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    summary = {
        'schema': 'r_record_lpk_transition_target_verify/1',
        'issue': 'ISSUE-20261011-02-original-fidelity',
        'module': 'D',
        'scope': 'target-only dual-arch replay of record/LPK transitions through the C4 '
                 'fixture; source mode 0 and mode 1 are owned by the fixture and the '
                 'original CPU chain is never executed here',
        'passed': False,
        'failures': [],
        'notes': [],
        'reuse': [
            'r_full_tob_lpk_target_verify.load_provider/resolve_input/provenance/'
            'read_source_map/attach_expected/build_job',
            'r_provider_lpk_verify.load_base/emit_payload/tjs/sha256_bytes/sha256_file',
            'r_lpk_reader_verify.prepare_run_dir/read_script_index/run_engine/workspace guard',
        ],
        'unverified': [
            'the A side original x86 CPU chain is not executed by this driver; a pass here '
            'is not a native, full picture-audio or four-version-100 claim',
            'the default --limit 1 is the minimal first pre-check (1 edge x 2 source modes); '
            'array / expression conditions and every other record stay uncovered',
            'global.C1Payload.expected_cases counts de-duplicated LPK entries, so '
            'global.C4ExpectedCases (2 * edge count) is the authoritative case number',
            'inline_offset is the absolute file offset of the inline item data '
            '(pack_ir.items.data_offset); the receipt records that basis',
            'this driver reports no application destructor: context teardown, pop and delete '
            'release order belong to the fixture side',
            'Win7 / Win10 are not covered, only the current Windows target',
            '--help parsing is not a run; no target replay is claimed by this source alone',
        ],
    }
    run_dir = None
    try:
        if args.limit < 0:
            fail('--limit must be >= 0')
        if args.start_index < 0:
            fail('--start-index must be >= 0')
        if args.jobs <= 0 or args.jobs > MAX_JOBS:
            fail('--jobs must be 1..%d' % MAX_JOBS)
        if args.chunk_size <= 0:
            fail('--chunk-size must be > 0')
        if args.max_decoded_bytes <= 0:
            fail('--max-decoded-bytes must be > 0')

        root = find_workspace_root()
        driver = load_module(root.joinpath(*DRIVER_TOOL_REL), 'r_record_lpk_transition_driver')
        driver.TARGET_MAIN = C4_TARGET_MAIN
        prov = driver.load_provider(root)
        base = prov.load_base(root)
        guard_root, guard = base.resolve_workspace()
        if Path(guard_root).resolve() != root:
            fail('workspace guard mismatch: %s vs %s' % (guard_root, root))
        root = Path(guard_root).resolve()
        base.bootstrap_paths(root)
        run_dir = base.prepare_run_dir(root, guard, args.run_dir)
        summary['run_dir'] = str(run_dir.relative_to(root))
        for folder in ('evidence', 'sidecars', 'jobs'):
            (run_dir / folder).mkdir(parents=True, exist_ok=True)
        tool = Path(__file__).resolve()
        script_dir = tool.parent
        if base.is_inside(tool, root):
            summary['tool'] = str(tool.relative_to(root))
            summary['tool_sha256'] = prov.sha256_file(tool)
        driver_tool = root.joinpath(*DRIVER_TOOL_REL)
        summary['driver_tool'] = str(driver_tool.relative_to(root))
        summary['driver_tool_sha256'] = prov.sha256_file(driver_tool)
        tob_path = root.joinpath(*TOB_MODULE_REL)
        tob = load_module(tob_path, 'lucifen_tob_dynamic_structure')
        summary['tob_module'] = str(tob_path.relative_to(root))
        summary['tob_module_sha256'] = prov.sha256_file(tob_path)

        records_path = resolve_input(driver, prov, base, root, args.records, '--records')
        records = load_manifest(records_path)
        summary['records_total'] = len(records)
        summary['start_index'] = args.start_index
        summary['limit'] = args.limit
        if args.start_index > len(records):
            fail('--start-index %d > %d records' % (args.start_index, len(records)))
        remaining = records[args.start_index:]
        if args.limit == 0:
            chosen = remaining
        else:
            chosen = remaining[:args.limit]
        if not chosen:
            fail('--start-index/--limit selects no record')
        summary['selected_count'] = len(chosen)
        for pos, raw in enumerate(chosen):
            if not isinstance(raw, dict):
                fail('record %d is not an object' % pos)

        source_map = resolve_input(
            driver, prov, base, root,
            args.source_map or str(root.joinpath(*driver.SOURCE_MAP_REL)), '--source-map')
        sdk_sources = driver.read_source_map(prov, base, root, source_map)
        sdk_dir = root.joinpath(*prov.SDK_REL)
        if args.adapter:
            adapter = resolve_input(driver, prov, base, root, args.adapter, '--adapter')
        else:
            adapter_default = script_dir / DEFAULT_ADAPTER_NAME
            if not adapter_default.is_file():
                fail('--adapter is required: default %s is absent' % adapter_default)
            adapter = resolve_input(driver, prov, base, root, str(adapter_default), '--adapter')
        c1_default = Path(prov.__file__).resolve().parent / driver.PROVIDER_FIXTURE_NAME
        c1_fixture = resolve_input(
            driver, prov, base, root, args.c1_fixture or str(c1_default), '--c1-fixture')
        c4_fixture = resolve_input(driver, prov, base, root, args.fixture, '--fixture')
        if args.c3_fixture:
            c3_fixture = resolve_input(driver, prov, base, root, args.c3_fixture, '--c3-fixture')
        else:
            c3_default = root.joinpath(*DEFAULT_C3_FIXTURE_REL)
            if not c3_default.is_file():
                fail('--c3-fixture is required: default %s is absent' % c3_default)
            c3_fixture = resolve_input(driver, prov, base, root, str(c3_default), '--c3-fixture')
        if C4_TARGET_MAIN not in c4_fixture.read_text(encoding='utf-8', errors='replace'):
            fail('C4 fixture %s does not mention %s' % (c4_fixture, C4_TARGET_MAIN))

        plan = build_copy_plan(driver, prov, sdk_dir, sdk_sources, adapter, c1_fixture,
                               c3_fixture, c4_fixture)
        load_names = [name for name, _ in plan] + [driver.PAYLOAD_NAME]
        summary['load_order'] = list(load_names)
        summary['start_source_manifest'] = [driver.provenance(root, name, path)
                                            for name, path in plan]
        summary['start_source_manifest_sha256'] = prov.sha256_bytes(
            json.dumps(summary['start_source_manifest'], ensure_ascii=False,
                       sort_keys=True).encode('utf-8'))
        summary['records_manifest'] = driver.provenance(root, records_path.name, records_path)

        script_lpk = resolve_input(
            driver, prov, base, root,
            args.script_lpk or str(root.joinpath(*driver.SETUP_REL, driver.SCRIPT_LPK_NAME)),
            '--script-lpk')
        source_dir = resolve_dir(
            base, root, args.source_dir or str(root.joinpath(*driver.SOURCE_REL)),
            '--source-dir')
        engine32 = resolve_input(
            driver, prov, base, root,
            args.engine32 or str(root.joinpath(*driver.KRRKZ_REL, 'tvpwin32.exe')), '--engine32')
        engine64 = resolve_input(
            driver, prov, base, root,
            args.engine64 or str(root.joinpath(*driver.KRRKZ_REL, 'tvpwin64.exe')), '--engine64')

        meta, entries = base.read_script_index(root, script_lpk)
        summary['script_lpk'] = str(Path(script_lpk).resolve().relative_to(root))
        summary['script_entry_count'] = len(entries)
        by_name = {}
        for entry in entries:
            key = str(entry['name']).lower()
            if key in by_name:
                fail('ambiguous SCRIPT index name (case-insensitive): %s' % entry['name'])
            by_name[key] = entry
        for pos, raw in enumerate(chosen):
            for key in ('source_name', 'target_name'):
                name = str(raw.get(key, '')).lower()
                if name not in by_name:
                    fail('record %d %s is not in the SCRIPT index: %r' % (pos, key, raw.get(key)))
        wanted = sorted({str(raw.get(key, '')).lower() for raw in chosen
                         for key in ('source_name', 'target_name')})
        wanted_entries = [by_name[name] for name in wanted]
        driver.attach_expected(wanted_entries, source_dir)
        sizes = {}
        for entry in wanted_entries:
            sizes[int(entry['index'])] = int(entry['decoded_size'])

        edges = build_edges(prov, tob, chosen, by_name)
        ids_in_order = [edge['id'] for edge in edges]
        summary['selection'] = ids_in_order
        summary['selection_sorted'] = sorted(ids_in_order)
        summary['selection_sorted_sha256'] = prov.sha256_bytes(
            (chr(10).join(sorted(ids_in_order)) + chr(10)).encode('ascii'))
        summary['selected_entries'] = len(wanted_entries)
        summary['expected_total_cases'] = 2 * len(edges)
        summary['edges'] = [edge_detail(edge) for edge in edges]

        gate_groups = group_edges(edges[:1], args.chunk_size, args.max_decoded_bytes, sizes)
        rest_groups = group_edges(edges[1:], args.chunk_size, args.max_decoded_bytes, sizes)
        groups = gate_groups + rest_groups
        jobs = []
        group_rows = []
        for pos, group in enumerate(groups):
            key = 'grp-%04d' % pos
            case_ids = []
            for edge in group['edges']:
                case_ids.append(edge['id'] + '@0')
                case_ids.append(edge['id'] + '@1')
            jobs.append({'key': key,
                         'entry': ';'.join(edge['id'] for edge in group['edges']),
                         'case_ids': case_ids,
                         'payload': build_group_payload(prov, meta, group['edges'])})
            group_rows.append({'key': key,
                               'edges': [edge['id'] for edge in group['edges']],
                               'entry_indices': sorted(group['indices']),
                               'unique_decoded_bytes': group['bytes'],
                               'max_decoded_bytes': args.max_decoded_bytes,
                               'over_quota': bool(group['bytes'] > args.max_decoded_bytes),
                               'expected_cases': len(case_ids)})
        summary['groups'] = group_rows
        summary['gate_group'] = jobs[0]['key']
        for job in jobs:
            side = run_dir / 'sidecars' / job['key']
            side.mkdir(parents=True, exist_ok=True)
            (side / driver.PAYLOAD_NAME).write_text(job['payload'], encoding='utf-8',
                                                    newline=chr(10))
        log('%d edge(s) in %d group(s); gate %s' % (len(edges), len(jobs), jobs[0]['key']))

        context = {'root': root, 'run_dir': run_dir, 'base': base, 'prov': prov,
                   'engine32': engine32, 'engine64': engine64,
                   'copy_plan': plan, 'load_names': load_names}
        verdicts = [driver.build_job(context, jobs[0])]
        if not verdicts[0].get('passed'):
            for job in jobs[1:]:
                verdicts.append({'key': job['key'], 'entry': job['entry'],
                                 'case_ids': list(job['case_ids']),
                                 'expected_cases': len(job['case_ids']), 'passed': False,
                                 'arches': {},
                                 'error': 'skipped: gate group %s failed' % jobs[0]['key']})
        elif len(jobs) > 1:
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
                futures = [(job, pool.submit(driver.build_job, context, job))
                           for job in jobs[1:]]
                for job, future in futures:
                    try:
                        verdicts.append(future.result())
                    except Exception as exc:
                        verdicts.append({'key': job['key'], 'entry': job['entry'],
                                         'case_ids': list(job['case_ids']),
                                         'expected_cases': len(job['case_ids']),
                                         'passed': False,
                                         'error': '%s: %s' % (type(exc).__name__, exc),
                                         'traceback': traceback.format_exc()[-4000:],
                                         'arches': {}})
        verdicts.sort(key=lambda verdict: str(verdict.get('key', '')))

        failures = []
        arch_cases = {'32': 0, '64': 0}
        job_rows = []
        for verdict in verdicts:
            row = {'key': verdict.get('key'), 'group': verdict.get('entry'),
                   'passed': bool(verdict.get('passed')),
                   'expected_cases': verdict.get('expected_cases'),
                   'case_ids': verdict.get('case_ids'), 'error': verdict.get('error'),
                   'arches': {}}
            failed = not verdict.get('passed')
            for arch, outcome in (verdict.get('arches') or {}).items():
                check = outcome.get('case_ids') or {}
                judged = outcome.get('judged') or {}
                cases = judged.get('cases')
                row['arches'][arch] = {
                    'ok': bool(outcome.get('ok')),
                    'fresh': outcome.get('fresh'),
                    'nonce': outcome.get('nonce'),
                    'start_ns': outcome.get('start_ns'),
                    'console_sha256': outcome.get('console_sha256'),
                    'engine': outcome.get('engine'),
                    'engine_sha256': outcome.get('engine_sha256'),
                    'process': outcome.get('process'),
                    'judged': judged,
                    'case_ids': check,
                }
                if not isinstance(cases, int):
                    failed = True
                    failures.append({'key': verdict.get('key'), 'arch': arch,
                                     'error': 'judged.cases is not an int: %r' % (cases,)})
                elif outcome.get('ok') and check.get('ok'):
                    arch_cases[arch] += cases
                else:
                    failed = True
            if failed:
                failures.append({
                    'key': verdict.get('key'), 'error': verdict.get('error'),
                    'arches': {arch: {'ok': outcome.get('ok'),
                                      'judged': outcome.get('judged'),
                                      'case_ids': outcome.get('case_ids')}
                               for arch, outcome in (verdict.get('arches') or {}).items()}})
            job_rows.append(row)
        want = 2 * len(edges)
        for arch in ('32', '64'):
            if arch_cases[arch] != want:
                failures.append({'key': 'arch-' + arch,
                                 'error': 'judged case total %d != %d' % (arch_cases[arch], want)})
        summary['jobs'] = job_rows
        summary['arch_case_totals'] = arch_cases
        summary['failures'] = failures
        summary['passed'] = bool(not failures and len(verdicts) == len(jobs))
        write_receipt(run_dir, summary)
        if summary['passed']:
            log('PASS: %d record edge(s), %d case(s) per arch (target only)'
                % (len(edges), want))
            return EXIT_OK
        log('FAIL: see receipt.json')
        return EXIT_FAIL
    except Exception as exc:
        kind = 'input' if isinstance(exc, DriverError) else 'internal'
        summary['failures'].append({'kind': kind,
                                    'detail': '%s: %s' % (type(exc).__name__, exc),
                                    'traceback': traceback.format_exc()[-4000:]})
        log('ERROR: %s' % exc)
        if run_dir is not None:
            write_receipt(run_dir, summary)
        return EXIT_FAIL


if __name__ == '__main__':
    sys.exit(main())
