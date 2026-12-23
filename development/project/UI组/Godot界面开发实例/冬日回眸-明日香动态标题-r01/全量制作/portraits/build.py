"""Produce the Godot portrait parameters. No art is copied, painted or re-encoded."""
from portrait_basis import *
from hero import SPECIAL, assemble
import sys
sys.path.insert(0,str(HERE.parent/'faces'))
from lid_trace import refine

def identifiers():
    if CATALOG.exists():
        return {r["variant"]:r for r in read_rows(CATALOG)}
    # Permits a standalone sample run during catalogue generation.
    codes = {}
    for g in read_rows(GROUPS):
        for card in g["reference_cards"]:
            for m in card["original_members"]:
                codes[(m["source"],Path(m["name"]).stem.lower())] = (g,card,m)
    rows = {}
    for k in SPECIAL:
        a = ASSETS[k]
        source = a["选中源"].upper()
        stem = Path(a["选中原名"]).stem.lower()[len(source)+1:]
        g,card,m = codes[source,stem]
        rows[k] = dict(id="portrait:"+k,source=source,asset_key=m["key"],
                    sources=sorted({x["source"] for x in card["original_members"]}),
                    actor=g["character"], character_id=g["character_id"],group=g["number"],
                    eligible=True)
    return rows

def transform(data, tr):
    s,x,y=tr
    def num(i):return round(float(i),2)
    def scale(p): return [num(i*s) for i in p]
    def point(p): return [num(x+p[0]*s),num(y+p[1]*s)]
    def rect(p): return point(p[:2])+scale(p[2:])
    b = data["body"]
    for k in ("head","neck","waist","pivot"):
        b[k] = point(b[k])
    b["shoulders"] = [point(p) for p in b["shoulders"]]
    b["scale"] = round(b["scale"]/s,7)
    for h in b["hands"]:
        h.update(center=point(h["center"]),radius=scale(h["radius"]))
    for h in b["hair"]+b["cloth"]:
        h.update(root=point(h["root"]),tip=point(h["tip"]),width=num(h["width"]*s))
    if "facial" not in data:return
    f = data["facial"]
    if f["mouth"]: f["mouth"]["rect"] = rect(f["mouth"]["rect"])
    for e in f["eyes"]:
        for k in ("rect","iris","brow"):
            if e.get(k):e[k] = rect(e[k])
        for k in ("upper","lower"):
            if e.get(k):e[k] = [num(y+v*s) for v in e[k]]

def finish(k,meta,data,im,tr):
    assert meta["eligible"] and data["character_id"]==meta["character_id"], k
    transform(data,tr)
    refine(data["facial"],im)
    a,b,c,d = im.getbbox()
    data["body"].update(size=list(im.size),bounds=[a,b,c-a,d-b])
    data.update({n:meta[n] for n in ("id","source","asset_key","sources","actor","character_id","group")})
    data.update(eligible=True,variant=k)
    return data

def pilot(meta):
    rows,checks = [],[]
    for k in SPECIAL:
        im = read_hd(k)
        data = assemble(k)
        tr = (1,0,0)
        if k in ("asu02d","asu02g","asu02i","asu02l"):
            tr,e,controls = map_anchors(k,im)
            assert e<25 and max(max(abs(x),abs(y)) for x,y,_ in controls.values())<=1, k
            checks.append(dict(id=k,local_offsets=controls,transform=tr,edge_error=e))
        rows.append(finish(k,meta[k],data,im,tr))
    return rows,checks

def main():
    assert digest(STUDY/"证据/明日香直切/冻结清单.sha256")==CUT
    meta = identifiers()
    rows,checks = pilot(meta)
    assert json.loads((HERE/"asu02-registration.json").read_bytes())==json.loads(tiny(checks))
    print("The pilot is a read-only regression check. Only publish.py can publish the full set.")
    print("portraits",len(rows),"IDs",len({r["id"] for r in rows}),"poses",len({r["pose_id"] for r in rows}))

if __name__=="__main__":
    main()
