"""Read-only cross-module checks for attached face sources and the one signed graphics container."""
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"tools04"))
from context04 import f,require

FACES="motion/faces/"
IDENTITY="motion/identity/"
RESOURCES="motion/resources/"
SIDE="WinglessMotion.assets"
CROWNS={"portrait:lr201","portrait:chi01","portrait:yuu02c","portrait:yuu02a"}
OLD="20dae97049a8b478db31e35185e1200fa69d9bb68f8f01b7e124a68e2fe8983a"
FULL="4192f3e76d9f5e840555f089b71d704c2ae33f6e686ecb13be7e23d2799c911b"


def token(row):
    return row.get("sha256") or row["recipe_id"]


COMPANION="89d1c1184832ccc80b9e0ad619e7675768a169bd3a5abbea4d67efb844cd425e"
# Only the registered, reachable full02 callers of the two converted source canvases.
COVER={
    ("portrait:asu01n","portrait:asu01a"):(
        {"portrait:asu01","portrait:asu01g"},
        "790a04ddbfa6f477ac65a3155f7cb6c40d1be69f92eeec643978948dbc8c479b",
        "e29672bca394d99b519ef369cc7d1eb8fceeab28564b1a2d56610c3786c2900e",
        1.1784034,857.5630568,102.1105),
    ("portrait:yuu02m","portrait:yuu02a"):(
        {"portrait:yuu02"},
        "336413bcab807feeadfa31aefb8413628fedc5eddafbafaad4130678cd755cdf",
        "4ff053228fa8e55ddf883107916cde700f77d44fc7da1698b1d259f190879183",
        0.83364073836,-667.39420995,22.58324424),
}


def assignments(p,dependencies):
    info=json.loads(p[IDENTITY+"index.json"])
    old_alias=set(info["aliases"])
    actor=info["actors"]
    items={}
    for profile in sorted(set(actor.values())):
        rows=json.loads(p[IDENTITY+"profile-"+profile+".json"])
        require(not items.keys()&rows.keys(),"duplicate actor registration")
        for k,r in rows.items():
            require(k==r["id"] and r["eligible"] is True and actor[k]==r["actor_id"]==profile,
                    "actor domain changed: "+k)
        items.update(rows)
    require(items.keys()==actor.keys() and not old_alias&items.keys() and
            set(info["aliases"].values())<=items.keys(),"actor index")
    for chapter in set(info["chapters"].values()):
        require(IDENTITY+chapter+".json" in p,chapter)
    roots={k for k,r in items.items() if "body" in r}
    require(len(roots)==1310 and roots==set(dependencies["roots"])==dependencies["links"].keys(),
            "actor or source authority drift")
    for k in items.keys()-roots:
        require(not {"body","facial","registration"}&items[k].keys(),"donor allowed as screen actor: "+k)
    joins,lids,speech=[json.loads(p[FACES+name+".json"]) for name in ("joins","lids","speech")]
    across=set()
    def sources(k):
        row={}
        if k in lids:
            lid=lids[k][0]
            row["lids"]=lid
            join=joins.get(k)
            if type(join) is dict and "cover" in join:
                peer,peer_pin,owner_pin,ref=join["cover"]
                require(ref==lid and peer!=ref and token(items[peer])==peer_pin and token(items[k])==owner_pin,
                        "cover identity "+k)
                if items[peer]["size"]!=items[ref]["size"]:
                    require((ref,peer) in COVER and f.sha(p[FACES+"companion.gd"])==COMPANION,
                            "unregistered cross-canvas companion "+k)
                    allowed,reference,donor,zoom,dx,dy=COVER[(ref,peer)]
                    require(k in allowed and token(items[ref])==reference and peer_pin==donor,
                            "cross-canvas identity "+k)
                    across.add(k)
                row["cover"]=peer
        mouth=speech.get(k,{})
        if mouth.get("donor") and mouth["kind"]!="cavity":
            peer=mouth["donor"]
            require(speech[peer]["kind"]=="cavity" and "turn" not in speech[peer],"mouth type "+k)
            row["speech"]=peer
        require(all(actor[pid]==actor[k] for pid in row.values()),"another actor's face: "+k)
        require(row==dependencies["links"][k],"facial relation changed: "+k)
        return row
    links={k:sources(k) for k in sorted(roots)}
    if f.sha(p[FACES+"companion.gd"])==COMPANION:
        require(across==set.union(*(v[0] for v in COVER.values())),"unexpected cross-canvas set")
    donors={d for v in links.values() for d in v.values()}
    require(donors==set(dependencies["support"]) and roots|donors==items.keys(),"donor authority")
    physical={x["sha256"] for key in donors for x in items[key].get("parts",[items[key]])}
    require(physical=={x["sha256"] for x in dependencies["files"]},"mismatched donor part")
    counts={"profiles":len(set(actor.values())),"portrait_ids":len(items),"roots":len(roots),
            "donors":len(donors),"cross_canvas":sorted(across),"donor_only":len(items)-len(roots),"physical":len(physical),
            "lids":sum("lids" in x for x in links.values()),"cover":sum("cover" in x for x in links.values()),
            "speech":sum("speech" in x for x in links.values())}
    return items,donors,counts


