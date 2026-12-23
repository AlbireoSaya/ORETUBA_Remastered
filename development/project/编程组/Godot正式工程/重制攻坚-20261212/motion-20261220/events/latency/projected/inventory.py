"""Identify original permissions and distinct drawing contexts. No image access."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
LAT=HERE.parent
SYNC=LAT/"sync"
sys.path[:0]=[str(SYNC),str(LAT),str(LAT.parent)]
import build
import measure
import special
import special63
import survey
from profile_event import base, need, read, sha, exact

RAW=build.compose.SEALED
LOCK={
    LAT.parent/"measure.py":"361525ff4d9f89fad5c08b771bd0c3b5f5b62738538293587337687360b2ef03",
    LAT/"compose.py":"43afd66bd4821a08a676e5cfecd62737a0c73a867f1b15a67fd153d880683111",
    LAT/"profile_event.py":"a642877fecdbde2c5002f99fa4a603ceafa125e4c8b904be21fe2c9ebf38b767",
    SYNC/"special63.py":"7029629a3975dd15d48ca93485c7083e08d1493ad8afad3971f4c2e58c497949",
    SYNC/"special.py":"0dd1a30ed061531695596f51df2adc32cd08819c2996a67d938fa7af0048d5f9",
    SYNC/"coverage.py":"777cb5f2c7dc1ade4f83a361dfe1b10161459c6fa32e672d676a5c45a91c45e2",
    RAW/"index.json":build.compose.INDEX,
    RAW/"links.json":"95de82d480ab507a2e67c5511bed3d3255c58f926617b0a4e3aa5295377b9bc0",
    measure.OUT/"measure01.json":"b2a298dfede08894d57e247fe43775e8a354b0fe30f29276f18475aa68f01eed",
}
# Secondary, exact independent receipt. Neither the rating alone nor a request alone is enough.
FILES={25996:"cg:hiy12",78831:"cg:aki61",78835:"cg:aki61a",81463:"cg:xx_67",
       84591:"cg:mis72",85049:"cg:mis77",85349:"cg:mis79"}
GALLERY={"cg:aki61a","cg:ai_36a","cg:xx_67","cg:aki61","cg:ai_38","cg:hiy14a","cg:mis79","cg:mis77","cg:mis72"}
HOLD={17539,19709,21801,26642,31162,31169,40825,49093,58728,65010,65014,74223,84583,84676,84970,84977,85043,85052}

def token(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,separators=(",",":"),sort_keys=True).encode("utf8")).hexdigest()


def plan():
    for path,digest in (LOCK|special.LOCK).items():
        need(sha(exact(path))==digest,path)
    source,paper,_,_=build.validate(special63.R63)
    kinds=survey.stats(source)["ids"]
    no_aux=json.JSONDecoder().raw_decode(source.read_text("utf8").split("const LASH_PAIR := ",1)[1])[0]
    cards=read(RAW/"index.json")["items"]
    links=read(RAW/"links.json")
    age=measure.parse(measure.D/"age-rating-r01.json")
    library={r["id"]:r for r in measure.lines(measure.Q/"entries.jsonl") if r.get("id")}
    admitted={r["selected_source_key"]:r for r in measure.lines(measure.Q/"cg-admission.jsonl")}
    previous=read(measure.OUT/"measure01.json")
    _,_,album,story,_=measure.inventory()
    need(story==previous["story"] and album==previous["gallery"],"source dispatch changed")
    dispatch={r["request"]["use_id"]:r for r in story}
    allowed={r["formal"]:r for r in album if r["visual"] and r["formal"] in links["gallery"]}
    need(len(allowed)==74,"independent preview evidence")
    buckets={}
    for group in ("story","gallery"):
        for label,row in links[group].items():
            k=row["id"]
            if row["mode"]!="motion" or kinds[k] not in ("custom","styles","legacy"):
                continue
            plate=row.get("image",row)
            digest=plate.get("sha",plate.get("sha256"))
            dim=plate["size"]
            card=cards[k]
            need(card["mode"]=="motion" and card["sha256"] not in no_aux,"external input")
            ident=(k,digest,tuple(dim),tuple(row["rect"]))
            bucket=buckets.setdefault(ident,dict(id=k,sha=digest,size=dim,rect=row["rect"],variant=kinds[k],
                original=card["sha256"],eyes=sum(len(actor["eyes"]) for actor in card["people"]),links=[]))
            bucket["links"].append([group,label])
            if digest==card["sha256"] and dim==card["size"] and row["rect"]==card["rect"]:
                bucket["decision"]="trial"
                continue
            src=dispatch[int(label)] if group=="story" else allowed[label]
            ref=src["formal"]
            need(src["id"]==k and ref in age["all_ages_gallery_entries"] and ref not in age["gallery_entries"],"formal identity")
            if group=="story":
                req=src["request"]
                route=req["source"]+":"+req["scene"]
                need(req==row["request"] and req["use_id"]==int(label) and req["asset_key"] not in age["gallery_assets"]
                    and route not in age["scenes"] and route not in age["chapter_ids"]
                    and src["hash"]==digest and src["size"]==dim and src["pair"]==card["sha256"]+"/"+digest,"story dispatch")
            if ref not in allowed:
                # These 18 require a live conditional flag, a dispatch or a registered native cursor.
                # Do not build a file name, read the file, synthesize the context or put them in the engine probe.
                need(group=="story" and not library[ref]["preview_ok"] and bucket.get("decision","held")=="held",
                     "conflicting permission")
                bucket["decision"]="held"
                bucket.setdefault("first",int(label))
                continue
            grant=allowed[ref]
            record=library[ref]
            original=admitted[grant["asset"]]
            need(grant["asset"] not in age["gallery_assets"] and grant["id"]==k==links["gallery"][ref]["id"]
                and record["preview_ok"] and not any(record[f] for f in ("review","conflicts","rating_hits","rating_scene_hits"))
                and record["gallery_gate"]==record["age_gate"]==record["visual_age_gate"]=="all_ages"
                and record["sha256"]==grant["image"]["sha256"] and original["selected_source"]==grant["source"]
                and original["selected_gate"]==original["age_gate"]==original["visual_age_gate"]=="all_ages"
                and original["preview_ok"] and not original["review"] and original["sha256"]==card["sha256"],"disputed image")
            need("decision" not in bucket or bucket["decision"]=="approved","conflicting permissions")
            if group=="story":
                need(grant["asset"]==req["asset_key"] and req["source"]==grant["source"],"different source")
                path="image-library/objects/"+digest[:2]+"/"+digest+".png"
            else:
                need(grant["image"]==row["image"],"different gallery version")
                path=grant["image"]["file"]
            params=dict(domain=group,formal=ref,asset=grant["asset"],gallery=grant["image"],file=path)
            if group=="story":
                params["request"]=req
            if "access" not in bucket:
                bucket.update(decision="approved",access=params)
    profiles=list(buckets.values())
    samples=[r for r in profiles if r["decision"]=="approved"]
    held=[r for r in profiles if r["decision"]=="held"]
    need(len(profiles)==50 and len(samples)==16 and len(held)==18 and sum(len(r["links"])for r in profiles)==78,"profiles")
    need({r["first"] for r in held}==HOLD and {r["access"]["request"]["use_id"]: r["id"]
         for r in samples if r["access"]["domain"]=="story"}==FILES and
         {r["id"] for r in samples if r["access"]["domain"]=="gallery"}==GALLERY,"allowlist")
    return profiles


def runtime(profiles):
    result=[]
    for row in profiles:
        if row["decision"]!="approved":continue
        result.append({k:v for k,v in row.items() if k not in ("decision","links")}|{"n":len(result)+1})
    need(len(result)==16 and len(set(r["sha"] for r in result))==16,"sample count")
    return result


if __name__=="__main__":
    plans=plan()
    print("metadata",token(plans),"engine",token(runtime(plans)))
    for group in ("trial","approved","held"):
        selected=[r for r in plans if r["decision"]==group]
        print(group,len(selected),sum(len(r["links"]) for r in selected),Counter(r["variant"] for r in selected))
