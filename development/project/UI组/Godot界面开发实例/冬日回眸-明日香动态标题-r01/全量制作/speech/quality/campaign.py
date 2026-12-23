"""Join the signed calibration trials and check every consumer against its actual preceding render."""
import argparse,hashlib,re
from collections import Counter
import numpy as np
from trial_lineage import BASELINE,LOCAL,SHAS,delta,marks
from frames import PHASE,HERE,TMP,load,sha,cache_profiles,evidence
from audit import serial,jsonl,persist
from changes import read
from pale_trial import contour
from signals import Field,diff

TRIALS=LOCAL+"+teeth05+teeth06"
V6="6ae823a76f4e8e06279232f1e2c3d8f1bdfbecbe78d7bc684d621c6a52288eae"
V7="8b4c52392c06159e787c05443cee7e1b0fdb2f7d1fc6e18ebcc9f881036bdbdd"


def link(run):
    labels=(BASELINE,LOCAL,"teeth05","teeth06",TRIALS)
    dirs={label:TMP/label/run for label in labels}
    manifests={k:sha(v/"manifest.json")for k,v in dirs.items()}
    versions={k:read(v)for k,v in dirs.items()}
    expected=[SHAS[BASELINE],SHAS["teeth04"],V6,V7,V7]
    for label,version in zip(labels,expected,strict=True):
        doc,entries=versions[label]
        assert doc["inputs"]["geometry"]==version and doc["tools"]==versions[BASELINE][0]["tools"]
        assert not any(z["critical"]for z in entries.values())
    before=versions[BASELINE][1]
    reference=versions[LOCAL][1]
    output=versions[TRIALS][1]
    assert len(output)==1667 and set(output)==set(before)==set(reference)
    interim=load(dirs[LOCAL]/"trial/summary.json")
    prior=load(dirs["teeth05"]/"flanks/summary.json")
    assert interim["manifests"][LOCAL]==manifests[LOCAL] and interim["strong_after"]==[]
    assert prior["inputs"]==[manifests[BASELINE],manifests["teeth05"]]
    assert sha(dirs["teeth05"]/"flanks/detail.jsonl")==prior["detail"]
    assert sha(dirs[LOCAL]/"trial/detail.jsonl")==interim["detail"]
    controls=dirs[TRIALS]/("vs_"+BASELINE)/"control_summary.json"
    summary=load(controls)
    assert summary["inputs"]==[manifests[BASELINE],manifests[TRIALS]] and not summary["issue_ids"]
    first=cache_profiles(SHAS[BASELINE])
    old=cache_profiles(V6)
    final=cache_profiles(V7)
    all_edits=delta(first,final)
    assert Counter(tuple(keys)for keys in all_edits.values())==Counter({("lower",):23,("carry",):27})
    assert {k for k in output if before[k]["rgb_sha"]!=output[k]["rgb_sha"]}==set(all_edits)
    latest=delta(old,final)
    assert len(latest)==3 and all(v==["carry"]for v in latest.values())
    consumer={k for k,p in final.items()if p.get("donor")in latest}
    fixed=set(versions["teeth06"][1])-set(latest)-consumer
    assert len(consumer)==28 and len(fixed)==1 and set(versions["teeth06"][1])==set(latest)|consumer|fixed
    assert len(set(prior["tested"])|set(latest))==7
    marks0=marks(dirs[BASELINE],manifests[BASELINE])
    assert set(prior["tested"])|set(latest)|fixed=={k for k,item in marks0.items() if item["status"]=="pale"}
    source,items=evidence("teeth05")
    target,stamps=evidence("teeth06")
    assert source==versions["teeth05"][0]["inputs"] and target==versions["teeth06"][0]["inputs"]
    control={r["id"]:(r,p,d)for r,p,d in items}
    rows=[]
    for current,q,u in stamps:
        k=current["id"]
        oldrow=reference[k]
        assert current["roi"]==oldrow["roi"] and current["center"]==oldrow["center"]
        assert output[k]["rgb_sha"]=={t:current["states"][t]["rgb_sha"]for t in PHASE}
        assert q==final[k]
        changed=[t for t in PHASE if output[k]["rgb_sha"][t]!=oldrow["rgb_sha"][t]]
        record=dict(id=k,changed=changed,comparison=oldrow["batch"],consumer=k in consumer,donor=q.get("donor"))
        if k not in latest:
            assert not changed and oldrow["profile_sha"]==output[k]["profile_sha"]
            rows.append(record)
            continue
        row,p,d=control[k]
        assert p==old[k] and changed==["rest","weak","half"]
        assert oldrow["rgb_sha"]=={t:row["states"][t]["rgb_sha"]for t in PHASE}
        assert row["actual_center"]==current["actual_center"] and current["roi"]==row["roi"]
        x=marks0[k]["signals"][0]["x"]
        y=round(row["actual_center"][1]-row["roi"][1])
        a,ref=contour(d,x,y)
        b,_=contour(u,x,y,ref)
        assert a["end"]==b["end"] and a["peak"]==b["peak"]
        field=Field(row,p,"end")
        edge=[]
        for phase in changed:
            change=diff(d[phase],u[phase])>0
            assert not np.any(change&field.outside)
            for yy,xx in np.argwhere(change&~field.live):
                edge.append(dict(tag=phase,xy=[int(xx),int(yy)],before=d[phase][yy,xx].tolist(),after=u[phase][yy,xx].tolist()))
        record.update(before=a,after=b,x=x,y=y,reference=ref,edge=edge,carry=q["carry"])
        rows.append(record)
    detail=jsonl(rows)
    meta=dict(source=LOCAL,reference=TRIALS,overlay=V7,manifests=manifests,
        previous=[sha(dirs[LOCAL]/"trial/summary.json"),sha(dirs["teeth05"]/"flanks/summary.json")],
        controls=sha(controls),latest=sorted(latest),consumers=len(consumer),unchanged=sorted(fixed),
        exceptions={z["id"]:z["edge"]for z in rows if z.get("edge")},
        comparisons=Counter(x["comparison"]for x in rows if not x["changed"]),
        total=len(output),effect=Counter(v[0]for v in all_edits.values()),
        same_all=len(output)-len(all_edits),detail=hashlib.sha256(detail).hexdigest(),
        tools={k:sha(HERE/k)for k in ("campaign.py","trial_lineage.py","pale_trial.py","signals.py",
                                      "changes.py","controls.py","frames.py","audit.py","highlights.py")})
    return meta,detail


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--run",default="r01")
    cli.add_argument("--check",action="store_true")
    a=cli.parse_args()
    assert re.fullmatch("[A-Za-z0-9_-]+",a.run)
    meta,rows=link(a.run)
    persist(TMP/TRIALS/a.run/"trial",{"detail.jsonl":rows,"summary.json":serial(meta)},a.check)
    print(hashlib.sha256(serial(meta)).hexdigest(),meta["effect"],meta["comparisons"],meta["exceptions"])
