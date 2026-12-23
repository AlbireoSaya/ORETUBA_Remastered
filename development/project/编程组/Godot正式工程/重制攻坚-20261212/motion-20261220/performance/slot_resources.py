"""Compare same-history F8 and direct slot restores without touching the host.

UI timing starts at the confirmed callback. Direct timing starts at the
recorded post-draw tick minus the direct call's entire post-draw interval.
Process-counter samples are not Godot method timings. Show neighboring sample
bounds, plus the original exact state and post-draw timestamps.
"""
from __future__ import annotations
from bisect import bisect_left
from collections import defaultdict
import json, re, statistics, sys
from diagnose import I, HERE, sha
import phase_costs


def counter(samples, offset, start, stop):
    assert start < stop
    clock = [x[0] * 1e6 - offset for x in samples]
    a = bisect_left(clock, start)
    b = bisect_left(clock, stop)
    assert 0 < a <= b < len(clock)
    first = min([a - 1, a], key=lambda j: abs(clock[j] - start))
    final = min([b - 1, b], key=lambda j: abs(clock[j] - stop))

    def delta(i, j):
        return round((samples[j][3] - samples[i][3]) * 1000, 4) if i < j else 0.0

    return {
        'cpu_ms': delta(first, final),
        'cpu_bracket_ms': [delta(a, b - 1), delta(a - 1, b)],
        'sample_skew_us': round(max(abs(clock[first] - start), abs(clock[final] - stop))),
        'private_B': [samples[first][2], max(row[2] for row in samples[first:final + 1]), samples[final][2]],
        'rss_B': [samples[first][1], max(row[1] for row in samples[first:final + 1]), samples[final][1]],
    }


def project(base):
    label = base['label']
    path = I / 'metrics' / label
    def doc(name):
        raw = (path / (name + '.json')).read_bytes()
        assert sha(raw) == base['evidence'][name + '.json']
        return json.loads(raw)
    t = doc('timing')
    s = doc('summary')
    seat = doc('seat')
    assert t['case'] == 'pair' and t['level'] == 'full'
    offset = s['startup_ms']['full_menu'] * 1000 - t['marks']['full_menu']
    events = [e[1] for e in t['events'] if e[0] == 'load_confirm']
    phase = {'ui_load': 'load', 'pair_api_load': 'pair_api_load'}
    output = {}
    ordered = [row['history'] for row in t['lines']]
    assert ordered[0] == 433
    for operation, tag in phase.items():
        targets = [row for row in t['runs'] if row['op'] == operation]
        draws = [r for r in t['lines'] if r['phase'] == tag and r['at'].endswith('/line-938')]
        assert len(targets) == len(draws) == len(events) == 3
        rows = []
        for index, (action, draw) in enumerate(zip(targets, draws)):
            assert action['verified'] and action['from'].endswith('/line-942') and draw['at'] == action['to']
            start = draw['t'] - action['post_us']
            if operation == 'ui_load':
                assert action['confirm'] is True and start == events[index]
                assert draw['t'] == action['begin'] + action['total_us']
            assert start <= draw['state'] <= start + action['direct_us'] <= draw['t']
            assert any(frame[0] == draw['t'] and frame[1] == tag and frame[3] == draw['frame'] for frame in t['frames'])
            rows.append({
                'history': draw['history'],
                'state_us': draw['state'] - start,
                'call_us': action['direct_us'],
                'draw_us': action['post_us'],
                'whole_us': action.get('total_us'),
                'process_during_call': counter(seat['samples'], offset, start, start + action['direct_us'])
            })
        output[operation] = rows
    return {'label': label, 'pck': base['pck'], 'history': ordered,
            'data': output, 'samples': base['samples'], 'evidence': base['evidence']}


def review(name, labels):
    assert __debug__ and re.fullmatch(r'slots[0-9]+', name) and len(labels) in (2, 4)
    assert len(set(labels)) == len(labels)
    check = phase_costs.compare([phase_costs.inspect(label) for label in labels])
    assert check['same_inputs'], check['input_delta']
    records = [project(entry) for entry in check['runs']]
    original = 'ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0'
    test = '75a85959683006c22f157d6fcc7584aa8648b73d6ea9bfc1c8b9ce297a7fe600'
    assert [x['pck'] for x in records] == [original, test, test, original][:len(labels)]
    paired = []
    for op in ('ui_load', 'pair_api_load'):
        sections = defaultdict(list)
        for pos in range(0, len(labels), 2):
            a, b = records[pos:pos + 2]
            if a['pck'] != original:
                a, b = b, a
            for k, (lhs, rhs) in enumerate(zip(a['data'][op], b['data'][op])):
                assert lhs['history'] == rhs['history']
                delta = {key: rhs[key] - lhs[key] for key in ('state_us', 'call_us', 'draw_us', 'whole_us') if lhs[key] is not None}
                paired.append({'op': op, 'baseline': a['label'], 'trial': b['label'],
                               'history': lhs['history'], 'trial_minus_baseline': delta})
                sections['first' if k == 0 else 'later'].append(delta['call_us'])
        print(op, {k: [round(v / 1000, 3) for v in vals] for k, vals in sections.items()})
        print('median ms', {k: round(statistics.median(vals) / 1000, 3) for k, vals in sections.items()})
    data = {'same_inputs': check['same_inputs'], 'inputs': check['runs'][0]['inputs'],
            'runs': records, 'paired': paired}
    raw = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode('utf8')
    with (HERE / (name + '.json')).open('xb') as out:
        out.write(raw)
    print(name, sha(raw))


if __name__ == '__main__':
    review(sys.argv[1], sys.argv[2:])
