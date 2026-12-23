#!/usr/bin/env python3
"""Inventory formal development inputs without traversing shared media trees."""
from pathlib import Path
import argparse
import json
import os
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import unified as cli


def small_files(root):
    result = []
    if not root.is_dir():
        return result
    for parent, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [name for name in dirs if name != "__pycache__" and not Path(parent, name).is_symlink() and not (hasattr(Path(parent, name), "is_junction") and Path(parent, name).is_junction())]
        for name in names:
            path = Path(parent, name)
            if path.suffix.lower() in (".tjs", ".py", ".json", ".rs", ".toml", ".lock", ".md", ".dll", ".bin", ".txt", ".dat", ".sob", ".tob", ".bcs"):
                result.append({"path": str(path), "bytes": path.stat().st_size})
    return result


def reference(path, role):
    path = Path(path)
    item = {"path": str(path), "role": role, "exists": path.exists()}
    if path.is_file():
        item.update(bytes=path.stat().st_size, sha256=cli.digest(path))
    return item


def collect():
    sources = []
    for row in cli.registry():
        profile_path = cli.U / row["profile"]
        profile = cli.resolve_profile(profile_path)
        folder = profile_path.parent
        manifests = [reference(path, "owner migration and evidence authority") for path in sorted(folder.glob("migration*")) if path.is_file()]
        roots = []
        for key, raw in profile.get("resourceRoots", {}).items():
            if raw.startswith("file://./"):
                path = Path(raw[9] + ":" + raw[10:])
            else:
                path = Path(raw)
                if not path.is_absolute():
                    path = folder / path
            roots.append({"namespace": key, "declared": raw, "resolved": str(path.resolve()), "exists": path.exists(),
                          "kind": "file" if path.is_file() else "directory", "policy": "shared; no recursive media hash or copy"})
        canonical = cli.G / "原作忠实层" / ("R" if row["id"] == "otr" else row["id"].upper())
        files = small_files(folder)
        sources.append({"source": row["id"], "scope": row["scope"], "profile": reference(profile_path, "actual CLI profile"),
                        "adapter": reference(profile["adapter"], "actual common host adapter"), "version": profile["version"],
                        "migration": manifests, "formal_files": files, "formal_bytes": sum(f["bytes"] for f in files),
                        "canonical_library": {"root": str(canonical), "files": small_files(canonical), "status": "retained canonical modules; not every module is in this sample"},
                        "resource_roots": roots, "request": profile.get("request"), "interactiveRequest": profile.get("interactiveRequest"),
                        "inputCapabilities": profile.get("inputCapabilities"), "unsupported": profile.get("unsupported"),
                        "source_pin_count": len(profile.get("sourcePins", [])), "review": "source owner's fixed manifest/review; no automatic promotion"})
    common = [
        (cli.G / "工具/run_four_version_scene_batch.py", "existing enumerate/check/plan/status/consume/next/queue; use explicit current state"),
        (cli.G / "演出链路/批量场景经验索引.json", "batch evidence navigation; technical denominator is not route restoration"),
        (cli.G / "演出链路/统一路线规划_V3_20261108/00_总体规划与阅读入口.md", "A-E product plan"),
        (cli.G / "演出链路/人工场景检查协议.md", "human AV evidence boundary"),
        (cli.G / "工具/r_private_desktop_process.py", "canonical owned process and private/current desktop lifecycle"),
        (cli.G / "工具/r_lpk_reader_verify.py", "canonical process launch workspace validation"),
        (cli.PIPELINE, "reviewed scheduler exact bytes, formal vendor path"),
        (cli.GUARD_BRIDGE, "reviewed preflight bridge exact bytes; memory guard bound to formal vendor path"),
        (cli.MEMORY_GUARD, "existing memory reader exact bytes"),
    ]
    archive = cli.B / "task-state.json"
    return {"schema": "unified-development-resources/1", "version": "U2807-resources-r01", "created_beijing": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "formal_entry": str(cli.U / "game/startup.tjs"), "sources": sources,
            "common": [reference(path, role) for path, role in common],
            "shared_engine": {"executable": reference(cli.ENGINE, "shared existing KRKR Win32 runtime"), "available_plugins": [reference(p, "shared plugin availability; not all plugins executed by each source") for p in sorted((cli.ENGINE.parent / "plugin").glob("*.dll"))]},
            "shared_frontend": {"root": str(cli.G / "krkr/game"), "files": [{"path": str(p), "bytes": p.stat().st_size} for p in sorted((cli.G / "krkr/game").glob("*.tjs"))], "policy": "canonical frontend library; per-source manifests distinguish reused, migrated and unused modules"},
            "converter_tools": {"root": str(cli.G / "工具"), "files": [{"path": str(p), "bytes": p.stat().st_size} for p in sorted((cli.G / "工具").glob("*.py"))], "policy": "navigation inventory, not all tools executed or accepted by this release"},
            "technical_denominators": {"ot": 388, "ota": 172, "otv": 463, "otr": 418, "policy": "not product, route, scene-complete or AV denominator"},
            "historic_mature_inputs": [reference(cli.ROOT / "子代理工作区/ISSUE-20261011-02/v3-20261111/runtime-delivery/thread2362-integration/r16/mature-inputs-thread2362-r16.json", "prior mature module/receipt inventory; preserve its source mismatches and partial states")],
            "cancelled_partial": {"authority": reference(archive, "paused legacy task state"), "sessions": ["2701 r08 bank owner", "2706 R15 yield", "2704 NP source-verified-r12"], "policy": "preserved candidate/history; never restored automatically; per-source owner manifests locate exact inventories"},
            "storage": {"whole_media_trees_copied": 0, "preexisting_bytes_reclaimed": 0, "fresh_control_outputs": str(cli.CONTROL_RUNS), "fresh_runtime_outputs": str(cli.RUNTIME)},
            "non_claims": ["directory presence is not implementation/runtime proof", "component/source checks do not imply complete routes or AV", "Win7/Win10 unverified"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    path = args.out.resolve()
    path.relative_to(cli.ROOT)
    if path.exists():
        raise FileExistsError("inventory version already exists: " + str(path))
    value = collect()
    cli.write_json(path, value)
    print(json.dumps({"path": str(path), "sources": len(value["sources"]), "formal_bytes": sum(s["formal_bytes"] for s in value["sources"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
