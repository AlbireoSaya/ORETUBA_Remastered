"""Offline check of the four isolated QA traces supplied by the integration owner."""
from pathlib import Path
import json, math, sys
from statistics import correlation, mean
from importlib.util import module_from_spec, spec_from_file_location
here = Path(__file__).resolve().parent
spec = spec_from_file_location('interlude_audit', here/'audit.py')
base = module_from_spec(spec)
spec.loader.exec_module(base)
preview = 'e830c92993e6b22ae93a4c1a35198ba0f32c151c553a4777dfbb340a9e52eb8a'
old = base.F483
base.BASE = base.TEMP/'release/preview03/Wingless.pck'
base.F483 = preview
bundle = base.packed()
project = base.read(here/'coverage.json')['source']['project']
project['otr_aya06_runtime.gd'] = '2beb5941219b3f0fb13a17aa7921367d9e754bbc6c750e277c3d06c647d6239d'
project['chapter01_haze.gd'] = 'f9edc2ff89e7615f41babd593da94f8e1b35689386e815632e0fe299c41102d9'
for k, v in project.items():
    assert base.sha(bundle['formal/'+k].encode()) == v
report = {'preview03':preview, 'base':old, 'pack_members':project, 'traces':{}}
for case in ['starbase01/star','starnew01/star2','otstarbase01/otstars','otstarnew01/otstars']:
    new, r = 'new' in case, not case.startswith('ot')
    file = base.TEMP/'qa'/case/'result.json'
    a = base.read(file)
    assert a['ok'] and not a['errors'] and a['pin'] == (preview if new else old)
    hold = [q for q in a['samples'] if q['phase']=='hold']
    assert len(hold) >= 150 and hold[-1]['ms']-hold[0]['ms'] >= 6000
    assert all(v['location'] == (['OTR','s03c_06a.tob','line-2'] if r else ['OT','s03_16a.sob','line-16']) for v in hold)
    assert all(v['bg'].get('texture') == '(1920.0, 1440.0)' for v in hold)
    if r:
        assert not a['samples'][-1]['native']['material'] and not a['samples'][-1]['surfaces']
        assert a['samples'][-1]['location'][-1] == 'line-9'
    else:
        assert a['background']['args']['canvas'] == [800,600]
        assert a['background']['asset']['asset_key'] == 'OT:PIC.LPK/ef05c.elg'
    tested = 0
    for row in a['samples']:
        bg = row['bg']
        if 'displacements' not in bg:
            continue
        assert new and bg['shifts'] == '(21.0, 600.0)'
        if not r: assert bg.get('star_rows') is True
        t = int(row['native']['clock']-row['native']['haze_start']) if r else int(bg['elapsed'])
        tick, strength = t%3000*400//3000, min(1000,t)*512//1000
        expected = []
        for y in [152,205,272,306,379,453]:
            theta = (((tick+y)%400)*83886)>>16
            signed = int(math.cos(math.tau*theta/512)*65536)*10>>16
            expected.append((signed*strength)>>9)
        assert expected == bg['displacements'], (case,t,expected,bg)
        tested += 6
    if new: assert tested >= 6*len(hold)
    stars = []
    for i in range(4):
        xs, ys = [[row['marks'][i][j] for row in hold] for j in [0,1]]
        pair_corr = correlation(xs,ys)
        if new:assert pair_corr > .99
        stars.append([round(max(xs)-min(xs),3),round(max(ys)-min(ys),3),round(pair_corr,6)])
    phases = {}
    for period in [1500,3000]:
        pairs = [(k,min(range(len(hold)),key=lambda j:abs(hold[j]['ms']-a['ms']-period)))
                 for k,a in enumerate(hold) if a['ms'] + period <= hold[-1]['ms']]
        error = [abs(hold[i]['marks'][star][axis]-hold[j]['marks'][star][axis])
                 for i,j in pairs for star in range(4) for axis in range(2)]
        phases[str(period)] = {'pairs':len(pairs),'mean_abs_px_per_axis':round(mean(error),5)}
    if new: assert phases['3000']['mean_abs_px_per_axis'] < 1 < phases['1500']['mean_abs_px_per_axis']
    report['traces'][case] = {'sha256':base.sha(file.read_bytes()),'samples':len(a['samples']),
        'hold':len(hold),'rows_checked':tested,'hold_span_ms':hold[-1]['ms']-hold[0]['ms'],
        'star_delta_x_y_corr':stars,'time_comparison':phases}
    print(case,len(hold),tested,stars,phases)
out = (json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
if '--write' in sys.argv:
    with (here/'traces.json').open('xb') as f: f.write(out)
assert out == (here/'traces.json').read_bytes()
print('PASS',base.sha(out))
