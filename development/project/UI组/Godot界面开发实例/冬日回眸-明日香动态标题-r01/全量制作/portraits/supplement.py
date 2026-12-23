"""Calibrate the additional full-frame source choices and original component recipes."""
from align_extra import *
from produce import record,qa,summarize
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor

EX_IDS=json.loads((HERE/"extra_references.json").read_text("utf8"))
assert sorted(EX)==EX_IDS
# Numbered on the checked, registered head contacts. Overridden when the nearest
# appearance has a different aperture, pupil state or a different costume.
CLOSED_EXTRA={5,6,12,16,18,27,37,45,54,72,74,78,90,93,107,120,125,127,140,145,153,155,160,161,164,165,168,174,175,181}
NARROW_EXTRA={0,1,24,25,26,30,39,40,41,46,56,58,59,67,83,84,85,101,103,108,115,117,122,124,128,131,133,148,149,150,151,158,171,177,179,180}
SYMBOL_EXTRA={4,7,96,111,119,178,190,191}
KAZ_LIPS={
    # Absolute grid on the armor head, including the angled smile and clenched teeth.
    "kaz05b":(14,136,105,190,.91,.34),"kaz05h":(23,147,102,179,.53,.23),
    "kaz05c":(15,142,101,193,.82,.32),"kaz05f":(18,137,106,196,1,.32),
    "kaz05e":(47,157,94,178,0,-.18),"kaz05":(31,155,95,174,0,.21),
    "kaz05a":(25,155,100,176,.5,.10),"kaz05g":(48,165,88,178,.51,.03),
    "kaz05i":(50,168,86,180,.52,.05),"kaz05d":(39,162,95,177,0,-.02),
}
# These are separate source-pose occurrences. In the cropped NP views the
# full-body sibling and hand contour distinguish the near-identical face crops.
LOOKUP={4:"aki04n",10:"asu02g",12:"asu05n",13:"asu08g",26:"asu_a12l",27:"asu_a11l",
        28:"asu_a12l",53:"asu03m",59:"asu03l",69:"asu_d11l",75:"asu08i",
        105:"hiy05l",114:"hiy05l",116:"hiy03i",119:"hiy_c15l"}

def decision(k,r):
    row=ALL_EXTRA[k]
    if k in PRE:
        ref=original_name(row)
        reason="前奏诗深肤调色原画" if k.startswith("extra_pre_kur") else "前奏诗原生独立画幅"
    elif r["family"]=="kaz05":
        name=original_name(row)
        ref=ARMOR[0 if name in ("kaz05b","kaz05h") else 1 if name in ("kaz05c","kaz05f") else 2]
        reason="甲胄与披风独立原画"
    else:
        i=EX_IDS.index(k)
        ref=LOOKUP.get(i,r["near"])
        reason={"s":"独立全身图及表情差分","l":"独立近景表情","v":"独立掌机画幅"}.get(r["mode"],"独立原身画幅及表情")
        if row.get("parts"):reason+="，按原底图和替换块组合"
    return dict(id=row["id"],source=row["source"],asset_key=row["asset_key"],decision="include",alias_of="",
                reason=reason,pose_reference=ref,representation=row["representation"],size=row["size"],
                transform=r["tr"],rgba_sha256=r["rgba"],torso_error=r.get("torso"),
                face_error=r.get("face"),edge_error=r.get("edge"),nearest=r.get("near",""))

