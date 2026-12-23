"""Short utterance risk triage. The r07 scan alone is never evidence of a live dispatch."""
from collections import Counter,defaultdict
from pathlib import Path
import json
import re
import sys

HERE=Path(__file__).resolve().parent
LAT=HERE.parent
sys.path.insert(0,str(LAT))
from profile_event import base, exact, read, sha, event, need

D=base.DATA
V=base.I/"voice/r03"
BOOK=D/"执行稿/r07"
SEQUENCE=BOOK/"scenes/OT-e918b917bfd59ba38cef.json"
IMG=D/"image-library/scenes/OT-c010a284d46a718c9aedc634.json"
MEDIA=D/"presentation-media/OT-ed17f9d7132775dfc1a38a9e.json"
OWNER=D/"presentation-ot-source-visual-program-v1.json"
CUES=D/"presentation-ot-approx-cues-v1.json"
VOICE="c386ac4b987c2916958aa119e4f76f3de64df32f7ff951cb2a452d0de698a87b"
STREAM="res://media/c3/"+VOICE+".ogg"
NAME="ASU1418"
SCENE="s01_07d.sob"
KEY="OT:PIC.LPK/asu07b.elg"
PHOTO="37ac4386edf6fe14d52ba6e463e0cd01ef03c0aff5c855be432dff2cc0348c2f"
ANCHOR="g08:ot_s01_07d:stage[17]"
REQUEST=dict(source="OT",scene=SCENE,site=9768,use_id=9309,role="named_cg_or_overlay",asset_key=KEY)
PINS={
    event.LINKS:"95de82d480ab507a2e67c5511bed3d3255c58f926617b0a4e3aa5295377b9bc0",
    event.LIB:"1434045deee6f1ccad2db516058043ea3a08ea0132bc15dd2af705e8c3375fb9",
    BOOK/"manifest.json":"7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69",
    D/"age-rating-r01.json":"550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf",
    D/"gallery-catalog/index.json":"77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059",
    V/"admitted.jsonl":"f376b8bae03d592b858b9c3f84930b07aa4abdd0b7e67f29f453655de812810c",
    V/"measurements.jsonl":"15f42578959bfcfc42ba7be779bb719ac6f48f2e8b73a6a80e147f3e2f5740bf",
    SEQUENCE:"4a29eec855f44517a0572b2f2dc8023f28fc3b0481285ddb65593ea09bf2a6e9",
    IMG:"51093e7ded73642ac69898ad5019389ddef16c71228c7144684541767169e399",
    MEDIA:"77513c44c95381370afcd089d1544c4d9873478160e5d8e12a3d634ed9b307be",
    OWNER:"7bd4981b1fd952355b88da18082896ec9ce41e63d225d1953f1bb76df5892060",
    CUES:"918e9901f856c9762a7ecebb8a9933e36818e47ee813bac7b6cd51c2c9a3c9e7",
    D/STREAM[6:]:VOICE,
}


def records(path):
    with path.open("rb") as handle:
        for line in handle:
            yield json.loads(line)


