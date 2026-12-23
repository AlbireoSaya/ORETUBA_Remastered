#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch readiness scanner for the OT / OTA Lucifen source sets.

Product: <out-root>/current-readiness.json with schema
"apeiria.scene-readiness.v1".

This is a thin, read-only consumer of existing manifests/maps:
  OT  : SOB0 source_manifest + bulk module_index/source_map/native_sites +
        resource_refs + support_gaps + D59 catalogs.
  OTA : TOB0 source_manifest + bulk source_map/resource_map/support_gaps +
        D58 object resource table/bundle catalog.

No game is started. No script, dialogue text, image or audio payload is copied.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, OrderedDict
from pathlib import Path

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H))
import readiness_adapters as adapters  # noqa: E402

SCHEMA = "apeiria.scene-readiness.v1"
ROOT_CAUSE_ORDER = [
    "native_support_gap",
    "static_operand_unknown",
    "resource_unmapped",
    "ota_structural_invalid_tob",
    "ota_native_abi_unbound",
    "runtime_not_run",
    "no_verified_skip_state",
    "local_cache_partial",
]
ROOT_CAUSE_NEXT = {
    "native_support_gap": "map the remaining handler/opcode to the current consumer; name/slot existence is not scene support",
    "static_operand_unknown": "keep the operand/dynamic target unknown until a source-level consumer is proven; do not infer",
    "resource_unmapped": "confirm archive identity; consume only proven entries; no default image or filename alias",
    "ota_structural_invalid_tob": "keep sr.tob opaque; do not parse it as a story scene",
    "ota_native_abi_unbound": "owner 137/131 resolves ABI 4302864/0x41A810; no coldstart workaround",
    "runtime_not_run": "collect scene-specific runtime evidence; ready/status/closed flags are not a live pass",
    "no_verified_skip_state": "use the same-process scene boundary and existing seam capture/restore; no coldstart/seed/PC injection",
    "local_cache_partial": "use catalog/dims and exact-hash local entries; no bulk asset copy",
}


def _merge_root_causes(version_results):
    merged = OrderedDict()
    for result in version_results:
        for cause in result["root_causes"]:
            key = cause["key"]
            if key not in merged:
                merged[key] = {
                    "key": key,
                    "owner": cause["owner"],
                    "owners": [cause["owner"]],
                    "status": cause.get("status", "open"),
                    "versions": list(cause.get("versions") or [result["version"]]),
                    "counts": dict(cause.get("counts") or {}),
                    "summary": cause.get("summary", ""),
                    "evidence": list(cause.get("evidence") or []),
                    "next": ROOT_CAUSE_NEXT.get(key, ""),
                }
            else:
                row = merged[key]
                if cause["owner"] not in row["owners"]:
                    row["owners"].append(cause["owner"])
                row["owner"] = " / ".join(row["owners"])
                for version in cause.get("versions") or [result["version"]]:
                    if version not in row["versions"]:
                        row["versions"].append(version)
                for version, counts in (cause.get("counts") or {}).items():
                    row["counts"].setdefault(version, {}).update(counts)
                for evidence in cause.get("evidence") or []:
                    if evidence not in row["evidence"]:
                        row["evidence"].append(evidence)
                if cause.get("summary") and cause["summary"] not in row["summary"]:
                    row["summary"] = (row["summary"] + " " + cause["summary"]).strip()
    # Cross-version / shared causes.
    ot = next((r for r in version_results if r["version"] == "OT"), None)
    ota = next((r for r in version_results if r["version"] == "OTA"), None)
    merged["no_verified_skip_state"] = {
        "key": "no_verified_skip_state",
        "owner": "Apeiria 130 / 131 / 140",
        "owners": ["Apeiria 130", "Apeiria 131", "Apeiria 140"],
        "status": "open",
        "versions": ["OT", "OTA"],
        "counts": {
            "OT": {"not_run": (ot or {}).get("denominators", {}).get("runtime", {}).get("not_run", 0),
                   "observed": sum(v for k, v in (ot or {}).get("denominators", {}).get("runtime", {}).items() if k != "not_run")},
            "OTA": {"not_run": (ota or {}).get("denominators", {}).get("runtime", {}).get("not_run", 0)},
        },
        "summary": "The project has a proven same-process scene-boundary handoff and seam capture/restore, but no verified save-state that can skip earlier scenes while preserving cross-scene variables.",
        "evidence": [item for r in version_results for item in r.get("shared_evidence", [])],
        "next": ROOT_CAUSE_NEXT["no_verified_skip_state"],
    }
    merged["local_cache_partial"] = {
        "key": "local_cache_partial",
        "owner": "Apeiria 130 / 131 / 140",
        "owners": ["Apeiria 130", "Apeiria 131", "Apeiria 140"],
        "status": "info",
        "versions": ["OT", "OTA"],
        "counts": {
            "OT": {
                "asset_catalog_entries": (ot or {}).get("local_cache", {}).get("catalogs", {}).get("assets", {}).get("entries", 0),
                "bgm_catalog_entries": (ot or {}).get("local_cache", {}).get("catalogs", {}).get("bgm", {}).get("entries", 0),
                "se_catalog_entries": (ot or {}).get("local_cache", {}).get("catalogs", {}).get("se", {}).get("entries", 0),
                "voice_catalog_entries": (ot or {}).get("local_cache", {}).get("catalogs", {}).get("voice", {}).get("entries", 0),
            },
            "OTA": {
                "object_resource_entries": (ota or {}).get("local_cache", {}).get("ota_object_resource_data", {}).get("source_entry_lines", 0),
                "ota_assets_files": (ota or {}).get("local_cache", {}).get("ota_assets", {}).get("files", 0),
                "story_assets_files": (ota or {}).get("local_cache", {}).get("story_assets", {}).get("files", 0),
            },
        },
        "summary": "Local candidates exist for both versions, but they are not a 1:1 mirror of the full static resource maps; counts are readiness evidence, not asset-completeness proof.",
        "evidence": (ot or {}).get("local_cache_evidence", []) + (ota or {}).get("local_cache_evidence", []),
        "next": ROOT_CAUSE_NEXT["local_cache_partial"],
    }
    return list(merged.values())


