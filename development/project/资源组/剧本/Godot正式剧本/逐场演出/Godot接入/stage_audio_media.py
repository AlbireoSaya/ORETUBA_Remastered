"""Resolve and stage only the exact original Ogg files requested by a cue overlay."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from build_ot_audio import FORMAL, WORKSPACE, dump


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--base-media", type=Path,
                        default=WORKSPACE / "成品/我们没有翅膀_Godot试玩/formal_data")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Select a fresh media output directory")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(FORMAL / "素材引用"))
    import runtime_assets as api

    library = runpy.run_path(str(api.LIBRARY / "asset_library.py"))
    options = SimpleNamespace(catalog=api.LIBRARY / "catalog-r02.sqlite3", upstream=library["UPSTREAM"])
    manifest = json.loads(args.plan.read_bytes())
    with closing(library["open_catalog"](options)) as db, TemporaryDirectory(dir=args.output.parent) as staging:
        payload = Path(staging) / "payload"
        payload.mkdir()
        resolver = api.Resolver(db, library)
        report = {}
        for key, entry in manifest.items():
            reference = entry.get("original_use", {"source": "OT", "asset_key": key})
            result = resolver.resolve(reference, "original")
            if result["status"] != "ready":
                raise ValueError(f"Original audio unresolved {key}: {result['reason']}")
            file = result["resolved"]["files"]["main"]
            relative = api.target_path(file)
            if "res://" + relative != entry["path"] or file["sha256"] != entry["sha256"]:
                raise ValueError(f"Original Ogg identity changed {key}")
            base = args.base_media / relative
            output = payload / relative
            if base.is_file():
                material = "base"
                checked = base
            elif output.is_file():
                material = "deduplicated"
                checked = output
            else:
                output.parent.mkdir(parents=True, exist_ok=True)
                source = Path(file["path"])
                if source.is_file() and not file.get("member") and file.get("offset") is None:
                    try:
                        os.link(source, output)
                        material = "hardlink"
                    except OSError:
                        api.copy_verified(file, output)
                        material = "verified_copy"
                else:
                    api.copy_verified(file, output)
                    material = "verified_extraction"
                checked = output
            if api.file_sha(checked) != entry["sha256"]:
                raise ValueError(f"Packaged Ogg readback differs {checked}")
            report[key] = {"path": relative, "sha256": entry["sha256"],
                           "bytes": checked.stat().st_size, "operation": material}
        dump(payload / "receipt.json", report)
        payload.rename(args.output)
    print(json.dumps({"assets": len(report), "staged_assets": sum(r["operation"] not in {"base", "deduplicated"} for r in report.values()),
                      "new_copied_bytes": sum(r["bytes"] for r in report.values() if r["operation"].startswith("verified"))}))


if __name__ == "__main__":
    main()