def check():
    for p,h in PINS.items():
        need(sha(exact(p))==h,p)
    entry=read(event.LINKS)["story"]["9309"]
    need(entry["request"]==REQUEST and entry["mode"]=="motion" and entry["sha"]==PHOTO and entry["size"]==[1600,1200],"motion")
    age=read(D/"age-rating-r01.json")
    chapter="OT:"+SCENE
    galleries=[q for q in read(D/"gallery-catalog/index.json")["pictures"] if chapter in q.get("visits",[])]
    need(chapter not in age["scenes"] and chapter not in age["chapter_ids"] and KEY not in age["gallery_assets"],"age state")
    need({g["label"] for g in galleries}=={"ASU07","ASU07A","ASU07B","BG08A"}
         and all(g["id"] in age["all_ages_gallery_entries"] for g in galleries),"ordinary scene")
    visible={"h:cg_asu07","h:cg_asu07a","h:cg_asu07b","h:bg_white","h:bg08a"}
    library={r["key"]:r for r in records(event.LIB) if r["key"] in visible}
    need(library.keys()==visible and all(r["preview_ok"] and not r["review"] for r in library.values())
         and library["h:cg_asu07b"]["sha256"]==PHOTO and library["h:cg_asu07b"]["trial_cg_admitted"],"ordinary art")
    # The original scripted cue includes an EC28 overlay. No independent preview is requested.
    picture=read(IMG)["selections"]
    need(all(row["status"]=="admitted_rendition" and row["request"]["asset_key"] not in age["gallery_assets"]
             for row in picture if row["request"]["site"]<=9820),"unverified native request")
    selected=[row for row in picture if row["request"]==REQUEST]
    need(len(selected)==1,"engine binding")
    part=selected[0]["rendition"]["parts"][0]
    need(sha(exact(D/"image-library"/part["path"]))==part["sha256"]==PHOTO and part["raster_size"]==entry["size"],"texture")
    body=read(SEQUENCE)["steps"]
    k=next(i for i,x in enumerate(body) if x["id"]=="line-211")
    need([s["id"] for s in body[k:k+3]]==["line-211",ANCHOR,"line-216"]
         and next(s["id"] for s in body if s["kind"]=="line")=="line-13"
         and not any(s["kind"] not in ("line","action") for s in body[:k+3])
         and not body[k].get("voice_request") and body[k+2]["voice_request"]==NAME,"source sequence")
    owner,cues=[next(t for t in read(p)["scenes"] if t["source"]=="OT" and t["scene"]==SCENE) for p in (OWNER,CUES)]
    need(owner["scene_sha256"]==cues["scene_sha256"]==PINS[SEQUENCE],"original source")
    progs=[a for a in owner["actions"] if a["anchor"]==ANCHOR]
    need([(a["origin_site"]["offset"],a["wait"]) for a in progs]==[(9768,"none"),(9820,"complete")],"cue sequence")
    ops=[p for r in progs for p in r["operations"]]
    need([p["method"] for p in ops]==["transition","transition_wait"] and KEY in ops[0]["bindings"]
         and ops[0]["args"]["spec"]["prepare_asset_key"]==KEY and ops[0]["args"]["spec"]["raw_stack"][3]==500,
         "original takeover")
    branch=next(x for x in cues["before"] if x["anchor"]==ANCHOR)
    need([a["id"] for a in branch["actions"]]==[a["id"] for a in progs] and
         all(a["args"]["source_gate"]=={"flag":905,"equals":0} for a in progs),"native branch")
    media=read(MEDIA)
    if isinstance(media,dict):
        media=media["assets"]
    voice=[v for v in media if v["kind"]=="audio" and v["reference"].get("asset_key")=="OT:VOICE.LPK/asu1418.ogg"]
    need(len(voice)==1 and voice[0]["reference"]["step_id"]=="line-216" and
         voice[0]["files"]["main"]==STREAM and voice[0]["status"]=="staged","original voice path")
    need(any(v["source"]=="OT" and v["scene"]==SCENE and v["step"]=="line-216" and v["key"]==VOICE
             and v["name"]==NAME for v in records(V/"admitted.jsonl")),"voice identity")
    need(any(v["key"]==VOICE and v["samples_16k"]==5608 for v in records(V/"measurements.jsonl")),"voice duration")
    return {"binding":REQUEST,"origin":PINS[SEQUENCE],"texture":PHOTO,"audio":VOICE,"samples_16k":5608,
            "static_candidates":len(picture),"source_gate":progs[0]["args"]["source_gate"],"cue_wait":500}


def broad():
    # r07 compatibility metadata is a filter. Only check() and actual playback establish the chosen witness.
    voice=defaultdict(set)
    times={v["key"]:v["samples_16k"] for v in records(V/"measurements.jsonl")}
    for item in records(V/"admitted.jsonl"):
        for k in ("step","story"):
            if item.get(k):
                voice[item["source"],item["scene"],item[k]].add((item["name"],times[item["key"]],item["key"]))
    groups=defaultdict(list)
    for number,row in read(event.LINKS)["story"].items():
        req=row["request"]
        groups[req["source"],req["scene"],row["id"][3:]].append(number)
    included={k[:2] for k in groups}
    age=read(D/"age-rating-r01.json")
    nearby=Counter()
    found=[]
    for descriptor in read(BOOK/"manifest.json")["scenes"]:
        src,scene=descriptor["source"],descriptor["scene"]
        if (src,scene) not in included or src+":"+scene in age["chapter_ids"] or src+":"+scene in age["scenes"]:
            continue
        origin=exact(BOOK/descriptor["file"],BOOK)
        need(sha(origin)==descriptor["sha256"],"manuscript drift")
        rows=read(origin)["steps"]
        for a,line in zip(rows,rows[1:]):
            if a.get("command")!="stage.background" or a.get("wait")!="none":
                continue
            match=re.fullmatch(r"legacy_game:story_assets/bg__([a-z0-9_]+)\.jpg",a.get("media",{}).get("product_asset",""))
            options=groups.get((src,scene,match[1]),[]) if match else []
            if not options:
                continue
            nearby[src]+=1
            tracks=voice[src,scene,line["id"]]
            if line["kind"]!="line" or len(tracks)!=1:
                continue
            name,samples,_=next(iter(tracks))
            if line.get("voice_request")==name:
                found.append((samples,src,scene,line["id"],options))
    need(min(found)==(5608,"OT",SCENE,"line-216",["9309"]),"short witness changed")
    return dict(stage_matches=dict(nearby),exact_named_line=dict(Counter(k[1] for k in found)),
                within_half_second=dict(Counter(k[1] for k in found if k[0]<8000)),selected=min(found))


if __name__=="__main__":
    print(check())
    print(broad())
