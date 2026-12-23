"""Archive only the signed r08 pair, their seal, generation rules and review notes."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEST = ROOT / "archive/r08"
PIN = "933f4ef419065e6b93185a5c70aa073f4d3b7ebd5793036b6a9570c461744af4"
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
seal = ROOT / "seals/r08.json"
if ROOT.drive.upper() != "X:" or ROOT.name != "bridge" or digest(seal) != PIN:
    raise ValueError("wrong archive anchor")
record = json.loads(seal.read_bytes())
items = {"project/" + name: row["sha256"] for name, row in record["files"].items()}
items["seals/r08.json"] = PIN
for name in ["build.py", "check.py", "cases.py", "aya06.py", "production.txt", "接线约定.md", "接线与复测-r08.md"]:
    items[name] = None
for name, fingerprint in items.items():
    src, dst = ROOT / name, DEST / name
    if not dst.exists():
        if (ROOT / "seals/r09.json").exists() or (fingerprint and digest(src) != fingerprint):
            raise ValueError("archive incomplete or changed")
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("xb") as out:
            out.write(src.read_bytes())
        if digest(src) != digest(dst):
            raise ValueError(name)
    if fingerprint and digest(dst) != fingerprint:
        raise ValueError(name)
    print(name, digest(dst))
