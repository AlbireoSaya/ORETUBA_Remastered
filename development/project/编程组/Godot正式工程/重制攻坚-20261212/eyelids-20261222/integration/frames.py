"""Reconcile renderer full-frame hashes with each changed program and atlas panel."""
import argparse
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baseline as b
from assemble import release

OUT = b.ROOT / '临时/Wingless-Eyelids-20261222'
OLD = b.ROOT / '临时/Wingless-Eyelids-20261221/qa'
PRIOR = {
    'gallery': 'ac1e7d86b1e82e8a00313b62ad04819520a188e80ba0acc7f25f51f9fd568c5a',
    'story': '65830b048fbd662658cf660be10bd7abd34c2e5c78f233e18aad3f55a7a65079',
}
STEPS = ('open', 'p08', 'p17', 'p32', 'half', 'p68', 'p80', 'p89', 'p95', 'closed', 'r68', 'r17', 'return')
GRADE = (0, .08, .17, .32, .50, .68, .80, .89, .95, 1, .68, .17, 0)
RECORDS = {'gallery': {r['picture_id']: r for r in b.grows},
           'story': {str(r['use_id']): r for r in b.srows}}


def digest(path):
    return b.sha(path.read_bytes())


def checked(path, expected):
    data = path.read_bytes()
    assert b.sha(data) == expected, path
    import json
    return json.loads(data)


def key_of(kind, row):
    return row['picture_id'] if kind == 'gallery' else str(row['use_id'])


def equivalent(kind, key):
    if kind == 'gallery':
        return (key,)
    row = b.story[key]
    return row['id'], row['sha'], tuple(row['rect']), tuple(row['size'])


def verify_frame(kind, key, sample):
    row = RECORDS[kind][key]
    picture = b.mapping[row['slot']]['row']['id']
    source = b.gallery[picture]['image']['sha256'] if kind == 'gallery' else row['sha']
    assert (sample['id'], sample['name'], sample['source']) == (picture, row['card'], source)
    assert sample['mode'] == 'motion' and len(sample['eyes']) == len(sample['owners']) == row['eyes']
    assert tuple(map(tuple, sample['phases_expected'])) == tuple(zip(STEPS, GRADE))
    assert all(len(sample[z]) == 64 for z in STEPS)
    assert sample['open'] == sample['return'] and sample['p68'] == sample['r68'] and sample['p17'] == sample['r17']
    assert Path(sample['shader']).stem in row['programs'], (key, sample['shader'], row['programs'])


@lru_cache(None)
def samples(directory, proof, pack):
    receipt = checked(directory / 'complete.json', proof)
    run = checked(directory / 'run.json', receipt['run'])
    assert receipt['exit'] == 0 and run['pack'] == pack
    result = checked(directory / run['case'] / 'result.json', receipt['receipt']['result.json'])
    assert result['pin'] == pack and result['ok'] and result['all_ages'] and not result['errors']
    assert all(result['checks'].values())
    return result['samples']


def prior_shots(kind):
    records = checked(OLD / (kind + '07.json'), PRIOR[kind])
    assert records['pack'] == b.PIN
    shots = {}
    for key, entry in records['records'].items():
        proof = records['jobs'][entry['job']]
        frame = samples(OLD / entry['job'], proof['receipt'], proof['pack'])[entry['tag']]
        verify_frame(kind, key, frame)
        assert equivalent(kind, key) not in shots
        shots[equivalent(kind, key)] = (entry['job'], key, frame)
    return shots


def collect(kind, version, spec, expected_pack, bundle):
    mount = OUT / 'qa' / spec
    audit = b.load(mount / 'audit.json')
    assert audit['label'] == spec and audit['pack'] == expected_pack and not audit['review']
    run = b.load(mount / 'run.json')
    assert run['delta'] == bundle and run['label'] == spec
    assert digest(b.HERE.parent / 'qa' / (spec + '.json')) == run['witness']
    shots = samples(mount, audit['complete'], expected_pack)
    assert len(shots) == len(audit['records'])
    records = defaultdict(list)
    for key, entry in audit['records'].items():
        frame = shots[entry['tag']]
        assert frame.get('uid', frame['id']) == key
        verify_frame(kind, key, frame)
        records[equivalent(kind, key)].append((version, spec, key, entry['tag'], frame))
    return records, dict(complete=audit['complete'], audit=digest(mount / 'audit.json'), pack=expected_pack)


