"""Recover exactly one c43a-declared, previously omitted JPEG, with no catalog edits."""
from pathlib import Path
from PIL import Image
import hashlib, json
ROOT = Path(__file__).resolve().parents[6]
T = ROOT / "临时/翼重制攻坚-20261212/runtime"
C43 = ROOT / "成品/我们没有翅膀_Godot试玩"
KEY = "70c1dcd94e0f179f2b1af933fe83134a3d31145df67a0cd95bcde3dc0e6ad149"
URI = f"media/70/{KEY}.jpg"
F = "formal_data/" + URI
TABLE = C43 / "formal_data/presentation-media/OT-db35a0f2604dd6100bd103eb.json"
legacy = ROOT / "临时/OT旧档恢复-r19" / F
rows = json.loads(TABLE.read_text("utf8"))
proof = [x for x in rows if x["reference"].get("step_id") in ["g08:ot_s01_03b:bg[0]", "g08:ot_s01_03b:stage[1]"]]
assert len(proof)==2
for row in proof:
    assert row["files"] == {"main": "res://"+URI}
    assert row["reference"]["product_asset"] == "legacy_game:story_assets/bg__bg_black.jpg"
    assert (row["reference"]["source"], row["reference"]["scene"]) == ("OT", "s01_03b.sob")
    assert row["geometry"]["raster_size"] == [2560,1440] and row["operation"] == "file"
    assert row["reason"] == "explicit_product_fallback" and row["status"] == "staged"
assert not (C43 / F).exists()
body = legacy.read_bytes()
assert len(body) == 43484 and hashlib.sha256(body).hexdigest() == KEY
with Image.open(legacy) as image:
    assert image.size == (2560,1440) and image.format == "JPEG"
    raster = image.convert("RGBA")
    assert raster.getextrema() == ((0,0),(0,0),(0,0),(255,255))
out = T / "sidecars" / F
out.parent.mkdir(parents=True, exist_ok=True)
if not out.is_file():
    with out.open("xb") as f:
        f.write(body)
assert out.read_bytes() == body
report = dict(original=str(legacy.relative_to(ROOT)),sha256=KEY,bytes=len(body),
              rgba=hashlib.sha256(raster.tobytes()).hexdigest(),extrema=raster.getextrema(),
              declared_by=str(TABLE.relative_to(ROOT)),contract=hashlib.sha256(TABLE.read_bytes()).hexdigest(),
              media=proof,destination=F)
check=T/"legacy-03b-black.json"
if not check.exists():
    with check.open("x",encoding="utf8",newline="\n") as f:
        json.dump(report,f,indent=2,ensure_ascii=False)
assert check.read_text("utf8")==json.dumps(report,indent=2,ensure_ascii=False)
print(KEY, len(body), len(proof))
