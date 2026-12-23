"""Native five-column comparison for the ambiguous light-skin group.

This diagnostic uses exactly the same subregion and the same threshold from
each source across phases and trials. It is not a mouth locator or an art gate.
"""
import argparse,re,hashlib
import numpy as np
from trial_lineage import BASELINE,SHAS,delta,marks
from frames import evidence,cache_profiles,PHASE,TMP,HERE,sha,load
from highlights import PHASES
from audit import serial,jsonl,persist
from changes import read
from signals import Field,diff,count


def contour(d,x,y,reference=None):
    # Brightest median blue level on either flank, with a floor chosen to keep
    # the naturally reddish aperture itself out of a nearby pale skin candidate.
    result={}
    for tag in PHASES:
        a=d[tag][y:y+15,x-5:x+6,2].astype(float)
        assert a.shape==(15,11)
        side=np.maximum(np.median(a[:,:3],axis=1),np.median(a[:,8:11],axis=1))
        contrast=np.maximum(a[:,3:8]-np.maximum(202,side)[:,None],0)
        if reference is None:reference=float(contrast.max())
        assert reference>0
        half=contrast>=reference*.5
        light=np.maximum(contrast-6,0)
        def equivalent(v):
            return round(float(v.sum()/max(v.max(),1)),3)
        result[tag]=dict(height=count(half.any(axis=1)),width=count(half.any(axis=0)),
            above_six=int(light.sum()),peak=int(contrast.max()),
            eq_height=equivalent(light.sum(axis=1)),eq_width=equivalent(light.sum(axis=0)),
            columns=[count(v)for v in half.T],peak_by_row=list(map(int,contrast.max(axis=1))))
    return result,reference


def run(label,suffix):
    ref_path=TMP/BASELINE/suffix
    new_path=TMP/label/suffix
    before,orig=read(ref_path)
    trial,later=read(new_path)
    assert before["tools"]==trial["tools"] and before["inputs"]["geometry"]==SHAS[BASELINE]
    source=marks(ref_path,sha(ref_path/"manifest.json"))
    group={k for k,v in source.items()if v["status"]=="pale"}
    assert group and group<=set(later)
    left,old=evidence(BASELINE)
    right,new=evidence(label)
    assert left==before["inputs"] and right==trial["inputs"]
    cards={r["id"]:(r,p,d)for r,p,d in new if r["id"]in group}
    profiles=cache_profiles(right["geometry"])
    base=cache_profiles(SHAS["teeth04"])
    updates=delta(base,profiles)
    assert all(v==["carry"]for v in updates.values()) and set(updates)<=group
    consumers={k for k,p in profiles.items()if p.get("donor") in updates}
    assert consumers<=set(later)
    for k in consumers:
        assert later[k]["rgb_sha"]==orig[k]["rgb_sha"]
    checked=[]
    for row,p,d in old:
        k=row["id"]
        if k not in group:continue
        current,q,u=cards[k]
        assert current["roi"]==row["roi"] and row["actual_center"]==current["actual_center"]
        assert {t:row["states"][t]["rgb_sha"]for t in PHASE}==orig[k]["rgb_sha"]
        assert {t:current["states"][t]["rgb_sha"]for t in PHASE}==later[k]["rgb_sha"]
        changed=[t for t in PHASE if orig[k]["rgb_sha"][t]!=later[k]["rgb_sha"][t]]
        edge=[]
        if k in updates:
            assert changed==["rest","weak","half"]
            field=Field(row,p,"end")
            for t in changed:
                altered=diff(d[t],u[t])>0
                # Keep every strict centre-boundary mismatch. The original whole-library
                # audit has an independent one-screen-sample texture-filtering guard.
                assert not np.any(altered&field.outside)
                for yy,xx in np.argwhere(altered&~field.live):
                    edge.append(dict(tag=t,xy=[int(xx),int(yy)],before=d[t][yy,xx].tolist(),after=u[t][yy,xx].tolist()))
        else:
            assert not changed
        x=source[k]["signals"][0]["x"]
        y=round(row["actual_center"][1]-row["roi"][1])
        a,reference=contour(d,x,y)
        b,_=contour(u,x,y,reference)
        assert a["end"]==b["end"]
        checked.append(dict(id=k,x=x,y=y,roi=row["roi"],changed=changed,kind=p["kind"],
                            reference=reference,before=a,after=b,carry=q.get("carry"),edge=edge))
    assert len(checked)==len(group)
    rows=jsonl(checked)
    stats=dict(label=label,source=BASELINE,ids=len(checked),tested=sorted(updates),
        strict_edges={z["id"]:z["edge"]for z in checked if z["edge"]},
        consumers=sorted(consumers),profiles=[SHAS["teeth04"],right["geometry"]],
        inputs=[sha(f/"manifest.json")for f in (ref_path,new_path)],ranking=sha(ref_path/"highlights/summary.json"),
        detail=hashlib.sha256(rows).hexdigest(),
        tools={k:sha(HERE/k) for k in ("pale_trial.py","trial_lineage.py","frames.py","highlights.py","changes.py","audit.py","signals.py")})
    return rows,stats


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("--run",default="r01")
    cli.add_argument("--check",action="store_true")
    cli.add_argument("--strict",action="store_true",help="Reject a difference at any centre outside the unpadded projection")
    a=cli.parse_args()
    assert re.fullmatch("[a-z_0-9]+",a.label) and re.fullmatch("[A-Za-z0-9_-]+",a.run)
    rows,summary=run(a.label,a.run)
    persist(TMP/a.label/a.run/"flanks",{"detail.jsonl":rows,"summary.json":serial(summary)},a.check)
    print(hashlib.sha256(serial(summary)).hexdigest(),summary["ids"],len(summary["tested"]),summary["strict_edges"])
    if a.strict and summary["strict_edges"]:raise SystemExit("Recorded strict pixel-centre mismatch")
