#!/usr/bin/env python3
"""Run the R lossless batch assembly/resource/semantic diagnostic pipeline.

Reuses the formal exporter (r_batch_scene_export.py) and the existing 418
bundle/source format.  This is a static batch entry only: no scene execution
and no semantic acceptance.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
G = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组"
EXPORTER = G / "工具" / "r_batch_scene_export.py"
SRC_ROOT = ROOT / "工程" / "我们没有翅膀R" / "语料" / "R版SCRIPT"
CANONICAL = G / "原作忠实层" / "R"
RUNTIME = CANONICAL / "r_scene_source_player.tjs"
HOST = CANONICAL / "r_scene_engine_host.tjs"
INLINE = G / "工具" / "lucifen_inline_expression_reference.py"
LITERAL = G / "工具" / "lucifen_literal_run_reference.py"
HERE = Path(__file__).resolve().parent


def run(command: list[str]) -> None:
    print("[run] " + " ".join(command), flush=True)
    result = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True, encoding="utf-8")
    if result.stdout.strip():
        print(result.stdout.rstrip(), flush=True)
    if result.returncode != 0:
        if result.stderr.strip():
            print(result.stderr.rstrip(), file=sys.stderr, flush=True)
        raise SystemExit("command failed: %s" % result.returncode)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out-root", required=True, type=Path)
    ap.add_argument("--batch-manifest", type=Path, default=None,
                    help="reuse an existing formal 418 batch manifest")
    ap.add_argument("--export", action="store_true",
                    help="run the formal batch exporter before assembly")
    ap.add_argument("--asset-root", action="append", default=[], type=Path)
    ap.add_argument("--expect-sources", type=int, default=418)
    ap.add_argument("--expect-records", type=int, default=218615)
    args = ap.parse_args()
    out = args.out_root.expanduser().resolve()
    if out.exists():
        raise SystemExit("refusing existing out root: %s" % out)
    out.mkdir(parents=True)
    if args.batch_manifest:
        batch = args.batch_manifest.expanduser().resolve()
    else:
        if not args.export:
            raise SystemExit("provide --batch-manifest or --export")
        batch_root = out / "batch-export"
        run([
            sys.executable, "-X", "utf8", "-B", str(EXPORTER),
            "--out", str(batch_root), "--workspace", str(out),
            "--source-root", str(SRC_ROOT),
            "--canonical-root", str(CANONICAL),
            "--runtime-script", str(RUNTIME),
            "--host-script", str(HOST),
            "--inline-reference", str(INLINE),
            "--literal-reference", str(LITERAL),
        ])
        batch = batch_root / "batch_manifest.json"
    if not batch.is_file():
        raise SystemExit("batch manifest missing: %s" % batch)
    assembly_dir = out / "source-map"
    run([
        sys.executable, "-X", "utf8", "-B", str(HERE / "r_batch_assemble.py"),
        "--batch-manifest", str(batch), "--out", str(assembly_dir),
        "--expect-sources", str(args.expect_sources),
        "--expect-records", str(args.expect_records),
    ])
    resource_dir = out / "resource-plan"
    resource_cmd = [
        sys.executable, "-X", "utf8", "-B", str(HERE / "r_batch_resources.py"),
        "--batch-manifest", str(batch), "--out", str(resource_dir),
    ]
    for root in args.asset_root:
        resource_cmd.extend(["--asset-root", str(root.expanduser().resolve())])
    run(resource_cmd)
    family_dir = out / "semantic-families"
    run([
        sys.executable, "-X", "utf8", "-B", str(HERE / "r_batch_semantic_families.py"),
        "--batch-manifest", str(batch), "--out", str(family_dir),
    ])
    assembly = json.loads((assembly_dir / "assembly_manifest.json").read_text(encoding="utf-8"))
    resources = json.loads((resource_dir / "resource_plan.json").read_text(encoding="utf-8"))
    families = json.loads((family_dir / "semantic_families.json").read_text(encoding="utf-8"))
    summary = {
        "schema": "r-batch-run/1",
        "out_root": str(out),
        "batch_manifest": str(batch),
        "sources": assembly["source_count"],
        "records": assembly["record_count"],
        "source_bytes": assembly["source_bytes"],
        "assembly_status": assembly["status"],
        "resource_reference_sites": resources["summary"]["reference_sites"],
        "unique_resources": resources["summary"]["unique_references"],
        "unresolved_resources": resources["summary"]["unresolved_unique_references"],
        "resource_binding_status": resources["summary"]["binding_status"],
        "observed_opcodes": families["summary"]["observed_opcode_count"],
        "unmapped_high_opcodes": families["summary"]["unmapped_high_opcode_count"],
        "unknown_variants": families["summary"]["unknown_variant_count"],
        "semantic_pass": False,
        "scene_execution": "not_run",
        "real_scene_full_run": "BLOCKED",
        "fullscene": False,
    }
    (out / "batch_run_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
