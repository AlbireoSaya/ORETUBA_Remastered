"""Restore only the 15 declared OT stage readings observed in the two route probes."""
import hashlib, json
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parents[6]
T = ROOT / "临时/翼重制攻坚-20261212/runtime"
C43 = ROOT / "成品/我们没有翅膀_Godot试玩/formal_data"
BASE = ROOT / "成品/我们没有翅膀——格雷塔迦露德与柳木原/game/story_assets"
R19 = ROOT / "临时/OT旧档恢复-r19/formal_data"
LOGS = ("test-kmnujism", "test-5wz612rh")
ALLOWED = {"bg__bg_white.jpg","bg__bg_black.jpg","chr__ai_01.png","chr__miy05b.png","chr__asu05b.png"}
digest=lambda data:hashlib.sha256(data).hexdigest()
wanted,proof,files,logs={},{},{},{}
for test in LOGS:
    log=T.parent/"finale/light"/test/"test.log"
    logs[test]=digest(log.read_bytes())
    lines=[json.loads(s.split(" ",2)[2]) for s in log.read_text("utf8").splitlines() if
        s.startswith("WARNING: 正式演出取件 ") and "explicit_product_fallback" in s]
    assert len(lines)==(8 if test==LOGS[0] else 9)
    for line in lines:
        cue=line["location"]
        assert cue["source"]=="OT" and line["kind"]=="image"
        identity=(cue["scene"],line["media"]["product_asset"])
        assert wanted.setdefault(cue["step"],identity)==identity
assert len(wanted)==15
for table in sorted((C43/"presentation-media").glob("OT-*.json")):
    wire=table.read_bytes()
    if not any(k.encode() in wire for k in wanted):continue
    for row in json.loads(wire):
        r=row["reference"]
        k=r["step_id"]
        if k not in wanted:continue
        scene,product=wanted[k]
        assert k not in proof and r["scene"]==scene and r["source"]=="OT" and r["product_asset"]==product
        label=product.removeprefix("legacy_game:story_assets/")
        assert label in ALLOWED and row["kind"]=="image" and row["operation"]=="file"
        assert row["reason"]=="explicit_product_fallback" and row["status"]=="staged"
        body=(BASE/label).read_bytes()
        sha=digest(body)
        uri=f"media/{sha[:2]}/{sha}{Path(label).suffix}"
        assert row["files"]=={"main":"res://"+uri} and (R19/uri).read_bytes()==body
        assert not (C43/uri).exists()
        with Image.open(BASE/label) as image:
            image.load()
            assert image.format==("PNG" if label.endswith(".png") else "JPEG")
            assert list(image.size)==row["geometry"]["raster_size"]
            raster=image.convert("RGBA")
            if label=="bg__bg_white.jpg":
                assert raster.getextrema()==((255,255),)*4
            if label=="bg__bg_black.jpg":
                assert raster.getextrema()==((0,0),(0,0),(0,0),(255,255))
            files[label]=dict(sha256=sha,bytes=len(body),uri=uri,size=image.size,rgba=digest(raster.tobytes()))
        proof[k]=dict(file=table.name,table_sha256=digest(wire),contract=row)
assert set(files)==ALLOWED and set(proof)==set(wanted)
for label,receipt in files.items():
    out=T/"sidecars/formal_data"/receipt["uri"]
    out.parent.mkdir(parents=True,exist_ok=True)
    body=(BASE/label).read_bytes()
    if not out.exists():
        with out.open("xb") as f:f.write(body)
    assert out.read_bytes()==body and digest(body)==receipt["sha256"]
report=T/"route-legacy-raster.json"
record=json.dumps(dict(logs=logs,proof=proof,files=files),indent=2,ensure_ascii=False)
if not report.exists():
    with report.open("x",encoding="utf8",newline="\n") as f:f.write(record)
assert record==report.read_text("utf8")
print(len(proof), len(files), sum(x["bytes"] for x in files.values()))
