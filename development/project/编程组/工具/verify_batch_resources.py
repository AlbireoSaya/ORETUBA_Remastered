#!/usr/bin/env python3
"""Independently verify the H18 catalogs, cache files and unresolved reasons."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List

from r_batch_asset_catalog import (
    load_audio_rows,
    load_elg_rows,
    ogg_facts,
    png_facts,
    read_json,
    sha256_file,
    write_json,
)

EXPECTED_UNRESOLVED = {
    "PIC\\BG06.ELG",
    "PIC\\BG06A.ELG",
    "PIC\\BG06B.ELG",
    "PIC\\BG07.ELG",
    "PIC\\BG07A.ELG",
    "PIC\\BG07B.ELG",
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--catalog-dir", required=True, type=Path)
    ap.add_argument("--cache-root", required=True, type=Path)
    ap.add_argument("--binding-plan", required=True, type=Path)
    ap.add_argument("--cache-manifest", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()

    catalog_dir = args.catalog_dir
    cache_root = args.cache_root
    plan = read_json(args.binding_plan)
    manifest = read_json(args.cache_manifest)
    checks: List[Dict[str, Any]] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        checks.append({"name": name, "passed": bool(condition), "detail": detail})

    elg_path = catalog_dir / "r_scene_elg_catalog.tjs"
    audio_path = catalog_dir / "r_scene_audio_catalog.tjs"
    check("elg_catalog_exists", elg_path.is_file(), str(elg_path))
    check("audio_catalog_exists", audio_path.is_file(), str(audio_path))
    elg_text = elg_path.read_text(encoding="utf-8") if elg_path.is_file() else ""
    audio_text = audio_path.read_text(encoding="utf-8") if audio_path.is_file() else ""
    elg_count = len(re.findall(r"%\[key:'", elg_text))
    audio_count = len(re.findall(r"%\[key:'se/", audio_text))
    check("elg_catalog_rows", elg_count == 1589, str(elg_count))
    check("audio_catalog_rows", audio_count == 436, str(audio_count))
    check("audio_catalog_declared_count", "count:436," in audio_text)

    resolved = plan.get("resolved", []) or []
    unresolved = plan.get("unresolved", []) or []
    summary = plan.get("summary", {})
    check("binding_summary_resolved", int(summary.get("resolved_unique_references", -1)) == 2025,
          str(summary.get("resolved_unique_references")))
    check("binding_summary_unresolved", int(summary.get("unresolved_unique_references", -1)) == 6,
          str(summary.get("unresolved_unique_references")))
    check("binding_resolved_count", len(resolved) == 2025, str(len(resolved)))
    check("binding_unresolved_count", len(unresolved) == 6, str(len(unresolved)))
    unresolved_names = {str(item.get("reference", "")) for item in unresolved}
    check("unresolved_exact_set", unresolved_names == EXPECTED_UNRESOLVED,
          json.dumps(sorted(unresolved_names), ensure_ascii=False))
    check("unresolved_family_notes", all(item.get("family_note") for item in unresolved))
    check("unresolved_no_resolution", all(not item.get("resolution") for item in unresolved))
    check("unresolved_reason_exact", all(item.get("reason") == "ARCHIVE_ENTRY_NOT_FOUND" for item in unresolved))

    cache_files = manifest.get("files", []) or []
    check("cache_manifest_count", len(cache_files) == 2025, str(len(cache_files)))
    actual_cache_files = [p for p in cache_root.rglob("*") if p.is_file()] if cache_root.is_dir() else []
    check("cache_file_count", len(actual_cache_files) == 2025, str(len(actual_cache_files)))
    check("cache_manifest_matches_disk", all((cache_root / item["cache_path"]).is_file() for item in cache_files))

    image_catalog = load_elg_rows(catalog_dir / "elg_assets" / "asset_catalog.json") if (catalog_dir / "elg_assets" / "asset_catalog.json").is_file() else {}
    # The H18 catalog is TJS, not JSON; validate through binding rows and disk.
    resolved_keys = {item["resolver_key"] for item in resolved if item["kind"] == "image"}
    audio_keys = {item["resolver_key"] for item in resolved if item["kind"] == "audio"}
    check("image_keys_unique", len(resolved_keys) == 1589, str(len(resolved_keys)))
    check("audio_keys_unique", len(audio_keys) == 436, str(len(audio_keys)))
    check("catalog_no_unresolved_keys", all(item["resolver_key"] not in elg_text.lower() for item in unresolved))

    bad_files: List[str] = []
    bad_hashes: List[str] = []
    image_dims: List[str] = []
    audio_codecs: List[str] = []
    for item in cache_files:
        path = cache_root / item["cache_path"]
        if not path.is_file():
            bad_files.append(item["cache_path"])
            continue
        if sha256_file(path) != item["sha256"]:
            bad_hashes.append(item["cache_path"])
        if item["cache_path"].startswith("elg_assets/images/"):
            try:
                facts = png_facts(path)
                image_dims.append("%dx%d" % (facts["png_width"], facts["png_height"]))
            except Exception as error:
                bad_files.append("%s:%s" % (item["cache_path"], error))
        elif item["cache_path"].startswith("audio_assets/se/"):
            try:
                facts = ogg_facts(path)
                audio_codecs.append(str(facts["codec"]))
            except Exception as error:
                bad_files.append("%s:%s" % (item["cache_path"], error))
        else:
            bad_files.append("unexpected-cache-prefix:" + item["cache_path"])
    check("cache_files_present", not bad_files, "; ".join(bad_files[:5]))
    check("cache_hashes", not bad_hashes, "; ".join(bad_hashes[:5]))
    check("image_png_dimensions_parsed", len(image_dims) == 1589, str(len(image_dims)))
    check("audio_ogg_pages_parsed", len(audio_codecs) == 436, str(len(audio_codecs)))
    check("audio_codecs_known", all(codec in ("vorbis", "opus", "flac") for codec in audio_codecs),
          json.dumps(sorted(set(audio_codecs))))
    check("no_placeholder_for_unresolved",
          all(not (cache_root / item["resolution"]).exists() for item in unresolved if item.get("resolution")))

    passed = all(item["passed"] for item in checks)
    result = {
        "schema": "r-batch-resource-binding-verification/1",
        "passed": passed,
        "checks": checks,
        "counts": {
            "resolved": len(resolved),
            "unresolved": len(unresolved),
            "images": 1589,
            "audio": 436,
            "cache_files": len(actual_cache_files),
            "cache_bytes": sum(p.stat().st_size for p in actual_cache_files),
        },
        "unresolved": unresolved,
        "catalog": {
            "elg": str(elg_path),
            "elg_sha256": sha256_file(elg_path).lower(),
            "elg_rows": elg_count,
            "audio": str(audio_path),
            "audio_sha256": sha256_file(audio_path).lower(),
            "audio_rows": audio_count,
        },
        "cache_root": str(cache_root),
        "cache_manifest": str(args.cache_manifest),
        "scene_execution": "not_run",
        "semantic_pass": False,
        "limits": [
            "Python file/catalog verification only; no TJS engine, scene or AV run.",
            "H19 denominator is text-item paths only; undecoded expressions are outside it.",
            "BG06/BG07 base entries remain unresolved; no frame was substituted.",
        ],
    }
    write_json(args.out, result)
    print(json.dumps({"ok": passed, "checks": len(checks),
                      "resolved": len(resolved), "unresolved": len(unresolved),
                      "out": str(args.out)}, ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
