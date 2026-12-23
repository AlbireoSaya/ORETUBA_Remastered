"""Only offline tools08 evidence and version gates, without composing a candidate or starting Godot."""
from pathlib import Path
import json
import subprocess
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import suite05 as s
from selfcheck import reject

def test():
    tools,doc,proof=s.lock()
    old=s.fixed(s.HERE/'selfcheck04.py','e46fd726a27fe1def019a43d9666fdc94a67d6779f55db2e243576a80bc9a9e9')
    def offline(script):
        raw=subprocess.check_output([sys.executable,'-B','-I','-X','utf8',str(script)],cwd=s.ROOT,
                                    creationflags=subprocess.CREATE_NO_WINDOW)
        return json.loads(raw)
    controls=offline(old)
    s.need(controls['old_rejected'] and controls['reject_count']==163 and controls['synthetic_cycles']==24,
           'historical process audit')
    s.need(offline(s.v.SOURCE/'selftest08.py')==proof,'08 embedded checks')
    s.need(len(proof['rejected'])==87 and 'bridge r12'in proof['rejected'],'bridge exclusion')
    # Sentinel digests exercise only the version parser. No release seal or plan is provided or emitted.
    fixed=proof['fixed_seals']
    def tags(bridge='r13',actors='r08',extra=None):
        d={**fixed,'actors':'actors:'+actors+':'+'a'*64,'bridge':'bridge:'+bridge+':'+'b'*64}
        d.update(extra or {})
        return sorted(d.values())
    s.need(s.roster(doc,tags())['bridge'][0]=='r13','r13 parser')
    n=0
    for version in ('r10','r11','r12','r14'):
        try:s.roster(doc,tags(bridge=version))
        except ValueError as exc:
            s.need(str(exc)=='wrong bridge version','specific bridge rejection')
            n+=1
        else:raise ValueError('accepted '+version)
    for version in ('r06','r07','r09'):
        n+=reject(lambda:s.roster(doc,tags(actors=version)))
    for key,line in fixed.items():
        n+=reject(lambda:s.roster(doc,tags(extra={key:line[:-64]+'c'*64})))
    n+=reject(lambda:s.roster(doc,tags()[:-1]))
    n+=reject(lambda:s.roster(doc,list(reversed(tags()))))
    n+=reject(lambda:s.specification(s.LABEL,'a'*64,'b'*64,'c'*64,s.v.old.ARCHIVE,'d'*64))
    s.need(s.prior.timing()['fixed_ms']==250480 and s.prior.timing()['runner_limit_s']==535,'timings')
    print(json.dumps(dict(entry=tools['suite05.py'],specific_rejections=n,r12_rejected=True,
                         tools08_rejections=len(proof['rejected']),retained_rejections=controls['reject_count'],
                         simulated_cycles=controls['synthetic_cycles'],formal08_checked=False,engine_started=False)))

if __name__=='__main__':
    test()
