"""G2 metadata and UI contract checks. No game execution, pixels or user files.
Run from the project root with python -B -I -X utf8 <this-file>.
"""
from pathlib import Path
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
import re
import sys

ROOT = Path.cwd().resolve()
UI = Path(__file__).resolve().parent
BASE = ROOT / "临时/Wingless-Hotfix-20261220/base/gallery"
T = ROOT / "临时/Wingless-Gallery-20261220"
DATA = ROOT / "成品/我们没有翅膀 重制版/formal_data"
MAPPING = UI.parent / "mapping"
PARSER = ROOT / "临时/Wingless-FullMotion-20261219/gateway/parser"
FILES = ("gallery.gd", "viewer.gd", "listen.gd")
if not (__debug__ and sys.dont_write_bytecode and sys.flags.isolated and UI.is_relative_to(ROOT)):
    raise SystemExit("use python -B -I -X utf8 in project root")
sys.path.insert(0, str(PARSER))
from gdtoolkit.parser import parser
parser._use_grammar_cache = False


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def checked(path, pin):
    assert digest(path) == pin, path.name
    return json.loads(path.read_bytes())


def grouped(rows):
    groups = defaultdict(list)
    for row in rows:
        m = re.fullmatch(r"([A-Z]+_?[0-9]+)([A-Z]{1,2})?", row["label"].upper())
        gid = row["id"] if not m else (row["kind"], m[1], tuple(row["sources"]), tuple(row["image"]["size"]), tuple(row["routes"]))
        groups[gid].append(row["id"])
    return groups


def module():
    files = UI / "project/gallery"
    assert sorted(p.name for p in files.iterdir()) == sorted(FILES)
    code = {}
    for name in FILES:
        code[name] = (files/name).read_text("utf8")
        parser.parse(code[name])
    gallery, viewer, listen = (code[name] for name in FILES)
    old = (BASE/"gallery.gd").read_text("utf8")
    for start, end in (("func _index_groups(", "# The official subclass"),
                       ("func _replay(", "func _on_picture("),
                       ("func _fullscreen(", None)):
        before = old.split(start)[1].split("func _collection(" if start == "func _index_groups(" else end or "\0")[0].strip()
        after = gallery.split(start)[1].split(end or "\0")[0].strip()
        assert before == after
    old_audio = (BASE/"listen.gd").read_text("utf8")
    assert listen.split("func _record(")[1] == old_audio.split("func _record(")[1]
    assert "const TRACK_HEIGHT=67" in listen and "TRACK_HEIGHT*TRACKS_IN_VIEW" in listen and 10*67 == 670
    index = gallery.split("func _index_album()")[1].split("func _collection")[0]
    assert index.index("_allowed.call(row)!=true:continue") < index.index("EventMap.gallery_capable(row)")
    assert "_resolve" not in index and "_resource_present" not in index
    assert "EventMap.gallery_capable" not in viewer
    assert "if _saved_list.get" in gallery and "edit.text.to_int()-1-int(_view().page)" in gallery
    assert "_highlights[row.id]=variant_id" in gallery and "item.variants[i].id==last" in gallery
    assert "D.start_focus(_restore_focus)" in gallery and "_viewer.revoked.connect(_revoke)" in gallery
    assert all(t not in gallery+viewer for t in ("save_png", "save_jpg", "ImageTexture.create", "Image.new()", "FileAccess.", "Image.load"))
    change = viewer.split("func _show(group:")[1].split("func _process(")[0]
    assert change.index("_detach()") < change.index("access.call(_row)") < change.index("_resolve.call(_row)") < change.index("_bind_motion()")
    assert "gallery_state(_picture)" in viewer and "gallery_stop(_picture)" in viewer
    assert "owner_page._allowed_card(current)==true and owner_page._resource_present(current)==true" in viewer
    assert "if _items.size()<2:return" in viewer and "var multi:=count>1" in viewer
    assert "1.,4." in viewer and "anchor-(anchor-_pan)*(_zoom/prior)" in viewer
    assert "if count<2:return" in gallery
    return {name: {"base": digest(BASE/name), "revision": digest(files/name), "bytes": (files/name).stat().st_size} for name in FILES}


