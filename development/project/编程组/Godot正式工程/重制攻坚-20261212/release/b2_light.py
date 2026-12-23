"""B2 drop-in headless overlay runner. Evidence stays in T/B2/<owner>/light."""
from pathlib import Path
import light
from common import W, T, require

B2 = T / "B2"
OWNERS = (*light.OWNERS, "audio", "type")

def changes(names):
    project, side = {}, {}
    for owner in ("core" if s == "reader" else s for s in names):
        require(owner in OWNERS, f"Unknown package {owner}")
        new = B2 / owner / "sidecars"
        # Script emits the whole manuscript again. Other packages may add
        # sidecars, but two producers may never supply the same path.
        old = T / owner / "sidecars"
        layers = [(W/owner/"project", project), (W/owner/"sidecars", side), (new, side)]
        if owner != "script" or not (new / "formal_data/manuscript-r01").is_dir():
            layers.append((old, side))
        for root, files in layers:
            if not root.exists():
                continue
            require(root.resolve() == root and root.is_dir(), f"Aliased source {root}")
            for path in root.rglob("*"):
                require(not path.is_symlink() and not path.is_junction(), f"Unexpected link {path}")
                if path.is_dir():
                    continue
                key = path.relative_to(root).as_posix()
                require(key not in files and ".godot" not in path.parts, f"Duplicate or generated path {key}")
                files[key] = path
    return project, side

if __name__ == "__main__":
    light.T, light.OWNERS, light.changes = B2, (*OWNERS, "reader"), changes
    light.main()

