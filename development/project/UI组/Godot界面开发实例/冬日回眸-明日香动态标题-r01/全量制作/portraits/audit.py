"""Check the final profile index, its source pixels and alias relations without starting Godot."""
import argparse
import io
import platform
from concurrent.futures import ThreadPoolExecutor
from collections import Counter,defaultdict
import PIL
from publish import verify
from produce import summarize
from extra_basis import *

def source_image(k):
    if k in ALL_EXTRA:return read_extra(ALL_EXTRA[k])
    row=META[k]
    assert row["eligible"] and k not in HELD
    path=hd_file(k)
    assert path.resolve()==(ROOT/row["file"]).resolve(),k
    raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==row["sha256"],k
    image=Image.open(io.BytesIO(raw)).convert("RGBA")
    assert list(image.size)==row["size"]
    return image

def active_coverage(r,im):
    # Any driven region falling into transparency indicates a bad registration.
    alpha=im.getchannel("A")
    b=r["body"]
    l,t,w,h=b["bounds"]
    assert im.getbbox()==(l,t,l+w,t+h),r["id"]
    assert len(r["registration"]["transform"])==3
    assert all(math.isfinite(z) for z in r["registration"]["transform"])
    assert b["scale"]>0 and 0<b["amplitude"]<=1
    def mean_alpha(p):
        a,b,w,h=p
        box=(int(a),int(b),math.ceil(a+w),math.ceil(b+h))
        return round(float(np.asarray(alpha.crop(box),dtype=float).mean()/255),4)
    readings=[]
    eyes=r["facial"]["eyes"]
    if len(eyes)==2:
        assert not (eyes[0]["blink"]!=eyes[1]["blink"] and all(e["visible"] and not e["closed"] for e in eyes)),r["id"]
    for e in eyes:
        if e.get("gaze"):
            x,y,rx,ry=e["iris"]
            a,b,w,h=e["rect"]
            assert a<=x<=a+w and b<=y<=b+h and rx>1 and ry>1,r["id"]
        if e.get("brow"):
            a,b,w,h=e["brow"]
            assert a>=0 and b>=0 and w>0 and h>0 and a+w<=im.width and b+h<=im.height,r["id"]
        if e.get("blink"):
            assert e["condition"]=="open"
            readings.append(("eye",mean_alpha(e["rect"])))
    m=r["facial"]["mouth"]
    if m:
        assert m["visible"] and m["speak"] and 0<=m["opening"]<=1 and m["rect"][2]>=4
        readings.append(("mouth",mean_alpha(m["rect"])))
    return readings

def input_record(r,selection):
    k=r["variant"]
    im=source_image(k)
    if k in ALL_EXTRA:
        assert hashlib.sha256(im.tobytes()).hexdigest()==selection[r["id"]]["rgba_sha256"]
    return k,active_coverage(r,im)

def count(rows):
    info=summarize(rows)
    eyes=[e for r in rows for e in r["facial"]["eyes"]]
    info["moving_eyes"]=sum(e.get("blink",False) for e in eyes)
    info["gaze_eyes"]=sum(e.get("gaze",False) for e in eyes)
    info["solo_eye"]=sum(sum(e.get("blink",False) for e in r["facial"]["eyes"])==1 for r in rows)
    info["cropped_top"]=sum(bool(r["body"].get("cropped_top")) for r in rows)
    info["source"]=Counter(r["source"] for r in rows)
    info["quality"]=Counter(r["quality"] for r in rows)
    info["with_prop"]=sum(any(p.get("prop") for p in r["body"]["hands"]) for r in rows)
    info["binding"]=Counter(p["bind"] for r in rows for p in r["body"]["hands"])
    info["jaw_only"]=sum(bool(r["facial"]["mouth"].get("preserve")) for r in rows)
    return info

