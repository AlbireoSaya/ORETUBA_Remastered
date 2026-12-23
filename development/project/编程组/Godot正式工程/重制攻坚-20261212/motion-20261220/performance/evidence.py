"""Read only execution metadata, image request keys and prior timing receipts.
No engine, dialogue output, real save slots, image bytes or writable install paths.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import statistics as stat
import sys
from diagnose import BASE, HERE, I, ROOT

DATA = ROOT / '成品/我们没有翅膀 重制版/formal_data'
R07 = DATA / '执行稿/r07'
IMAGES = DATA / 'image-library'
OLD = ROOT / '临时/翼重制后端-20261216/exec'
R903 = ROOT / '临时/翼重制后端-20261218/field/visit-r903'
SCENE = 's01_02a.sob'
META = frozenset('steps source scene id kind entry step options cases target np_next'.split())


def sha(raw):
    return sha256(raw).hexdigest()


def skim(row):
    return {k:v for k,v in row if k in META}


def checked(folder, pin):
    path = (folder / pin['file']).resolve(strict=True)
    assert path.is_relative_to(folder) and path.suffix == '.json'
    buf = path.read_bytes()
    if pin.get('sha256'):
        assert sha(buf) == pin['sha256']
    return buf


class Prefix:
    def __init__(self):
        self.ids = []
        self.size = 0
        self.first = {}
        self.visited = 0
        self.built = 0
        self.examined = 0

    def bind(self, ids):
        if self.ids is ids and len(ids) == self.size:
            return
        self.ids = ids
        self.size = len(ids)
        self.first = {}
        self.visited = 0

    def find(self, ids, label):
        if ids is self.ids and len(ids) == self.size:
            known = self.first.get(label, -1)
            if known >= 0:
                self.examined += 1
                if ids[known] == label:
                    return known
                self.bind([])
            else:
                while self.visited < self.size:
                    pos = self.visited
                    key = ids[pos]
                    self.first.setdefault(key, pos)
                    self.visited += 1
                    self.built += 1
                    self.examined += 1
                    if label == key:
                        return pos
                return -1
        return linear(ids, label)


def linear(ids, label):
    try:
        return ids.index(label)
    except ValueError:
        return -1


def outcome(rows, pos):
    if pos == -1:
        return ('unknown',)
    row = rows[pos]
    kind = row['kind']
    if kind in ('jump', 'choice', 'branch', 'dispatch', 'return', 'call', 'blocked', 'end'):
        return (pos, kind, row.get('target'), row.get('options'), row.get('cases'))
    return (pos, kind, row.get('np_next'), rows[pos+1]['id'] if pos+1 < len(rows) else None)


def negative():
    # Compare equal-value different objects, first duplicate, miss then rewind,
    # invalidated hit, resize and new scene after teardown.
    p = Prefix()
    a = ['x', 'jump', 'x', 'choice', 'tail']
    b = list(reversed(a))
    n = 0
    for active in (a, b, list(a)):
        p.bind(active)
        for target in (active, a, b, list(active)):
            for label in ('tail', 'x', 'missing', 'choice', 'x', 'jump'):
                assert p.find(target, label) == linear(target, label)
                n += 1
        p.bind(active)
        active[-1] = 'moved'
        assert p.find(active, 'tail') == linear(active, 'tail')
        active.append('more')
        assert p.find(active, 'more') == linear(active, 'more')
        p.bind([])
        assert p.first == {} and p.visited == 0
        n += 3
    return n


def script_check():
    root = (R07 / 'manifest.json').read_bytes()
    manifest = json.loads(root)['scenes']
    sizes = Counter()
    kinds = Counter()
    largest = total = n = direct = seen = indexed = 0
    identity = Prefix()
    base_sample = []
    for pin in manifest:
        doc = json.loads(checked(R07, pin), object_pairs_hook=skim)
        assert (pin['source'], pin['scene']) == (doc['source'], doc['scene'])
        rows = doc['steps']
        ids = [s['id'] for s in rows]
        assert len(ids) == len(set(ids)) and doc['entry'] in ids
        largest = max(largest, len(ids))
        sizes[pin['source']] += 1
        kinds.update(x['kind'] for x in rows)
        total += len(rows)
        if pin['source'] == 'OT' and pin['scene'] == SCENE:
            base_sample = list(ids)
        identity.bind(ids)
        before = identity.examined
        # The branch/option and NP dispatch blocks are identical text.
        # Check the selected row and successor/control payload in both
        # orders, also exercising a miss and an arbitrary jump to entry.
        for label in (*ids, '__missing__', doc['entry'], *reversed(ids)):
            expected = linear(ids, label)
            got = identity.find(ids, label)
            assert (got == expected and outcome(rows, got) == outcome(rows, expected))
            seen += expected + 1 if expected >= 0 else len(ids)
            direct += int(got >= 0)
            n += 1
        indexed += identity.examined - before
        assert len(identity.first) == len(ids)
        identity.bind([])
        assert not identity.first
    return {'manifest_sha256':sha(root), 'scenes':len(manifest), 'source_scenes':dict(sizes),
            'raw_steps':total,'kinds':dict(kinds),'largest_scene_steps':largest,
            'comparisons':n,'hits':direct,'old_examined':seen,'candidate_examined':indexed,
            'counterexamples':negative()}, base_sample


def site_key(x):
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        assert math.isfinite(x) and int(x) == x and x >= 0
        return ('pc', int(x))
    # Production uses the very same _site_key on rows and callers. This
    # model only compares equivalent canonical representations within Python.
    if isinstance(x, (str, dict)) and x:
        return ('spec', json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',',':')))
    raise ValueError('invalid site')


def replay_pictures():
    records = []
    for path in sorted(R903.glob('details-*.json')):
        raw = path.read_bytes()
        data = json.loads(raw)
        calls = [(site_key(c[3]['request']['site']),c[3]['request']['asset_key']) for c in data]
        assert all(c[3]['request']['source']=='OT' and c[3]['request']['scene']==SCENE for c in data)
        parts = [p for c in data for p in c[3]['rendition']['parts']]
        files = {p['sha256']:p['bytes'] for p in parts}
        records.append({'sha256':sha(raw),'calls':calls, 'old_us':sum(c[0] for c in data),
                        'parts':len(parts),'distinct':len(files),'unique_bytes':int(sum(files.values()))})
    assert len(records) == 3 and all(item['calls'] == records[0]['calls'] for item in records)
    return records


def picture_check():
    root = (IMAGES / 'index.json').read_bytes()
    assert sha(root) == json.loads((I/'base/data.json').read_bytes())['formal_data/image-library/index.json']['sha256']
    all_rows = json.loads(root)['scenes']
    # Only OT and OTA call picture_requests_at in the extracted runtime.
    callers = [p for p in all_rows if p['source'] in ('OT','OTA')]
    q = replay_pictures()
    largest = []
    comparisons = ambiguous = raw_requests = sites = 0
    script_replay = {}
    for pin in callers:
        doc = json.loads(checked(IMAGES, pin))
        rows = [row['request'] for row in doc['selections']]
        assert len(rows) == pin['rows']
        largest.append(len(rows))
        raw_requests += len(rows)
        keys = [(site_key(t['site']), t['asset_key']) for t in rows]
        ordered = defaultdict(list)
        for index, (site, asset) in enumerate(keys):
            ordered[site].append(index)
        sites += len(ordered)
        for pos, key in enumerate(dict.fromkeys(keys)):
            old = [n for n,t in enumerate(keys) if t == key]
            new = [n for n in ordered[key[0]] if keys[n][1] == key[1]]
            assert old == new and new
            comparisons += 1
            ambiguous += int(len(old) > 1)
        if pin['source']=='OT' and pin['scene']==SCENE:
            calls = q[0]['calls']
            assert all(key in keys for key in calls)
            script_replay = {'queries_per_preflight':len(calls),'scene_rows':len(rows),
                'original_request_visits':len(calls) * len(rows),
                'one_time_bucket_rows':len(rows),'indexed_request_visits':sum(len(ordered[x[0]]) for x in calls)}
    assert script_replay
    assert site_key(1) == site_key(1.0) and site_key('1') != site_key(1)
    assert site_key({'s':1,'k':2}) == site_key({'k':2,'s':1})
    return {'index_sha256':sha(root),'callable_scenes':len(callers),'request_count':raw_requests,'unique_sites':sites,
            'unique_pairs':comparisons,'ambiguous_pairs':ambiguous,'six_largest_combined_rows':sum(sorted(largest)[-6:]),
            'r903_old_trace':[{k:v for k,v in r.items() if k!='calls'} for r in q], 'replay_model':script_replay}


def r10_summary(ids):
    logs, timings = [], defaultdict(list)
    for file in sorted(OLD.glob('r10-pass*-trip/events.jsonl')) + [OLD/'r10-pass3-loglong/events.jsonl', OLD/'r10-pass4-titlelong/events.jsonl']:
        raw = file.read_bytes()
        events = [json.loads(line) for line in raw.splitlines()]
        keys = [e['at'].split('/',1)[1].split(' ')[0] for e in events if e['event']=='step' and e.get('at','').startswith(SCENE+'/')]
        matching = [k for k in keys if k in ids]
        # Visible state matches only. Lines inserted by cue application
        # aren't in the r07 baseline and therefore can't be inferred here.
        logs.append({'run':file.parent.name,'event_sha256':sha(raw),'steps':len(keys),'matched_base_ids':len(matching)})
        if file.parent.name.endswith('-trip'):
            for e in events:
                if e['event'] in ('load','load2','save','save2'):
                    timings[e['event']].append(e['us'])
    assert len(logs)==7 and all(len(a)==5 for a in timings.values())
    return {'receipts':logs, 'timing_us':dict(timings), 'median_load_us':stat.median(timings['load']+timings['load2']),
            'median_save_us':stat.median(timings['save']+timings['save2'])}


def check_delta(folder):
    keys = (folder / 'production.txt').read_text('utf8').splitlines()
    report = {}
    for path in keys:
        orig = (BASE / path).read_bytes()
        new = (folder/'project'/path).read_bytes()
        assert orig != new and b'metrics_peek' not in new and b'_qa_meters' not in new
        if path.endswith('execution_store.gd'):
            assert orig[orig.index(b'\t\tmatch step["kind"]:'):] == new[new.index(b'\t\tmatch step["kind"]:'):]
        if path.endswith('unified_picture_store.gd'):
            for method in ['request_key','_site_key','preflight_ot_selection','selection','_verified','texture_for','_composed','_remember']:
                get=lambda b: re.search(rb'(?ms)^(?:static )?func '+method.encode()+rb'\(.*?(?=^\S)',b).group(0).strip()
                assert get(orig)==get(new), method
        if path.endswith('presentation_catalog.gd'):
            assert new[new.index(b'static func open('):]==orig[orig.index(b'static func open('):]
        report[path] = {'base':sha(orig), 'candidate':sha(new), 'delta_bytes':len(new)-len(orig)}
    return report


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('checks require enabled assertions')
    label, origin = sys.argv[1:]
    assert re.fullmatch('evidence[0-9]+',label) and re.fullmatch('experiment[0-9]+|production',origin)
    folder = Path(__file__).resolve().parent if origin=='production' else HERE / origin
    results = {'scope':'metadata models only, no engine, no images or source dialogue copied',
               'delta':check_delta(folder)}
    results['scripts'], ids = script_check()
    results['requests'] = picture_check()
    results['historical'] = r10_summary(ids)
    data = (json.dumps(results, ensure_ascii=False, indent=2)+'\n').encode('utf8')
    with (HERE / (label+'.json')).open('xb') as f:
        f.write(data)
    print(label, sha(data))
    print(results['scripts'])
    print({k:v for k,v in results['requests'].items() if k!='r903_old_trace'})
    print('old timing medians', results['historical']['median_load_us'], results['historical']['median_save_us'])