def _summary(rows):
    return {
        "scenes": len(rows),
        "structural": dict(sorted(Counter(r["structural"]["status"] for r in rows).items())),
        "capability": dict(sorted(Counter(r["capability"]["status"] for r in rows).items())),
        "resource": dict(sorted(Counter(r["resource"]["status"] for r in rows).items())),
        "runtime": dict(sorted(Counter(r["runtime"]["status"] for r in rows).items())),
        "pending_resource_scenes": sum(1 for r in rows if r["resource"]["status"] != "ready"),
        "pending_runtime_scenes": sum(1 for r in rows if r["runtime"]["status"] in ("not_run", "failed", "blocked")),
        "unknown_scenes": sum(1 for r in rows if any(r[d]["status"] == "unknown" for d in ("structural", "capability", "resource"))),
    }


def _write_root_causes_md(path, root_causes, generated_at):
    lines = [
        "# OT / OTA 全批 readiness 共同根因",
        "",
        "- schema：`%s`" % SCHEMA,
        "- generated_at：`%s`" % generated_at,
        "- 口径：结构 / 能力 / 资源 / 运行分列；`runtime_not_run` 不等于失败，`resource_ready` 不等于运行通过。",
        "",
    ]
    for cause in root_causes:
        lines.extend([
            "## `%s`" % cause["key"],
            "",
            "- owner：%s" % cause["owner"],
            "- status：`%s`；versions：%s" % (cause.get("status"), ", ".join(cause.get("versions") or [])),
            "- 影响：%s" % cause.get("summary", ""),
            "- 计数：`%s`" % json.dumps(cause.get("counts") or {}, ensure_ascii=False, sort_keys=True),
        ])
        for evidence in cause.get("evidence") or []:
            lines.append("- 证据：`%s`%s" % (
                evidence.get("path"),
                ("（SHA256 `%s`，%s）" % (evidence.get("sha256"), evidence.get("date")))
                if evidence.get("sha256") else ""))
            if evidence.get("locator"):
                lines.append("  - locator：`%s`" % evidence["locator"])
        lines.extend([
            "- 下一依赖：%s" % cause.get("next", ""),
            "",
        ])
    lines.extend([
        "## 使用边界",
        "",
        "- 本报告合并公共缺陷，不按脚本逐条列 bug。",
        "- 未证明的 native/opcode/参数/资源一律保留 unknown/blocked；不以 ready、status、closed=false 推成 live。",
        "- 具体场景请直接读 `current-readiness.json` 的 `scenes[]` 四维状态与 `root_causes` 引用。",
        "",
    ])
    path.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Scan OT/OTA full-batch structure, capability, resource and runtime readiness from existing manifests.")
    parser.add_argument("--versions", nargs="+", choices=["OT", "OTA"], default=["OT", "OTA"],
                        help="versions to scan (default: OT OTA)")
    parser.add_argument("--out-root", type=Path, default=H / "runs" / "run-001",
                        help="output root (default: <script-dir>/runs/run-001)")
    parser.add_argument("--workers", type=int, default=4,
                        help="per-version worker count for scene rows (default: 4)")
    args = parser.parse_args(argv)

    out_root = args.out_root.resolve()
    if args.workers < 1 or args.workers > 32:
        print("error: --workers must be 1..32", file=sys.stderr)
        return 2
    out_root.mkdir(parents=True, exist_ok=True)
    (out_root / "versions").mkdir(parents=True, exist_ok=True)

    inputs = adapters.InputRegistry()
    version_results = []
    if "OT" in args.versions:
        version_results.append(adapters.ot_adapter(inputs, args.workers))
    if "OTA" in args.versions:
        version_results.append(adapters.ota_adapter(inputs, args.workers))

    # Attach shared runtime-state evidence for the cross-version cause.
    for result in version_results:
        result["shared_evidence"] = [
            inputs.evidence("h130_receipt", "same-process h1 boundary; no save-state skip"),
            inputs.evidence("h131_receipt", "run24 system eyecatch ABI blocker; no scene pass"),
        ]
        result["local_cache_evidence"] = [
            inputs.evidence("d59_assets", "D59 OT catalog count"),
            inputs.evidence("d58_object_table", "D58 OTA object table count"),
        ]

    rows = [row for result in version_results for row in result["scenes"]]
    version_order = {version: index for index, version in enumerate(adapters.VERSION_ORDER)}
    rows.sort(key=lambda row: (version_order.get(row["version"], 99), row["scene_id"]))
    root_causes = _merge_root_causes(version_results)
    known_keys = {cause["key"] for cause in root_causes}
    for row in rows:
        missing_keys = [key for key in row.get("root_causes") or [] if key not in known_keys]
        if missing_keys:
            raise SystemExit("root cause key missing from top-level table: %s" % missing_keys)

    generated_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    denominators = {result["version"]: result["denominators"] for result in version_results}
    totals = _summary(rows)
    totals["versions"] = len(version_results)
    totals["version_order"] = [result["version"] for result in version_results]

    readiness = {
        "schema": SCHEMA,
        "generated_at": generated_at,
        "issue": "ISSUE-20261011-02-original-fidelity",
        "thread": "Apeiria thread 139",
        "targets": {
            "OT": {
                "source_root": str(adapters.OT_SOURCE),
                "profile_root": str(adapters.OT_PROFILE),
                "engine_contract": "SOB0 source_ir / Lucifen OT build",
            },
            "OTA": {
                "source_root": str(adapters.OTA_SOURCE),
                "profile_root": str(adapters.OTA_PROFILE),
                "engine_contract": "TOB0 source_manifest / existing OTA partition producer",
            },
        },
        "inputs": inputs.rows,
        "denominators": denominators,
        "versions": {
            result["version"]: {
                "denominators": result["denominators"],
                "local_cache": result["local_cache"],
                "notes": result.get("notes") or [],
            } for result in version_results
        },
        "root_causes": root_causes,
        "scenes": rows,
        "totals": totals,
        "limitations": [
            "Static readiness only: no game, GUI, audio or route was started.",
            "OT and OTA use different source models; OT SOB0 semantics are not applied to OTA TOB0.",
            "A scene that is resource-ready is not runtime-pass; runtime remains not_run unless scene-specific evidence exists.",
            "Unknown dynamic operands/targets are kept unknown; no default image, filename alias or inferred target is used.",
            "Candidate catalogs are counted from current bytes; they are not a 1:1 proof of full asset completeness.",
        ],
    }

    readiness_path = out_root / "current-readiness.json"
    adapters.write_json(readiness_path, readiness)
    for result in version_results:
        compact = [{
            "scene_id": row["scene_id"],
            "structural": row["structural"]["status"],
            "capability": row["capability"]["status"],
            "resource": row["resource"]["status"],
            "runtime": row["runtime"]["status"],
            "root_causes": row.get("root_causes") or [],
        } for row in result["scenes"]]
        adapters.write_json(out_root / "versions" / ("%s.scenes.json" % result["version"]), {
            "version": result["version"],
            "denominators": result["denominators"],
            "scenes": compact,
        })
    adapters.write_json(out_root / "input-sources.json", {
        "schema": "apeiria.input-sources.v1",
        "generated_at": generated_at,
        "inputs": inputs.rows,
    })
    _write_root_causes_md(out_root / "root-causes.md", root_causes, generated_at)

    summary = {
        "schema": SCHEMA,
        "generated_at": generated_at,
        "out_root": str(out_root),
        "readiness": str(readiness_path),
        "versions": {result["version"]: result["denominators"] for result in version_results},
        "totals": totals,
        "root_causes": len(root_causes),
    }
    (out_root / "scan.log").write_text(
        json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
