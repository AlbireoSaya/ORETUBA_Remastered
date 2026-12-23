"""Build a non-shipping, synchronous diagnostic overlay. No engine or packer."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re

F = Path(__file__).resolve().parent
ROOT = F.parents[6]
I = ROOT / '临时/Wingless-FullMotion-20261219/formal'
BASE = I / 'base/project'
HERE = I / 'performance'
POINTS = {
    'formal/vendor/execution_store.gd': ('step_at', 'next_reference', 'load_scene', '_validate_scene', '_read_object', 'read_line'),
    'formal/session.gd': ('_load_target_scene', 'snapshot', 'validate_snapshot', 'restore', '_seek', '_pump'),
    'formal/unified_picture_store.gd': ('exact_requests_at', 'selection', '_read_pinned_json', 'preflight_ot_selection',
                                        'texture_for', '_image', '_verified', '_composed'),
    'formal/navigation_history.gd': ('prepare_history', 'export_history', '_pack_bookmark', '_live_bookmark'),
}
EXTRA = {
    'load_scene': 'ret.get("steps", []).size()',
    'step_at': 'scene.get("steps", []).size()',
    'next_reference': 'scene.get("steps", []).size()',
    '_load_target_scene': 'ret.get("steps", []).size()',
    'exact_requests_at': 'ret.size()',
    '_image': '0 if ret == null else ret.get_width() * ret.get_height()',
}
HELPERS = '''
# Private timing experiment only. Nested costs overlap and must not be added.
var _qa_meters: Dictionary = {}


func _qa_note(label: String, dt: int, units: int) -> void:
	if not _qa_meters.has(label):
		_qa_meters[label] = {"count": 0, "us": 0, "max_us": 0, "units": 0}
	var item: Dictionary = _qa_meters[label]
	item.count += 1
	item.us += dt
	item.max_us = maxi(item.max_us, dt)
	item.units += units


func metrics_peek() -> Dictionary:
	return _qa_meters.duplicate(true)
'''

def wrap(source: str, fn: str) -> str:
    meter = fn
    if fn == 'validate_snapshot' and 'func _admit_snapshot(' in source:
        fn = '_admit_snapshot'
    pat = re.compile(r'(?m)^func ' + re.escape(fn) + r'\(([^)]*)\) -> ([\w\[\]]+):$')
    found = list(pat.finditer(source))
    if len(found) != 1:
        raise RuntimeError(f'not one ordinary function {fn}')
    m = found[0]
    args = m.group(1).replace('\n', '').split(',')
    names = [re.split('[ :=]', a.strip())[0] for a in args if a.strip()]
    assert all(n.isidentifier() for n in names)
    end = re.search(r'(?m)^(?:static )?func ', source[m.end():])
    block = source[m.end():m.end()+end.start() if end else None]
    if 'await ' in block or m.group(2) == 'void' or re.search(r'(\bqa_t0\b|\bret\b)', m.group(1)):
        raise ValueError(fn)
    old = m.group(0)
    alt = '_qa_body' + ('_' if not fn.startswith('_') else '') + fn
    args = ', '.join(names)
    inject = f'''{old}
	var qa_t0 := Time.get_ticks_usec()
	var ret: {m.group(2)} = {alt}({args})
	_qa_note("{meter}", Time.get_ticks_usec() - qa_t0, {EXTRA.get(fn, "0")})
	return ret


{old.replace("func "+fn+"(", "func "+alt+"(")}'''
    return source[:m.start()] + inject + source[m.end():]


def sha(binary: bytes) -> str:
    return hashlib.sha256(binary).hexdigest()


def build(label: str, candidate: bool = False, experiment: str = ''):
    assert re.fullmatch(r'profile-(base|test)[0-9]+', label)
    assert candidate == label.startswith('profile-test')
    targets = {}
    pins = {r['path']: r['sha256'] for r in map(json.loads, (I / 'base/members.jsonl').read_text('utf8').splitlines())}
    assert not experiment or (candidate and re.fullmatch(r'experiment[0-9]+', experiment))
    stage = HERE / experiment if experiment else F
    extra = (stage / 'production.txt').read_text('utf8').splitlines() if candidate else []
    for path in dict.fromkeys([*POINTS, *extra]):
        base = (BASE / path).read_bytes()
        assert sha(base) == pins[path]
        chosen = (stage / 'project' / path).read_bytes() if path in extra else base
        value = chosen.decode('utf8')
        assert 'metrics_peek' not in value
        if path in POINTS:
            for fn in POINTS[path]:
                value = wrap(value, fn)
            value += '\n' + HELPERS
        targets[path] = (value.encode('utf8'), sha(chosen), sha(base))
    out = HERE / label
    out.mkdir(parents=False, exist_ok=False)
    report = {}
    for path, (raw, before, base) in targets.items():
        dest = out / 'project' / path
        dest.parent.mkdir(exist_ok=True, parents=True)
        dest.write_bytes(raw)
        report[path] = {'original': base, 'before_trace': before, 'diagnostic': sha(raw), 'functions': list(POINTS.get(path, ()))}
    value = (json.dumps(report, indent=2, ensure_ascii=False) + '\n').encode('utf8')
    (out / 'diagnostic.json').write_bytes(value)
    print(label, 'manifest', sha(value), 'files', len(targets), 'probes', sum(map(len, POINTS.values())))

if __name__ == '__main__':
    args = argparse.ArgumentParser()
    args.add_argument('label')
    args.add_argument('--candidate', action='store_true')
    args.add_argument('--experiment', default='')
    a = args.parse_args()
    build(a.label, a.candidate, a.experiment)
