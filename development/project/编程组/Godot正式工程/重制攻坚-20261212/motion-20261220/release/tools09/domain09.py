"""Independent read-only selection of the real source/target pairs for formal 09."""
from collections import Counter
from decimal import Decimal as D
from pathlib import Path
import json,sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from context09 import f,read_parent,require,images,FACE78,PRIOR_SHADER,A07,RULE06

SIGNED=f.I.parent/"speech/inspection/eyes/lines/vertical01/full-78-proof.jsonl"
PIN="0d97dd29de472a5b9342ca2e81ac5cd1d077ef1a172b54d7b6054b784525b41a"
EXCLUDED={"portrait:"+stem for stem in ("asu_a11l","asu_a11x","asu_g08l","asu_g08x","extra_kob_019_v775",
          "extra_kob_020_v101","extra_kob_023_v787","extra_kob_024","hiy04b","hiy_c16l","kob06f","kob06g")}
MONO={"portrait:"+k for k in ("miy01","miy01b","miy02b","miy03","miy07")}


def decimal(value):
    require(type(value) in (int,float,str),"non-numeric registration")
    number=D(str(value))
    require(number.is_finite(),"non-finite registration")
    return number


def assets(p,refs):
    key=p["id"]
    require(p["eligible"] is True and refs["sizes"][key]==p["size"],"missing or mismatched canvas "+key)
    if "parts" in p:
        require([item["op"] for item in p["parts"]]==["base","replace"] and
                all(item["id"]=="part:"+item["sha256"] and item["eligible"] is True for item in p["parts"]),
                "unapproved composition "+key)
        return {item["id"]:item["sha256"] for item in p["parts"]}
    require(refs["refs"][key]==p["sha256"],"unmatched original "+key)
    return {key:p["sha256"]}


def projection(record):
    """Return closed and open centers, both in open portrait space."""
    _,scale,x,y=record["placement"]
    factor=decimal(scale)
    require(factor>0,"scale")
    desired=[]
    for name,field in (("closed","additional"),("open","original")):
        component=record["raw_geometry"][name]["component"]
        point=record["projected_source"][field]
        for column,shift in enumerate([x,y]):
            center=decimal(component[column])+D("0.5")
            if name=="closed":
                center=(center-decimal(shift))/factor
            require(abs(center-decimal(point[column]))<=D("0.0005"),"projection drift")
            desired.append(point[column])
    return desired


def bounds(values,entry):
    require(len(values)==4,"point count")
    cx,cy,ox,oy=map(decimal,values)
    z,tx,ty=map(decimal,entry["map"])
    w,h=entry["canvas"]
    dw,dh=entry["closed_canvas"]
    require(0<=cx<w and 0<=cy<h and 0<=ox<w and 0<=oy<h,"outside target canvas")
    require(0<=cx*z+tx<dw and 0<=cy*z+ty<dh,"outside closed canvas")
    midpoint=entry["mid"]
    if midpoint is not None:
        require((cx<decimal(midpoint))==(ox<decimal(midpoint))==(entry["side"]==0),"wrong eye side")


def derive(parts):
    rows=[json.loads(line) for line in f.pinned(SIGNED,PIN).splitlines()]
    deps=json.loads(f.pinned(f.I/"identity/dependencies-r02.json",images.FULL))
    roots=set(deps["roots"])
    index=json.loads(parts["motion/identity/index.json"])
    refs=json.loads(parts["motion/resources/index.json"])
    lids=json.loads(parts["motion/faces/lids.json"])
    require(len(rows)==88 and len({r["id"] for r in rows})==86 and
            len({(r["id"],r["side"]) for r in rows})==88,"proof scope")
    require(len(roots)==1310 and not EXCLUDED & roots and
            {r["id"] for r in rows}-roots==EXCLUDED,"wrong formal domain")
    profiles={}
    evidence={}
    for number,item in enumerate(rows,1):
        key=item["id"]
        if key not in roots:
            continue
        side=item["side"]
        donor=item["donor"]
        require(side in (0,1) and item["level"]=="confirmed" and item["raw_geometry"]["tear"] is False,
                "unverified point")
        require(item["raw_geometry"]["id"]==key and item["raw_geometry"]["side"]==side and
                item["placement"]==lids[key][:4] and deps["links"][key]["lids"]==donor==item["placement"][0],
                "changed source relation "+key)
        actor=index["actors"][key]
        require(index["actors"][donor]==actor and key not in index["aliases"],"different actor")
        if actor not in profiles:
            profiles[actor]=json.loads(parts["motion/identity/profile-"+actor+".json"])
        profile=profiles[actor][key]
        closed=profiles[actor][donor]
        require(assets(profile,refs)==item["single_sources"]["open_assets"] and
                assets(closed,refs)==item["single_sources"]["closed_assets"],"image evidence "+key)
        visible=[eye for eye in profile["facial"]["eyes"] if eye["visible"] and not eye["closed"] and
                 (eye["blink"] or eye["gaze"])][:2]
        slots=[j for j,e in enumerate(visible) if e["side"]==side and e["blink"]]
        require(len(slots)==1 and (len(visible)==1)==(key in MONO),"ambiguous eye channel "+key)
        midpoint=sum(e["rect"][0]+e["rect"][2]*0.5 for e in visible)/2 if len(visible)==2 else None
        entry={"line":number,"donor":donor,"map":item["placement"][1:],"side":side,"slot":slots[0],
               "canvas":profile["size"],"closed_canvas":closed["size"],"mid":midpoint,
               "mark":projection(item),"fit":item["autofit"]}
        bounds(entry["mark"],entry)
        evidence.setdefault(key,{})[str(side)]=entry
    all_active=[e for group in evidence.values() for e in group.values()]
    require(len(evidence)==74 and Counter(e["side"] for e in all_active)=={0:5,1:70} and
            {k for k,g in evidence.items() if len(g)>1}=={"portrait:kob03b"} and
            {k for k,g in evidence.items() if any(e["side"]!=e["slot"] for e in g.values())}==MONO,
            "eligible group or render slot changed")
    return evidence


