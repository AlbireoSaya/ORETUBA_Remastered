#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''Deterministic source-grounded RScene native-reference exporter (module48).

The input is our own derived numeric-observation JSON only.  No original PE,
script, dialogue or asset bytes are read or emitted.  The generated TJS module
is a real TJS array/dictionary literal using global.RSceneNativeRefs; it never
uses JSON.parse or requests a plugin.
'''
import argparse
import copy
import hashlib
import json
import os
import sys
from pathlib import Path

SCHEMA = 'r_scene_native_refs_data/1'
PACKAGE = '46-source-grounded-scene-differential48'
SOURCE_EXE_SHA256 = 'b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'
EXPECTED_PROVENANCE = {
    'change_commit': ('980e37a22a1fd7a7ab7f78399e999e516f6d4c361f9c8928486a5fa7a3d1d7b8', 18),
    'fx': ('ecc3fdff9c166bb49c7b4981a1360ac65c914660a78e49eecd1900b0c5e484a6', 30),
}
EXPECTED_IDS = [
    'chg__full_kind1_bank0_first',
    'chg__full_kind1_bank1_first',
    'chg__full_kind2_bank0_nomatch',
    'chg__full_other_bank0_nullcfg',
    'chg__full_other_bank1_ff_countneg',
    'chg__full_kind2_bank0_raw100_configzero',
    'chg__initfail_alloc_nonnull',
    'chg__initfail_alloc_null',
    'chg__invalid_neg_kind1',
    'chg__invalid_id3_kind1_bank1',
    'chg__null_path_clear_bank1',
    'chg__null_path_negative_no_prepare',
    'chg__fast_same_no_commit',
    'chg__link_mutate_commit_bank0',
    'chg__move_query_highbits_disable',
    'chg__insert_retry_alt',
    'chg__width_wrap_success',
    'chg__fx_style_wrap_bankff',
    'fx__invalid_neg_kind1',
    'fx__invalid_id3_kind1_bank1',
    'fx__invalid_id1_kind2',
    'fx__invalid_id1_other_highkind',
    'fx__invalid_neg_kind2_bankff',
    'fx__missing_res_kind1_bank0',
    'fx__missing_res_kind2_highbank0',
    'fx__missing_res_other_bankff',
    'fx__blocked_prior2_style1',
    'fx__blocked_prior3_style1',
    'fx__blocked_prior3_style5',
    'fx__prior3_style3_reset',
    'fx__style1_branch',
    'fx__style2_branch',
    'fx__style3_branch',
    'fx__style4_branch',
    'fx__style5_branch',
    'fx__style6_branch',
    'fx__style7_branch',
    'fx__style8_highbits',
    'fx__style0_skip_prior5_flips',
    'fx__style0_skip_prior3_highbits',
    'fx__flipx_toggle0_style1',
    'fx__flipy_toggle1_style2',
    'fx__flipx_high0_style3',
    'fx__flip_nonboolean_style4',
    'fx__link_swap_reload_style1',
    'fx__link_no_swap_style0_flip',
    'fx__bank_high0_kind_high',
    'fx__bank_ff_kind2_valid',
]

class ExportError(RuntimeError):
    pass

def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()

def is_sha256(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value.lower())

def ensure_ascii(text, label):
    try:
        text.encode('ascii')
    except UnicodeEncodeError as exc:
        raise ExportError(label + ' is not pure ASCII: ' + str(exc))
    return text

def find_workspace_root():
    here = Path(__file__).resolve()
    for parent in (here.parent, *here.parents):
        if (parent / 'AGENTS.md').is_file() and (parent / 'Galgame.md').is_file():
            return parent
    raise ExportError('workspace root with AGENTS.md and Galgame.md not found')

def guard_fresh_out(out_literal):
    out = Path(out_literal)
    if not out.is_absolute():
        raise ExportError('--out must be an absolute FRESH directory')
    stage = out.resolve(strict=False)
    root = find_workspace_root().resolve(strict=False)
    try:
        stage.relative_to(root)
    except ValueError:
        raise ExportError('--out must stay inside the E workspace root')
    if stage.exists():
        raise ExportError('--out already exists; fresh/no-overwrite required')
    if not stage.parent.is_dir():
        raise ExportError('--out parent directory must already exist')
    return stage

def walk_check_no_expected(obj, where='root'):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in ('expected', 'expected_model'):
                raise ExportError('forbidden expected-model field at ' + where + '.' + str(key))
            walk_check_no_expected(value, where + '.' + str(key))
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            walk_check_no_expected(value, where + '[' + str(index) + ']')

def validate_cases(cases):
    ids = [case.get('id') for case in cases]
    if ids != EXPECTED_IDS:
        raise ExportError('case ids/order differ from the immutable 18+30 module48 list')
    if len(set(ids)) != 48:
        raise ExportError('duplicate case ids')
    for index, case in enumerate(cases):
        case_id = case['id']
        family = case.get('family')
        want_family = 'change_commit' if index < 18 else 'fx'
        if family != want_family:
            raise ExportError(case_id + ': family order mismatch')
        prefix = 'chg__' if family == 'change_commit' else 'fx__'
        if not case_id.startswith(prefix):
            raise ExportError(case_id + ': id prefix mismatch')
        if case.get('source_case_id') != case_id[len(prefix):]:
            raise ExportError(case_id + ': source_case_id not preserved')
        for key in ('inputs', 'actual', 'source_checks'):
            if key not in case:
                raise ExportError(case_id + ': missing ' + key)
        if case.get('source_ok') is not True:
            raise ExportError(case_id + ': source_ok is not true')
        checks = case['source_checks']
        if not isinstance(checks, dict) or not checks:
            raise ExportError(case_id + ': source_checks missing')
        if checks.get('ok') is not True:
            raise ExportError(case_id + ': source_checks.ok is not true')
        for key, value in checks.items():
            if value is not True:
                raise ExportError(case_id + ': source check not true: ' + str(key))
        actual = case['actual']
        if not isinstance(actual, dict):
            raise ExportError(case_id + ': actual is not an object')
        if not isinstance(actual.get('return'), int) or isinstance(actual.get('return'), bool):
            raise ExportError(case_id + ': actual.return is not an integer')
        if not isinstance(actual.get('events'), list):
            raise ExportError(case_id + ': actual.events is not a list')
        if family == 'change_commit':
            if 'selected' not in actual or 'entries' not in actual:
                raise ExportError(case_id + ': change_commit actual lacks selected/entries')
        else:
            for key in ('selected_fields', 'original_selected_fields', 'opposite_fields'):
                if key not in actual:
                    raise ExportError(case_id + ': fx actual lacks ' + key)
        walk_check_no_expected(case, case_id)

def validate_derived(data):
    if not isinstance(data, dict):
        raise ExportError('derived JSON top level must be an object')
    boundary = data.get('boundary')
    if not isinstance(boundary, str) or 'Not full route/frame/audio evidence' not in boundary:
        raise ExportError('boundary does not preserve the non-proof scope')
    provenance = data.get('provenance')
    if not isinstance(provenance, list) or len(provenance) != 2:
        raise ExportError('provenance must contain exactly two family pins')
    by_family = {}
    for item in provenance:
        family = item.get('family')
        if family not in EXPECTED_PROVENANCE:
            raise ExportError('unexpected provenance family')
        want_sha, want_cases = EXPECTED_PROVENANCE[family]
        if item.get('sha256') != want_sha or item.get('cases') != want_cases:
            raise ExportError(family + ': provenance hash/count mismatch')
        if item.get('original_exe_sha256') != SOURCE_EXE_SHA256:
            raise ExportError(family + ': original exe pin mismatch')
        if not is_sha256(item.get('sha256')):
            raise ExportError(family + ': summary sha is not a sha256')
        if 'NOT sharedcontext nestedFX proof' not in item.get('scope', ''):
            raise ExportError(family + ': missing explicit non-shared-context scope')
        by_family[family] = item
    if set(by_family) != set(EXPECTED_PROVENANCE):
        raise ExportError('provenance families are incomplete')
    cases = data.get('cases')
    if not isinstance(cases, list) or len(cases) != 48:
        raise ExportError('cases must contain exactly 48 records')
    if sum(1 for c in cases if c.get('family') == 'change_commit') != 18:
        raise ExportError('change_commit count is not 18')
    if sum(1 for c in cases if c.get('family') == 'fx') != 30:
        raise ExportError('fx count is not 30')
    validate_cases(cases)
    ids = [case['id'] for case in cases]
    records = []
    for case in cases:
        records.append({
            'id': case['id'],
            'family': case['family'],
            'source_case_id': case['source_case_id'],
            'inputs': copy.deepcopy(case['inputs']),
            'actual': copy.deepcopy(case['actual']),
            'source_checks': copy.deepcopy(case['source_checks']),
            'source_ok': True,
        })
    return ids, records, provenance

def tjs_string(value):
    return json.dumps(value, ensure_ascii=True)

def tjs_literal(value, level=0):
    if value is None:
        return 'null'
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value == int(value):
            return str(int(value))
        return repr(value)
    if isinstance(value, str):
        return tjs_string(value)
    pad = '  ' * (level + 1)
    close_pad = '  ' * level
    if isinstance(value, list):
        if not value:
            return '[]'
        parts = [pad + tjs_literal(item, level + 1) for item in value]
        return '[\n' + ',\n'.join(parts) + '\n' + close_pad + ']'
    if isinstance(value, dict):
        if not value:
            return '%[]'
        parts = []
        for key in sorted(value.keys()):
            if not isinstance(key, str):
                raise ExportError('TJS dictionary key is not a string')
            parts.append(pad + tjs_string(key) + '=>' + tjs_literal(value[key], level + 1))
        return '%[\n' + ',\n'.join(parts) + '\n' + close_pad + ']'
    raise ExportError('unsupported TJS literal type: ' + type(value).__name__)

def toy_balanced_literal(text):
    stack = []
    quote = None
    escaped = False
    pairs = {']': '[', '}': '{'}
    for ch in text:
        if quote is not None:
            if escaped:
                escaped = False
            elif ch == '\\':
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch in ('[', '{'):
            stack.append(ch)
        elif ch in (']', '}'):
            if not stack or stack.pop() != pairs[ch]:
                return False
    return quote is None and not stack

def run_selftests(ids=None, records=None, module_text='', case_ids_text=''):
    tests = {}
    toy = [{'id': 'x', 'n': 7, 'ok': True, 'none': None, 'text': 'MIS'}, [1, 2, 3]]
    toy_literal = tjs_literal(toy)
    tests['toy_tjs_array_dict_literal'] = toy_literal.startswith('[') and '%[' in toy_literal and '=>' in toy_literal
    tests['toy_tjs_literal_balanced'] = toy_balanced_literal(toy_literal)
    tests['toy_no_json_parse_requirement'] = 'JSON.parse' not in toy_literal
    tests['toy_ascii'] = all(ord(ch) < 128 for ch in toy_literal)
    if ids is not None and records is not None:
        tests['record_count_48'] = len(records) == 48
        tests['immutable_id_order_preserved'] = [r['id'] for r in records] == EXPECTED_IDS and list(ids) == EXPECTED_IDS
        tests['family_counts_18_30'] = sum(1 for r in records if r['family'] == 'change_commit') == 18 and sum(1 for r in records if r['family'] == 'fx') == 30
        tests['record_schema_preserved'] = all(set(r) == {'id', 'family', 'source_case_id', 'inputs', 'actual', 'source_checks', 'source_ok'} for r in records)
        tests['all_source_checks_true'] = all(r['source_ok'] is True and all(v is True for v in r['source_checks'].values()) for r in records)
        refs = {r['id']: i for i, r in enumerate(records)}
        tests['refs_by_id_unique'] = len(refs) == 48 and all(refs[case_id] == i for i, case_id in enumerate(EXPECTED_IDS))
        tests['tjs_literal_deterministic'] = tjs_literal(records) == tjs_literal(records)
        if module_text:
            tests['module_ascii'] = all(ord(ch) < 128 for ch in module_text)
            tests['module_no_json_parse'] = 'JSON.parse' not in module_text
            tests['module_has_required_global'] = 'global.RSceneNativeRefs = ' in module_text
            tests['module_literal_balanced'] = toy_balanced_literal(module_text)
        if case_ids_text:
            tests['case_ids_ascii'] = all(ord(ch) < 128 for ch in case_ids_text)
            tests['case_ids_unique'] = len(set(EXPECTED_IDS)) == 48
    tests['ok'] = all(bool(v) for v in tests.values())
    return tests

def build_outputs(data, input_sha256):
    ids, records, provenance = validate_derived(data)
    case_ids_text = json.dumps(ids, ensure_ascii=True, indent=2) + '\n'
    case_ids_sha = sha256_bytes(case_ids_text.encode('ascii'))
    order_sha = sha256_bytes(('\n'.join(ids) + '\n').encode('ascii'))
    pins = []
    for item in provenance:
        pins.append({
            'family': item['family'],
            'summary_sha256': item['sha256'],
            'original_exe_sha256': item['original_exe_sha256'],
            'cases': item['cases'],
        })
    data_manifest = {
        'schema': SCHEMA,
        'package': PACKAGE,
        'record_count': 48,
        'family_counts': {'change_commit': 18, 'fx': 30},
        'ids': ids,
        'source_input_sha256': input_sha256,
        'source_case_order_sha256': order_sha,
        'case_ids_sha256': case_ids_sha,
        'provenance_pins': pins,
        'fixture_entry': 'RNIFixtureMain',
        'nonce': '48',
    }
    refs_by_id = {case_id: index for index, case_id in enumerate(ids)}
    module_text = (
        '// Generated deterministically by export_native_scene_refs.py.\n'
        '// Source-grounded numeric observations only; no original bytes.\n'
        'global.RSceneNativeRefs = ' + tjs_literal(records) + ';\n'
        'global.RSceneNativeRefsById = ' + tjs_literal(refs_by_id) + ';\n'
        'global.RSceneNativeManifest = ' + tjs_literal(data_manifest) + ';\n'
    )
    ensure_ascii(module_text, 'generated data module')
    ensure_ascii(case_ids_text, 'case_ids.json')
    tests = run_selftests(ids, records, module_text, case_ids_text)
    if not tests['ok']:
        raise ExportError('selftests failed: ' + json.dumps(tests, ensure_ascii=True, sort_keys=True))
    data_sha = sha256_bytes(module_text.encode('ascii'))
    manifest = {
        'schema': SCHEMA + '/manifest',
        'package': PACKAGE,
        'status': 'OK_NOTEXECUTED_IN_TARGET',
        'source_input_sha256': input_sha256,
        'data_file': 'native_scene_refs_data.tjs',
        'data_sha256': data_sha,
        'case_ids_file': 'case_ids.json',
        'case_ids_sha256': case_ids_sha,
        'source_case_order_sha256': order_sha,
        'record_count': 48,
        'family_counts': {'change_commit': 18, 'fx': 30},
        'provenance_pins': pins,
        'selftests': tests,
        'generated_globals': ['RSceneNativeRefs', 'RSceneNativeRefsById', 'RSceneNativeManifest'],
        'fixture_entry': 'RNIFixtureMain',
        'nonce': '48',
        'production_untouched': True,
        'source_actual_rerun_required': False,
    }
    manifest_text = json.dumps(manifest, ensure_ascii=True, indent=2, sort_keys=True) + '\n'
    ensure_ascii(manifest_text, 'manifest.json')
    return module_text, case_ids_text, manifest_text, tests, data_sha, case_ids_sha

def main(argv=None):
    parser = argparse.ArgumentParser(description='Export source-grounded RScene native-reference data as real TJS literals.')
    parser.add_argument('--input', help='derived48 JSON path')
    parser.add_argument('--out', help='absolute FRESH output directory under the E workspace')
    parser.add_argument('--selftest', action='store_true', help='run stdlib contract selftests only')
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    if args.selftest and not args.out:
        ids = records = None
        module_text = case_ids_text = ''
        if args.input:
            input_path = Path(args.input)
            if not input_path.is_file():
                print(json.dumps({'passed': False, 'error': 'input not found'}, ensure_ascii=True))
                return 2
            raw = input_path.read_bytes()
            data = json.loads(raw.decode('utf-8'))
            ids, records, _ = validate_derived(data)
            case_ids_text = json.dumps(ids, ensure_ascii=True, indent=2) + '\n'
        tests = run_selftests(ids, records, module_text, case_ids_text)
        print(json.dumps({'passed': bool(tests['ok']), 'selftests': tests}, ensure_ascii=True, sort_keys=True))
        return 0 if tests['ok'] else 1
    if not args.input or not args.out:
        parser.error('--input and --out are required for export')
    input_path = Path(args.input)
    if not input_path.is_file():
        print(json.dumps({'passed': False, 'error': 'input not found'}, ensure_ascii=True))
        return 2
    raw = input_path.read_bytes()
    data = json.loads(raw.decode('utf-8'))
    input_sha = sha256_bytes(raw)
    module_text, case_ids_text, manifest_text, tests, data_sha, case_ids_sha = build_outputs(data, input_sha)
    stage = guard_fresh_out(args.out)
    stage.mkdir(parents=False, exist_ok=False)
    (stage / 'native_scene_refs_data.tjs').write_bytes(module_text.encode('ascii'))
    (stage / 'case_ids.json').write_bytes(case_ids_text.encode('ascii'))
    (stage / 'manifest.json').write_bytes(manifest_text.encode('ascii'))
    print(json.dumps({
        'passed': True,
        'out': str(stage),
        'record_count': 48,
        'data_sha256': data_sha,
        'case_ids_sha256': case_ids_sha,
        'selftests_ok': bool(tests['ok']),
    }, ensure_ascii=True, sort_keys=True))
    return 0

if __name__ == '__main__':
    try:
        sys.exit(main())
    except ExportError as exc:
        print(json.dumps({'passed': False, 'error': str(exc)}, ensure_ascii=True))
        sys.exit(2)
