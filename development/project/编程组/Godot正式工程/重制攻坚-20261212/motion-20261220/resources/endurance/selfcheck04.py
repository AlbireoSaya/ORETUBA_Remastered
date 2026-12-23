"""Read-only unit tests of the version transition and unchanged 3x8 evidence shape. No release or run."""
from pathlib import Path
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from copy import deepcopy
import suite04 as s
from selfcheck import matter,reject

def test():
    tools,base=s.baseline()
    need=s.need
    old={k.split(':')[0]:tuple(k.split(':')[1:])for k in base['modules']}
    fields=s.sealed(s.RUNS/'tools03-motion06',base,old)
    need(len(fields)==23 and len(old)==10 and set(old)==s.OWNERS,'old pinned fixture')
    n=reject(lambda:s.roster(base,base['modules']))
    n+=reject(lambda:s.changed(base,base['overlay']))
    n+=reject(lambda:s.roster(base,base['modules'][1:]))
    n+=reject(lambda:s.roster(base,base['modules']+[base['modules'][0]]))
    # Exercise the name predicate with local sentinels. No new signature or approval is manufactured.
    layout=deepcopy(base['overlay'])
    for name in s.A08|s.B12:
        layout[name]['sha256']='field-only'
    need(s.changed(base,layout)==sorted(s.A08|s.B12),'four names')
    for name in layout:
        probe=layout.copy()
        if name in s.A08|s.B12:
            probe[name]=base['overlay'][name]
        else:
            probe[name]=dict(probe[name],sha256='field-only')
        n+=reject(lambda:s.changed(base,probe))
    probe=deepcopy(layout)
    probe['motion/faces/face.gd']['owner']='bridge'
    n+=reject(lambda:s.changed(base,probe))
    path=s.RUNS/'load-motion06'
    verdict=s.signed(path/'verdict.json','cf9537a79481b48f4cd44a524f013519e6c7ea8eca3e0dcb69f9a81ac84c84fd')
    expected=s.signed(path/'expected.json',verdict['bindings']['expected.json'])
    n+=reject(lambda:s.preload_scope(verdict,expected,base,s.D06))
    need(len(expected['scripts'])==81 and len(expected['parents'])==10,'06 reference shape')
    n+=reject(lambda:s.specification(base['label'],base['pck'],s.D06,'','',''))
    old_plan=s.signed(s.RUNS/'tools03/tools03-motion06.plan.json',
                      'e71064e6e0d6bb2ba104f94d6b67af9a825ae6056ac16bd0270c45cd7224f702')
    n+=reject(lambda:s.joined(base,old_plan,base))
    audit=s.prior.evaluator
    results={}
    for case in s.SEQUENCE:
        rows,events,proc=matter(case)
        need(len(audit.check_frames(rows,8,case))==8,case)
        results[case]={'cycles':audit.cycle_trace(rows,events,proc)}
        n+=reject(lambda:audit.check_frames([r for r in rows if r[1]!=8],8,case))
    s.old.all_cycles(results)
    need(s.prior.timing()==dict(minimum_requested_wait_ms=[75840,75840,98800],fixed_ms=250480,
         runner_limit_s=535,probe_limit_s=[142,142,227]),'timing')
    print(json.dumps(dict(scope='offline fixture only',runner=tools['suite04.py'],runtime=len(fields),old_rejected=True,
         reject_count=n,synthetic_cycles=24,actual08_tested=False,engine_started=False)))

if __name__=='__main__':
    test()
