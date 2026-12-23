"""Extra ordinary-scene cases on the fixed private-desktop runner, with one synthetic cross-version slot."""
from pathlib import Path
import argparse,hashlib,sys
Q=Path(__file__).resolve().parent
if not (sys.flags.isolated and __debug__ and sys.dont_write_bytecode and Q.drive.upper()=='X:' and hashlib.sha256((Q/'run.py').read_bytes()).hexdigest()=='a23728e9a4ca63ac96342e86695ae29c6acca3c878e9b5bade9a0c754d5b7aed'):
    raise SystemExit('unexpected harness')
sys.path.insert(0,str(Q))
import run as r
initial=r.base.seed
ROOT=r.W/'old04/donor/roaming'/r.USER/'formal-saves-cleared'
SLOTS=["7036826a4e6ecc02ac5608767dbb1d856554b974f34313fd77e7ad4ff09b07d2","5a70a2340fe7a4ae458c81be8f5785b30d76a93d48d024f2f371c66095a03362","a5e9f1acbe91d22f5c34cfa6798a8b309f63734dd50c30ceac2a3a7baf62e7bf","f19114657176972b7bee00f27810019dfbf213abe5d2d83c58c407635b89c48e"]
def init(job,case,mode,pin):
    env=initial(job,case,mode,pin)
    for n,sha in enumerate(SLOTS,1):
        name=f'slot-{n:02d}.a.save'
        r.base.copy(ROOT/name,job/'roaming'/r.USER/'formal-saves-cleared'/name,sha)
    r.emit(job/'cross.json',{str(ROOT.relative_to(r.W)):SLOTS})
    return env
r.base.seed=init
base_ticket=r.ticket
r.ticket=lambda obj:base_ticket(obj|{'additional':r.sha(Path(__file__).resolve()),'cross_slot':SLOTS})
if __name__=='__main__':
    p=argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument('label')
    p.add_argument('case',choices=['rewind','recheck','cross','other'])
    p.add_argument('--candidate')
    p.add_argument('--pack',default=r.P0)
    p.add_argument('--delta')
    p.add_argument('--seat')
    a=p.parse_args()
    r.need(a.candidate and r.checked(ROOT.parents[3]/'result.json','35a0190b85601b32c4e8eaca739b6aa19c9926b97551c1122fbf3a320c72cc71'),'prior run')
    r.collect(a)