def regions(resources,items,donors):
    require(resources["v"]==1 and resources["sizes"]=={k:r["size"] for k,r in items.items()},"size table drift")
    portraits={k:v for k,v in resources["refs"].items() if k.startswith("portrait:")}
    require(portraits=={k:r["sha256"] for k,r in items.items() if "sha256" in r},"portrait file identity")
    require(donors|CROWNS==resources["regions"].keys(),"missing or extra face window")
    for key,row in resources["regions"].items():
        ref,recipe,x,y,w,h,start,n,digest=row
        source=items[key]
        sw,sh=source["size"]
        require(ref==token(source) and recipe==int("recipe_id" in source) and
                0<=x<x+w<=sw and 0<=y<y+h<=sh and start>=40 and n>0 and len(digest)==64,
                "mismatched facial window: "+key)


def graphics(parts,resources,entry):
    source=f.plain(f.ROOT/f.relative(entry["source"]))
    require(source.is_relative_to(f.I/"resources") and source.name==SIDE,"resource location")
    expected={"bytes":entry["bytes"],"sha256":entry["sha256"]}
    require(f.facts(source)==expected,"signed graphics archive drift")
    index=f.sha(parts[RESOURCES+"index.json"])
    contract=parts[RESOURCES+"contract.gd"]
    require(contract.splitlines()[-2:]==[('const INDEX_SHA := "'+index+'"').encode(),
            ('const BYTE_LENGTH := '+str(entry["bytes"])).encode()],"graphics header constants")
    blocks=set()
    originals=0
    for k,(where,n,w,h,off) in resources["images"].items():
        require(len(k)==64 and min(n,w,h)>0,"image metadata")
        if where==0:
            blocks.add((off,n,k))
        else:
            require(where==1 and not off and all(c in "0123456789abcdef" for c in k),"foreign asset")
            path=f.GAME/"formal_data/image-library/objects"/k[:2]/(k+".png")
            require(f.facts(path)=={"sha256":k,"bytes":n},"registered image drift")
            originals+=1
    for row in resources["regions"].values():
        blocks.add(tuple(row[6:9]))
    with source.open("rb") as fp:
        require(fp.read(40)==b"WMOTION1"+bytes.fromhex(index),"graphics archive index")
        for off,n,h in sorted(blocks):
            require(0<n<=8*1024*1024 and off==fp.tell() and f.sha(fp.read(n))==h,"graphics block")
        require(fp.tell()==expected["bytes"] and not fp.read(1),"unindexed trailer")
    return {"images":len(resources["images"]),"regions":len(resources["regions"]),"blocks":len(blocks),
            "originals":originals,"index":index}


def verify(parts,sidecars,dependencies,dep_pin):
    require(f.sha(dependencies)==dep_pin and set(sidecars)=={SIDE},"unbound outer archive or authority")
    items,donors,counts=assignments(parts,json.loads(dependencies))
    resources=json.loads(parts[RESOURCES+"index.json"])
    regions(resources,items,donors)
    return {**counts,"graphics_archive":graphics(parts,resources,sidecars[SIDE]),"dependencies":dep_pin}
