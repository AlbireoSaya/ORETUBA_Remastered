"""Retain everything not transformed. No symlinks, no second install, no user profile data."""
from paths import *
from collections import Counter
def inputs():
    d,v,a=[json.loads((QA/(k+'.json')).read_bytes()) for k in ('documents','voices','proposal')]
    return set(d)|{k for k,r in v.items() if 'sha' in r}|set(a)|{PCK,'成品说明.md'}
def run():
    check_root()
    lower_priority()
    inv=json.loads((QA/'source.json').read_bytes())
    skip=inputs()
    assert skip<=inv.keys()
    keep={k:n for k,n in inv.items() if k not in skip}
    assert shutil.disk_usage(LAB).free>sum(keep.values())+2**30
    proof={}
    for k,n in keep.items():
        before=SRC/k
        out=GAME/k
        assert before.resolve()==before
        raw=before.read_bytes()
        assert len(raw)==n
        safe_write(out,raw)
        pin=sha(raw)
        assert out.stat().st_nlink==1 and digest(out)==pin
        proof[k]=pin
        if len(proof)%10000==0:print(len(proof),flush=True)
    print('kept',len(proof),sum(keep.values()),'deferred',len(skip))
    save_json(QA/'unchanged.json',proof)
if __name__=='__main__':run()