def candidates(version, kind):
    chain = []
    while version != 'eyelids07':
        folder = b.HERE / release(version)
        manifest = b.load(folder / 'manifest.json')
        info = checked(folder / 'delta.json', manifest['delta_sha256'])
        label = 'blink' + version[1:]
        report = OUT / 'release' / label / 'delta.json'
        receipt = b.load(report)
        assert receipt['base'] == b.PIN and receipt['manifest'] == digest(folder / 'manifest.json')
        assert receipt['integration_delta'] == manifest['delta_sha256'] and receipt['label'] == label
        chain.append((version, info, digest(report), receipt['pck']))
        previous = info['previous']
        if previous != 'eyelids07':
            assert previous < version and digest(b.HERE / release(previous) / 'manifest.json') == info['previous_manifest']
        version = previous
    bindings = {}
    jobs = {}
    for rev, info, receipt, pack in reversed(chain):
        updates = {equivalent(kind, key_of(kind, r)) for r in info['incremental'][kind]}
        if not updates:
            continue
        spec = kind + rev[1:]
        actual, jobs[spec] = collect(kind, rev, spec, pack, receipt)
        assert actual.keys() == updates, (spec, actual.keys() ^ updates)
        bindings.update(actual)
    expected = {equivalent(kind, key_of(kind, r)) for r in chain[0][1][kind]}
    assert expected <= bindings.keys()
    return chain[0][1][kind], {k: bindings[k] for k in expected}, jobs


def summarize(version, emit):
    rows = [['类型', '槽位', '标题', '标签', '剧情编号', '眼数', '证据版本', '实拍目录', '实拍标签', '实际剧情样本',
             '同配置复用', '实际着色器', '07基线实拍', '07剧情样本', '睁眼与07', '13个时刻中与07不同的时刻',
             '睁眼及回睁整帧摘要', '取样图ID']]
    summary = dict(version=version, manifest=digest(b.HERE / version / 'manifest.json'), prior=PRIOR, jobs={})
    for kind in ('gallery', 'story'):
        references = prior_shots(kind)
        targets, available, jobs = candidates(version, kind)
        summary['jobs'].update(jobs)
        stats = Counter()
        for match, tests in available.items():
            frame = tests[0][-1]
            for other in tests[1:]:
                assert all(other[-1][z] == frame[z] for z in STEPS), ('same input, different outputs', tests[0][2], other[2])
            stats['configurations'] += 1
            stats['eyes_per_configuration_total'] += len(frame['eyes'])
            stats['fixed_observations'] += len(tests)
            if match in references:
                stats['configurations_with_07'] += 1
                old = references[match][-1]
                assert all(old[k] == frame[k] for k in ['owners', 'pose_time', 'geometry', 'open', 'return'])
                if any(old[k] != frame[k] for k in STEPS):
                    stats['configurations_changed_vs_07'] += 1
        for r in targets:
            key = key_of(kind, r)
            match = equivalent(kind, key)
            shots = available[match]
            rev, batch, actual, tag, frame = next((s for s in shots if s[2] == key), shots[0])
            inherited = rev != version
            stats['entries'] += 1
            stats['earlier_version_entries' if inherited else 'current_version_entries'] += 1
            stats['exact_entries' if key == actual else 'equivalent_entries'] += 1
            old_batch, old_key, old = references.get(match, ('', '', None))
            eq, different = '缺同配置旧实拍', ''
            if old:
                stats['entries_with_07'] += 1
                eq = '一致'
                different = ','.join(k for k in STEPS if old[k] != frame[k]) or '无'
            m = b.mapping[r['slot']]
            rows.append(['鉴赏' if kind == 'gallery' else '剧情', r['slot'], m['title'], m['row']['label'],
                         r.get('use_id', ''), r['eyes'], rev, batch, tag, actual if kind == 'story' else '',
                         int(key != actual), Path(frame['shader']).stem, old_batch, old_key if kind == 'story' else '',
                         eq, different, frame['open'], m['row']['id']])
        summary[kind] = dict(stats)
        print(kind, stats)
    dest = b.HERE / 'coverage'
    table = b.tsv(rows)
    summary['table_sha256'] = b.sha(table)
    b.save(dest / (version + '-定相核对.tsv'), table, emit)
    b.save(dest / (version + '-定相核对.json'), b.pack(summary), emit)
    print(version, b.sha(b.pack(summary)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('version', type=release)
    parser.add_argument('--emit', action='store_true')
    summarize(**vars(parser.parse_args()))
