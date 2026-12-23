"""Only the E-only trial, identical canonical bytes, live gallery and still-mode regression. No release target."""
from pathlib import Path
import hashlib,json,sys,argparse
Q=Path(__file__).resolve().parent
R=Q.parent/'release'
for module,pin in [(R/'trial.py','cb97c1660cc440ae3689442399e6cab3f2787699a9ef4a322ac7368e0047941d'),
                   (Q/'observe.py','41db9922857cb70c4c84a37e33a65a5e3f9f379bf31553d5459061bea56a2523')]:
    if module.resolve(strict=True)!=module or hashlib.sha256(module.read_bytes()).hexdigest()!=pin:raise SystemExit('source mismatch')
sys.path.insert(0,str(R));sys.path.insert(0,str(Q))
import observe as o
import trial
def run(a):
    root,reference,record=trial.staged(a,1)
    o.need(root==o.T/'release'/a.case and root.resolve(strict=True)==root and reference['links']==1,'trial only')
    fn=o.provision
    src=o.source
    def provision(folder):
        o.need(folder==o.T/'release'/a.label/o.PACK and o.digest(folder)==reference['sha256'],'canonical source')
        trial.staged(a,1)
        return fn(root/o.PACK)
    def source(args,spec):
        return src(args,spec)+('\n# NTFS only '+a.proof+' '+o.digest(Q/'compressed.py')+'\n').encode()
    o.provision=provision
    o.source=source
    req=argparse.Namespace(kind='catalog',version=a.label,delta=a.delta,label=a.case,slots=None,uses=None,seat=a.seat)
    o.main(req)
    if a.seat:
        host=o.W/a.case/'host'/o.PACK
        o.need(host.samefile(root/o.PACK) and not host.samefile(o.T/'release'/a.label/o.PACK),'host must use independent compressed file')
        trial.staged(a,2)
        proof=o.W/a.case/'complete.json'
        print('ready for E rollback',o.digest(proof))
if __name__=='__main__':
    p=argparse.ArgumentParser(allow_abbrev=False)
    for key in ('case','label','delta','pck','proof'):p.add_argument(key)
    p.add_argument('--seat')
    run(p.parse_args())
