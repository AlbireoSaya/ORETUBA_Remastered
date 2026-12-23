"""Archive only the signed r09 sources, their seal, generation rules and review notes."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEST = ROOT / "archive/r09"
PIN = "0205fe70711809d47dba6f9a0190b2769cd53025e57b901e6873f0efe4d9c7ca"
digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
seal = ROOT / "seals/r09.json"
if ROOT.drive.upper() != "X:" or ROOT.name != "bridge" or digest(seal) != PIN:
    raise ValueError("wrong archive anchor")
record = json.loads(seal.read_bytes())
items = {"project/" + name: row["sha256"] for name, row in record["files"].items()}
items["seals/r09.json"] = PIN
for name in ["build.py", "check.py", "cases.py", "aya06.py", "production.txt", "接线约定.md", "接线与复测-r09.md"]:
    items[name] = None
for name, fingerprint in items.items():
    src, dst = ROOT / name, DEST / name
    if not dst.exists():
        if (ROOT / "seals/r10.json").exists() or (fingerprint and digest(src) != fingerprint):
            raise ValueError("archive incomplete or changed")
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("xb") as out:
            out.write(src.read_bytes())
        if digest(src) != digest(dst):
            raise ValueError(name)
    if fingerprint and digest(dst) != fingerprint:
        raise ValueError(name)
    print(name, digest(dst))
