"""Windows Godot PCK v4 content writer for the project's unencrypted raw scripts."""
from pathlib import Path
from hashlib import md5,sha256
import argparse,struct,re,_winapi
from common import T,W,LIVE,PIN,pack,digest,require,save
from light import reuse,changes
from prepare import receipt,BASE_DIRS

def write_pack(prototype,payload,dest):
    with prototype.open("rb") as f:
        head=f.read(112)
        f.seek(struct.unpack_from("<Q",head,32)[0])
        directory=f.read()
    offsets={}
    cur=4
    for _ in range(struct.unpack_from("<I",directory)[0]):
        length=struct.unpack_from("<I",directory,cur)[0]
        name=directory[cur+4:cur+4+length].rstrip(b"\x00").decode()
        cur+=4+length
        offsets[name]=struct.unpack_from("<Q",directory,cur)[0]
        cur+=36
    require(head[:4]==b"GDPC" and struct.unpack_from("<5IQ",head,4)==(4,4,7,2,2,112),"Unsupported template")
    records={}
    with dest.open("xb") as out:
        out.write(head)
        for n in sorted(payload,key=lambda k:(offsets.get(k,2**64),k)):
            data=payload[n]
            key=n.encode("utf-8")
            key+=bytes((-len(key))%4)
            records[n]=(struct.pack("<I",len(key))+key+struct.pack("<QQ16sI",out.tell()-112,len(data),md5(data).digest(),0))
            out.write(data)
            out.write(bytes((-out.tell())%16))
        index=out.tell()
        out.write(struct.pack("<I",len(records)))
        out.writelines(records[n] for n in sorted(records))
        out.seek(32)
        out.write(struct.pack("<Q",index))
    require(pack.recipe()[4].bundle(dest,digest(dest))==payload,"Repack drift")

def perf(rev,presentation=False):
    require(re.fullmatch(r"[a-z0-9-]+",rev),"Bad sandbox name")
    rec=receipt()
    dest=T/"perf"/("perfpack-"+rev)
    delta,side=changes(["perf"])
    require(not side and all(f.suffix in {".gd",".gdshader",".json",".uid"} for f in delta.values()),"Text-only perf pack")
    if presentation:
        name="formal/presentation.gd"
        path=W/"finale/project"/name
        require(name not in delta and path.is_file() and path.resolve()==path,"No unique presentation overlay")
        delta[name]=path
    data=pack.recipe()[4].bundle(LIVE/"Wingless.pck",PIN)
    src={n:f.read_bytes() for n,f in delta.items() if f.suffix!=".uid"}
    data.update(src)
    dest.mkdir(parents=True)
    file=dest/"Wingless.pck"
    write_pack(LIVE/"Wingless.pck",data,file)
    for n in rec["windows_binaries"]:
        reuse(LIVE/n,dest/n)
    for n in BASE_DIRS:
        _winapi.CreateJunction(str(LIVE/n),str(dest/n))
    save(dest/"temporary.json",{"pck":digest(file),"parent":PIN,"text":{n:sha256(b).hexdigest() for n,b in src.items()},"test_only":True})
    print(dest,digest(file))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("--presentation",action="store_true",help="Also test finale/project/formal/presentation.gd")
    args=parser.parse_args()
    perf(args.revision,args.presentation)
