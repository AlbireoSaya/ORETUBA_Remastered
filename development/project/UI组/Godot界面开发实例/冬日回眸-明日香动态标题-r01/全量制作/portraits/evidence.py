"""Export numeric ledgers and recheck the anomalous crop anchors. No rendered output."""
import io
import csv
import argparse
from collections import Counter
from extra_basis import *


def origin_source(k,r):
    if k in ALL_EXTRA:
        if ALL_EXTRA[k]["source"]=="Prelude":return "prelude_refit"
        return {"native":"source_origin","v":"otv_refit"}.get(r["mode"],"np_refit")
    if r["mode"]!="native":return "otv_refit" if r["mode"]=="v" else "np_refit"
    item=META[k]
    if any(t["source"]==item["source"] and t.get("anchor") and
           [2*i for i in t["size"]]==item["size"] for t in item["members"]):
        return "source_origin"
    hits={t["anchor"][0] for v,s in META.items() if family(v)==family(k) and s["size"]==item["size"]
          for t in s["members"] if t.get("anchor") and t["source"]==s["source"]}
    return "shared_crop" if len(hits)==1 else "manual_origin"


def eye_use(f):
    eyes=f["eyes"]
    if not eyes:return "covered"
    if f.get("eye_guard"):return f["eye_guard"]
    n=sum(e["blink"] for e in eyes)
    if n:return "both" if n==2 else "single_visible"
    states={e["condition"] for e in eyes}
    if "closed" in states and "open" in states:return "wink"
    if len(states)==1 and "open" not in states:return next(iter(states))
    if f.get("occlusion") in ("paint","glasses"):return "hold_"+f["occlusion"]
    return "hold_unconfirmed"


def tabular(data):
    f=io.StringIO()
    w=csv.DictWriter(f,list(data[0]),delimiter="\t",lineterminator="\n")
    w.writeheader()
    w.writerows(data)
    return f.getvalue()


def crop_control(k,r,c,reg):
    # A Prelude source cropped away the leftmost 50 or 52.5 ruler pixels.
    # Rerun matching over the extended region without allowing edge wrap-around.
    _,tag,left,right,mouth,_=head_info(r)
    ref=c["reference"]
    assert k in META and ref in META and tag=="cit" and frame(r)!=92
    target=patch(k,r)
    base=patch(ref,reg[ref])
    mask=np.zeros_like(target,dtype=bool)
    mask[22:192,48:221]=True
    for a,b,x,y in feature_squares((left,right,mouth)):
        mask[b+35:y+49,a-5:x+5]=False
    mask &= (np.abs(np.roll(base,2,0)-base)+np.abs(np.roll(base,2,1)-base))>50
    yy,xx=np.nonzero(mask)
    assert len(yy)>100
    def score(dx,dy):
        return float(np.minimum(55,np.abs(base[yy,xx]-target[yy+dy,xx+dx])).mean())
    best,i,j=min((score(i,j),i,j) for i in range(-46,-32) for j in range(-3,4))
    dx=-42 if frame(r)==96 else -40
    e=score(dx,0)
    assert i==dx and abs(j)<=1 and e<23
    return dict(id=META[k]["id"],reference=ref,samples=len(yy),initial=c["edge_score"],
                applied=tiny([dx,0]),applied_score=round(e,4),best=tiny([i,j]),best_score=round(best,4))


def report(save=False):
    rows=json.loads((OUT/"index.json").read_bytes())["portraits"]
    reg=json.loads((TEMP/"reg.json").read_bytes())
    faces=json.loads((TEMP/"faces.json").read_bytes())
    other=json.loads((TEMP/"extra-measured.json").read_bytes())
    selected={r["id"]:r for r in read_rows(HERE/"selection.jsonl")}
    refs=json.loads((TEMP/"face_refs.json").read_bytes())
    assert refs==IDS
    assert set(reg)==set(faces)==set(META) and set(other)==set(ALL_EXTRA)
    assert {r["cluster"] for r in reg.values()}==set(REFS)
    assert {c["face"] for c in faces.values()}==set(IDS)
    assert digest(TEMP/"selection.jsonl")==digest(HERE/"selection.jsonl")
    blocked=[dict(id=d["id"],reason=d["reason"]) for d in [*read_rows(CATALOG),*CANDIDATES,*PRELUDE] if not d["eligible"]]
    assert not set(d["id"] for d in blocked)&set(d["id"] for d in rows)
    assert len(rows)==len(set(reg)|set(other))
    controls=[crop_control(k,reg[k],c,reg) for k,c in faces.items() if c["edge_score"]>32]
    assert len(controls)==11
    result=[]
    for q in rows:
        k=q["variant"]
        raw=reg.get(k,other.get(k))
        f=q["facial"]
        src=origin_source(k,raw)
        if k in META:
            c=faces[k]
            nearest,body_delta=raw["nearest"],raw["score"]
            face_near,face_delta=c["near"],c["delta"]
            body_reference=raw["cluster"]
            head=c["reference"]
            offset=tiny(c["offset"])
            if c["seed"]=="cit" and frame(raw)!=92:
                offset=tiny([-42 if frame(raw)==96 else -40,c["offset"][1]])
            head_edge=c["edge_score"]
            face_seed=c["seed"]
        else:
            decision=selected[q["id"]]
            assert decision["rgba_sha256"]==raw["rgba"]
            body_reference=decision["pose_reference"]
            nearest,body_delta=raw.get("body_near"),raw.get("body_d",[None])[0]
            face_near,face_delta=raw.get("face_near"),raw.get("face_d",[None])[0]
            c=faces.get(body_reference)
            if c:
                head,face_seed,offset=body_reference,c["seed"],tiny(c["offset"])
            else:
                assert raw["family"]=="kaz05"
                head,face_seed,offset=body_reference,"kaz5","[0,0]"
            head_edge=None
        assert q["registration"]["transform"]==raw["tr"]
        result.append(dict(id=q["id"],quality=q["quality"],origin=src,mode=raw["mode"],
            edge=raw["edge"],body_ref=body_reference,body_near=nearest,body_delta=body_delta,
            face_seed=face_seed,head_ref=head,head_xy=offset,head_edge=head_edge,
            face_near=face_near,face_delta=face_delta,occlusion=f.get("occlusion",""),
            eyes=eye_use(f),mouth=f.get("mouth_evidence","hand_measured"),jaw=int(bool(f["mouth"].get("preserve")))))
    assert len(blocked)==116 and len(result)==1672
    for key in ("quality","origin","eyes","mouth"):
        print(key,tiny(Counter(r[key] for r in result)))
    for name,data in (("registration.tsv",result),("held.tsv",blocked),("crop-controls.tsv",controls)):
        f=HERE/name
        text=tabular(data)
        if save:write(f,text)
        assert f.read_bytes()==text.encode("utf8")
        print(name,digest(f))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--save",action="store_true")
    report(parser.parse_args().save)
