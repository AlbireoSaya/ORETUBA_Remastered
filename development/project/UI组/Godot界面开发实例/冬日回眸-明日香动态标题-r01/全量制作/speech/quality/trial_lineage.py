"""Bind the two accepted local trials to the original capture without re-rendering art."""
import argparse,hashlib,json,re
from collections import Counter
import numpy as np
from audit import serial,jsonl,persist
from changes import read
from frames import evidence,PHASE,sha,load,TMP,HERE,RELEASE,cache_profiles
from signals import Field,warm_pixels,diff,count

BASELINE="set07"
LOCAL="set07+teeth02+teeth04"
SHAS={
    BASELINE:"3b65005257f644c800a20e35b9073d14599592960b37f765078fefc3b0b94535",
    "teeth02":"319a763fff7efff4d05cbeb9953e274ea0f872c1e87cd22050a77b04e0a8f857",
    "teeth03":"458d82d522f9125b907d04ce36a699f9907a523b76e9a23cf00c4cfa6812c6a8",
    "teeth04":"31a7a08f96af7a4be06283b7e847b1c2f93451a2d89eedc48a34b5327eb487a0"
}


def delta(profile,new):
    assert profile.keys()==new.keys()
    return {k:sorted(t for t in set(p)|set(new[k]) if p.get(t)!=new[k].get(t))
            for k,p in profile.items() if p!=new[k]}


def marks(folder,manifest):
    source=folder/"highlights"
    meta=load(source/"summary.json")
    assert meta["manifest"]==manifest and meta["rows"]==sha(source/"measure.jsonl")
    assert all(sha(HERE/k)==v for k,v in meta["tools"].items())
    entries=[json.loads(v) for v in (source/"measure.jsonl").read_bytes().splitlines()]
    out={z["id"]:z for z in entries}
    assert len(out)==len(entries)==meta["count"]
    return out


