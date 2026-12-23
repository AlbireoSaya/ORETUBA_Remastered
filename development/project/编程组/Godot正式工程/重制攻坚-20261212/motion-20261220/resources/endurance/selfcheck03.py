"""Exercise only the immutable tools06 references and the three existing synthetic telemetry fixtures."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from copy import deepcopy
import json
import subprocess
import suite03 as s
from selfcheck import matter,reject

def test():
    tools,rule=s.tools()
    tests=s.read(s.RUNS/'tools06/checks06.json')
    raw=subprocess.check_output([sys.executable,'-B','-I','-X','utf8',str(s.T/'selftest06.py')],
                       cwd=s.ROOT,creationflags=subprocess.CREATE_NO_WINDOW)
    s.need(json.loads(raw)==tests and tests['signed_plan']is False and tests['candidate_built']is False,'tools06 tests')
    # r06 is solely a historical reference and must be rejected as a candidate.
    signed=rule['modules']|s.PAIR
    keys={}
    for name,line in signed.items():
        _,version,h=line.split(':')
        seal=s.signed(s.F/name/'seals'/(version+'.json'),h)
        if name=='actors':before=seal['files']
        s.need(not keys.keys()&seal['files'].keys(),'ownership')
        keys.update(seal['files'])
    s.need(len(signed)==10 and len(keys)==152 and len(before)==42 and set(s.RUNTIME)<=keys.keys(),'scope')
    s.need(len(keys.keys()-s.EYES)==149 and s.EYES<=before.keys(),'fixed range')
    stale=sorted(signed.values())
    total=reject(lambda:s.roster(rule,stale))
    total+=reject(lambda:s.roster(rule,sorted(rule['modules'].values())))
    total+=reject(lambda:s.roster(rule,stale[:-1]))
    total+=reject(lambda:s.roster(rule,sorted(stale+[stale[-1]])))
    total+=reject(lambda:s.delta_scope(before,before))
    # Exercise the pure change-set predicate. No later actor version or synthetic seal is introduced.
    for k in before:
        probe=deepcopy(before)
        probe[k]['sha256']='unit-test-only'
        if k in s.EYES:
            s.need(s.delta_scope(before,probe)==[k],k)
        else:
            total+=reject(lambda:s.delta_scope(before,probe))
    for i in ('sidecar','actor','dependency'):
        probe=deepcopy(before)
        probe[i]={}
        total+=reject(lambda:s.delta_scope(before,probe))
    s.need(s.sha(s.prior.TARGET)==rule['sidecars'][s.prior.BUNDLE]['sha256'],'sidecar')
    audit=s.prior.evaluator
    records={}
    for case in s.SEQUENCE:
        rows,result,proc=matter(case)
        s.need(len(audit.check_frames(rows,8,case))==8,case)
        records[case]={'cycles':audit.cycle_trace(rows,result,proc)}
        total+=reject(lambda:audit.check_frames([r for r in rows if r[1]!=8],8,case))
    s.all_cycles(records)
    for case in s.SEQUENCE:
        incomplete=deepcopy(records)
        incomplete[case]['cycles'].pop()
        total+=reject(lambda:s.all_cycles(incomplete))
        incomplete[case]['cycles'].append({'round':7})
        total+=reject(lambda:s.all_cycles(incomplete))
        incomplete.pop(case)
        total+=reject(lambda:s.all_cycles(incomplete))
    s.need(s.prior.timing()['fixed_ms']==250480 and s.prior.timing()['runner_limit_s']==535,'time')
    print(json.dumps(dict(suite03=tools['suite03.py'],runner_runtime_pins=len(s.RUNTIME),
       approved_plan_loaded=False,engine_started=False,old_actor_rejected=True,ledger_slots=len(keys),
       own_negative_tests=total,retained=tests['retained_tests'],tools06_negative=len(tests['rejected']),
       synthetic_cycles=sum(len(v['cycles'])for v in records.values()),timing=s.prior.timing())))

if __name__=='__main__':
    test()