ACTOR_DOMAIN=f.I/"actors/r09dev80/domain.json"
ACTOR_PIN="fc697fa7f0c25e773678cfcdda43228b26b32c01c6e33508c3061ab994b9e83a"
LEFT={
    "portrait:kob03h":[209.21,269.64,209.36,274.79],
    "portrait:kob07h":[211.21,269.64,211.36,274.79]
}
SOCKETS={"portrait:kob03h":33,"portrait:kob07h":34,"portrait:kob03b":35}


def check_target(values,entry,info):
    bounds(values,entry)
    x,y,_,_=map(decimal,values)
    z,dx,dy=map(decimal,entry["map"])
    x=x*z+dx
    y=y*z+dy
    l,t,r,b=info["window"]
    l0,t0,r0,b0=info["reserved"]
    require(l0<=l<=x<r<=r0 and t0<=t<=y<b<=b0,"outside approved donor window")


def crosscheck(parts):
    evidence=derive(parts)
    actors=json.loads(f.pinned(ACTOR_DOMAIN,ACTOR_PIN))
    pins=actors["pins"]
    grouping=actors["rows"]
    require(pins["actors"]==A07.split(":")[-1] and pins["proof"]==PIN and pins["overlay"]==FACE78 and
            pins["shader"]==PRIOR_SHADER and all(pins[k]==RULE06["modules"][k].split(":")[-1]
            for k in ("identity","resources")),"incompatible actor input")
    require(set(grouping)==set(evidence) and set(actors["excluded"])==EXCLUDED,"actor eligibility differs")
    for key,group in evidence.items():
        info=grouping[key]
        require(info["registration"].keys()==group.keys() and info["old_mark"]==LEFT.get(key) and
                info["old_socket"]==(4 if key=="portrait:min01e" else 0),"existing face state changed")
        for side,entry in group.items():
            item=info["registration"][side]
            source=item["projected_source"]
            require(item["row"]==.25+.5*entry["slot"] and item["autofit"]==entry["fit"] and
                    info["pair"]==[entry["donor"],*entry["map"]] and info["donor"]==entry["donor"] and
                    source["additional"]+source["original"]==entry["mark"],"actor derivation differs "+key)
            check_target(entry["mark"],entry,info)
        if key in LEFT:
            require(group.keys()=={"1"},"unapproved left override")
            entry=group["1"]|{"line":None,"mark":LEFT[key],"slot":0,"side":0,"fit":"existing"}
            check_target(entry["mark"],entry,info)
            group["0"]=entry
        require((len(group)==2)==(key in SOCKETS),"dual socket scope")
    return evidence,grouping


def verify_records(actual,evidence,grouping):
    require(actual.keys()==evidence.keys(),"omitted or extra formal portrait")
    for key,expected in evidence.items():
        entry=actual[key]
        require(entry.keys()==expected.keys(),"omitted or extra eye "+key)
        for side,ref in expected.items():
            candidate=entry[side]
            require(candidate["donor"]==ref["donor"] and candidate["map"]==ref["map"],
                    "donor or placement drift "+key)
            require(candidate["side"]==ref["side"] and candidate["slot"]==ref["slot"],
                    "visual or render slot changed "+key)
            check_target(candidate["mark"],ref,grouping[key])
            require(candidate==ref,"changed registered point or evidence "+key)
    return True


if __name__=="__main__":
    records,_=crosscheck(read_parent()[1])
    print(PIN,len(records),sum(1 for group in records.values() for e in group.values() if e["line"] is not None),
          len(SOCKETS),f.sha(f.canonical(records)))
