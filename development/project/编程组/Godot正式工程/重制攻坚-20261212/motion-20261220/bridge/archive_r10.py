"""Additive, byte-exact copy of the last r10 bridge, test tools and evidence references."""
from hashlib import sha256
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
DEST = ROOT / "archive/r10"
PIN = "010ef0accb91832baacba05ab0732a4f11cfa5cafb0a6ed7a62c433f56e8afc7"
WORK = {
    "build.py": "788897193550ef7021cef0e0a3e9b6b0f15621fd4507f69c8699967de7c68fc1",
    "check.py": "85e54e1b99a3271d2957551f488ad6a6e2143c6b35cf3bc6b000fe0e9dc5e14f",
    "cases.py": "6fc1957d05420af1efef87ed105cded8a39b4647a4a92cdbdfe5988de92990d4",
    "aya06.py": "2a336c8ce6c41937b3749c81695b6aef6759c753fc70be0735ee4755259f673b",
    "production.txt": "f428966e2c864aaba754b40c8fe2d189a17c65b3a08dea2b437c18b01cbeb208",
    "接线与复测-r10.md": "acd26bcb0d9cdb85b1710fbcdb4a5b998aa7a3cfc54765938a71226bc118698b",
    "接线约定.md": "70c2dbe4c2268b6a0f977fef0f30fb542b27f92f6c9e87cbc9e09c54934ae833",
    "seals/r10.json": PIN,
}


def checked(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError(str(path))
    return raw


def backup(create=False):
    if ROOT.drive.upper()!="X:" or ROOT.name!="bridge" or not DEST.resolve().is_relative_to(ROOT):
        raise ValueError("unexpected archive destination")
    seal = json.loads(checked(ROOT/"seals/r10.json",PIN))
    items = WORK | {"project/"+key:meta["sha256"] for key,meta in seal["files"].items()}
    missing = [name for name in items if not (DEST/name).is_file()]
    if missing:
        if not create or (ROOT/"seals/r13.json").exists():
            raise ValueError("missing original r10 materials")
        copies = {k:checked(ROOT/k,v) for k,v in items.items()}
        for key in missing:
            dst=DEST/key
            if not dst.resolve().is_relative_to(DEST):
                raise ValueError("invalid archive path")
            dst.parent.mkdir(exist_ok=True,parents=True)
            with dst.open("xb") as f:
                f.write(copies[key])
    return sum(len(checked(DEST/k,v)) for k,v in items.items())


if __name__=="__main__":
    print("r10", PIN, "archived bytes", backup(True))