def catalogue():
    records = checked(DATA/"gallery-catalog/index.json", "77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059")["pictures"]
    age = checked(DATA/"age-rating-r01.json", "550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf")
    seals = json.loads((MAPPING/"seal.json").read_bytes())["files"]
    for name, pin in seals.items():
        assert digest(MAPPING/"project"/name) == pin
    links = checked(MAPPING/"project/motion/events/links.json", seals["motion/events/links.json"])
    active = set(links["gallery"])
    approved = set(age["all_ages_gallery_entries"])-set(age["gallery_entries"])
    assert active <= approved and len(records) == 1159 and len(active) == 229
    safe = [r for r in records if r["id"] in approved]
    assert len(safe) == len(approved) == 940
    groups = grouped(safe)
    assert (len(grouped(records)), len(groups)) == (750,688)
    assert max(map(len,groups.values())) == 9
    mixed = {g for g,v in groups.items() if active.intersection(v) and set(v)-active}
    assert len(mixed)==4
    counts = Counter()
    for r in safe:
        key = r["id"]
        if key not in active:
            continue
        counts[r["kind"]] += 1
        link = links["gallery"][key]
        assert link["kind"] == r["kind"] and link["image"] == r["image"]
        assert links["gallery_scope"][key] == {k:v for k,v in r.items() if k not in ("id","image","kind")}
    assert counts == {"cg":221,"background":8}
    # Independently model all access masks within each real age-cleared group.
    masks = 0
    for rows in groups.values():
        for mask in product([False,True], repeat=len(rows)):
            accepted = [r for r,passed in zip(rows,mask) if passed]
            dynamic = [r for r in accepted if r in active]
            assert set(dynamic)==set(accepted)&active and len(dynamic)==len(set(dynamic))
            for row in dynamic:
                assert accepted[accepted.index(row)] == dynamic[dynamic.index(row)]
            masks += 1
    ordered = [[r for r in rows if r in active] for rows in groups.values() if active.intersection(rows)]
    assert len(ordered)==138
    # Merge against G4's read-only trace if supplied. Preserve the exact
    # candidate identity. A replay from an earlier version is not a retest.
    sweep = T/"qa/sweep01/motion/result.json"
    evidence = {}
    if sweep.is_file():
        raw = checked(sweep,"e745c839981b0d391de18d8aef84f79745d57edd624ee590e12e69db7d0b4ef8")
        assert not raw["errors"] and all(raw["checks"].values())
        rows = raw["measurements"]
        expectation = [(g,n,k) for g,batch in enumerate(ordered) for n,k in enumerate(batch)]
        assert [(x["group"],x["variant"],x["id"]) for x in rows] == expectation
        assert all(x["ok"] and x["retired"] and x["state"]=="playing" and x["first_visible"] for x in rows)
        evidence = {"artifact":"preview03/sweep01", "result":digest(sweep), "confirmed_in_order":len(rows)}
    return {"mapping":seals,"ordinary":len(safe),"groups":len(groups),"dynamic":counts,"dynamic_groups":len(ordered),"mixed":len(mixed),"synthetic_masks":masks,"external_sweep":evidence}


def dimensions():
    for w,h in ((640,480),(1280,960),(1440,1080),(1920,1080)):
        scale=min(w/1280,h/960)
        dx,dy=(w-1280*scale)*.5,(h-960*scale)*.5
        assert 0<=dx<=w/2 and 0<=dy<=h/2
        assert 49+314*2+298 < 980 < 991 and 182+228.5*2+212.5 < 872
        assert 991+240<=1280 and 171+684<=872 and 894+44<=960
        assert dx+1231*scale<=w and dy+938*scale<=h
        for groups,differences,mixed,dynamic in product([False,True], repeat=4):
            if mixed and not differences:
                continue
            width=380+180*groups+192*differences+135*(dynamic or mixed)+123*mixed
            assert width<=1010 and 640-width/2>0
            assert 11+(width-380)+305+43 < width
        assert 875+59<=960 and 810+53<875 and 595+264<875
    pages=0
    for size in (1,9,10,27,138,276,688,750):
        count=(size+8)//9
        for current,requested in product(range(count),range(1,count+1)):
            assert current+(requested-1-current)==requested-1
            pages+=1
    return {"page_pairs":pages,"logical_canvas":[1280,960],"layout_model_only":True}


out = {"scope":"metadata, mirrored arithmetic and GDScript grammar only","module":module(),"catalogue":catalogue(),"geometry":dimensions()}
print(json.dumps(out,indent=2,ensure_ascii=False))
