"""Stage an independent asset tree, with hash receipts and a resumable copy."""
from pathlib import Path
import argparse, os, shutil, stat, time
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
from common import PIN, LIVE, STAGE, PATCH, digest, pack, require, save, json

TARGET=Path("E:/Wingless-20261212")
PLAN=STAGE/"copy-plan.json"
COPIED=STAGE/"physical-base.json"
DONOR=PATCH.parent/"win64-title-wording-r02/exported.json"
RECEIPT="9e68b9a93af2ce3cbce36bf5e251948eab3494e40beb0aa300dda1dd8cee6705"
BASE_DIRS=("formal_data","np-media","prelude-source","licenses")

def plain(p,directory=False,unique=False):
    s=os.lstat(p)
    require(not s.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, f"Reparse point {p}")
    require(stat.S_ISDIR(s.st_mode) if directory else stat.S_ISREG(s.st_mode), f"Unexpected type {p}")
    if unique:
        require(s.st_nlink==1, f"Hard-linked output {p}")
    return s

def walk(root,unique=False):
    plain(root,True)
    def branch(path,prefix):
        with os.scandir(path) as scan:
            for item in scan:
                s=item.stat(follow_symlinks=False)
                require(not (s.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT), f"Unexpected link {item.path}")
                if item.is_dir(follow_symlinks=False):
                    yield from branch(item.path,prefix+item.name+"/")
                else:
                    require(stat.S_ISREG(s.st_mode),item.path)
                    yield prefix+item.name,plain(item.path,unique=True) if unique else s
    yield from branch(root,"")

def receipt():
    rec=pack.pinned_json(DONOR,RECEIPT)
    require(rec["pck_sha256"]==PIN==digest(LIVE/"Wingless.pck"),"PCK mismatch")
    for n,h in {**rec["windows_binaries"],**rec["formal_data_differences"]}.items():
        require(digest(LIVE/n)==h,f"Runtime mismatch {n}")
    return rec

def preflight():
    sizes={n:s.st_size for n,s in walk(LIVE) if n.split("/")[0] in BASE_DIRS}
    require(len(sizes)==47517 and sum(sizes.values())==11014371078, "New donor inventory")
    plan={"live":str(LIVE),"target":str(TARGET),"pck":PIN,"files":sizes}
    if PLAN.is_file():
        require(json.loads(PLAN.read_bytes())==plan,"Changed plan")
    else:
        require(not TARGET.exists(),"Candidate path already occupied")
        save(PLAN,plan)
    print("unique sidecars",len(sizes),"bytes",sum(sizes.values()),"remaining E",shutil.disk_usage(TARGET.anchor).free,flush=True)
    return sizes

def stream_copy(src,dst):
    sig=sha256()
    dst.parent.mkdir(exist_ok=True,parents=True)
    with src.open("rb") as fi, dst.open("xb") as fo:
        while block:=fi.read(1024*1024):
            fo.write(block)
            sig.update(block)
    return sig.hexdigest()

def copy(plan):
    if COPIED.exists():
        raise RuntimeError(f"Already staged: {COPIED}")
    if TARGET.exists():
        exist={n:s.st_size for n,s in walk(TARGET,True)}
        require(exist.keys()<=plan.keys(),"Unexpected files in pending candidate")
    else:
        TARGET.mkdir()
        exist={}
    amount=sum(plan.values())-sum(exist.values())
    require(shutil.disk_usage(TARGET).free>amount+(1<<30),"Insufficient destination space")
    def one(n):
        src=LIVE/n
        dst=TARGET/n
        if n in exist:
            wanted=digest(src)
        else:
            wanted=stream_copy(src,dst)
        require(plain(dst,unique=True).st_size==plan[n] and digest(dst)==wanted,f"Physical copy verify failed {n}")
        return n,wanted
    start=time.monotonic()
    with ThreadPoolExecutor(max_workers=3) as pool:
        result=dict(pool.map(one,sorted(plan),buffersize=18))
    require({n:s.st_size for n,s in walk(TARGET)}==plan,"Copied tree differs")
    save(COPIED,{"plan":digest(PLAN),"sha256":result,"bytes":sum(plan.values()),"elapsed":time.monotonic()-start})
    print("readback",len(result),digest(COPIED),round(time.monotonic()-start,2))

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--copy",action="store_true")
    args=ap.parse_args()
    receipt()
    plan=preflight()
    if args.copy:
        copy(plan)
