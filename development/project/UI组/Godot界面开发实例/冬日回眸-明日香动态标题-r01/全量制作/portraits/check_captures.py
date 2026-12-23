"""Quantify approved glass-set screenshots, in their unscaled test sprite coordinate system."""
import argparse
import numpy as np
from PIL import Image
from portrait_basis import OUT,HERE,ROOT,digest,json,write,tiny


def measurements():
    source={r["id"]:r for r in json.loads((OUT/"index.json").read_bytes())["portraits"]}
    records=json.loads((HERE/"glasses.json").read_bytes())
    assert records["profile"]==digest(OUT/"index.json")
    local=ROOT/"临时/Wingless-FullMotion-20261219/release"
    captures=local/"glass05"
    eyelid_delta=json.loads((HERE/"eyelid_delta.json").read_bytes())
    previous=json.loads((HERE/"glass02.json").read_bytes())
    assert previous["profile"]==eyelid_delta["base"] and records["profile"]==eyelid_delta["candidate"]
    old={f["id"]:f for f in previous["items"]}
    assert len(eyelid_delta["edits"])==24
    batch=json.loads((captures/"glasses.json").read_bytes())
    assert sorted("portrait:"+s for s in batch)==sorted(row["id"] for row in records["items"])
    probe=json.loads((captures/"probe.json").read_bytes())
    screen=probe["details"]["screen"]
    assert not probe["errors"] and not screen["failures"] and screen["freed"] is True
    assert screen["kind"]=="portraits" and screen["count"]==screen["total"]==len(batch)==41
    assert sorted(probe["details"]["delta"]["ids"])==sorted(old)
    rows=[]
    for t in records["items"]:
        r=source[t["id"]]
        assert r["eligible"] and r["character_id"]=="hiy"
        k=r["variant"]
        s,dx,dy=r["registration"]["transform"]
        width,height=r["body"]["size"]
        # The test sprite is top-aligned and centred horizontally at 1:1.
        left=720-width/2
        def box(x,y,w,h):
            return tuple(round(v) for v in (left+x,y,left+x+w,y+h))
        eyes=[box(*e["rect"]) for e in r["facial"]["eyes"]]
        mouth=box(*r["facial"]["mouth"]["rect"])
        bridge=box(546*s+dx,235*s+dy,28*s,22*s)
        trial="glass04" if k in eyelid_delta["edits"] else "glass02"
        def render(stage):
            path=captures/(k+"-"+str(stage)+".png")
            baseline=local/"glass02"/path.name
            chosen=local/trial/path.name
            assert digest(baseline)==old[r["id"]]["captures"][stage]
            assert digest(chosen)==digest(path),(k,stage,trial,"different frame")
            if stage==0:assert digest(baseline)==digest(path),(k,"changed original drawing")
            with Image.open(path) as image:
                assert image.size==(1440,1080)
                def patch(rect):
                    assert 0<=rect[0]<rect[2]<=image.width and 0<=rect[1]<rect[3]<=image.height
                    return np.asarray(image.crop(rect).convert("RGB"),dtype=np.int16)
                boxes=[patch(rect) for rect in [*eyes,mouth,bridge]]
            return digest(path),boxes
        frames=[render(j) for j in range(3)]
        parts=[f[1] for f in frames]
        def delta(n):
            def count(a,b):return int((abs(a-b).max(-1)>0).sum())
            return [count(parts[0][n],parts[j][n]) for j in (1,2)]
        changes=[delta(0),delta(1)]
        mouth_delta=delta(2)
        bridge_delta=delta(3)
        blue=[]
        for p in parts:
            a=p[3]
            blue.append(int(((a[:,:,2]-a[:,:,0]>=17)&(a[:,:,0]<185)&(a[:,:,1]<190)).sum()))
        assert min(blue)>0,(k,blue)
        assert (not t["donor"] and max(max(v) for v in changes)==0) or (t["donor"] and min(min(v) for v in changes)>0),k
        assert mouth_delta[1]>0,k
        assert mouth_delta==old[r["id"]]["mouth_change"]
        assert blue==old[r["id"]]["bridge_blue"]
        rows.append(dict(id=r["id"],state=t["decision"],trial=trial,eye_change=changes,
                         mouth_change=mouth_delta,bridge_change=bridge_delta,bridge_blue=blue,
                         captures=[f[0] for f in frames]))
    return dict(profile=records["profile"],lids=records["lids"],frames=3*len(rows),
                composition=digest(captures/"combined.json"),probe=digest(captures/"probe.json"),
                draw_count=screen["count"],draw_sha256=screen["screen_sha256"],items=rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    report=measurements()
    path=HERE/"glass05.json"
    data=tiny(report)+"\n"
    if args.save:write(path,data)
    assert data.encode("utf8")==path.read_bytes()
    print("frames",report["frames"],"sha",digest(path))
    print("minimum blue pixels",min(min(v["bridge_blue"]) for v in report["items"]),
          "retained",sum(bool(v["eye_change"][0][0]) for v in report["items"]))

