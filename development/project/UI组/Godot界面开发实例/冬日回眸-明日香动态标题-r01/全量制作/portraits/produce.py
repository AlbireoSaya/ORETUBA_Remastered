"""Full data assembly and numeric verification. Run after register.py, measure.py, inspect_faces.py."""
from extract import *
import build
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

def record(k,r,c,meta,im):
    if "native_height" not in r and r["mode"] in ("s","v"):
        r=dict(r,native_height=META[PROJ[r["family"]+"-"+r["mode"]]["ref"]]["size"][1])
    data=rig_data(r)
    data["character_id"]=meta["character_id"]
    s,x,y=r["tr"]
    if r["family"] in ("ai_01","asu02") and r["mode"] not in ("l","x","zoom"):
        # The hand-checked meshes are keyed to the pilot PNG, not the offline ruler.
        key=data["pose_id"]
        data["body"]=hero.assemble(key)["body"]
        build.transform(data,(s,x-s*direct(key)[1],y))
    else:
        build.transform(data,r["tr"])
    b=data["body"]
    if r["mode"] in ("l","x","zoom") and r["bounds"][1]==0:
        # Only a broad cut through a near shot is a truncated head. A single strand
        # of hair reaching the texture edge in a regular pose stays untouched.
        span=int((np.asarray(im.getchannel("A").crop((0,0,im.width,1)))>100).sum())
        if span>im.width*.025:
            b["scale"]=round(max(b["scale"],1100/b["pivot"][1]),7)
            b["cropped_top"]=True
    data["facial"],data["face"]=facial(im,r,c)
    data["registration"]=dict(body=r["cluster"],face=c["face"],transform=r["tr"])
    data=build.finish(k,meta,data,im,(1,0,0))
    return data

def qa(data):
    k=data["id"]
    b=data["body"]
    w,h=b["size"]
    def point(p):
        assert 0<=p[0]<=w and 0<=p[1]<=h,(k,p,(w,h))
    def box(rect):
        x,y,r,s=rect
        point((x,y));point((x+r,y+s))
        assert min(r,s)>0,(k,rect)
    assert b["head"][1]<b["neck"][1]<b["waist"][1], (k,b)
    for name in ("pivot","head","neck","waist"):point(b[name])
    for p in b["shoulders"]:point(p)
    assert b["shoulders"][0][0]<b["shoulders"][1][0]
    for p in b["hands"]:
        point(p["center"])
        assert min(p["radius"])>0 and p["bind"] in DIRECTION.values()
    for p in b["hair"]+b["cloth"]:
        point(p["root"]);point(p["tip"])
    for e in data["facial"]["eyes"]:
        box(e["rect"])
        if e.get("blink"):
            assert e["visible"] and not e["closed"] and e.get("trace_quality")=="measured"
            assert len(e["upper"])==len(e["lower"])>=9
            assert all(0<=a<z<=h for a,z in zip(e["upper"],e["lower"])), (k,e)
        if e.get("gaze"):assert len(e["iris"])==4 and min(e["iris"][2:])>0
    m=data["facial"]["mouth"]
    if m:box(m["rect"])

def summarize(rows):
    eyes=[e for r in rows for e in r["facial"]["eyes"]]
    return dict(total=len(rows),characters=len({r["character_id"] for r in rows}),
        outfits=len({(r["character_id"],r["outfit"]) for r in rows}),
        poses=len({r["pose_id"] for r in rows}),angles=Counter(r.get("camera","标准") for r in rows),
        hand_pins=sum(len(r["body"]["hands"]) for r in rows),
        body_with_hair=sum(bool(r["body"]["hair"]) for r in rows),
        body_with_cloth=sum(bool(r["body"]["cloth"]) for r in rows),
        with_blink=sum(any(e["blink"] for e in r["facial"]["eyes"]) for r in rows),
        with_speech=sum(bool(r["facial"]["mouth"].get("speak")) for r in rows),
        with_both=sum(any(e["blink"] for e in r["facial"]["eyes"]) and bool(r["facial"]["mouth"].get("speak")) for r in rows),
        trace=Counter(e.get("trace_quality","disabled") for e in eyes),
        eye_condition=Counter(e.get("condition","unspecified") for e in eyes),
        speech=Counter(r["facial"].get("mouth_evidence","hand_measured") for r in rows))

def core():
    reg=json.loads((TEMP/"reg.json").read_text())
    census=json.loads((TEMP/"faces.json").read_text())
    assert sorted({r["cluster"] for r in reg.values()})==REFS
    assert sorted({r["face"] for r in census.values()})==sorted(IDS)
    rows,controls=build.pilot(META)
    for r in rows:
        r["camera"]="标准"
        k=r["variant"]
        r["registration"]=dict(body=reg[k]["cluster"],face=census[k]["face"],transform=reg[k]["tr"])
    overrides={r["variant"]:r for r in rows}
    def one(k):
        if k in overrides: return overrides[k]
        return record(k,reg[k],census[k],META[k],read_hd(k))
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(one,META))

def main():
    assert digest(STUDY/"证据/明日香直切/冻结清单.sha256")==CUT
    cache=TEMP/"main.json"
    rows=core()
    write(cache,tiny(rows))
    print(tiny(summarize(rows)))
    issues=[]
    for r in rows:
        body=r["body"]
        # The offline crop is rounded to 0.1 source pixel. The standing pivot is the lower texture edge.
        if abs(body["pivot"][1]-body["size"][1])<=0.21:
            body["pivot"][1]=body["size"][1]
        try:qa(r)
        except AssertionError as e: issues.append((r["id"],str(e)[:220]))
    print("QA issues",len(issues),issues[:12])
    assert not issues
    assert len(rows)==len({r["id"] for r in rows})
if __name__=="__main__":main()

