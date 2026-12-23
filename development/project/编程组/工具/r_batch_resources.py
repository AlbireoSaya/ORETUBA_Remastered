#!/usr/bin/env python3
"""Build a resource-reference plan from the existing R batch records.

The plan preserves source/offset provenance and uses the existing formal
resolver as the intended consumer.  It never copies assets and does not bind
or execute a scene.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List

ASSET_RE = re.compile(
    r"(?i)([A-Za-z0-9_][A-Za-z0-9_ .\\/+-]*\.(?:elg|png|jpg|jpeg|bmp|ogg|wav|mp3|mpg|avi|wmv|psb|lpk))"
)
ROOT = Path(__file__).resolve().parents[4]
RESOLVER = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "原作忠实层" / "R" / "r_scene_elg_resolver.tjs"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8-sig") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError("expected JSON object: %s" % path)
    return value


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def kind_of(extension: str) -> str:
    ext = extension.lower()
    if ext in (".elg", ".png", ".jpg", ".jpeg", ".bmp"):
        return "image"
    if ext in (".ogg", ".wav", ".mp3"):
        return "audio"
    if ext in (".mpg", ".avi", ".wmv"):
        return "video"
    if ext == ".psb":
        return "task_or_script"
    return "container"


def resolve(rel: str, roots: List[Path]) -> str:
    rel_win = rel.replace("/", "\\").strip()
    for root in roots:
        candidate = root / rel_win
        if candidate.is_file():
            return str(candidate)
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--batch-manifest", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--asset-root", action="append", default=[], type=Path)
    args = ap.parse_args()
    batch_path = args.batch_manifest.expanduser().resolve()
    out = args.out.expanduser().resolve()
    if out.exists():
        raise SystemExit("refusing existing resource plan: %s" % out)
    batch = read_json(batch_path)
    files = batch.get("files", [])
    roots = [p.expanduser().resolve() for p in args.asset_root]
    refs: Dict[str, Dict[str, Any]] = {}
    total_sites = 0
    sources_with_refs = set()
    for item in sorted(files, key=lambda row: str(row.get("source", "")).casefold()):
        source_name = str(item.get("source", ""))
        bundle_dir = (batch_path.parent / str(item.get("bundle", ""))).resolve()
        records_path = bundle_dir / "records.json"
        if not records_path.is_file():
            raise SystemExit("missing records for %s" % source_name)
        records_doc = read_json(records_path)
        for record in records_doc.get("records", []):
            ordinal = record.get("ordinal")
            start = record.get("start")
            for hit in record.get("items", []):
                text = hit.get("text")
                if not isinstance(text, str) or not text:
                    continue
                for match in ASSET_RE.finditer(text):
                    rel = match.group(1).strip().replace("/", "\\")
                    if not rel:
                        continue
                    entry = refs.setdefault(rel.casefold(), {
                        "reference": rel,
                        "kind": kind_of(Path(rel).suffix),
                        "sites": [],
                    })
                    entry["sites"].append({
                        "source": source_name,
                        "ordinal": ordinal,
                        "start": start,
                    })
                    total_sites += 1
                    sources_with_refs.add(source_name)
    references = []
    unresolved = 0
    by_kind: Counter = Counter()
    for key in sorted(refs):
        entry = refs[key]
        resolved = resolve(entry["reference"], roots) if roots else ""
        if resolved:
            entry["resolved"] = resolved
        else:
            entry["resolved"] = ""
            unresolved += 1
        by_kind[entry["kind"]] += 1
        references.append(entry)
    out.mkdir(parents=True)
    result = {
        "schema": "r-batch-resource-plan/1",
        "batch_manifest": str(batch_path),
        "batch_manifest_sha256": sha256_file(batch_path),
        "asset_roots": [str(path) for path in roots],
        "resolver": {
            "path": str(RESOLVER),
            "sha256": sha256_file(RESOLVER) if RESOLVER.is_file() else "",
            "binding_status": "plan_only_not_bound",
            "consumer": "existing RScene ELG resolver / scene bundle resource adapter",
        },
        "summary": {
            "reference_sites": total_sites,
            "unique_references": len(references),
            "resolved_unique_references": len(references) - unresolved,
            "unresolved_unique_references": unresolved,
            "sources_with_references": len(sources_with_refs),
            "by_kind": dict(sorted(by_kind.items())),
            "binding_status": "plan_only_not_bound",
            "asset_copy": False,
        },
        "references": references,
        "unresolved": [entry["reference"] for entry in references if not entry["resolved"]],
    }
    write_json(out / "resource_plan.json", result)
    verification = {
        "schema": "r-batch-resource-verification/1",
        "passed": len(references) == len(set(entry["reference"].casefold() for entry in references)),
        "reference_sites": total_sites,
        "unique_references": len(references),
        "unresolved_unique_references": unresolved,
        "sources_with_references": len(sources_with_refs),
        "binding_status": "plan_only_not_bound",
        "no_asset_copy": True,
        "resolver_sha256": result["resolver"]["sha256"],
    }
    write_json(out / "resource_verification.json", verification)
    print(json.dumps({
        "status": "ok",
        "resource_plan": str(out / "resource_plan.json"),
        "reference_sites": total_sites,
        "unique_references": len(references),
        "unresolved": unresolved,
        "binding_status": "plan_only_not_bound",
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
