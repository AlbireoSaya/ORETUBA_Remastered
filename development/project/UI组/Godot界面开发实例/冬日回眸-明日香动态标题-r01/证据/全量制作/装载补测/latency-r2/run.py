from compose import *
import seat
from regression import direct
from checks import receipt
import numpy as np
work=T/'latency-r2'
assert work.resolve()==work
assert not (work/'timings.json').exists()
candidate=E/'候选-r2'
assert sha(candidate/'验证清单.sha256')=='1167ab136dbac991734641c050171fff41901e4eb0de2596d1e1573d32cf5b83'
assert sha(T/'Windows/AsukaMotion.pck')==read(candidate/'交付.json')['package']
assert sha(P/'tests/coverage.gd')=='e36cce80b8ab752fc7f773a32826e44648279600001d3e2c76dfe41c8ef5adb5'
assert sha(P/'actors/geometry.gd')=='24e42465885e833445dd939860f38801d199cf3a1a2faff8c0a6d700cbb06785'
assert (P/'tests/probe.gd').read_text('utf8').split('func stamp()')[1].split('func ')[0].strip()==(work/'tests/probe.gd').read_text('utf8').split('func stamp()')[1].split('func ')[0].strip()
prior={q['id']:q for tag in ('scan01','scan02','scan03','scan04') for q in lines(T/tag/'screen.jsonl')}
ids=sorted(prior,key=lambda k:-prior[k]['load_us'])[:20]
assert len(prior)==1667 and sum(prior[i]['load_us']>1000000 for i in ids)==7
summary,expected=direct()
control='portrait:asu02'
assert control not in ids
order=[[control]+ids,[ids[(n*7+8)%20] for n in range(20)],list(reversed(ids))]
plan=dict(ids=ids,control=control,order=order,helper=(P/'tests/coverage.gd').as_posix(),coverage=sha(P/'tests/coverage.gd'),geometry=sha(P/'actors/geometry.gd'))
path=work/'tests/plan.json'
if not path.exists():dump(path,plan)
assert read(path)==plan
tag=sys.argv[1]
seat.P=work
seat.run('sample',tag,'archive,packed,latency')
d=T/tag
report=receipt(tag)
assert report['details']['binary'] and read(d/'pack-read.json')['sha256']==read(candidate/'交付.json')['package']
assert report['launch']['probe']==sha(work/'tests/probe.gd')
rows={k:dict(original_us=prior[k]['load_us'],parts=prior[k]['assembled'],old_vs_corrected=[],delta=[],tests_us=[]) for k in ids}
skip={'load_us','elapsed_us'}
for k in ids:
    rows[k]['old_vs_corrected']=[f for f in sorted(expected[k]) if f not in skip and prior[k][f]!=expected[k][f]]
for n,group in enumerate(order):
    f=d/f'pass{n}/screen.jsonl'
    assert sha(f)==report['details']['samples'][n]['screen_sha256']
    readings=lines(f)
    assert [r['id'] for r in readings]==group
    for item in readings:
        k=item['id']
        if k==control:continue
        rows[k]['tests_us'].append(item['load_us'])
        rows[k]['delta'].append([f for f in sorted(item) if f not in skip and item[f]!=expected[k][f]])
def stats(arr):
    return dict(n=len(arr),over_s=sum(q>1000000 for q in arr),us=[round(float(q),1) for q in np.percentile(arr,[0,50,95,100])])
stats0=dict(prior=stats([rows[k]['original_us'] for k in ids]),first=stats([rows[k]['tests_us'][0] for k in ids]),repeat=stats([v for k in ids for v in rows[k]['tests_us'][1:]]))
proof=dict(seat=report,pack=read(d/'pack-read.json'),source=sha(work/'run.py'),plan=sha(path),stats=stats0,rows=rows,order=order,
           limit='No OS cache eviction. First load in a new process after one separate ASU02 control, then two reordered passes with fresh stages.')
dump(work/'timings.json',proof)
print(stats0)
for k in ids:
    print(k,rows[k])
assert all(not any(q['delta']) for q in rows.values())