def compare(run):
    labels=list(SHAS)+[LOCAL]
    folder={n:TMP/n/run for n in labels}
    manifests={n:sha(d/"manifest.json") for n,d in folder.items()}
    docs,books={},{}
    for n,d in folder.items():
        docs[n],books[n]=read(d)
        assert docs[n]["inputs"]["geometry"]==SHAS["teeth04" if n==LOCAL else n]
        assert docs[n]["tools"]==docs[BASELINE]["tools"]
    assert docs[LOCAL]["inputs"]["parts"]==[docs[k]["inputs"] for k in LOCAL.split("+")]
    controls={n:folder[n]/("vs_"+BASELINE)/"control_summary.json" for n in labels if n!=BASELINE}
    for n,path in controls.items():
        t=load(path)
        assert not t["issue_ids"] and t["inputs"]==[manifests[BASELINE],manifests[n]]
    profiles=[cache_profiles(k)for k in SHAS.values()]
    original,teeth,pilot,latest=profiles
    lower=delta(original,teeth)
    first=delta(teeth,pilot)
    carry=delta(teeth,latest)
    assert len(lower)==23 and set(lower)==set(books["teeth02"]) and all(v==["lower"]for v in lower.values())
    assert len(first)==12 and set(first)==set(books["teeth03"]) and all(v==["carry"]for v in first.values())
    assert len(carry)==20 and all(v==["carry"]for v in carry.values())
    assert not set(carry)&set(lower) and set(first)<set(carry)
    assert all(pilot[k]==latest[k] and books["teeth03"][k]["rgb_sha"]==books["teeth04"][k]["rgb_sha"]for k in first)
    assert not any(p.get("donor") in lower for p in latest.values())
    consumers={k for k,p in latest.items()if p.get("donor") in carry}
    fixed=set(books["teeth04"])-set(carry)-consumers
    assert len(consumers)==16 and len(fixed)==4 and set(books["teeth04"])==set(carry)|consumers|fixed
    prev,dst=books[BASELINE],books[LOCAL]
    assert len(prev)==len(dst)==1667 and prev.keys()==dst.keys()
    assert {k for k in prev if prev[k]["rgb_sha"]!=dst[k]["rgb_sha"]}==set(carry)|set(lower)
    assert all(not z["critical"]for z in dst.values())
    hsh={n:sha(folder[n]/"highlights/summary.json")for n in (BASELINE,"teeth03","teeth04")}
    ha,hb=marks(folder[BASELINE],manifests[BASELINE]),marks(folder["teeth04"],manifests["teeth04"])
    assert set(ha)==set(prev) and set(hb)==set(books["teeth04"])
    rec,seq=evidence("teeth04")
    assert rec==docs["teeth04"]["inputs"]
    follow={r["id"]:(r,p,d)for r,p,d in seq}
    rec,seq=evidence(BASELINE)
    assert rec==docs[BASELINE]["inputs"]
    report=[]
    for r,p,d in seq:
        k=r["id"]
        if k not in follow and k not in lower:continue
        start,end=prev[k],dst[k]
        assert all(start["rgb_sha"][t]==r["states"][t]["rgb_sha"]for t in PHASE)
        slot="lower" if k in lower else "carry" if k in carry else "consumer" if k in consumers else "comparison"
        changed=[t for t in PHASE if start["rgb_sha"][t]!=end["rgb_sha"][t]]
        row=dict(id=k,slot=slot,changed=changed,source=end["batch"],profile=end["profile_sha"])
        if k in lower:
            row.update(roi_changed=start["roi"]!=end["roi"],
                       half_dip=[start["dip_half"],end["dip_half"]],peak_dip=[start["dip_peak"],end["dip_peak"]],
                       growth=[start["growth"],end["growth"]])
        elif k in carry:
            s,q,u=follow[k]
            assert row["source"]=="teeth04" and s["roi"]==r["roi"] and s["center"]==r["center"]
            assert all(end["rgb_sha"][t]==s["states"][t]["rgb_sha"]for t in PHASE)
            assert changed==["rest","weak","half"] and p==original[k] and q==latest[k]
            span=Field(r,p,"rest")
            changes={}
            for t in changed:
                raw=diff(d[t],u[t]); mask=raw>0
                before=warm_pixels(*d[t].transpose(2,0,1))
                after=warm_pixels(*u[t].transpose(2,0,1))
                assert not np.any(mask&~span.live)
                changes[t]=dict(changed=count(mask),strong=count(raw>10),warm_class_changes=count(before^after),
                                range=[round(float(v),3)for v in (span.axis[mask].min(),span.axis[mask].max())])
            c0,c1=ha[k]["center"],hb[k]["center"]
            assert c0["x"]==c1["x"] and c0["y"]==c1["y"]
            assert max(abs(z-c1["b230"][0]) for z in c1["b230"])<=1
            row.update(carry=q["carry"],center=[c0,c1],rank=[ha[k]["status"],hb[k]["status"]],changes=changes)
        else:
            assert not changed and start["roi"]==end["roi"]
        report.append(row)
    strong={k for k,z in ha.items()if z["status"]=="highlight"}
    assert len(report)==len(lower)+len(carry)+len(consumers)+len(fixed)
    packed=jsonl(report)
    meta=dict(reference=LOCAL,manifests=manifests,ink=hsh,profiles=SHAS,
        controls={n:sha(p)for n,p in controls.items()},roles=Counter(z["slot"]for z in report),
        strong_before=sorted(strong),strong_after=sorted((strong-set(hb))|{k for k,z in hb.items()if z["status"]=="highlight"}),
        initial_trial_held=len(first),same_all=len(prev)-len(carry)-len(lower),
        detail=hashlib.sha256(packed).hexdigest(),
        tools={k:sha(HERE/k)for k in ("trial_lineage.py","frames.py","signals.py","audit.py","changes.py","highlights.py","controls.py")})
    return meta,packed


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run",default="r01")
    cli.add_argument("--check",action="store_true")
    args=cli.parse_args()
    assert re.fullmatch("[A-Za-z0-9_-]+",args.run)
    info,data=compare(args.run)
    persist(TMP/LOCAL/args.run/"trial",{"detail.jsonl":data,"summary.json":serial(info)},args.check)
    print(info["roles"],info["same_all"],len(info["strong_before"]),info["strong_after"])
    print(hashlib.sha256(serial(info)).hexdigest())
