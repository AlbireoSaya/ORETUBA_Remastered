"""Offline OT migration integrity and shared-resource readiness audit."""
from pathlib import Path
import argparse
import hashlib
import json
import re

HERE = Path(__file__).resolve().parent

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check():
    profile = json.loads((HERE / "profile-r01.json").read_text(encoding="utf-8"))
    mapping = json.loads((HERE / "migration-map.json").read_text(encoding="utf-8"))
    checks = []
    def add(name, ok, detail=""):
        checks.append(dict(name=name, ok=bool(ok), detail=str(detail)))
    for item in mapping["files"]:
        add("source-pin:" + Path(item["source"]).name,
            digest(Path(item["source"])) == item["source_sha256"])
        add("overlay-pin:" + item["target"],
            digest(HERE / item["target"]) == item["sha256"])
    roots = {key: (HERE / value).resolve() if not Path(value).is_absolute() else Path(value)
             for key, value in profile["resourceRoots"].items()}
    for key, root in roots.items():
        add("root:" + key, root.is_dir(), root)
    add("one-common-window", not any(re.search(r"new\s+(?:OTK10Window|Window)\s*\(|extends\s+Window", p.read_text(encoding="utf-8-sig"))
                                    for p in (HERE / "runtime").glob("*.tjs")))
    add("no-source-exit", not any("System.exit(" in p.read_text(encoding="utf-8-sig")
                                 for p in (HERE / "runtime").glob("*.tjs")))
    add("seam-complete-preserved", "function OTK10SeamComplete(" in (HERE / "runtime/ot_source_scene_continuation_native.tjs").read_text(encoding="utf-8"))
    for rel in ("bundles/s01_01a/ot_bundle.tjs", "bundles/s01_02a/ot_bundle.tjs", "ot_bulk_scene_catalog.tjs"):
        add("bundle:" + rel, (roots["ot.bulk"] / rel).is_file())
    required = []
    for scene in ("s01_01a", "s01_02a"):
        sidecar = roots["ot.maps"] / "modules" / scene / "ot_text_voice_map.tjs"
        add("sidecar:" + scene, sidecar.is_file())
        body = sidecar.read_text(encoding="utf-8-sig")
        voices = re.findall(r'path:"assets/([^"]+)"', body)
        missing = [p for p in voices if not (roots["ot.assets"] / p).is_file()]
        add("exported-voice-files:" + scene, not missing, dict(voices=len(voices), missing=missing))
        required.extend(roots["ot.assets"] / p for p in voices)
    bgm = roots["ot.assets"] / "bgm/asset_2351651579.ogg"
    add("first-scene-bgm", bgm.is_file(), bgm)
    required.append(bgm)
    # Validate every resource actually required by this declared first-scene
    # sample; do not claim the full catalog is materialized or route-covered.
    return dict(schema="ot-unified-offline-check/1", checks=checks,
                ok=all(item["ok"] for item in checks),
                resource_file_count=len(set(required)),
                runtime_files=len(mapping["files"]),
                limits=["No KRKR execution, input/AV or full-route proof."])

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True, type=Path)
    args = ap.parse_args()
    result = check()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(dict(ok=result["ok"], checks=len(result["checks"]), runtime_files=result["runtime_files"], resource_file_count=result["resource_file_count"])))
    raise SystemExit(0 if result["ok"] else 1)
