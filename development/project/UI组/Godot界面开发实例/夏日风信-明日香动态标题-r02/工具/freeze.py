"""Produce a portable manifest once an isolated export and its source are pinned."""
from private import EVIDENCE_ROOT, STUDY, TEMP, PACKAGE, source, check, digest, json
import sys

def freeze(label):
    log = TEMP / label
    start = json.loads((log / "launch.json").read_bytes())
    result = json.loads((log / "result.json").read_bytes())
    src = source()
    check(start["mode"] == "export" and result["terminal"]["returncode"] == 0
          and not result["errors"], "export must pass")
    check(src == start["before"] == result["after"], "source differs from export input")
    check({p.name for p in PACKAGE.iterdir()} == {"AsukaMotion.exe", "AsukaMotion.pck",
          "Studio-OFL.txt", "Godot-LICENSE.txt", "Godot-COPYRIGHT.txt"}, "Incomplete package")
    manifest = {"project/" + k: v for k, v in src.items()}
    for f in sorted(PACKAGE.iterdir()):
        check(f.resolve() == f and f.is_file(), f)
        checksum = digest(f)
        if f.name in result["package"]:
            check(checksum == result["package"][f.name], f)
        manifest["Windows/" + f.name] = checksum
    target = EVIDENCE_ROOT / "证据/冻结清单.sha256"
    target.parent.mkdir(exist_ok=True)
    data = "".join(f"{sha}  {rel}\n" for rel, sha in sorted(manifest.items())).encode()
    if target.exists():
        check(target.read_bytes() == data, "An earlier freeze exists")
    else:
        target.write_bytes(data)
    print(target, len(manifest), digest(target), result["package"])

if __name__ == "__main__":
    freeze(sys.argv[1])