def audit(save):
    TEMP.mkdir(exist_ok=True,parents=True)
    index=OUT/"index.json"
    rows=json.loads(index.read_bytes())["portraits"]
    pairs=verify(rows)
    selected={r["id"]:r for r in read_rows(HERE/"selection.jsonl")}
    assert set(selected)=={r["id"] for r in ALL_EXTRA.values()}
    assert all(v["decision"]=="include" for v in selected.values())
    overrides=json.loads((HERE.parent/"mouth_extra/overrides.json").read_bytes())
    byid={r["id"]:r for r in rows}
    assert all(byid[k]["facial"]["mouth"]==m for k,m in overrides.items())
    assert {r["variant"] for r in rows if not r["facial"]["mouth"]}=={"asu09","hiy08","kur04","ten03"}
    # The source ledger is authoritative. Keep the five alias profiles usable for
    # original-address lookup, but expose only the identical principal costume.
    catalog=json.loads((OUT.parent/"catalog/index.json").read_bytes())["portraits"]
    principal={r["id"] for r in catalog}
    aliases={a:r["id"] for r in catalog for a in r.get("alias_ids",[])}
    assert not principal.intersection(aliases) and principal.union(aliases)==set(byid)
    for a,k in aliases.items():
        for f in ("actor","character_id","outfit","pose_id","camera","body","facial"):
            assert byid[a][f]==byid[k][f],(a,k,f)
    public=[r for r in rows if r["id"] in principal]
    for r in catalog:
        p=byid[r["id"]]
        assert r["size"]==p["body"]["size"] and r["character_id"]==p["character_id"] and r["eligible"]
    assert len(rows)==1672 and len(public)==1667
    blocked=[r for r in [*read_rows(CATALOG),*CANDIDATES,*PRELUDE] if not r["eligible"]]
    assert not (set(byid)&{r["id"] for r in blocked})
    assert {r["variant"] for r in read_rows(CATALOG) if r.get("reason")=="only_rated_scripts"}==HELD
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=dict(pool.map(lambda r:input_record(r,selected),rows))
    assert set(results)=={r["variant"] for r in rows}
    minima={field:min((v,k) for k,rr in results.items() for f,v in rr if f==field) for field in ("mouth","eye")}
    print("minimum active alpha",minima)
    sparse=[(k,f,v) for k,rr in results.items() for f,v in rr if v<.95]
    assert not sparse,sparse[:16]
    pilot=[r for r in rows if re.fullmatch("asu02[a-n]?",r["variant"])]
    assert len(pilot)==15 and len({r["pose_id"] for r in pilot})==5
    assert {r["variant"] for r in pilot if r["source"]=="NP"}=={"asu02d","asu02g","asu02i","asu02l"}
    assert all(r["actor"]=="渡来明日香" and r["quality"]=="measured" for r in pilot)
    summary=dict(profile_sha256=digest(index),cut_manifest=CUT,
        raw_profiles=count(rows),gallery_visible=count(public),aliases=aliases,
        all_profile_pairs=pairs,primary_HD=len(META),additional_by_representation=Counter(v["representation"] for v in ALL_EXTRA.values()),
        rejected_metadata_only=Counter(v["reason"] for v in blocked),
        checked_inputs=len(results),min_active_alpha=minima,blocked_mouth=[r["id"] for r in rows if not r["facial"]["mouth"]],
        actors=[],inputs={str(f.relative_to(HERE.parent)):digest(f) for f in (
            CATALOG,EXTRA,CATALOG.with_name("portraits.prelude.jsonl"),HERE/"selection.jsonl",
            HERE.parent/"mouth_extra/overrides.json",HERE.parent/"faces/lid_trace.py")},
        tools={"Python":platform.python_version(),"Pillow":PIL.__version__,"numpy":np.__version__})
    for name in sorted({r["character_id"] for r in rows}):
        all_items=[r for r in rows if r["character_id"]==name]
        info=count([r for r in public if r["character_id"]==name])
        summary["actors"].append(dict(id=name,actor=all_items[0]["actor"],profiles=len(all_items),**{
            f:info[f] for f in ("total","outfits","poses","with_speech","with_blink","with_both","solo_eye","moving_eyes","cropped_top")}))
    print("verified",summary["profile_sha256"],tiny(summary["gallery_visible"]))
    if save:
        write(HERE/"verified.json",json.dumps(summary,ensure_ascii=False,indent=2)+"\n")
    return summary

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    audit(args.save)
