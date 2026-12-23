"""I9 title overlay. Retain the complete H8 r02 directory layout, including every resource offset."""
from pathlib import Path
import sys,struct,hashlib,shutil
HERE=Path(__file__).resolve().parent
H8=HERE.parents[1]/"duo-20261213/pack"
sys.path.insert(0,str(H8))
from fixed import ENTRY,DEST,EXE,PCK,CMD,DOC,T,pack,read,save,require,plain,digest,sha,walk,fixed
G7=T/"G7/pack/r02"
PARENT=T/"H8/pack/r02"
JOB=T/"I9/pack/r01"
SOURCE=HERE.parent/"project/project.godot"
PIN="9da50dd46afbd9ad0b8f58278e19bb089b6da62b02ba329eefd5f6d0e267db23"
PLAN="2621782c7005f1abebe45375c951d2e29030277eb9891d63bad8a3925cd65f67"
POST="f78ec5f2265b5eebeaebabacf98ca5b1dfa520ecce85578b0d052bccc7cf0b17"
OLD="我们没有翅膀 重制版　来自个人汉化者AlbireoSaya 模型&工具:Deepseek v4.1 flash+ZCode"
TITLE="我们没有翅膀 重制版 / 测试中"
PROFILE="Wingless/Candidate-20261212-RC02"
KEY="application/config/name"
CONFIG="project.binary"
def baseline():
    require(digest(PARENT/"postcheck.json")==POST and digest(PARENT/"install-plan.json")==PLAN,
            "H8 approved baseline mismatch")
    post=read(PARENT/"postcheck.json")
    require(post["plan"]==PLAN and post["critical"]==read(PARENT/"install-plan.json")["after"]
            and post["critical"][PCK]==PIN and post["physical"]==str(DEST)
            and post["entry"]==str(ENTRY),"Wrong existing target")
    return post["critical"]

def source():
    src=(G7/"project/project.godot").read_bytes()
    require(sha(src)=="6ef977fde40af6dd2a79ed4241060c40546b8a79e1ce638a4de11819c03f75db" and
            src.count(('config/name="'+OLD+'"').encode())==1 and src.count(OLD.encode())==1,"Unexpected source")
    return src.replace(OLD.encode(),TITLE.encode())

def variant(s):
    b=s.encode()
    return struct.pack("<II",4,len(b))+b+bytes(-len(b)%4)

def parse(b):
    require(b[:4]==b"ECFG","Unsupported exported config")
    pos=8
    out={}
    for i in range(struct.unpack_from("<I",b,4)[0]):
        n=struct.unpack_from("<I",b,pos)[0]
        pos+=4
        key=b[pos:pos+n].decode()
        pos+=n
        n=struct.unpack_from("<I",b,pos)[0]
        require(key not in out and pos+4+n<=len(b),"Malformed project.binary")
        out[key]=(pos,b[pos+4:pos+4+n])
        pos+=4+n
    require(pos==len(b) and len(out)==12,"Trailing settings")
    return out

def updated(b):
    require(sha(b)=="4354a5d599667644c7b0dad9dc9551169ac1fb8d29f74afd576a9ae8b8509ea1","Old settings drift")
    old=parse(b)
    pos,v=old[KEY]
    require(v==variant(OLD) and old["application/config/use_custom_user_dir"][1]==struct.pack("<II",1,1)
            and old["application/config/custom_user_dir_name"][1]==variant(PROFILE),"Incorrect name or profile")
    new=variant(TITLE)
    result=b[:pos]+struct.pack("<I",len(new))+new+b[pos+4+len(v):]
    require({k:x[1] for k,x in parse(result).items()}=={**{k:x[1] for k,x in old.items()},KEY:new},
            "Additional settings changed")
    return result

def slot(path):
    with path.open("rb") as f:
        head=f.read(112)
        require(head[:4]==b"GDPC" and struct.unpack_from("<5IQ",head,4)==(4,4,7,2,2,112),"Invalid PCK")
        index=struct.unpack_from("<Q",head,32)[0]
        f.seek(index)
        directory=f.read()
    pos=4
    records={}
    for _ in range(struct.unpack_from("<I",directory)[0]):
        n=struct.unpack_from("<I",directory,pos)[0]
        pos+=4
        name=directory[pos:pos+n].rstrip(b"\0").decode()
        pos+=n
        offset,size,md5,flags=struct.unpack_from("<QQ16sI",directory,pos)
        require(name not in records,"Duplicate key")
        records[name]=(112+offset,index+pos+8,size,md5)
        pos+=36
    require(len(records)==868 and pos==len(directory),"Unexpected directory")
    return records

def build(src,dst):
    require(digest(src)==PIN and SOURCE.read_bytes()==source(),"Base or overlay drift")
    off,record,size,md5=slot(src)[CONFIG]
    with src.open("rb") as f, dst.open("xb") as out:
        f.seek(off)
        b=f.read(size)
        new=updated(b)
        require(hashlib.md5(b).digest()==md5 and len(new)<size and off+size<record,"Config does not fit")
        f.seek(0)
        shutil.copyfileobj(f,out)
        out.seek(off)
        out.write(new+bytes(size-len(new)))
        out.seek(record)
        out.write(struct.pack("<Q16s",len(new),hashlib.md5(new).digest()))

def check(path):
    require(SOURCE.read_bytes()==source() and {k for k,_ in walk(SOURCE.parent)}=={"project.godot"},"Source drift")
    base=pack.recipe()[4].bundle(PARENT/PCK,PIN)
    stamp=digest(path)
    data=pack.recipe()[4].bundle(path,stamp)
    require(data=={**base,CONFIG:updated(base[CONFIG])},"Unexpected PCK change")
    before,after=slot(PARENT/PCK),slot(path)
    require(all(row[:2]==after[n][:2] and (n==CONFIG or row==after[n]) for n,row in before.items())
            and path.stat().st_size==(PARENT/PCK).stat().st_size,"Layout drift")
    return {"base":PIN,"pck":stamp,"bytes":path.stat().st_size,"items":len(data),"unchanged":len(data)-1,
            "changed":[CONFIG],"added":[],"before":{CONFIG:sha(base[CONFIG])},"after":{CONFIG:sha(data[CONFIG])},
            "source":{"project.godot":digest(SOURCE)},"setting":KEY,"title":TITLE,"profile":PROFILE,
            "old_length":len(base[CONFIG]),"new_length":len(data[CONFIG]),"unchanged_offsets":len(after),
            "config_offset":after[CONFIG][0],"directory_length_offset":after[CONFIG][1],
            "tool":digest(HERE/"title_patch.py")}

if __name__=="__main__":
    require(fixed(PIN)==baseline(),"Wrong installed package")
    build(PARENT/PCK,JOB/PCK)
    report=check(JOB/PCK)
    save(JOB/"delta.json",report)
    print(report)
