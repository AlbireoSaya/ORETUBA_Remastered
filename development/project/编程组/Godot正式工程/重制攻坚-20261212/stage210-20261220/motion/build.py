"""S2. Reconstruct the seven event-only files. Run without flags to verify."""
from pathlib import Path
import os,sys,json,hashlib
home=Path(__file__).resolve().parent
root=next(p for p in home.parents if (p/'Galgame.md').is_file())
Y=home.parents[1]
out=root/'临时/Wingless-Stage210-20261220/motion'
tmp=str(out);os.environ['TEMP']=os.environ['TMP']=tmp
sys.dont_write_bytecode=True
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
def sha(b):return hashlib.sha256(b).hexdigest()
def verified(path,pin):
    b=path.read_bytes()
    if sha(b)!=pin:raise ValueError(path)
    return b
def change(b,old,new):
    if b.count(old)!=1:raise ValueError(old)
    return b.replace(old,new)
old_sha='ee3da3d4bde423151a3f83be020f01bd94bb0460a60d211aab50b6692a32d5de'
base_sha='f483d94b663512c9415f2f26e34bdab879681396f5d1ac634d66f0d487f88221'
old=parse(verified(root/'临时/Wingless-Gallery-20261220/release/gallery02/Wingless.pck',old_sha))
base=parse(verified(root/'临时/Wingless-CGBreath-20261220/release/breath01/Wingless.pck',base_sha))
D='motion/events/'
shaders=['basic','custom','paper','plain']
paths={'motion/events.gd',D+'contract.gd',D+'surface.gd'}|{D+s+'.gdshader' for s in shaders}
assert old.keys()==base.keys() and {k for k in old if old[k]!=base[k]}==paths
delta={k:old[k] for k in paths}
marker=b'\tVERTEX += motion / cg_sheet.zw;'
factor=b'\tmotion *= 0.15;\n'
for s in shaders:
    name=D+s+'.gdshader'
    # All displacement terms, including the YY_02 hand and paper blend
    # and the edge taper, have already been combined. Eye ink is separate.
    revised=change(old[name],marker,factor+marker)
    delta[name]=revised
    holder=D+('contract.gd' if s=='paper' else 'surface.gd')
    delta[holder]=change(delta[holder],sha(old[name]).encode(),sha(revised).encode())
delta[D+'contract.gd']=change(delta[D+'contract.gd'],sha(old[D+'surface.gd']).encode(),sha(delta[D+'surface.gd']).encode())
def emit(path,data):
    if '--emit' in sys.argv and not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as f:f.write(data)
    assert path.read_bytes()==data,path
manifest={'base':base_sha,'reference':old_sha,'factor':0.15,'builder':sha(Path(__file__).read_bytes()),'files':{}}
for n in sorted(paths):
    assert base[n]!=delta[n]
    emit(home/'project'/n,delta[n])
    manifest['files'][n]={'base':sha(base[n]),'reference':sha(old[n]),'sha256':sha(delta[n]),'bytes':len(delta[n])}
seal=json.dumps(manifest,sort_keys=True,indent=2).encode()
emit(home/'r01.json',seal)
print('r01',sha(seal))
