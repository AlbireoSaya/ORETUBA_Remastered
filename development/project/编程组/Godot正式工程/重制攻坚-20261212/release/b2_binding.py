"""Bind each changed installed source and changed sidecar to its reviewed B2 owner."""
from b2_build import W,B2,HERE,OUTPUT,job_for,changes,OWNERS,read,save,require,digest
from common import ROOT
from pathlib import Path
import argparse

def bind(job,system,reader,flow,finale,script,typo,audio):
    files={
        "reader":W/"core"/reader, "system":W/"system"/system,
        "flow":B2/"flow"/flow, "finale":W/"finale"/finale,
        "audio":W/"audio"/audio, "type":B2/"type"/typo,
        "script":B2/"script"/script}
    manifest=read(job/"inputs.json")
    reports={k:{"path":str(p.relative_to(ROOT)),"sha256":digest(p),"project":[],"sidecars":[]} for k,p in files.items()}
    table={}
    def declare(owner,p,h):
        require(p not in table,"Two owners "+str(p))
        table[p]=(owner,h)
    for key,h in read(files["reader"])["changes"].items():
        declare("reader",W/key,h)
    for owner in ("flow","system"):
        for key,h in read(files[owner])["project"].items():
            declare(owner,W/owner/"project"/key,h)
    for key,h in read(files["finale"])["files"].items():
        if key.startswith(("project/","sidecars/")):
            declare("finale",W/"finale"/key,h)
    for owner,field in [("audio","delivery"),("type","sha256")]:
        for key,h in read(files[owner])[field].items():
            if (ROOT/key).is_relative_to(W) and "project" in Path(key).parts:
                declare(owner,ROOT/key,h)
    for line in files["script"].read_text("utf-8-sig").splitlines():
        if not line.strip():
            continue
        h,key=line.split(None,1)
        src=ROOT/key
        if (src.is_relative_to(W) and "project" in Path(key).parts) or src.is_relative_to(B2/"script/sidecars"):
            declare("script",src,h)
    diff=read(job/"delta.json")["producer_delta"]
    for group,items in zip(("project","sidecars"),changes(OWNERS)):
        for n,p in items.items():
            require(n not in diff[group] or p in table,"Unacknowledged change "+n)
            if p not in table:continue
            owner,h=table.pop(p)
            require(manifest[group].get(n)==h==digest(p),f"Mismatch {owner} {n}")
            reports[owner][group].append(n)
    require(not table,f"Declared but not assembled: {list(table)[:4]}")
    require(all(r["project"] for r in reports.values()),"Missing package")
    require(len(reports["script"]["sidecars"])==740,"Unconfirmed manuscript entries")
    print("Manifest columns",[(k,len(r["project"]),len(r["sidecars"])) for k,r in reports.items()])
    return reports

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("revision")
    ap.add_argument("--system",default="manifest-b2-r02.json")
    ap.add_argument("--reader",default="manifest-B2-r01a.json")
    ap.add_argument("--flow",default="flow-b2-r02.json")
    ap.add_argument("--finale",default="manifest-b2-r03.json")
    ap.add_argument("--script",default="交付清单-B2-r03b.sha256")
    ap.add_argument("--typo",default="r02/type-b2-r02.json")
    ap.add_argument("--audio",default="manifest-r01.json")
    params=vars(ap.parse_args())
    job=job_for(params.pop("revision"))
    save(job/"owner-receipts.json",bind(job,**params))

