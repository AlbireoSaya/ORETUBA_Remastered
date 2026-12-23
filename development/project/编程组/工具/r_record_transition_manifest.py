import argparse, hashlib, importlib.util, json, os, stat, sys
from pathlib import Path
sys.dont_write_bytecode = True
SCHEMA = 'r_record_lpk_transitions/1'
def find_root():
    here = Path(__file__).resolve()
    for parent in [here.parent, *here.parents]:
        if (parent / 'AGENTS.md').is_file() and (parent / 'Galgame.md').is_file():
            return parent
    raise RuntimeError('workspace root not found')
def load_module(path):
    spec = importlib.util.spec_from_file_location('lucifen_tob_dynamic_structure', str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
def find_tool(root):
    c = root / '工程' / '我们没有翅膀——格雷塔迦露德与柳木原' / '编程组' / '工具' / 'lucifen_tob_dynamic_structure.py'
    if c.is_file():
        return c
    hits = sorted(root.rglob('lucifen_tob_dynamic_structure.py'))
    if len(hits) != 1:
        raise RuntimeError('tool not found or ambiguous')
    return hits[0]
def find_source_dir(root):
    c = root / '工程' / '我们没有翅膀R' / '语料' / 'R版SCRIPT'
    if c.is_dir() and any(c.glob('*.tob')):
        return c
    hits = []
    for p in root.rglob('*.tob'):
        if p.parent.name == 'R版SCRIPT':
            hits.append(p.parent)
    dirs = sorted(set(hits))
    if len(dirs) != 1:
        raise RuntimeError('source dir not found or ambiguous')
    return dirs[0]
def is_reparse(p):
    try:
        st = os.lstat(p)
    except FileNotFoundError:
        return False
    return bool(getattr(st, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT) or p.is_symlink()
def guard_out(root, out):
    if not out.is_absolute():
        raise ValueError('out must be absolute')
    if '..' in out.parts:
        raise ValueError('out must not contain ..')
    rootp = root.resolve()
    allowed = (rootp / '临时', rootp / '子代理工作区')
    for base in allowed:
        if is_reparse(base):
            raise ValueError('allowed stage is reparse point')
    rel_base = None
    for base in allowed:
        try:
            rel = out.relative_to(base)
        except ValueError:
            continue
        rel_base = (base, rel)
        break
    if rel_base is None or rel_base[1] == Path('.'):
        raise ValueError('out must be a new subdir under 临时 or 子代理工作区')
    cur = Path(out.anchor)
    parts = out.parts[1:] if out.anchor else out.parts
    for part in parts:
        cur = cur / part
        if cur.exists() and is_reparse(cur):
            raise ValueError('reparse point in out path')
    parent = out.parent
    if not parent.exists() or not parent.is_dir():
        raise ValueError('out parent missing')
    if out.exists():
        raise ValueError('out already exists')
    return out.resolve()
def header_end(parts):
    if not parts or parts[0].get('kind') != 'header':
        raise ValueError('no header part')
    end = parts[0].get('end')
    if not isinstance(end, int) or end < 0:
        raise ValueError('bad header end')
    return end
def item_shape(items):
    return '(' + ','.join(str(it.get('kind', '?')) + ':' + str(it.get('flags', 0)) for it in items) + ')'
def condition_kind(rec):
    cond = rec.get('condition') or {}
    return str(cond.get('kind', '?'))
def scan_source(p, mod):
    raw = p.read_bytes()
    if raw[:4] != b'TOB0':
        raise ValueError('not TOB0')
    obj = mod.pack_ir(raw)
    parts = obj.get('parts')
    if not isinstance(parts, list) or not parts:
        raise ValueError('bad parts')
    h_end = header_end(parts)
    prev = 0
    for part in parts:
        if part.get('start') != prev or part.get('end', -1) < prev or part.get('end') > len(raw):
            raise ValueError('part bounds')
        prev = part['end']
    if prev != len(raw):
        raise ValueError('part cover')
    return raw, parts, h_end
def ascii_stem(inline):
    if not inline or inline[-1] != 0:
        return None
    body = inline[:-1]
    if not body or any(b == 0 for b in body):
        return None
    if any(b < 0x20 or b > 0x7e for b in body):
        return None
    return body.decode('ascii').lower()
def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=False), encoding='utf-8')
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--limit', type=int, default=0)
    ns = ap.parse_args()
    if ns.limit < 0:
        raise SystemExit('limit must be >= 0')
    root = find_root()
    out = guard_out(root, Path(ns.out))
    tool = find_tool(root)
    mod = load_module(tool)
    src = find_source_dir(root)
    tobs = sorted([p for p in src.rglob('*.tob') if p.is_file()], key=lambda p: p.name.lower())
    by_lower = {p.name.lower(): p for p in tobs}
    files_ok = 0
    records_total = 0
    low = {7: 0, 8: 0, 9: 0, 10: 0}
    op_cond = {7: {}, 8: {}, 9: {}, 10: {}}
    selected_all = []
    rejected = []
    for p in tobs:
        try:
            raw, parts, h_end = scan_source(p, mod)
        except Exception as e:
            rejected.append({'file': p.name.lower(), 'reason': 'source:' + type(e).__name__})
            continue
        files_ok += 1
        sha = hashlib.sha256(raw).hexdigest()
        for part in parts:
            if part.get('kind') != 'record':
                continue
            records_total += 1
            op = int(part.get('opcode', -1))
            if op not in (7, 8, 9, 10):
                continue
            low[op] += 1
            ck = condition_kind(part)
            sk = item_shape(part.get('items') or [])
            op_cond[op].setdefault(ck, {}).setdefault(sk, 0)
            op_cond[op][ck][sk] += 1
            if op != 8 or ck != 'always':
                continue
            items = part.get('items') or []
            if len(items) != 2 or items[0].get('kind') != 'empty' or items[1].get('kind') != 'inline':
                continue
            inline_off = items[1].get('data_offset')
            inline_size = items[1].get('data_size')
            if not isinstance(inline_off, int) or not isinstance(inline_size, int):
                rejected.append({'file': p.name.lower(), 'record_start': part.get('start'), 'reason': 'inline_meta'})
                continue
            if inline_off < h_end or inline_size <= 0 or inline_off + inline_size > len(raw):
                rejected.append({'file': p.name.lower(), 'record_start': part.get('start'), 'reason': 'inline_bounds'})
                continue
            stem = ascii_stem(raw[inline_off:inline_off + inline_size])
            if stem is None:
                rejected.append({'file': p.name.lower(), 'record_start': part.get('start'), 'reason': 'inline_not_single_nul_ascii'})
                continue
            target = by_lower.get(stem + '.tob')
            if target is None:
                rejected.append({'file': p.name.lower(), 'record_start': part.get('start'), 'reason': 'target_missing'})
                continue
            try:
                traw, tparts, th_end = scan_source(target, mod)
            except Exception as e:
                rejected.append({'file': p.name.lower(), 'record_start': part.get('start'), 'reason': 'target:' + type(e).__name__})
                continue
            rs = int(part['start'])
            re_ = int(part['end'])
            if rs < h_end or re_ > len(raw) or rs >= re_:
                rejected.append({'file': p.name.lower(), 'record_start': rs, 'reason': 'source_record_bounds'})
                continue
            source_name = p.name.lower()
            target_name = target.name.lower()
            rid = source_name + '#' + str(rs) + '->' + target_name
            if any(ch.isspace() or ord(ch) < 0x20 or ord(ch) > 0x7e for ch in rid):
                rejected.append({'file': source_name, 'record_start': rs, 'reason': 'non_ascii_id'})
                continue
            selected_all.append({'id': rid, 'source_name': source_name, 'target_name': target_name, 'source_sha256': sha, 'target_sha256': hashlib.sha256(traw).hexdigest(), 'record_start': rs, 'record_end': re_, 'record_sha256': hashlib.sha256(raw[rs:re_]).hexdigest(), 'inline_offset': inline_off, 'inline_size': inline_size, 'source_body_offset': h_end, 'target_body_offset': th_end})
    selected_all.sort(key=lambda r: (r['source_name'], r['record_start']))
    limit = 0 if ns.limit == 0 else max(0, ns.limit)
    emitted = selected_all if limit == 0 else selected_all[:limit]
    transitions = {'schema': SCHEMA, 'records': emitted}
    out.mkdir(exist_ok=False)
    write_json(out / 'transitions.json', transitions)
    edges = {}
    self_loops = 0
    for r in selected_all:
        edges[(r['source_name'], r['target_name'])] = edges.get((r['source_name'], r['target_name']), 0) + 1
        if r['source_name'] == r['target_name']:
            self_loops += 1
    dup = sum(1 for v in edges.values() if v > 1)
    covered = sum(1 for r in selected_all)
    census = {'schema': 'r_record_transition_census/1', 'behavior_validation': 'not_run', 'manifest_is_recon_only': True, 'files_scanned': len(tobs), 'files_ok': files_ok, 'records_total': records_total, 'low_counts': {'opcode7': low[7], 'opcode8': low[8], 'opcode9': low[9], 'opcode10': low[10], 'low8_total': low[8]}, 'opcode_conditions': {str(k): v for k, v in op_cond.items()}, 'selection': {'available': len(selected_all), 'emitted': len(emitted), 'limit': ns.limit, 'rejected': len(rejected), 'covered_unconditional_empty_inline': covered, 'uncovered_other_records': records_total - covered}, 'edges': {'unique_source_target': len(edges), 'duplicates': dup, 'self_loops': self_loops}, 'rejected': rejected, 'rejected_reasons': {}}
    for r in rejected:
        k = r.get('reason', '?')
        census['rejected_reasons'][k] = census['rejected_reasons'].get(k, 0) + 1
    write_json(out / 'census.json', census)
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
