"""Read only. Count single-link X capture files, excluding separately budgeted encoder work."""
from pathlib import Path
import json
import os
import stat
from collections import ChainMap
import headroom as h
from rename import open_view


def footprint(root):
    count=size=rounded=0
    for base,dirs,files in os.walk(root):
        path=Path(base)
        if path==root:
            dirs[:]=[d for d in dirs if d!="segments" and not d.startswith("encode-")]
        dirs[:]=[d for d in dirs if not (path/d).lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT]
        for file in files:
            if path==root and file in ("encode.json","encode.lock","production.json"):
                continue
            info=(path/file).lstat()
            if info.st_nlink!=1 or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                continue
            count+=1
            size+=info.st_size
            rounded+=(info.st_size+4095)//4096*4096
    return dict(bytes=size,files=count,rounded_4KiB=rounded)


if __name__=="__main__":
    q=open_view()
    rows=ChainMap(q.state["jobs"],q.state["r16_repairs"])
    assert q.state["batch"]==h.b.t.BATCH
    out={}
    for k,r in rows.items():
        if r.get("recorded") and r.get("capture_volume")=="E" and r.get("owner")==h.b.t.BATCH:
            take=q.take(r)
            assert take.resolve()==take and take.parent==q.root/"takes"
            out[k]=footprint(take)
    print(json.dumps(dict(count=len(out),peak=max(out,key=lambda k:out[k]["rounded_4KiB"]),rows=out),indent=2))
