"""Reproduce a backend-only PCK for the I9 release, verifying the entire directory and all payloads."""
from pathlib import Path
import sys,runpy,hashlib,struct,json,re,difflib,shutil
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
WORK=ROOT/'临时/翼重制后端-20261216/exec'
I9=ROOT/'临时/翼重制攻坚-20261212/I9/pack/r01/Wingless.pck'
if not I9.exists():I9=ROOT/'备份/我们没有翅膀 重制版/backend-20261216-I9/Wingless.pck'
PIN='d672a5c286a76c03b1ed06f9b0f2664348140b9da8bd6283218303b84a0c8814'
TOOL=HERE.parent/'title-20261213/pack'
sys.path.insert(0,str(TOOL))
slot=runpy.run_path(str(TOOL/'title_patch.py'))['slot']
def sha(b):return hashlib.sha256(b).hexdigest()
def build(name):
    assert re.fullmatch(r'r[0-9]+',name)
    if not __debug__:raise SystemExit('Verification requires Python assertions.')
    binary=I9.read_bytes()
    assert sha(binary)==PIN
    base=slot(I9)
    index=struct.unpack_from('<Q',binary,32)[0]
    folder=WORK/name
    folder.mkdir()
    src=HERE/'project'
    overlays={f.relative_to(src).as_posix():f.read_bytes() for f in src.rglob('*.gd')}
    assert set(overlays) and set(overlays)<=set(base)
    directory=bytearray(binary[index:])
    out=bytearray(binary[:112])
    changes={}
    patches=[]
    for file,(off,pos,size,digest) in sorted(base.items(),key=lambda kv:kv[1][0]):
        old=binary[off:off+size]
        assert hashlib.md5(old).digest()==digest
        payload=overlays.get(file,old)
        if file in overlays:
            assert old!=payload and not file.startswith('formal/ui/')
            changes[file]={'before':sha(old),'after':sha(payload)}
            patches.extend(difflib.unified_diff(old.decode().splitlines(True),payload.decode().splitlines(True),fromfile='a/'+file,tofile='b/'+file))
            dst=folder/'project'/file
            dst.parent.mkdir(parents=True,exist_ok=True)
            dst.write_bytes(payload)
        struct.pack_into('<QQ16s',directory,pos-index-8,len(out)-112,len(payload),hashlib.md5(payload).digest())
        out.extend(payload)
        out.extend(bytes(-len(out)%16))
    struct.pack_into('<Q',out,32,len(out))
    out.extend(directory)
    target=folder/'Wingless.pck'
    target.write_bytes(out)
    data=target.read_bytes()
    actual=slot(target)
    assert data==out and base.keys()==actual.keys()
    for file,(off,pos,size,digest) in actual.items():
        orig,record,n,_=base[file]
        payload=data[off:off+size]
        assert hashlib.md5(payload).digest()==digest and payload==overlays.get(file,binary[orig:orig+n])
        assert data[pos+24:pos+28]==binary[record+24:record+28]
    (folder/'backend.diff').write_bytes(''.join(patches).encode())
    report={'base':PIN,'pck':sha(data),'bytes':len(data),'items':len(actual),'unchanged':len(base)-len(changes),'changed':changes,'builder':sha(Path(__file__).read_bytes())}
    (folder/'delta.json').write_text(json.dumps(report,indent=2),'utf8')
    print(report)
if __name__=='__main__':build(sys.argv[1])
