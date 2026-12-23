"""Check the frozen art release through its local, library-relative paths."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path

from PIL import Image

from 构建美术库 import APPROVED_PORTRAIT_METHODS, DELIVERY_SIZE, PREVIOUS_RELEASE, RELEASE, file_sha, image_spec


ROOT = Path(__file__).resolve().parent


def require(condition, diagnostic):
    if not condition:
        raise ValueError(diagnostic)


def jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def verify(full_decode):
    report = json.loads((ROOT / "摘要.json").read_text(encoding="utf-8"))
    require(report["release"] == RELEASE, "unexpected release")
    for name, expected in report["manifest_sha256"].items():
        require(file_sha(ROOT / name) == expected, name)
    jobs = {row["job_id"]: row for row in jsonl(ROOT / "工单索引.jsonl")}
    rows = jsonl(ROOT / "索引.jsonl")
    adopted = {row["job_id"]: row for row in jsonl(ROOT / "立绘补块采用.jsonl")}
    excluded_retry_raw = {row["excluded_retry_raw_sha256"] for row in adopted.values()
                          if row.get("excluded_retry_raw_sha256")}
    require(len(excluded_retry_raw) == 3
            and not excluded_retry_raw.intersection(row["sha256"] for row in rows), "excluded retry raw images")
    require(len(jobs) == report["work_orders"] == 2382, "work order uniqueness/coverage")
    require(len(rows) == report["storage"]["logical_files"], "indexed file count")
    predecessor = ROOT / "版本" / PREVIOUS_RELEASE.rsplit("/", 1)[-1]
    old_report_path = predecessor / "摘要.json"
    if old_report_path.is_file():
        old_report = json.loads(old_report_path.read_text(encoding="utf-8"))
        old_index = predecessor / "索引.jsonl"
        require(file_sha(old_index) == old_report["manifest_sha256"]["索引.jsonl"], old_index)
        previous = jsonl(old_index)
        unchanged = ("path", "origin_path", "job_id", "representation", "sha256", "width", "height", "rgba_sha256")
        old_media = Counter(tuple(row[key] for key in unchanged) for row in previous)
        new_media = Counter(tuple(row[key] for key in unchanged) for row in rows)
        added = new_media - old_media
        require(not old_media - new_media and sum(added.values()) == 29
                and {key[2] for key in added} == set(adopted), "predecessor media delta")
    by_path = {row["path"]: row for row in rows}
    require(len(by_path) == len({name.casefold() for name in by_path}) == len(rows), "case-fold path collision")
    counts = Counter()
    files = {}
    published_paths = defaultdict(set)
    representatives = {}
    current = set()
    groups = {}
    wide = portrait_patches = different_legacy_sources = reprojected_composites = 0
    reviewed_composites = set()
    methods = Counter()
    for row in rows:
        path = ROOT / row["path"]
        require(path.resolve().is_relative_to(ROOT) and path.is_file(), row["path"])
        stat = path.stat()
        require(stat.st_size == row["bytes"], row)
        require(row["sha256"] == row["origin_sha256"], row)
        inode = stat.st_dev, stat.st_ino
        files.setdefault(inode, row)
        canonical = by_path[row["canonical_path"]]
        require(os.path.samefile(path, ROOT / canonical["path"]), row)
        require(row["dedupe_sha256"] == canonical["dedupe_sha256"] and
                row["rgba_sha256"] == canonical["rgba_sha256"] and
                row["sha256"] == canonical["sha256"], row)
        groups.setdefault(row["dedupe_sha256"], canonical["path"])
        require(groups[row["dedupe_sha256"]] == canonical["path"], row)
        representatives.setdefault((row["status"], row["representation"]), row)
        require(row["runtime_binding"] == "pending", row)
        job_id = row["job_id"]
        if job_id:
            job = jobs[job_id]
            primary = row["source_identities"][0]
            if primary["asset_key"] != job["asset_key"]:
                require(row["status"] == "historical" and primary["relation"] == "legacy_selected_exact_rgba"
                        and primary["source"] == "OTR" and job["source"] == "OTA"
                        and any(a["asset_key"] == job["asset_key"]
                                and a["relation"] == "associated_current_job_source"
                                for a in row["source_identities"]), row)
                different_legacy_sources += 1
            published_paths[(job_id, row["status"])].add(row["path"])
        for derived in row["derived_from"]:
            for origin in derived["paths"]:
                require(by_path[origin]["origin_sha256"] == derived["sha256"], row)
        if row["media_acceptance"] == "user_dimension_table_pass":
            require(job_id not in current, row)
            current.add(job_id)
            require(row["processing_stage"] == "upscale_master" and row["status"] == "selected" and
                    row["is_upscale_result"] and row["completion_status"] == "completed", row)
            native = tuple(row["geometry"]["native_canvas"])
            target = DELIVERY_SIZE[native][:2]
            with Image.open(path) as image:
                require(image.format == "PNG" and image.size == target, row)
            counts[native] += 1
        if row["representation"] == "legacy_outpaint":
            require(row["status"] == "historical" and row["media_acceptance"] == "previous_user_visual_approval", row)
            with path.open("rb") as stream:
                md5 = hashlib.file_digest(stream, "md5").hexdigest()
            require(md5[:16] == row["evidence"]["md5_prefix"], row)
            wide += 1
        if row["status"] == "selected" and row["category"] == "portrait_component":
            geometry = row["geometry"]
            require(geometry["runtime_replace_mode"] == "replace_rgba_without_alpha_blend", row)
            left, top, right, bottom = geometry["runtime_rect"]
            require([right - left, bottom - top] == [row["width"], row["height"]], row)
            base = next(item for item in row["derived_from"] if item["kind"] == "placement_base")
            require(base["binding_status"] == "verified_file" and base["paths"], row)
            for anchor in base["paths"]:
                original = by_path[anchor]
                require(0 <= left < right <= original["width"] and 0 <= top < bottom <= original["height"], row)
            proof = row["evidence"].get("composite_rgba_sha256")
            if proof:
                require(len(base["paths"]) == 1 and by_path[base["paths"][0]]["representation"] ==
                        "runtime_reprojected_base", row)
                with Image.open(ROOT / base["paths"][0]) as source_image, Image.open(path) as patch_image:
                    composed = source_image.convert("RGBA")
                    composed.paste(patch_image.convert("RGBA"), (left, top))
                    require(hashlib.sha256(composed.tobytes()).hexdigest() == proof, row)
                reprojected_composites += 1
            review = row.get("visual_review")
            if review:
                require(review == adopted[job_id] == jobs[job_id]["visual_review"], row)
                require(job_id not in reviewed_composites and jobs[job_id]["selected_paths"] == [row["path"]], row)
                require(row["media_acceptance"] == "user_visual_review_passed"
                        and row["sha256"] == review["texture"]["sha256"]
                        and base["sha256"] == review["base"]["sha256"] and len(base["paths"]) == 1, row)
                with Image.open(ROOT / base["paths"][0]) as source_image, Image.open(path) as patch_image:
                    assembled = source_image.convert("RGBA")
                    assembled.paste(patch_image.convert("RGBA"), (left, top))
                    require(hashlib.sha256(assembled.tobytes()).hexdigest() ==
                            review["composite"]["rgba_sha256"], row)
                reviewed_composites.add(job_id)
                methods[review["selection_method"]] += 1
            portrait_patches += 1
    for row in jobs.values():
        for status in ("selected", "candidate", "historical"):
            require(set(row[status + "_paths"]) == published_paths[(row["job_id"], status)], row)
    require(len(current) == 1022 and counts == {native: values[2] for native, values in DELIVERY_SIZE.items()},
            "latest 1,022 image dimension coverage")
    require((wide, portrait_patches, different_legacy_sources, reprojected_composites) == (46, 826, 8, 1),
            "provenance, MD5 and component coverage")
    require(reviewed_composites == set(adopted) and methods == APPROVED_PORTRAIT_METHODS,
            "user-approved selection coverage")
    require(len(files) == report["storage"]["unique_file_records"], "physical file-record count")
    require(len(groups) == report["storage"]["exact_context_groups"], "exact group count")
    actual_media = {path.relative_to(ROOT).as_posix() for top in ("现行", "候选", "历史")
                    for path in (ROOT / top).rglob("*") if path.is_file()}
    require(actual_media == set(by_path), "unindexed media appeared")

    def check_file(row):
        path = ROOT / row["path"]
        if full_decode:
            spec = image_spec(path)
            for field in ("sha256", "rgba_sha256", "width", "height", "mode", "format", "alpha_range"):
                require(spec[field] == row[field], (path, field))
        else:
            require(file_sha(path) == row["sha256"], path)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(check_file, files.values()))
    if not full_decode:
        for row in representatives.values():
            spec = image_spec(ROOT / row["path"])
            require(spec["rgba_sha256"] == row["rgba_sha256"], row)
    print(json.dumps({"release": RELEASE, "work_orders": len(jobs), "logical_files": len(rows),
                      "physical_records_rehashed": len(files), "current_size_checks": len(current),
                      "decoded_pixel_checks": len(files) if full_decode else len(representatives),
                      "approved_historic_widescreen_checks": wide,
                      "separate_historical_source_checks": different_legacy_sources,
                      "component_replace_mode_checks": portrait_patches,
                      "reprojected_composites_checked": reprojected_composites,
                      "user_reviewed_composites_checked": len(reviewed_composites),
                      "user_reviewed_selection_methods": methods,
                      "excluded_retry_raw_hashes_absent": len(excluded_retry_raw),
                      "exact_context_groups": len(groups), "status": "passed"}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full-decode", action="store_true")
    verify(parser.parse_args().full_decode)
