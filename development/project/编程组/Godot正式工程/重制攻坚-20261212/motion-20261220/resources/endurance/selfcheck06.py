"""Isolated shape and control tests. No new actor source, tools09 draft, forecast seal or engine."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import suite06 as s
from selfcheck import matter,reject

def test():
    code,base,fixed,bridge=s.reference()
    need=s.need
    n=0
    for i in range(5):
        missing=['a'*64]*5
        missing[i]=''
        n+=reject(lambda:s.inputs(s.LABEL,*missing))
    n+=reject(lambda:s.inputs(s.LABEL,*(['a'*64]*4)))
    n+=reject(lambda:s.inputs('tools03-motion08',*(['a'*64]*5)))
    # Pure label and set tests use sentinels, never a synthetic release or approval.
    actor='actors:r09:'+'a'*64
    current=sorted([*fixed.values(),s.BRIDGE,actor])
    need(len(s.roster(current,fixed,actor))==10,'shape')
    for line in current:
        n+=reject(lambda:s.roster(sorted(x if x!=line else x[:-64]+'0'*64 for x in current),fixed,actor))
    for v in ('r07','r08','r10'):
        n+=reject(lambda:s.roster(current,fixed,actor.replace('r09',v)))
    n+=reject(lambda:s.roster(base['modules'],fixed,actor))
    starting=base['overlay']
    faces={k:{'before':starting[k]['before'],'sha256':'a'*64,'bytes':1}for k in s.ACTOR}
    layout={**starting,**{k:{**r,'owner':'bridge'}for k,r in bridge.items()},
            **{k:{**r,'owner':'actors'}for k,r in faces.items()}}
    need(set(s.members(base,layout,bridge,faces))==s.ACTOR|s.BRFILES,'five required')
    for name in layout:
        broken=layout.copy()
        broken[name]=starting[name] if name in s.ACTOR|s.BRFILES else dict(starting[name],bytes=0)
        n+=reject(lambda:s.members(base,broken,bridge,faces))
    old=s.RUNS/'load-motion06'
    verdict=s.read(old/'verdict.json')
    expected=s.read(old/'expected.json')
    n+=reject(lambda:s.coverage(base,s.v.D06,verdict,expected))
    n+=reject(lambda:s.permissions(s.read(s.RUNS/'tools03/tools03-motion06.plan.json'),base,base))
    audit=s.prior.evaluator
    records={}
    for case in s.SEQUENCE:
        rows,events,proc=matter(case)
        need(len(audit.check_frames(rows,8,case))==8,case)
        records[case]={'cycles':audit.cycle_trace(rows,events,proc)}
        n+=reject(lambda:audit.check_frames([r for r in rows if r[1]!=8],8,case))
    s.v.old.all_cycles(records)
    need(s.prior.timing()['fixed_ms']==250480 and s.prior.timing()['runner_limit_s']==535,'timing')
    print(json.dumps(dict(suite06=code['suite06.py'],selftest=s.sha(Path(__file__).resolve()),rejected=n,
        old_runtime_pins=len(s.v.old.RUNTIME),synthetic_cycles=24,formal09_checked=False,engine_started=False)))

if __name__=='__main__':
    test()
