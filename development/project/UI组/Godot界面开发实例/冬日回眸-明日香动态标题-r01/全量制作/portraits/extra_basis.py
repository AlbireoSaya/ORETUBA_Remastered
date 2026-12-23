"""Read the formally selected whole/replace-RGBA recipes. No runtime textures are emitted."""
from extract import *
import io
EXTRA=CATALOG.with_name("portraits.extra.jsonl")
CANDIDATES=list(read_rows(EXTRA))
PRELUDE=list(read_rows(CATALOG.with_name("portraits.prelude.jsonl")))
EX={r["id"].split(":",1)[1]:r for r in CANDIDATES if r["eligible"]}

PRE={r["id"].split(":",1)[1]:r for r in PRELUDE if r["eligible"]}
ALL_EXTRA={**EX,**PRE}

def load_piece(p):
    assert p["eligible"]
    path=ROOT / p["file"]
    assert path.resolve().is_relative_to(ROOT.resolve())
    raw=path.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==p["sha256"],p["id"]
    im=Image.open(io.BytesIO(raw)).convert("RGBA")
    assert list(im.size)==p["size"]
    return im

def read_extra(r):
    assert r["eligible"] and (not r["rated_scene_count"] or (
        r["script_scene_count"] > r["rated_scene_count"] and
        r["id"] in {"portrait:extra_asu_006_v499","portrait:extra_asu_012_v1157"}))
    if r.get("file"):return load_piece(r)
    assert r["geometry"]["runtime_replace_mode"]=="replace_rgba_without_alpha_blend"
    base,*parts=r["parts"]
    assert base["op"]=="base" and base["offset"]==[0,0]
    image=load_piece(base)
    for p in parts:
        assert p["op"]=="replace"
        tile=load_piece(p)
        x,y=p["offset"]
        assert 0<=x<x+tile.width<=image.width and 0<=y<y+tile.height<=image.height
        # Exact renderer semantics. Pasting with a mask here would incorrectly blend eyelids.
        image.paste(tile,(x,y))
    assert list(image.size)==r["size"]
    return image

def original_name(r):
    return Path(r["selected_name"]).stem.lower().removeprefix("st_")

def family_for(r):
    name=original_name(r)
    if name[:5] in NP_SETS:return NP_SETS[name[:5]]
    f=re.sub(r"(?<=\d)[a-z]$","",name)
    if r["source"]=="OTV" and f=="aki03":return "aki04"
    if f=="mis01":return "mis01v"
    if r["source"]=="OTV" and f in {"miy02","miy07"}:return "miy07" if f=="miy02" else "miy02"
    return f
if __name__=="__main__":
    for k,r in EX.items():
        try:im=read_extra(r)
        except Exception as e:print("Error",k,str(e))
    print("Checked",len(EX),collections.Counter(family_for(r) for r in EX.values()))

