"""Extra ordinary-scene cases on the fixed private-desktop runner, with one synthetic cross-version slot."""
from pathlib import Path
import argparse,hashlib,sys
Q=Path(__file__).resolve().parent
if not (sys.flags.isolated and __debug__ and sys.dont_write_bytecode and Q.drive.upper()=='X:' and hashlib.sha256((Q/'run.py').read_bytes()).hexdigest()=='a23728e9a4ca63ac96342e86695ae29c6acca3c878e9b5bade9a0c754d5b7aed'):
    raise SystemExit('unexpected harness')
sys.path.insert(0,str(Q))
import run as r
initial=r.base.seed
synthetic=r.W/'before01/scene/roaming'/r.USER/'formal-saves-cleared/slot-01.a.save'
EXPECTED='ce349a4a3ae3fa601fe79d8c04e2eb31e06176e476be4779542a5fb8dbb56a87'
def init(job,case,mode,pin):
    env=initial(job,case,mode,pin)
    if case=='oldslot':
        out=job/'roaming'/r.USER/'formal-saves-cleared'/synthetic.name
        r.base.copy(synthetic,out,EXPECTED)
        r.emit(job/'cross.json',{'path':str(synthetic.relative_to(r.W)),'source':r.sha(synthetic),'before':r.sha(out)})
    return env
r.base.seed=init
base_ticket=r.ticket
r.ticket=lambda obj:base_ticket(obj|{'additional':r.sha(Path(__file__).resolve()),'cross_slot':EXPECTED if obj['case']=='oldslot' else None})
if __name__=='__main__':
    p=argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument('label')
    p.add_argument('case',choices=['oldslot','otstars','hot','personal','donor','rewind','common210','others','hazeot','layer'])
    p.add_argument('--candidate')
    p.add_argument('--pack',default=r.P0)
    p.add_argument('--delta')
    p.add_argument('--seat')
    a=p.parse_args()
    if a.case=='oldslot':
        r.need(a.candidate and r.checked(synthetic,EXPECTED),'old controlled slot')
    r.collect(a)
