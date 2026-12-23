import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'release'))
import r40paths as v, pck40 as pk
BASE='f8b88f22ab329bb3b33a87967bd8245470ed9953b1e14ab7b0e4a0c287e3c77d'
def build(label):
    src,pin=v.candidate('fast09')
    assert pin==BASE
    data=src.read_bytes()
    old=pk.parse(data)
    changed={}
    for f in (HERE/'project').rglob('*.gd'):
        key=f.relative_to(HERE/'project').as_posix()
        assert f.resolve()==f and key in old and key not in pk.FIXED
        changed[key]=f.read_bytes()
    assert changed and set(changed)=={k for k in changed if changed[k]!=old[k]}
    new={**old,**changed}
    pk.verify_refs(new)
    raw=pk.encode(data,new)
    folder=v.RUNS/v.name(label)
    folder.mkdir()
    out=folder/v.PACK
    out.write_bytes(raw)
    assert pk.parse(out.read_bytes())==new and v.digest(out)==v.sha(raw)
    v.emit(folder/'delta.json',{'pck':v.digest(out),'base':pin,'bytes':len(raw),
        'overlay':{k:v.sha(b) for k,b in changed.items()}})
    print(label,len(raw),v.digest(out))
if __name__=='__main__':build(sys.argv[1])
