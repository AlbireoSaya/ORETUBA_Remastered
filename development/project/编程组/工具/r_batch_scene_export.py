#!/usr/bin/env python3
"""Export every R .tob file with the formal single-source K02 exporter.

The per-source bundle format remains owned by export_r_scene_bundle.py. This
entry point only finds the source set, invokes that exporter once per file,
and writes a compact index of the resulting bundles. Defaults point at the
formal exporter under 编程组/工具 and the runtime/host under
编程组/原作忠实层/R; the contract comparison is optional and only runs when
--contract-reference is given explicitly.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


REPO = Path(__file__).resolve().parents[4]
DEFAULT_SOURCE_ROOT = REPO / "工程" / "我们没有翅膀R" / "语料" / "R版SCRIPT"
DEFAULT_PROGRAM_ROOT = (
    REPO
    / "工程"
    / "我们没有翅膀——格雷塔迦露德与柳木原"
    / "编程组"
)
DEFAULT_FORMAL_ROOT = DEFAULT_PROGRAM_ROOT / "原作忠实层"
DEFAULT_TOOLS_ROOT = DEFAULT_PROGRAM_ROOT / "工具"
DEFAULT_EXPORTER = DEFAULT_TOOLS_ROOT / "export_r_scene_bundle.py"
DEFAULT_RUNTIME = DEFAULT_FORMAL_ROOT / "R" / "r_scene_source_player.tjs"
DEFAULT_HOST = DEFAULT_FORMAL_ROOT / "R" / "r_scene_engine_host.tjs"
DEFAULT_CANONICAL_ROOT = DEFAULT_FORMAL_ROOT / "R"
DEFAULT_INLINE_REFERENCE = DEFAULT_TOOLS_ROOT / "lucifen_inline_expression_reference.py"
DEFAULT_LITERAL_REFERENCE = DEFAULT_TOOLS_ROOT / "lucifen_literal_run_reference.py"

CONTRACT_FILES = (
    "records.json",
    "partition.json",
    "coverage.json",
    "standalone_expressions.json",
    "labels.json",
    "r_scene_bundle_data.tjs",
    "source_fixture.tjs",
)
HIGH_OPCODE_THRESHOLD = 11
REUSE_ARTIFACTS = ("manifest.json", "records.json", "r_scene_bundle_data.tjs")


def absolute(path: Path) -> Path:
    return path.expanduser().resolve()


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Batch-export all R TOB source files using the formal single-source exporter."
    )
    parser.add_argument("--out", required=True, help="new bundle root inside the workspace")
    parser.add_argument("--workspace", type=Path, default=REPO)
    parser.add_argument("--source-root", type=Path, default=DEFAULT_SOURCE_ROOT)
    parser.add_argument("--exporter", type=Path, default=DEFAULT_EXPORTER)
    parser.add_argument("--canonical-root", type=Path, default=DEFAULT_CANONICAL_ROOT)
    parser.add_argument("--runtime-script", type=Path, default=DEFAULT_RUNTIME)
    parser.add_argument("--host-script", type=Path, default=DEFAULT_HOST)
    parser.add_argument("--inline-reference", type=Path, default=DEFAULT_INLINE_REFERENCE)
    parser.add_argument("--literal-reference", type=Path, default=DEFAULT_LITERAL_REFERENCE)
    parser.add_argument(
        "--contract-reference", type=Path, default=None,
        help="optional existing canonical first-scene bundle; omitted = no comparison",
    )
    parser.add_argument(
        "--resume-existing", action="store_true",
        help="incrementally refresh this output root, reusing only hash-verified bundles",
    )
    return parser.parse_args(argv)


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def canonical_json_sha256(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def exporter_core_modules(exporter: Path) -> List[str]:
    tree = ast.parse(exporter.read_text(encoding="utf-8"), filename=str(exporter))
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        if any(isinstance(target, ast.Name) and target.id == "CORE_MODULES"
               for target in node.targets):
            value = ast.literal_eval(node.value)
            if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
                raise SystemExit("exporter CORE_MODULES is not a string list")
            if len(value) != len(set(value)):
                raise SystemExit("exporter CORE_MODULES contains duplicates")
            return value
    raise SystemExit("exporter CORE_MODULES declaration is missing")


def generation_inputs(args: argparse.Namespace, workspace: Path,
                      source_root: Path, exporter: Path) -> Dict[str, Any]:
    """Fingerprint the parser and every canonical/runtime input used per source."""
    named_paths = {
        "exporter": exporter,
        "runtime_script": absolute(args.runtime_script),
        "host_script": absolute(args.host_script),
        "inline_reference": absolute(args.inline_reference),
        "literal_reference": absolute(args.literal_reference),
    }
    files = []
    for role, path in sorted(named_paths.items()):
        if not path.is_file():
            raise SystemExit("generation input missing: %s" % path)
        files.append({"role": role, "path": str(path), "sha256": sha256_file(path)})

    canonical_root = absolute(args.canonical_root)
    if not canonical_root.is_dir():
        raise SystemExit("canonical root is missing: %s" % canonical_root)
    canonical_files = []
    core_modules = exporter_core_modules(exporter)
    for relative in core_modules:
        path = canonical_root / relative
        if not path.is_file():
            raise SystemExit("canonical exporter input missing: %s" % path)
        canonical_files.append({
            "path": relative.replace("\\", "/"),
            "sha256": sha256_file(path),
        })
    return {
        "workspace": str(workspace),
        "source_root": str(source_root),
        "canonical_root": str(canonical_root),
        "files": files,
        "canonical_files": canonical_files,
    }


def artifact_hashes(bundle_dir: Path, source_name: str) -> Dict[str, str]:
    paths = ("manifest.json", "records.json", "r_scene_bundle_data.tjs",
             "source/" + Path(source_name).name)
    result: Dict[str, str] = {}
    for relative in paths:
        path = bundle_dir / Path(relative)
        if not path.is_file():
            raise ValueError("bundle artifact missing: %s" % relative)
        result[relative] = sha256_file(path)
    return result


def safe_bundle_path(out_root: Path, relative: str) -> Path:
    normalized = relative.replace("\\", "/")
    raw = Path(normalized)
    if raw.is_absolute() or any(part in ("", ".", "..") for part in normalized.split("/")):
        raise ValueError("unsafe bundle path in prior manifest: %s" % relative)
    target = (out_root / raw).resolve()
    try:
        target.relative_to(out_root.resolve())
    except ValueError:
        raise ValueError("bundle path escapes output root: %s" % relative)
    return target


def index_previous_entries(manifest: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    entries = manifest.get("files")
    if not isinstance(entries, list):
        raise ValueError("resume manifest has no files list")
    indexed: Dict[str, Dict[str, Any]] = {}
    for entry in entries:
        key = str(entry.get("source", "")).casefold()
        if not key or key in indexed:
            raise ValueError("resume manifest has an empty or duplicate source")
        indexed[key] = entry
    return indexed


def reusable_bundle(previous: Optional[Dict[str, Any]], out_root: Path,
                    source_sha256: str, generation_fingerprint: str) -> Optional[Tuple[Path, Dict[str, str]]]:
    if not previous or previous.get("source_sha256") != source_sha256:
        return None
    if previous.get("generation_fingerprint") != generation_fingerprint:
        return None
    if previous.get("status") not in ("exported", "exported_with_unknowns"):
        return None
    recorded = previous.get("artifact_sha256")
    if not isinstance(recorded, dict):
        raise ValueError("resume entry lacks artifact hashes: %s" % previous.get("source"))
    bundle_dir = safe_bundle_path(out_root, str(previous.get("bundle", "")))
    current: Dict[str, str] = {}
    for relative in REUSE_ARTIFACTS + ("source/" + Path(str(previous.get("source", ""))).name,):
        path = bundle_dir / Path(relative)
        if not path.is_file():
            raise ValueError("resume artifact missing: %s" % path)
        current[relative] = sha256_file(path)
        if current[relative] != recorded.get(relative):
            raise ValueError("resume artifact hash mismatch: %s" % path)
    return bundle_dir, current


def destination_for_source(out_root: Path, relative: Path, source_sha256: str,
                           generation_fingerprint: str) -> Path:
    base = out_root / "bundles" / relative.with_suffix("")
    if not base.exists():
        return base
    versioned = base.parent / (base.name + "-" + source_sha256[:12] + "-" + generation_fingerprint[:8])
    if versioned.exists():
        raise SystemExit("refusing to overwrite an existing versioned bundle: %s" % versioned)
    return versioned


def write_json_atomic(path: Path, value: Dict[str, Any]) -> None:
    data = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    temporary = path.with_name(path.name + ".%d.tmp" % os.getpid())
    temporary.write_text(data, encoding="utf-8")
    os.replace(str(temporary), str(path))


def count_map(counter: Counter) -> Dict[str, int]:
    return {str(key): counter[key] for key in sorted(counter, key=lambda value: str(value))}


def inspect_bundle(bundle_dir: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]], Counter, Counter, Counter]:
    manifest = read_json(bundle_dir / "manifest.json")
    records_data = read_json(bundle_dir / "records.json")
    partition = read_json(bundle_dir / "partition.json")
    labels = read_json(bundle_dir / "labels.json")

    opcode_counts: Counter = Counter()
    condition_status_counts: Counter = Counter()
    condition_tag_counts: Counter = Counter()
    for record in records_data.get("records", []):
        opcode = record.get("opcode")
        if isinstance(opcode, int):
            opcode_counts[opcode] += 1
        condition_status = record.get("condition_status")
        if condition_status is not None:
            condition_status_counts[str(condition_status)] += 1
        condition_tag = record.get("condition_tag")
        if condition_tag is not None:
            condition_tag_counts[str(condition_tag)] += 1

    unknowns: List[Dict[str, Any]] = []
    for segment in partition.get("segments", []):
        kind = str(segment.get("kind", ""))
        code = segment.get("unknown_code")
        if code is None and not (segment.get("unknown") or kind.startswith("unknown")):
            continue
        item: Dict[str, Any] = {
            "kind": kind or "unknown",
            "code": str(code if code is not None else kind or "UNKNOWN"),
            "start": segment.get("start"),
            "end": segment.get("end"),
        }
        for field in ("opcode", "tag", "selector"):
            if field in segment:
                item[field] = segment[field]
        unknowns.append(item)

    parse = manifest.get("parse", {})
    result = {
        "record_count": records_data.get("record_count", 0),
        "standalone_count": parse.get("standalone_count", 0),
        "literal_count": parse.get("literal_count", 0),
        "terminator_count": parse.get("terminator_count", 0),
        "unknown_segment_count": records_data.get("unknown_segment_count", 0),
        "parse_failure_count": len(records_data.get("parse_failures", [])),
        "coverage_segment_count": len(partition.get("coverage", [])),
        "coverage_ok": bool(partition.get("coverage_ok", False)),
        "structural_complete": bool(records_data.get("structural_complete", False)),
        "labels_status": labels.get("labels_status", "unknown"),
        "label_count": len(labels.get("labels", [])),
        "source_sha256": records_data.get("source_sha256", ""),
        "real_scene_full_run": manifest.get("acceptance", {}).get("real_scene_full_run", "UNKNOWN"),
        "fullscene": bool(manifest.get("acceptance", {}).get("fullscene", False)),
    }
    return result, unknowns, opcode_counts, condition_status_counts, condition_tag_counts


def compare_contract(bundle_dir: Path, reference_dir: Path) -> Dict[str, Any]:
    compared: Dict[str, bool] = {}
    for relative in CONTRACT_FILES:
        actual = bundle_dir / relative
        reference = reference_dir / relative
        compared[relative] = actual.is_file() and reference.is_file() and actual.read_bytes() == reference.read_bytes()
    source_name = read_json(bundle_dir / "manifest.json").get("source", {}).get("name", "")
    actual_source = bundle_dir / "source" / source_name
    reference_source = reference_dir / "source" / source_name
    compared["source/" + source_name] = (
        actual_source.is_file()
        and reference_source.is_file()
        and actual_source.read_bytes() == reference_source.read_bytes()
    )
    return {
        "reference": str(reference_dir),
        "compared_files": compared,
        "all_equal": bool(compared) and all(compared.values()),
    }


def invoke_exporter(
    source: Path,
    destination: Path,
    args: argparse.Namespace,
    workspace: Path,
) -> Tuple[int, Optional[Dict[str, Any]]]:
    command = [
        sys.executable, "-X", "utf8", "-B", str(absolute(args.exporter)),
        "--source", str(source),
        "--out", str(destination),
        "--workspace", str(workspace),
        "--require-canonical",
        "--canonical-root", str(absolute(args.canonical_root)),
        "--runtime-script", str(absolute(args.runtime_script)),
        "--host-script", str(absolute(args.host_script)),
        "--inline-reference", str(absolute(args.inline_reference)),
        "--literal-reference", str(absolute(args.literal_reference)),
        "--json",
    ]
    result = subprocess.run(command, cwd=str(workspace), capture_output=True, text=True, encoding="utf-8")
    summary: Optional[Dict[str, Any]] = None
    if result.stdout.strip():
        try:
            parsed = json.loads(result.stdout)
            if isinstance(parsed, dict):
                summary = parsed
        except json.JSONDecodeError:
            summary = None
    return result.returncode, summary


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    workspace = absolute(args.workspace)
    source_root = absolute(args.source_root)
    exporter = absolute(args.exporter)
    out_root = absolute(Path(args.out))
    if not workspace.is_dir() or not source_root.is_dir() or not exporter.is_file():
        raise SystemExit("workspace, source root, or exporter path is missing")

    sources = sorted(source_root.rglob("*.tob"), key=lambda path: path.relative_to(source_root).as_posix().casefold())
    if not sources:
        raise SystemExit("no .tob sources found")
    input_fingerprint = generation_inputs(args, workspace, source_root, exporter)
    generation_fingerprint = canonical_json_sha256(input_fingerprint)
    previous_manifest: Dict[str, Any] = {}
    previous_entries: Dict[str, Dict[str, Any]] = {}
    if args.resume_existing:
        if not out_root.is_dir():
            raise SystemExit("--resume-existing requires an existing output root")
        previous_path = out_root / "batch_manifest.json"
        if not previous_path.is_file():
            raise SystemExit("--resume-existing requires batch_manifest.json")
        previous_manifest = read_json(previous_path)
        if not previous_manifest.get("generation_fingerprint"):
            raise SystemExit("resume manifest predates input fingerprints; use a fresh output root")
        try:
            previous_entries = index_previous_entries(previous_manifest)
        except ValueError as exc:
            raise SystemExit("resume manifest is not reusable: %s" % exc)
    else:
        if out_root.exists():
            raise SystemExit("refusing existing batch output: %s" % out_root)
        out_root.mkdir(parents=True)
    bundles_root = out_root / "bundles"
    bundles_root.mkdir(exist_ok=True)

    entries: List[Dict[str, Any]] = []
    total_source_bytes = 0
    totals: Counter = Counter()
    opcode_counts: Counter = Counter()
    condition_status_counts: Counter = Counter()
    condition_tag_counts: Counter = Counter()
    variant_counts: Counter = Counter()
    variant_first: Dict[Tuple[str, str], Dict[str, Any]] = {}
    export_failures: List[Dict[str, Any]] = []
    contract_comparison: Optional[Dict[str, Any]] = None
    reused_count = 0
    exported_this_run = 0
    current_source_keys = set()

    for index, source in enumerate(sources, start=1):
        relative = source.relative_to(source_root)
        source_name = relative.as_posix()
        source_key = source_name.casefold()
        current_source_keys.add(source_key)
        source_sha256 = sha256_file(source)
        previous = previous_entries.get(source_key)
        try:
            reusable = reusable_bundle(previous, out_root, source_sha256, generation_fingerprint)
        except ValueError as exc:
            raise SystemExit("resume bundle is not reusable: %s" % exc)

        if reusable is not None:
            destination, reused_hashes = reusable
            return_code = 0 if previous.get("status") == "exported" else 3
            cli_summary = {"source_sha256": source_sha256}
            incremental_status = "reused"
            reused_count += 1
        else:
            if args.resume_existing:
                destination = destination_for_source(
                    out_root, relative, source_sha256, generation_fingerprint)
            else:
                destination = bundles_root / relative.with_suffix("")
            destination.parent.mkdir(parents=True, exist_ok=True)
            return_code, cli_summary = invoke_exporter(source, destination, args, workspace)
            incremental_status = "exported"
            exported_this_run += 1
        total_source_bytes += source.stat().st_size
        entry: Dict[str, Any] = {
            "source": source_name,
            "bundle": destination.relative_to(out_root).as_posix(),
            "source_bytes": source.stat().st_size,
            "exporter_return_code": return_code,
            "source_sha256": source_sha256,
            "generation_fingerprint": generation_fingerprint,
            "incremental_status": incremental_status,
        }

        if cli_summary is None or return_code not in (0, 3):
            entry["status"] = "export_failed"
            entry["error_code"] = "EXPORTER_EXIT_" + str(return_code)
            export_failures.append({"source": source_name, "error_code": entry["error_code"]})
        else:
            try:
                inspected, unknowns, file_opcodes, file_condition_status, file_condition_tags = inspect_bundle(destination)
                current_hashes = reused_hashes if reusable is not None else artifact_hashes(destination, source.name)
            except (OSError, ValueError, KeyError, TypeError):
                entry["status"] = "bundle_summary_failed"
                entry["error_code"] = "BUNDLE_OUTPUT_METADATA_UNREADABLE"
                export_failures.append({"source": source_name, "error_code": entry["error_code"]})
                entries.append(entry)
                continue
            entry["status"] = "exported_with_unknowns" if return_code == 3 else "exported"
            entry.update(inspected)
            if cli_summary.get("source_sha256", inspected["source_sha256"]) != source_sha256:
                raise SystemExit("source SHA changed during export: %s" % source_name)
            if inspected["source_sha256"] != source_sha256:
                raise SystemExit("bundle source SHA mismatch: %s" % source_name)
            entry["source_sha256"] = source_sha256
            entry["artifact_sha256"] = current_hashes
            for key in (
                "record_count", "standalone_count", "literal_count", "terminator_count",
                "unknown_segment_count", "parse_failure_count", "coverage_segment_count", "label_count",
            ):
                totals[key] += int(inspected.get(key, 0) or 0)
            totals["structural_complete_files"] += int(inspected["structural_complete"])
            totals["coverage_ok_files"] += int(inspected["coverage_ok"])
            totals["parsed_exports"] += 1
            opcode_counts.update(file_opcodes)
            condition_status_counts.update(file_condition_status)
            condition_tag_counts.update(file_condition_tags)
            for unknown in unknowns:
                key = (unknown["kind"], unknown["code"])
                variant_counts[key] += 1
                variant_first.setdefault(key, {"source": source_name, "offset": unknown.get("start")})
            if relative.as_posix().casefold() == "s01_01a.tob" and args.contract_reference:
                contract_comparison = compare_contract(destination, absolute(args.contract_reference))

        entries.append(entry)
        if index == 1 or index == len(sources) or index % 50 == 0 or entry["status"] == "export_failed":
            print("[{}/{}] {}".format(index, len(sources), entry["status"]), flush=True)

    high_opcodes = [
        {"opcode": opcode, "record_count": count}
        for opcode, count in sorted(opcode_counts.items())
        if opcode > HIGH_OPCODE_THRESHOLD
    ]
    unknown_variants = []
    for (kind, code), count in sorted(variant_counts.items()):
        item = {"kind": kind, "code": code, "count": count}
        item.update(variant_first[(kind, code)])
        unknown_variants.append(item)

    failed_count = len(export_failures)
    degraded_count = sum(1 for item in entries if item.get("status") == "exported_with_unknowns")
    removed_count = len(set(previous_entries) - current_source_keys)
    added_count = len(current_source_keys - set(previous_entries))
    batch_manifest = {
        "schema": "r-batch-scene-export-v1",
        "exporter": str(exporter),
        "source_root": str(source_root),
        "canonical_root": str(absolute(args.canonical_root)),
        "runtime_script": str(absolute(args.runtime_script)),
        "host_script": str(absolute(args.host_script)),
        "inline_reference": str(absolute(args.inline_reference)),
        "literal_reference": str(absolute(args.literal_reference)),
        "generation_inputs": input_fingerprint,
        "generation_fingerprint": generation_fingerprint,
        "bundle_contract_files": ["source/<source filename>"] + list(CONTRACT_FILES),
        "source_file_count": len(sources),
        "processed_file_count": len(entries),
        "parsed_export_count": totals["parsed_exports"],
        "export_failure_count": failed_count,
        "degraded_export_count": degraded_count,
        "source_bytes": total_source_bytes,
        "totals": {key: totals[key] for key in sorted(totals)},
        "observed_opcodes": count_map(opcode_counts),
        "condition_status_counts": count_map(condition_status_counts),
        "condition_tag_counts": count_map(condition_tag_counts),
        "runtime_high_opcodes_need_native_mapping": high_opcodes,
        "unknown_variants": unknown_variants,
        "contract_comparison": contract_comparison,
        "scene_execution": "not_run",
        "real_scene_full_run": "BLOCKED",
        "fullscene": False,
        "export_failures": export_failures,
        "incremental": {
            "mode": "resume_existing" if args.resume_existing else "fresh_export",
            "reused_file_count": reused_count,
            "exported_this_run_count": exported_this_run,
            "added_source_count": added_count,
            "removed_source_count": removed_count,
        },
        "files": entries,
    }
    batch_manifest["status"] = (
        "failed" if failed_count else ("exported_with_unknowns" if degraded_count else "exported")
    )
    write_json_atomic(out_root / "batch_manifest.json", batch_manifest)

    result = {
        "status": batch_manifest["status"],
        "out": str(out_root),
        "source_file_count": len(sources),
        "parsed_export_count": totals["parsed_exports"],
        "export_failure_count": failed_count,
        "degraded_export_count": degraded_count,
        "source_bytes": total_source_bytes,
        "record_count": totals["record_count"],
        "standalone_count": totals["standalone_count"],
        "literal_count": totals["literal_count"],
        "unknown_segment_count": totals["unknown_segment_count"],
        "unknown_variants": unknown_variants,
        "runtime_high_opcodes_need_native_mapping": high_opcodes,
        "incremental": batch_manifest["incremental"],
        "generation_fingerprint": generation_fingerprint,
        "sample_contract_equal": (
            contract_comparison.get("all_equal") if contract_comparison else None
        ),
        "scene_execution": "not_run",
        "real_scene_full_run": "BLOCKED",
    }
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 1 if failed_count else 0


if __name__ == "__main__":
    raise SystemExit(main())
