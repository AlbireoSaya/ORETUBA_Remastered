"""Compare the packed full sweep to the exact signed profile trials, retaining all control differences."""
import argparse,hashlib,re
from collections import Counter
from audit import persist,serial,jsonl
from frames import HERE,TMP,RELEASE,PHASE,VOICE_SHA,load,sha,evidence
from regions import overlay,compare,summarize
from campaign import TRIALS,V7
from changes import read


def signed_pack(label,bundle):
    build=RELEASE/bundle
    staged=load(build/"staged.json")
    inventory=load(build/"inventory.json")
    d=RELEASE/label
    receipt=load(d/"pack-read.json")
    actual=load(d/"actual.json")
    result=load(d/"result.json")
    probe=load(d/"probe.json")
    assert staged["tag"]==bundle and len(inventory)==staged["entries"]
    assert receipt["receipt"]==sha(build/"staged.json") and receipt["sha256"]==staged["pack"]
    assert receipt["assets"]==staged["assets"]==actual["assets"]
    assert "--main-pack" in actual["cmd"] and not actual["overlay"].get("trial")
    assert probe.get("packed") or probe["details"].get("binary") or probe["details"].get("pack",{}).get("project_binary")
    t=result["terminal"]
    assert result["source_unchanged"] and not result["errors"] and not probe["errors"]
    assert t["desktop_mode"]=="private" and t["desktop_closed"]and t["cleanup_ok"] and t["returncode"]==0
    assert not t["timed_out"]and not t["errors"] and not t["observer_errors"]
    src=staged["source"]
    assert result["after"]==src and actual["overlay"]["overlay"].items()<=src.items()
    assert actual["baseline"]==sha(RELEASE/"baseline.json")
    assert src["motion/faces/speech.json"]==V7 and src["motion/voices/index.json"]==VOICE_SHA
    for path in ("motion/faces/speech.json","motion/voices/index.json","motion/portraits/index.json"):
        assert inventory[path]["sha256"]==src[path]
    for path in ("motion/faces/speech.gd","motion/faces/face.gd","motion/gateway/gallery.gd","motion/actors/slot.gd"):
        assert inventory[path+"c"]["sha256"]==staged["scripts"][path]
    return dict(tag=label,bundle=bundle,pack=staged["pack"],staged=sha(build/"staged.json"),
                inventory=sha(build/"inventory.json"),receipt=sha(d/"pack-read.json"),
                actual=sha(d/"actual.json"),probe=sha(d/"probe.json"),result=sha(d/"result.json"))


def live_rows(base_doc,source,new_doc,target,label):
    # Preserve ID order but apply the exact same overwrite semantics as frames.combined.
    labels=TRIALS.split("+")
    bound=[]
    stored={}
    for i,name in enumerate(labels):
        snap,seq=evidence(name)
        bound.append(snap)
        if i==0:master=seq
        else:
            for data in seq:stored[data[0]["id"]]=data
    assert base_doc["inputs"]["parts"]==bound and bound[-1]["geometry"]==V7
    cert,latest=evidence(label)
    assert new_doc["inputs"]==cert and cert["geometry"]==V7 and base_doc["tools"]==new_doc["tools"]
    seen=set()
    for left,right in zip(master,latest,strict=True):
        key=left[0]["id"]
        assert key==right[0]["id"]and key not in seen
        seen.add(key)
        left=stored.pop(key,left)
        for sample,tbl in ((left,source),(right,target)):
            row,p,data=sample
            old=tbl[key]
            assert old["batch"]==row["capture"] and old["roi"]==row["roi"] and old["center"]==row["center"]
            assert old["rgb_sha"]=={t:row["states"][t]["rgb_sha"]for t in PHASE}
            assert old["profile_sha"]==(hashlib.sha256(serial(p)).hexdigest()if p else None)
        assert left[1]==right[1]
        yield compare(left[0],right[0],right[1],left[2],right[2])
    assert not stored and len(seen)==1667 and seen==set(source)==set(target)


def region_report(label,bundle,version):
    source=TMP/TRIALS/version
    target=TMP/label/version
    receipt=signed_pack(label,bundle)
    previous,old=read(source)
    current,new=read(target)
    assert all(receipt[k]==current["inputs"][k]for k in ("probe","actual","result"))
    prior,origin=overlay("teeth06")
    dest,runtime=overlay(label)
    assert prior==dest
    for k in ("motion/faces/speech.gd","motion/faces/speech.gdshaderinc","motion/faces/speech.json",
              "motion/gateway/gallery.gd","motion/actors/stage.gd"):
        assert origin[k]==runtime[k]
    changed={k:[origin.get(k),runtime.get(k)]for k in sorted(origin.keys()|runtime.keys())if origin.get(k)!=runtime.get(k)}
    rows=list(live_rows(previous,old,current,new,label))
    data=summarize(rows)
    side=target/("vs_"+TRIALS)
    controls=load(side/"control_summary.json")
    assert controls["inputs"]==[sha(f/"manifest.json")for f in (source,target)]
    exact={z["id"]for z in rows if z["stable"] and any(z["states"][t]["changed"]for t in ("art","end","mute"))}
    assert exact==set(controls["issue_ids"])-set(data["framing"])
    assert len(rows)==data["same_view"]+len(data["framing"])
    table=jsonl(rows)
    meta=dict(receipt=receipt,inputs=controls["inputs"],controls=sha(side/"control_summary.json"),
        changes=sha(side/"summary.json"),split=Counter(z["source"]for z in rows),
        old=TRIALS,new=label,runtime_delta=changed,results=data,detail=hashlib.sha256(table).hexdigest(),
        tools={f:sha(HERE/f)for f in ("packed_regions.py","regions.py","campaign.py","audit.py",
                                      "signals.py","changes.py","frames.py","controls.py")})
    return meta,table


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("batch")
    cli.add_argument("bundle")
    cli.add_argument("--run",default="r01")
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--strict",action="store_true")
    a=cli.parse_args()
    assert all(re.fullmatch("[a-z0-9_-]+",v)for v in (a.batch,a.bundle,a.run))
    meta,table=region_report(a.batch,a.bundle,a.run)
    persist(TMP/a.batch/a.run/("vs_"+TRIALS),{"regions.jsonl":table,"region_summary.json":serial(meta)},a.check)
    summary=meta["results"]
    print(hashlib.sha256(serial(meta)).hexdigest(),{k:v for k,v in summary.items()if k!="phases"})
    print("peak",summary["phases"]["peak"])
    if a.strict and (summary["framing"]or summary["review"]):
        raise SystemExit("New framing, control or motion differences logged")