def attach(k,r,entry):
    ref=entry["pose_reference"]
    row=ALL_EXTRA[k]
    if r["family"]=="kaz05":
        r["cluster"]=ref
        r["native_height"]=1192
        a,b,x,y,opening,angle=KAZ_LIPS[original_name(row)]
        c=dict(face=k,manual_fid=-1,offset=[0,0],lip=[a,b-117,x,y-117,opening,angle])
        c["eye_boxes"]=((25,52,71,95),(101,80,144,118))
        if original_name(row)=="kaz05":c["eye_boxes"]=((28,53,70,95),(101,79,144,117))
    else:
        assert REG[ref]["family"]==r["family"],(k,r["family"],ref,REG[ref]["family"])
        r["cluster"]=REG[ref]["cluster"]
        c=deepcopy(CENSUS[ref])
    if k in EX:
        i=EX_IDS.index(k)
        c["state"]="closed" if i in CLOSED_EXTRA else "narrow" if i in NARROW_EXTRA else "symbol" if i in SYMBOL_EXTRA else "open"
        # The inserted face variant is named by its own source, even when the
        # head placement and eyelid span can be transferred from a shared seed.
        if "manual_fid" not in c:c["manual_fid"]=-1
        c["face"]=k
        if i==126:
            c["lip"]=[11,22,95,75,.88,.35]
            c["eye_boxes"]=((62,14,106,58),(139,48,176,87))
        if i==137:c["lip"]=[21,33,97,66,.82,.03]
        if i in (115,117):c["lip"]=[46,48,82,58,0,-.2]
    else:
        name=original_name(row)
        if name in ("eri01b","eri02b","eri03b"):c["lip"]=[44,37,78,68,.98,-.03]
        if name in ("eri02f","eri03f","eri03k"):c["lip"]=[44,36,81,68,1,.01]
        if name=="hiy03":c["lip"]=[47,41,75,50,0,-.14]
        if name=="hiy03f":c["lip"]=[44,36,80,69,1,-.14]
    return c

# Left eye is interrupted by the same diagonal forelock on all six armor
# expressions. The measured trace follows the lashes on either side of it.
# Grid origin is the armor head's (525, 142.5) in native HD coordinates.
ARMOR_LIDS={
    129:((55,95,13,14),[85,76,70,71,74,77,82,89,96],[113,116,119,121,122,123,120,113,101]),
    130:((54,94,9,10),[87,78,75,76,78,81,86,92,98],[109,112,114,116,117,118,117,110,103]),
    132:((55,92,15,17),[91,81,73,74,76,80,85,92,101],[112,114,116,117,119,119,116,111,106]),
    134:((52,99,13,16),[93,82,74,74,77,80,85,94,104],[117,121,124,127,128,127,124,117,108]),
    135:((66,96,15,15),[89,83,79,80,82,85,89,94,101],[111,114,117,119,120,120,117,112,105]),
    136:((49,98,14,15),[89,83,80,81,82,85,89,95,104],[111,115,117,118,119,119,116,111,108]),
}

def trace_armor(result,idx):
    s,x,y=result["registration"]["transform"]
    x+=s*525;y+=s*142.5
    eye=result["facial"]["eyes"][0]
    pupil,hi,lo=ARMOR_LIDS[idx]
    upper=[round(y+s*v,2) for v in hi];lower=[round(y+s*v,2) for v in lo]
    iris=fmt((x+s*pupil[0],y+s*pupil[1],s*pupil[2],s*pupil[3]))
    eye.update(rect=fmt((x+33*s,min(upper),57*s,max(lower)-min(upper))),upper=upper,lower=lower,
               iris=iris,blink=True,gaze=False,trace_quality="measured",trace_origin="manual_grid")

def generate():
    d=json.loads((TEMP/"extra-measured.json").read_text("utf8"))
    assert sorted(d)==sorted(ALL_EXTRA)
    assert len({v["rgba"] for v in d.values()})==len(d)
    assert not ({tuple(v["size"]) for v in ALL_EXTRA.values()} & {tuple(v["size"]) for v in META.values()})
    decisions=[decision(k,d[k]) for k in d]
    def emit(entry):
        k=entry["id"].split(":",1)[1]
        r=d[k]
        m=ALL_EXTRA[k]
        c=attach(k,r,entry)
        im=read_extra(m)
        assert hashlib.sha256(im.tobytes()).hexdigest()==entry["rgba_sha256"]
        result=record(k,r,c,m,im)
        if k in EX and EX_IDS.index(k) in ARMOR_LIDS:trace_armor(result,EX_IDS.index(k))
        result["source_variant"]=original_name(m)
        result["representation"]=m["representation"]
        return result
    with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(emit,decisions))
    write(TEMP/"extra.json",tiny(rows))
    write(TEMP/"selection.jsonl","".join(tiny(row)+"\n" for row in decisions))
    print(tiny(summarize(rows)))
    issues=[]
    for r in rows:
        b=r["body"]
        if abs(b["pivot"][1]-b["size"][1])<.21:b["pivot"][1]=b["size"][1]
        try:qa(r)
        except AssertionError as e:issues.append((r["id"],str(e)[:120]))
    print("QA",len(issues),issues[:16])
    assert not issues
if __name__=="__main__":generate()
