"""Audit installed image calls and build a portable, original-coordinate HD media layer."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
import os
from pathlib import Path
import runpy
import sqlite3
import struct
import tempfile

from asset_variants import HERE, LIBRARY, SCREEN_ORDER, file_record, load_images, tsv
from runtime_assets import copy_verified, file_sha, write_json


ROOT = HERE.parents[5]
ORIGIN = ROOT / "工具/五源素材索引/asset-index.sqlite3"
CATALOG = LIBRARY / "catalog-r02.sqlite3"
INSTALLED = ROOT / "成品/我们没有翅膀_Godot试玩"
SCHEMA = "wingless-hd-media/1"
FULL_ROLES = {
    "background", "cg", "event_cg", "event_image", "named_cg_or_overlay", "overlay_effect",
    "picture", "background_main", "background_image", "named_scene_image", "stage-background",
    "staged-picture", "scene_main", "ending_scene", "draw_bg",
}
PORTRAIT_ROLES = {
    "portrait_pose", "portrait_set", "portrait_image", "character_image", "character_pose",
    "character_staged_pose", "previous_pose_during_replacement", "bustshot",
}
CHAPTER_SITES = {12868, 13028, 13792, 14976, 15088, 15544, 15656, 15744, 27720, 38192, 40940}
RELEASE_PINS = {
    "Wingless.pck": "7c230abf775ad7b652e043877b4985ff7b4add51d6d04bdfc578180a3041ff0f",
    "formal_data/media-resources.json": "55f69d35167a72ea10e2cc041055161771d9841774bba1b4a941b8b1c7a0eed2",
    "formal_data/presentation-media-index.json": "71816fc8bfc35a959ab198c75b3caa5a4806ebab670e956a351c61590ab0991f",
}


def readonly(path):
    return path.absolute().as_uri() + "?mode=ro"


def origin_geometry(record):
    b = record.get("bindings") or {}
    origin = [b.get("elg_offset_x"), b.get("elg_offset_y")]
    if None in origin:
        anchor = b.get("anchor") or {}
        if anchor.get("source") == "original ELG signed header offset":
            origin = [anchor.get("x"), anchor.get("y")]
    return [record.get("width"), record.get("height")], origin if None not in origin else None


def resized_proportion(before, after):
    return (
        all(type(value) is int and value > 0 for value in before + after)
        and all(n > o for o, n in zip(before, after))
        and abs(before[0] * after[1] - before[1] * after[0]) <= max(before)
    )


def native_identity(record):
    size, origin = origin_geometry(record)
    return record.get("visual_sha256"), tuple(size), tuple(origin) if origin is not None else None


def selected_art(db):
    rows = db.execute("""
        SELECT record_json FROM variant WHERE category='art' AND status='selected'
          AND representation IN ('proportional_master','portrait_master','component_texture')
    """)
    return [json.loads(row[0]) for row in rows]


def select_components(art, sources, by_digest, explicit_recipes):
    digest = art["sha256"]
    if digest in explicit_recipes:
        return explicit_recipes[digest]
    geometry = art["geometry"]
    if geometry.get("runtime_replace_mode") != "replace_rgba_without_alpha_blend":
        return None
    derived = [d for d in art.get("derived_from", []) if d["kind"] == "placement_base"
               and d["binding_status"] == "verified_file" and d.get("paths")]
    if len(derived) != 1:
        return None
    base = by_digest.get(derived[0]["sha256"])
    rect = geometry.get("runtime_rect")
    size, _ = origin_geometry(sources[(art["source"], art["asset_key"])])
    known_native = geometry.get("native_target_canvas", geometry.get("native_canvas"))
    if (not base or not rect or geometry.get("runtime_rect_space") != "accepted_master_local"
            or known_native != size):
        return None
    extent = [base["width"], base["height"]]
    l, t, r, b = rect
    if not (0 <= l < r <= extent[0] and 0 <= t < b <= extent[1]
            and [r - l, b - t] == [art["width"], art["height"]]):
        return None
    return {"operation": "replace_rgba",
            "files": {"base": file_record(LIBRARY / base["path"], base["sha256"]),
                      "patch": file_record(LIBRARY / art["path"], digest)},
            "geometry": {"base_size": extent, "raster_size": extent, "patch_rect": rect,
                         "coordinate_space": "accepted_master_local",
                         "composition": "replace_rgba_without_alpha_blend"}}


def image_candidates(db, native, recipes):
    """Hash equality is required for aliases, in addition to the native canvas and origin."""
    signatures = defaultdict(list)
    for key, asset in native.items():
        sig = native_identity(asset)
        if asset.get("frame_count", 1) == 1 and sig[0]:
            signatures[sig].append(key)
    arts = selected_art(db)
    bases = {base["sha256"]: base for row in db.execute(
        "SELECT record_json FROM variant WHERE category='art' AND status='selected' "
        "AND representation IN ('runtime_sprite','technical_base_texture','runtime_reprojected_base')"
    ) if (base := json.loads(row[0])).get("sha256")}
    reviewed = {r["files"]["patch"]["sha256"]: r for r in recipes if r["intent"] == "component"}
    result = defaultdict(list)
    for art in arts:
        key = art["source"], art["asset_key"]
        original = native.get(key)
        if not original or original.get("frame_count", 1) != 1:
            continue
        size, origin = origin_geometry(original)
        shape = [art.get("width"), art.get("height")]
        rep = art["representation"]
        if rep == "component_texture":
            choice = select_components(art, native, bases, reviewed)
            if not choice:
                continue
            roles = PORTRAIT_ROLES
        else:
            if not resized_proportion(size, shape):
                continue
            roles = FULL_ROLES if rep == "proportional_master" else PORTRAIT_ROLES
            choice = {"operation": "file",
                      "files": {"main": file_record(LIBRARY / art["path"], art["sha256"])},
                      "geometry": {"raster_size": shape}}
        geometry = dict(choice["geometry"], native_size=size, native_origin=origin)
        geometry["raster_size"] = geometry.get("raster_size") or geometry["base_size"]
        geometry["texture_scale"] = [r / n for r, n in zip(geometry["raster_size"], size)]
        identities = signatures.get(native_identity(original), [key])
        for identity in identities:
            if identity != key and origin is None:
                continue
            rule = "same_source_key" if identity == key else "same_rgba_canvas_and_origin"
            candidate = {**choice, "geometry": geometry, "job_id": art["job_id"],
                         "intent": "component" if rep == "component_texture" else "full_texture",
                         "master_source": key[0], "master_asset_key": key[1],
                         "basis": rule, "roles": roles,
                         "representation": rep}
            result[identity].append(candidate)

    orders = {row["工单ID"]: row for row in tsv(SCREEN_ORDER)}
    for r in recipes:
        if r["intent"] != "overlay":
            continue
        key = r["source"], r["asset_key"]
        order = orders[r["job_id"]]
        original = native[key]
        base_id = r["geometry"]["base_identity"]
        base = native[(base_id["source"], base_id["asset_key"])]
        size, origin = origin_geometry(original)
        g = r["geometry"]
        if (original["visual_sha256"] != order["原生目标RGBA_SHA256"]
                or base["visual_sha256"] != order["原生底图RGBA_SHA256"]
                or origin_geometry(base) != (size, origin) or g["native_size"] != size):
            continue
        result[key].append({
            **r, "geometry": dict(g, native_origin=origin, raster_size=g["base_size"],
                                  texture_scale=[raster / source for raster, source in
                                                 zip(g["base_size"], size)]),
            "master_source": base_id["source"], "master_asset_key": base_id["asset_key"],
            "basis": "exact_original_background_state", "representation": "verified_screen_overlay",
            "roles": {"background", "background_image"},
        })

    ids = defaultdict(list)
    for r in recipes:
        if r["intent"] != "cutin":
            continue
        key = r["source"], r["asset_key"]
        primary = native[key]
        for use in r["uses"]:
            identity = use["source"], use["asset_key"]
            before = native.get(identity)
            full = [0, 0, *r["geometry"]["native_size"]]
            if (before and use["texture_rect"] == full and
                    (identity == key or origin_geometry(before)[1] is not None) and
                    native_identity(before) == native_identity(primary) and
                    native_identity(before)[0] == r["evidence"]["source_rgba"]):
                ids[use["use_id"]].append({
                    **r, "geometry": dict(r["geometry"], native_origin=origin_geometry(before)[1]),
                    "master_source": key[0], "master_asset_key": key[1],
                    "basis": "indexed_full_texture_use_with_same_rgba_canvas_and_origin",
                    "representation": "verified_full_cutin",
                })
    return result, ids


def choose(candidates):
    if not candidates:
        return None

    def priority(r):
        return (r["intent"] == "cutin", r["intent"] == "overlay",
                r["basis"] == "same_source_key")

    top = max(priority(r) for r in candidates)
    viable = [r for r in candidates if priority(r) == top]
    variants = {tuple((k, f["sha256"]) for k, f in sorted(r["files"].items())) for r in viable}
    return viable[0] if len(variants) == 1 else None


def png_size(path):
    with path.open("rb") as stream:
        header = stream.read(29)
    if len(header) != 29 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError(f"invalid PNG {path}")
    return list(struct.unpack(">II", header[16:24]))


class Payload:
    def __init__(self, out):
        self.out = out
        self.records = {}

    def add(self, spec, shape):
        digest = spec["sha256"]
        prefix = f"media/{digest[:2]}/{digest}.png"
        if digest not in self.records:
            dest = self.out / prefix
            dest.parent.mkdir(parents=True, exist_ok=True)
            if spec.get("member"):
                copy_verified(spec, dest)
                provenance = "verified_zip_member"
            else:
                source = Path(spec["path"])
                if file_sha(source) != digest:
                    raise ValueError(f"output file identity changed: {source}")
                try:
                    os.link(source, dest)
                    provenance = "verified_hardlink"
                except OSError:
                    copy_verified(spec, dest)
                    provenance = "verified_copy"
            self.records[digest] = {"sha256": digest, "bytes": dest.stat().st_size,
                                    "shape": png_size(dest), "path": prefix,
                                    "materialization": provenance}
        if self.records[digest]["shape"] != shape:
            raise ValueError(f"raster dimensions changed for {digest}")
        return "res://" + prefix

    def descriptor(self, recipe):
        g = recipe["geometry"]
        size = g.get("raster_size") or g.get("base_size")
        rect = g.get("patch_rect")
        files = {key: self.add(spec, [rect[2] - rect[0], rect[3] - rect[1]]
                               if key == "patch" else size)
                 for key, spec in recipe["files"].items()}
        return {"operation": recipe["operation"], "files": files, "geometry": g,
                "job_id": recipe["job_id"], "intent": recipe["intent"],
                "basis": recipe.get("basis"), "runtime_binding": "geometry_and_bytes_verified",
                "master_source": recipe.get("master_source", recipe.get("source")),
                "master_asset_key": recipe.get("master_asset_key", recipe.get("asset_key"))}


def media_path(root, res):
    if not isinstance(res, str) or not res.startswith("res://"):
        return None
    part = Path(res.removeprefix("res://"))
    if part.is_absolute() or ".." in part.parts:
        raise ValueError(f"nonportable runtime path {res}")
    return root / part


def read_installed(data):
    manifest = json.loads((data / "media-resources.json").read_bytes())
    index = json.loads((data / "presentation-media-index.json").read_bytes())
    if index["source_manifest_sha256"] != file_sha(data / "media-resources.json"):
        raise ValueError("installed per-scene index has a different media plan")
    manifest_images = [r for r in manifest["assets"] if r["kind"] == "image"]
    indexed_images = []
    for scene in index["scenes"]:
        entries = json.loads((data / scene["file"]).read_bytes())
        if len(entries) != scene["assets"]:
            raise ValueError(f"installed per-scene size mismatch: {scene['scene']}")
        indexed_images.extend(r for r in entries if r["kind"] == "image")
    def identity(row):
        return json.dumps(row, ensure_ascii=False, sort_keys=True)
    if Counter(map(identity, indexed_images)) != Counter(map(identity, manifest_images)):
        raise ValueError("installed per-scene references differ from image plan")
    return indexed_images, manifest, index


def apply_installed_exact(data, out, manifest, index, by_use_id, bindings):
    """Publish the updated compatible runtime descriptors for already installed exact calls."""
    replaced = Counter()

    def update(row):
        ref = row["reference"]
        if row["kind"] != "image" or ref.get("use_id") is None:
            return row
        hit = by_use_id.get(str(ref["use_id"]))
        if not hit:
            return row
        if any(ref.get(key) != hit[key] for key in ("source", "scene", "asset_key")):
            raise ValueError(f"installed reference disagrees with formal use {ref}")
        descriptor = bindings[hit["binding"]]
        if row.get("files") == descriptor["files"] and row.get("operation") == descriptor["operation"]:
            return row
        return {**row, "files": descriptor["files"], "operation": descriptor["operation"],
                "status": "staged", "reason": "exact_native_use_hd_media",
                "runtime_binding": descriptor["runtime_binding"], "hd_job_id": descriptor["job_id"],
                "geometry": {**row["geometry"], **descriptor["geometry"]},
                "fallback_files": row.get("files", {})}

    new_assets = []
    for row in manifest["assets"]:
        updated = update(row)
        if updated is not row:
            replaced[row["reference"]["source"]] += 1
        new_assets.append(updated)
    manifest["assets"] = new_assets
    manifest_path = out / "media-resources.json"
    write_json(manifest_path, manifest)
    index["source_manifest_sha256"] = file_sha(manifest_path)
    changed_scenes = 0
    (out / "presentation-media").mkdir()
    for scene in index["scenes"]:
        leaf = scene["file"]
        old = json.loads((data / leaf).read_bytes())
        new = [update(row) for row in old]
        if new != old:
            write_json(out / leaf, new)
            changed_scenes += 1
    write_json(out / "presentation-media-index.json", index)
    return replaced, changed_scenes


def build(db, installed, out):
    for leaf, expected in RELEASE_PINS.items():
        if file_sha(installed / leaf) != expected:
            raise ValueError(f"installed baseline changed: {leaf}")
    data = installed / "formal_data"
    library = runpy.run_path(str(LIBRARY / "asset_library.py"))
    installed_images, manifest, runtime_index = read_installed(data)
    exact = defaultdict(list)
    loose = defaultdict(list)
    deployed_files = {}

    def read_installed_file(resource):
        if resource in deployed_files:
            return
        leaf = media_path(data, resource)
        if not leaf or not leaf.is_file():
            deployed_files[resource] = "missing"
        elif len(leaf.stem) == 64 and file_sha(leaf) == leaf.stem:
            deployed_files[resource] = "verified_sha256"
        else:
            raise ValueError(f"installed content digest differs: {resource}")

    for index, row in enumerate(installed_images):
        ref = row["reference"]
        identity = ref["source"], ref["scene"], ref.get("asset_key")
        use_id = ref.get("use_id")
        if use_id is not None:
            exact[use_id].append(index)
        elif identity[2]:
            loose[identity].append(index)
        for value in row.get("files", {}).values():
            read_installed_file(value)

    native = {(row["source"], row["asset_key"]): json.loads(row["record_json"])
              for row in db.execute("SELECT * FROM origin.asset WHERE kind='image'")}
    grouped = load_images(db)
    recipes = [row for group in grouped.values() for row in group]
    selectable, cutin_uses = image_candidates(db, native, recipes)
    payload = Payload(out)
    job_inventory = [{
        "reference": {"source": r["source"], "asset_key": r["asset_key"], "job_id": r["job_id"],
                      "intent": r["intent"]},
        **payload.descriptor(r),
        "dispatch": "explicit_state_and_clean_base_required" if r["intent"] == "overlay"
        else "request_selected_source_site",
    } for r in recipes]
    jobs_by_use = defaultdict(set)
    for recipe in recipes:
        for use in recipe.get("uses", []):
            jobs_by_use[use["use_id"]].add(recipe["job_id"])

    stats = defaultdict(Counter)
    scene_stats = defaultdict(Counter)
    selected_scenes = set()
    by_native_site = {}
    jobs_used = defaultdict(Counter)
    compact_bindings = {}
    by_use_id = {}
    query = library["USE_QUERY"] + """
       WHERE u.kind='image' AND (sc.status='selected' OR EXISTS
           (SELECT 1 FROM scope_use su WHERE su.use_id=u.use_id
            AND json_extract(su.record_json,'$.admit_assets')=1))
       ORDER BY u.source,u.scene,u.use_id
    """
    with (out / "selected-image-uses.jsonl").open("x", encoding="utf-8", newline="\n") as stream:
        for row in db.execute(query):
            use = library["use_data"](row, library["scoped"](row))
            if use["product_status"] != "selected":
                continue
            source, scene, key = row["source"], row["scene"], row["asset_key"]
            use_id = use["use_id"]
            matches = exact[use_id]
            candidates = [r for r in selectable[(source, key)] if use["role"] in r["roles"]]
            eligible = candidates + cutin_uses[use_id]
            chosen = choose(eligible)
            binding_id = None
            if chosen:
                binding_id = f'{source}:{key}:{chosen["job_id"]}'
                if binding_id not in compact_bindings:
                    compact_bindings[binding_id] = payload.descriptor(chosen)
                by_use_id[str(use_id)] = {"source": source, "scene": scene, "asset_key": key,
                                          "binding": binding_id}
            stats[source]["selected_image_uses"] += 1
            stats[source]["installed_exact_use"] += bool(matches)
            stats[source]["installed_exact_nonconditional_use"] += any(
                not installed_images[i].get("native_dependency") for i in matches)
            stats[source]["installed_same_scene_key_without_use_id"] += bool(loose[(source, scene, key)])
            stats[source]["eligible_hd_use"] += bool(chosen)
            stats[source]["ambiguous_hd_use"] += bool(eligible and not chosen)
            counts = scene_stats[(source, scene)]
            counts["selected_image_uses"] += 1
            counts["installed_exact_use"] += bool(matches)
            counts["eligible_hd_use"] += bool(chosen)
            selected_scenes.add((source, scene))
            all_jobs = set(jobs_by_use[use_id])
            all_jobs.update(r["job_id"] for r in grouped.get((source, key), []) if r["intent"] != "cutin")
            for job in all_jobs:
                jobs_used[job]["selected_source_uses"] += 1
                jobs_used[job]["installed_exact_use"] += bool(matches)
            record = {"source": source, "scene": scene, "use_id": use_id, "site": use["site"],
                      "asset_key": key, "role": use["role"], "source_condition": use["status"],
                      "installed_exact": matches, "installed_same_scene_key": loose[(source, scene, key)],
                      "hd_binding": binding_id, "eligible_jobs": sorted({r["job_id"] for r in eligible}),
                      "authoring_jobs": sorted(all_jobs)}
            stream.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
            coord = use["site_coordinates"]
            if source == "OT" and scene == "s01_02a.sob" and coord and coord[0] in CHAPTER_SITES:
                by_native_site[(coord[0], key)] = [use_id, binding_id]

    # The chapter's dedicated handler already consumes this exact layout and uses native display geometry.
    chapter = json.loads((data / "presentation-visual-chapter01-media.json").read_bytes())
    chapter_changes = {}
    for key, legacy in chapter["assets"].items():
        for value in legacy.get("files", {}).values():
            read_installed_file(value)
        size = legacy.get("geometry", {}).get("native_size")
        original = native.get(("OT", key))
        if not original or origin_geometry(original)[0] != size:
            continue
        chosen = choose(selectable[("OT", key)])
        if chosen:
            updated = payload.descriptor(chosen)
            chapter_changes[key] = {"before": legacy.get("files"), "after": updated["files"]}
            geometry = dict(legacy["geometry"], **updated["geometry"])
            chapter["assets"][key] = {**legacy, **updated, "geometry": geometry,
                                       "fallback_files": legacy.get("files")}
    sample = [{"offset": offset, "asset_key": key, "use_id": match[0], "binding": match[1]}
              for (offset, key), match in sorted(by_native_site.items())]
    for item in sample:
        key = item["asset_key"]
        if key not in chapter["assets"]:
            binding = item["binding"]
            if binding:
                chapter["assets"][key] = {"asset_key": key, **compact_bindings[binding]}
                continue
            original, = db.execute("""
                SELECT record_json FROM variant
                WHERE category='original' AND status='available' AND source='OT' AND asset_key=?
            """, (key,)).fetchall()
            r = json.loads(original[0])
            size, origin = origin_geometry(native[("OT", key)])
            exact_original = payload.add(file_record(LIBRARY / r["path"], r["sha256"]), size)
            chapter["assets"][key] = {
                "asset_key": key, "files": {"main": exact_original}, "operation": "file",
                "geometry": {"native_size": size, "native_origin": origin, "raster_size": size},
                "basis": "exact_original",
            }
    write_json(out / "presentation-visual-chapter01-media.json", chapter)
    for row in job_inventory:
        key = row["reference"]["job_id"]
        row["selected_source_evidence"] = jobs_used[key]
        verified = [f for f in row["files"].values() if deployed_files.get(f) == "verified_sha256"]
        row["installed_matching_hd_files"] = verified
        row["installed_complete_recipe"] = len(verified) == len(row["files"])
    write_json(out / "hd-media.json", {"schema": SCHEMA, "bindings": compact_bindings, "by_use_id": by_use_id,
                                      "recipes": job_inventory, "chapter01_sites": sample})
    with (out / "installed-image-requests.jsonl").open("x", encoding="utf-8", newline="\n") as stream:
        for index, row in enumerate(installed_images):
            ref = row["reference"]
            info = {"id": index, **row, "verified_files": {f: deployed_files[f] for f in row.get("files", {}).values()}}
            stream.write(json.dumps(info, ensure_ascii=False, separators=(",", ":")) + "\n")
            stats[ref["source"]]["installed_image_requests"] += 1
            stats[ref["source"]]["installed_legacy_fallback_requests"] += row["reason"] == "explicit_product_fallback"
            stats[ref["source"]]["installed_native_conditional_requests"] += bool(row.get("native_dependency"))
            counts = scene_stats[(ref["source"], ref["scene"])]
            counts["installed_image_requests"] += 1
            counts["installed_legacy_fallback_requests"] += row["reason"] == "explicit_product_fallback"
    for source, _ in selected_scenes:
        stats[source]["selected_scenes_with_image_use"] += 1
    write_json(out / "scene-image-counts.json", {"schema": SCHEMA, "scenes": [
        {"source": k[0], "scene": k[1], **v} for k, v in sorted(scene_stats.items())]})
    replaced, changed_scenes = apply_installed_exact(
        data, out, manifest, runtime_index, by_use_id, compact_bindings)
    write_json(out / "hd-stage.json", {"schema": SCHEMA, "files": list(payload.records.values())})
    write_json(out / "summary.json", {"schema": SCHEMA, "baseline": RELEASE_PINS,
               "catalog_sha256": file_sha(CATALOG), "origin_sha256": file_sha(ORIGIN),
               "source_counts": dict(stats), "installed_image_files": len(deployed_files),
               "installed_missing_image_files": sum(v == "missing" for v in deployed_files.values()),
               "compatible_manifest_replacements": replaced, "changed_scene_media_files": changed_scenes,
               "payload_file_count": len(payload.records),
               "recipes_by_intent": dict(Counter(r["reference"]["intent"] for r in job_inventory)),
               "installed_complete_recipes_by_intent": dict(Counter(
                   r["reference"]["intent"] for r in job_inventory if r["installed_complete_recipe"])),
               "chapter01_changes": chapter_changes, "chapter01_sites": sample})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installed", type=Path, default=INSTALLED)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    output = args.out.resolve()
    if output.exists():
        parser.error("choose a fresh output directory")
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".hd-media-") as tmp, \
            closing(sqlite3.connect(readonly(CATALOG), uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("ATTACH DATABASE ? AS origin", (readonly(ORIGIN),))
        package = Path(tmp) / "payload"
        package.mkdir()
        build(db, args.installed.resolve(), package)
        if output.exists():
            raise ValueError(f"destination already created: {output}")
        package.rename(output)
    print(output)


if __name__ == "__main__":
    main()
