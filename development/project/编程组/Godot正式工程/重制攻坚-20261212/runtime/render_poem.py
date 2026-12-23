"""Typeset changed opening captions with the original approved project renderer.
No background, CG, or source raster is edited. The release uses sibling media.
"""
from pathlib import Path
import csv, hashlib, io, json, runpy, sys
HERE = Path(__file__).resolve().parent
WORK = HERE.parents[3]
ROOT = WORK.parents[1]
T = ROOT / "临时/翼重制攻坚-20261212/runtime"
OUT = T / "sidecars/formal_data"
BASE = ROOT / "成品/我们没有翅膀_Godot试玩/formal_data"
MASTER = WORK / "资源组/修正/全剧情重译-20261212/总览/开场诗逐图校勘.tsv"
ART = ROOT / "临时/开场诗汉化-20261206/art/render_poem.py"
TABLE = "ot-opening-zh-cn-r01.json"

def sha(payload):
    return hashlib.sha256(payload).hexdigest()

def dump(path, contents):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(contents, ensure_ascii=False, indent=2)+"\n",encoding="utf-8",newline="\n")

def main():
    art = runpy.run_path(str(ART))
    docs = json.loads((BASE/TABLE).read_bytes())
    source = art["load_json"](art["SOURCE"])
    assert docs["source_sha256"] == source["original_sob_sha256"]
    rows = list(csv.DictReader(io.StringIO(MASTER.read_text("utf-8-sig")), delimiter="\t"))
    assert len(rows) == len(docs["rows"]) == len(source["rows"]) == 40
    font_px = round(art["FONT_PX"]*art["WORK_SCALE"])
    font, quotes = [art["ImageFont"].truetype(art[k], font_px) for k in ("FONT","QUOTE_FONT")]
    assert font.getname() == ("Slideqiuhong","Regular")
    needed = art["verify_font"](font, quotes, [row["译文候选"] for row in rows])
    prog = T.parent/"script/sidecars/formal_data/manuscript-r01/poem.json"
    compiled = json.loads(prog.read_bytes())["rows"] if prog.is_file() else {}
    audit = {}
    new = []
    for row, item, original in zip(rows,docs["rows"],source["rows"],strict=True):
        text = row["译文候选"]
        name = row["art"]
        assert item["source_pc"] == int(row["pc"]) == original["pc"]
        assert item["original_art"] == original["original_art"] == name
        if compiled:
            assert compiled[name]["text"] == text and compiled[name]["source_pc"] == item["source_pc"]
        cue = name.removeprefix("ot_op_").removesuffix(".png")
        if item["text"] == text:
            raw = (BASE/item["media_uri"].removeprefix("res://")).read_bytes()
            assert sha(raw) == item["sha256"] and len(raw) == item["bytes"]
        else:
            tile, top = art["render"](text, font, quotes)
            box = art["position_for"](cue, original["native_rect"], tile, top)
            stream = io.BytesIO()
            tile.save(stream, format="PNG", optimize=True)
            raw = stream.getvalue()
            digest = sha(raw)
            part = Path("media",digest[:2],digest+".png")
            if not (BASE/part).is_file():
                (OUT/part).parent.mkdir(parents=True,exist_ok=True)
                (OUT/part).write_bytes(raw)
            item.update(text=text, native_rect=box, raster_size=list(tile.size), sha256=digest,
                        bytes=len(raw), media_uri="res://"+part.as_posix())
            new.append(name)
        with art["Image"].open(io.BytesIO(raw)) as raster:
            assert raster.mode == "RGBA" and list(raster.size) == item["raster_size"]
            audit[cue] = dict(item,alpha_bounds=list(raster.getchannel("A").getbbox()))
    gap = art["verify_geometry"](audit)
    report = {"glyphs":needed,"changed":new,"source":sha(MASTER.read_bytes()),
              "font":art["digest"](art["FONT"]),"renderer":art["digest"](ART),
              "compiled":sha(prog.read_bytes()) if compiled else None,"minimum_gap":gap,"rows":audit}
    assert len(new) == 7
    dump(T/"poem-check.json",report)
    docs["art_manifest_sha256"] = art["digest"](T/"poem-check.json")
    dump(OUT/TABLE,docs)
    print("poem",len(rows),"changed",new,"minimum_gap",gap,"compiled",bool(compiled))
if __name__ == "__main__":
    main()
