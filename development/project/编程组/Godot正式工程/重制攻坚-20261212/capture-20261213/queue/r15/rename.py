"""Default read-only manifest. Apply to the drained batch only, never replace an MP4."""
import argparse
import ctypes as C
from ctypes import wintypes as W
from contextlib import ExitStack
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import sys
from uuid import uuid4

from binding import EQueue, run, base, named, t, bound, require
import reclaim


def open_view():
    q = EQueue.__new__(EQueue)
    q.root = run.PROD
    q.folders = dict(X=run.OUT/("批次-"+t.BATCH),E=run.SPILL/("批次-"+t.BATCH))
    q.state = named.read(q.root/"state.json")
    q.rows = q.state["jobs"]
    require(q.state["batch"]==t.BATCH and q.root.resolve()==q.root,"Not the expected batch")
    return q


def scan(q,cache=None):
    files = []
    present = set()
    names = set()
    for key,row in sorted(q.rows.items()):
        if not row.get("delivery"):
            continue
        actual = bound(q,key,row,cache,full=True)
        for part in row["delivery"]["segments"]:
            movie = actual[part["id"]]
            target = movie.with_name(named.filename(part))
            require(movie not in present and target.name.casefold() not in names,"Duplicate published cut")
            present.add(movie)
            names.add(target.name.casefold())
            files.append(dict(job=key,take=row["take"],segment=part["id"],
                              delivery_sha256=row["delivery_sha256"],sha256=part["sha256"],bytes=part["bytes"],
                              source=str(movie.with_name(part["path"])),target=str(target),current=str(movie)))
    for folder in q.folders.values():
        if not folder.exists():
            continue
        q.verify_folder(folder)
        for child in folder.iterdir():
            if not child.is_dir() or child.name.startswith(".writing-"):
                continue
            require(child.resolve()==child,"Redirected directory")
            for movie in child.glob("*.mp4"):
                require(movie in present,"Untracked MP4: "+str(movie))
    stable = [{k:v for k,v in f.items() if k!="current"} for f in files]
    signature = hashlib.sha256(json.dumps(stable,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    return dict(batch=t.BATCH,manifest_sha256=signature,count=len(files),files=files,
                pending=sum(f["current"]!=f["target"] for f in files))


def rename_one(source,target,sha,size):
    require(source.parent==target.parent and source!=target and not os.path.lexists(target),
            "Destination in use or wrong directory")
    before = named.token(source)
    with ExitStack() as stack:
        handle = reclaim.checked_handle(stack,source,sha,size)
        require(handle is not None and not os.path.lexists(target),"Source missing or target conflict")
        # The same exclusive, hashed handle is renamed. Flags=0 forbids replacement.
        length = len(str(target).encode("utf-16-le"))
        class Rename(C.Structure):
            _fields_ = [("Flags",W.DWORD),("RootDirectory",W.HANDLE),("FileNameLength",W.DWORD),
                        ("FileName",W.WCHAR*(length//2+1))]
        request = Rename(0,None,length,str(target))
        if not reclaim.kernel.SetFileInformationByHandle(handle,3,C.byref(request),C.sizeof(request)):
            raise C.WinError(C.get_last_error())
    require(named.token(target)[:3]==before[:3] and not os.path.lexists(source),"Rename identity changed")


def indexes(q,manifest):
    by_id = {(f["job"],f["segment"]):f["target"] for f in manifest["files"]}
    movies = []
    for key,row in sorted(q.rows.items(),key=lambda pair:pair[1]["priority"]):
        if not row.get("delivery"):
            continue
        state = "快档异常，等待重试" if row.get("seed_blocked") else run.PHASE[row["phase"]]
        for part in row["delivery"]["segments"]:
            movies.append(dict(part,path=by_id[key,part["id"]],state=state,job=key,take=row["take"]))
    playlist = ["#EXTM3U"]
    for part in movies:
        if part["state"]!="审查返工":
            playlist.extend([f'#EXTINF:{round(part["frames"]/60)},{part["title"]}',part["path"]])
    run.save(q.root/"delivery-index.json",movies)
    for folder in q.folders.values():
        if folder.exists():
            q.verify_folder(folder)
            run.save(folder/"成片索引.json",movies)
            temp = folder/(uuid4().hex+".tmp")
            with temp.open("x",encoding="utf8") as f:
                f.write("\n".join(playlist)+"\n")
            temp.replace(folder/"分章播放.m3u8")


def migrate(q,expected):
    require(not any(r.get("running") for r in q.rows.values()),"Active jobs remain")
    require(q.state==named.read(q.root/"state.json"),"Queue state changed")
    plan = scan(q)
    require(plan["manifest_sha256"]==expected and plan["count"]>0,"Manifest drift")
    for f in plan["files"]:
        if f["current"]==f["target"]:
            continue
        row = q.rows[f["job"]]
        with base.closed_encoder(q.take(row)):
            source,target = Path(f["source"]),Path(f["target"])
            require(named.digest(source.parent/"delivery.json")==f["delivery_sha256"],"Receipt drift")
            rename_one(source,target,f["sha256"],f["bytes"])
    complete = scan(q)
    require(not complete["pending"] and complete["manifest_sha256"]==expected
            and q.state==named.read(q.root/"state.json"),"Reverification failed")
    indexes(q,complete)
    return dict(batch=t.BATCH,manifest_sha256=expected,renamed=plan["pending"],count=complete["count"])


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--apply",action="store_true")
    parser.add_argument("--batch")
    parser.add_argument("--manifest-sha256")
    args = parser.parse_args()
    if args.apply:
        require(args.batch==t.BATCH and args.manifest_sha256,"Specify batch and manifest SHA-256")
        file = run.PROD/"controller.lock"
        named.plain(file)
        with file.open("r+b") as lock:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            result = migrate(open_view(),args.manifest_sha256)
    else:
        result = scan(open_view())
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()

