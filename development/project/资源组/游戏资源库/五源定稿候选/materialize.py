"""Freeze one portable offline catalogue of admitted five-source media use sites."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
import hashlib
from itertools import groupby
import json
from pathlib import Path, PurePosixPath
import re
import runpy
import shutil
import sqlite3
import sys
import tempfile

from PIL import Image


HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parent
sys.path.insert(0, str(LIBRARY))
import asset_library as source_catalog


WORKSPACE = source_catalog.WORKSPACE
SCRIPT = LIBRARY.parent / "剧本/Godot正式剧本"
MEDIA = SCRIPT / "素材引用"
OT = SCRIPT / "逐场演出/OT"
HD = WORKSPACE / "临时/Godot-HD-media-build14-r03"
ORIGINAL = LIBRARY / "原始媒体/manifest.jsonl"
SCREEN_REVIEW = LIBRARY / "验收/独审-背景补块屏内版-r01.md"
OT_ASSETS = Path("X:/E盘暂存/codex借用/临时/five-source-used-assets-20261122/OT")
SOURCES = source_catalog.SOURCES
SCHEMA = "five-source-final-media/1"
KNOWN_STOP = {
    "use_id": 74158, "source": "OTA", "scene": "21_3a", "pc": 8625,
    "source_sha256": "a0bd40ccd0af1588775680c46e380a839badd4871a5e29f1a81a1b8f894c6f5a",
    "action": "stop_now", "review": "pending",
}


SQL = """
CREATE TABLE metadata(key TEXT PRIMARY KEY,value_json TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE media_object(
    object_id TEXT PRIMARY KEY, kind TEXT NOT NULL, format TEXT NOT NULL,
    relative_path TEXT NOT NULL UNIQUE, byte_sha256 TEXT NOT NULL UNIQUE, bytes INTEGER NOT NULL,
    image_json TEXT
) WITHOUT ROWID;
CREATE TABLE object_provenance(
    object_id TEXT NOT NULL REFERENCES media_object,
    input_path TEXT NOT NULL, input_byte_sha256 TEXT NOT NULL,
    PRIMARY KEY(object_id,input_path)
) WITHOUT ROWID;
CREATE TABLE canonical_asset(
    canonical_id TEXT PRIMARY KEY, kind TEXT NOT NULL, operation TEXT NOT NULL,
    composition_json TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE asset_part(
    canonical_id TEXT NOT NULL REFERENCES canonical_asset, part TEXT NOT NULL,
    object_id TEXT NOT NULL REFERENCES media_object, PRIMARY KEY(canonical_id,part)
) WITHOUT ROWID;
CREATE TABLE asset_alias(
    source TEXT NOT NULL, asset_key TEXT NOT NULL, kind TEXT NOT NULL,
    source_entity_id TEXT, raw_sha256 TEXT, original_asset_json TEXT NOT NULL,
    original_file_json TEXT, PRIMARY KEY(source,asset_key)
) WITHOUT ROWID;
CREATE TABLE approved_movie(
    source TEXT NOT NULL, asset_key TEXT NOT NULL, canonical_id TEXT NOT NULL REFERENCES canonical_asset,
    evidence_json TEXT NOT NULL, PRIMARY KEY(source,asset_key),
    FOREIGN KEY(source,asset_key) REFERENCES asset_alias
) WITHOUT ROWID;
CREATE TABLE asset_call(
    call_id TEXT PRIMARY KEY, source TEXT NOT NULL, scene TEXT NOT NULL,
    use_id INTEGER UNIQUE, site_json TEXT NOT NULL, pc INTEGER, asset_key TEXT,
    kind TEXT NOT NULL, role TEXT, original_status TEXT NOT NULL, scope_status TEXT NOT NULL,
    selection_status TEXT NOT NULL, reason TEXT NOT NULL,
    canonical_id TEXT REFERENCES canonical_asset,
    original_ref_json TEXT NOT NULL, geometry_json TEXT, selection_evidence_json TEXT,
    FOREIGN KEY(source,asset_key) REFERENCES asset_alias
) WITHOUT ROWID;
CREATE INDEX call_site ON asset_call(source,scene,site_json,asset_key);
CREATE INDEX call_pc ON asset_call(source,scene,pc,asset_key);
CREATE INDEX call_alias ON asset_call(source,asset_key);
CREATE INDEX call_canonical ON asset_call(canonical_id);
CREATE INDEX call_status ON asset_call(source,selection_status);
"""


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True,
                      allow_nan=False).encode("utf-8")


def json_text(value):
    return json_bytes(value).decode("utf-8")


def read_json(path):
    return json.loads(path.read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    return source_catalog.sha256(path)


def input_path(path):
    return path.relative_to(WORKSPACE).as_posix() if path.is_relative_to(WORKSPACE) else path.as_posix()


def check(condition, details):
    if not condition:
        raise ValueError(details)


@dataclass(frozen=True)
class Blob:
    path: Path
    sha256: str
    bytes: int
    kind: str
    format: str
    size: tuple | None = None
    rgba8_sha256: str | None = None
    provenance: str | None = None


def image_facts(path):
    with Image.open(path) as encoded:
        check(getattr(encoded, "n_frames", 1) == 1, f"Animated file requires separate verification: {path}")
        rgba = encoded.convert("RGBA")
        rgba_hash = digest(rgba.tobytes())
        bbox = rgba.getchannel("A").getbbox()
        if bbox and bbox == (0, 0, *rgba.size):
            edge_digest = rgba_hash
        else:
            edge_digest = digest(rgba.crop(bbox).tobytes()) if bbox else None
        return {
            "size": rgba.size, "rgba8_sha256": rgba_hash,
            "alpha_bbox": bbox, "alpha_window_rgba8_sha256": edge_digest,
        }


def inspect(blob):
    check(blob.path.stat().st_size == blob.bytes, f"Byte count changed: {blob.path}")
    check(file_sha(blob.path) == blob.sha256, f"SHA-256 changed: {blob.path}")
    if blob.kind == "image" and blob.format == "png":
        facts = image_facts(blob.path)
        check(not blob.size or facts["size"] == blob.size, f"Image canvas changed: {blob.path}")
        check(not blob.rgba8_sha256 or facts["rgba8_sha256"] == blob.rgba8_sha256,
              f"Original decoded RGBA changed: {blob.path}")
        return f"image-rgba8-{facts['size'][0]}x{facts['size'][1]}-{facts['rgba8_sha256']}", facts
    return f"file-sha256-{blob.sha256}", None


class Media:
    def __init__(self):
        self.inputs = {}
        self.assets = {}

    def register(self, kind, operation, parts, composition=None):
        record = (kind, operation, parts, composition or {})
        token = digest(json_bytes((kind, operation, {key: str(v.path) for key, v in parts.items()},
                                   record[3])))
        for blob in parts.values():
            check(self.inputs.setdefault(blob.path, blob) == blob, f"Conflicting input {blob.path}")
        check(self.assets.setdefault(token, record) == record, "Candidate identity conflict")
        return token

    def seal(self, db, out, workers):
        sorted_blobs = sorted(self.inputs.values(), key=lambda blob: blob.path.as_posix())
        with ThreadPoolExecutor(max_workers=workers) as pool:
            scanned = pool.map(inspect, sorted_blobs)
            results = sorted(zip(sorted_blobs, scanned, strict=True), key=lambda row: row[1][0])
        by_path = {}
        contents = []
        savings = 0
        aliases_by_bytes = 0
        aliases_by_rgba = 0
        for object_id, group in groupby(results, key=lambda row: row[1][0]):
            aliases = list(group)
            # Prefer the smallest equivalent lossless still image, then its deterministic hash.
            chosen, (_, facts) = min(aliases, key=lambda row: (row[0].bytes, row[0].sha256,
                                                               row[0].path.as_posix()))
            content_hashes = {alias.sha256: alias.bytes for alias, _ in aliases}
            savings += sum(content_hashes.values()) - chosen.bytes
            aliases_by_bytes += len(aliases) - len(content_hashes)
            aliases_by_rgba += len(content_hashes) - 1
            check(all(alias.kind == chosen.kind and alias.format == chosen.format
                      and alias_facts == facts for alias, (_, alias_facts) in aliases),
                  f"Conflicting decoder or metadata for {object_id}")
            relative = f"objects/{chosen.sha256[:2]}/{chosen.sha256}.{chosen.format}"
            contents.append((chosen, relative))
            db.execute("INSERT INTO media_object VALUES(?,?,?,?,?,?,?)",
                       (object_id, chosen.kind, chosen.format, relative, chosen.sha256, chosen.bytes,
                        json_text(facts) if facts else None))
            for alias, _ in aliases:
                by_path[alias.path] = object_id
                db.execute("INSERT INTO object_provenance VALUES(?,?,?)",
                           (object_id, alias.provenance or input_path(alias.path), alias.sha256))

        needed = sum(blob.bytes for blob, _ in contents)
        check(shutil.disk_usage(out).free >= needed, f"Need {needed} free bytes for selected objects")
        copies = [(blob.path, out / relative) for blob, relative in contents]
        for parent in sorted({target.parent for _, target in copies}):
            parent.mkdir(parents=True, exist_ok=True)
        print(f"Copying {len(copies)} unique physical objects ({needed} bytes)", flush=True)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(lambda pair: shutil.copyfile(*pair), copies))
        canonical = {}
        identity_rows = {}
        for token, (kind, operation, inputs, composition) in self.assets.items():
            parts = {part: by_path[blob.path] for part, blob in inputs.items()}
            identity = (operation, parts, composition)
            canonical_id = parts["main"] if (operation == "file" and set(parts) == {"main"}) else (
                f"recipe-sha256-{digest(json_bytes(identity))}")
            record = (kind, operation, composition, parts)
            canonical[token] = canonical_id
            check(identity_rows.setdefault(canonical_id, record) == record, "Canonical recipe conflict")
        for key, (kind, operation, composition, parts) in sorted(identity_rows.items()):
            db.execute("INSERT INTO canonical_asset VALUES(?,?,?,?)",
                       (key, kind, operation, json_text(composition)))
            db.executemany("INSERT INTO asset_part VALUES(?,?,?)",
                           ((key, part, obj) for part, obj in sorted(parts.items())))
        return canonical, {
            "input_files_read": len(sorted_blobs), "object_files": len(contents), "object_bytes": needed,
            "canonical_assets": len(identity_rows), "duplicate_input_paths_same_bytes": aliases_by_bytes,
            "different_encodings_same_rgba_skipped": aliases_by_rgba,
            "object_bytes_avoided_after_byte_dedup": savings, "hardlinks_created": 0,
        }


def original_blob(record):
    shape = record.get("width"), record.get("height")
    return Blob(ORIGINAL.parent / record["path"], record["sha256"], record["bytes"],
                record["kind"], record["media_format"], shape if all(shape) else None,
                record.get("rgba8_sha256"))


def original_geometry(record):
    if not record:
        return None
    bindings = record.get("bindings") or {}
    size = [record.get("width"), record.get("height")]
    if not all(size):
        streams = [x for x in bindings.get("streams", []) if x.get("codec_type") == "video"]
        if streams:
            size = [streams[0].get("width"), streams[0].get("height")]
    origin = [bindings.get("elg_offset_x"), bindings.get("elg_offset_y")]
    if None in origin:
        anchor = bindings.get("anchor") or {}
        origin = [anchor.get("x"), anchor.get("y")]
    return {"native_size": size if all(size) else None,
            "native_origin": origin if None not in origin else None, "native_bindings": bindings}


def origin_assets(db):
    return {(row["source"], row["asset_key"]): row for row in db.execute(
        "SELECT source,asset_key,kind,entity_id,raw_sha256,record_json FROM origin.asset")}


def input_pins(db):
    metadata = dict(db.execute("SELECT name,value FROM metadata"))
    metadata = {key: json.loads(value) for key, value in metadata.items()}
    scoped = {"original", "scene_scope", "use_scope", "np_scope"}
    items = {
        "catalog": source_catalog.CATALOG, "original_index": source_catalog.UPSTREAM,
        "catalog_query_code": LIBRARY / "asset_library.py",
        "hd_bindings": HD / "hd-media.json", "hd_payload": HD / "hd-stage.json",
        "hd_receipt": HD / "summary.json",
        "screen_review": SCREEN_REVIEW,
        "movies": MEDIA / "最终字幕映射.json", "movie_sources": MEDIA / "最终字幕片源.json",
        "ot_r01": OT / "版本-r01.json", "ot_scenes": OT / "逐场索引-r01.jsonl",
        "ot_g850": OT / "对白音效原档-r01.json",
        "ot_archive_reader": OT_ASSETS / "ot_asset_catalog.py",
        "ot_ogg_parser": OT_ASSETS / "build_ot_assets.py",
        **{k: LIBRARY / metadata["manifests"][k]["path"] for k in scoped},
    }
    pins = {key: {"path": input_path(path), "sha256": file_sha(path)} for key, path in items.items()}
    for key in scoped:
        check(pins[key]["sha256"] == metadata["manifests"][key]["sha256"], f"Pinned scope drift: {key}")
    check(pins["original_index"]["sha256"] == metadata["upstream"]["sha256"],
          "Original index SHA-256 drift")
    summary = read_json(HD / "summary.json")
    check(summary["catalog_sha256"] == pins["catalog"]["sha256"]
          and summary["origin_sha256"] == pins["original_index"]["sha256"],
          "HD evidence uses a different catalogue")
    movies = read_json(MEDIA / "最终字幕映射.json")
    check(movies["approved_source_manifest_sha256"] == pins["movie_sources"]["sha256"],
          "Movie mapping uses a different user approval list")
    return pins


class Selection:
    def __init__(self, media, native):
        self.media = media
        self.original = {(row["source"], row["asset_key"]): row
                         for row in source_catalog.read_rows(ORIGINAL)}
        self.hd = read_json(HD / "hd-media.json")
        self.hd_files = {item["path"]: item for item in read_json(HD / "hd-stage.json")["files"]}
        self.hd_bound = set()
        self.g850_originals = {}
        self.movie_mappings = read_json(MEDIA / "最终字幕映射.json")
        self.movies = self.register_movies(native)

    def register_movies(self, native):
        movies = {}
        masters = {row["path"]: row for row in read_json(MEDIA / "最终字幕片源.json")["files"]}
        for row in self.movie_mappings["movies"]:
            key = row["source"], row["asset_key"]
            check(native[key]["raw_sha256"] == row["original_raw_sha256"], f"Movie raw SHA mismatch {key}")
            master = masters[row["master"]]
            path = Path(master["path"])
            check(path.parent == Path("X:/超分视频/最终版") and path.suffix.casefold() == ".mp4"
                  and master["sha256"] == row["source_movie_sha256"], f"Unexpected movie input {key}")
            media = self.media.register("video", "file", {
                "main": Blob(path, master["sha256"], master["bytes"], "video", "mp4"),
            })
            check(key not in movies, f"Duplicate approved movie mapping {key}")
            movies[key] = (media, row)
        check({item["master"] for _, item in movies.values()} == set(masters), "Unused approved master")
        return movies

    def choose_hd(self, source, scene, use_id, asset_key):
        ref = self.hd["by_use_id"].get(str(use_id))
        if ref is None:
            return None
        check((ref["source"], ref["scene"], ref["asset_key"]) == (source, scene, asset_key),
              f"HD input site does not match original: {use_id}")
        recipe = self.hd["bindings"][ref["binding"]]
        check(recipe["runtime_binding"] == "geometry_and_bytes_verified", f"Unverified HD file {use_id}")
        parts = {}
        for part, name in recipe["files"].items():
            relpath = name.removeprefix("res://")
            staged = self.hd_files[relpath]
            check(PurePosixPath(relpath).name == staged["sha256"] + ".png", f"Unpinned HD object {relpath}")
            parts[part] = Blob(HD / relpath, staged["sha256"], staged["bytes"], "image", "png",
                               tuple(staged["shape"]))
        operation = recipe["operation"]
        geometry = recipe["geometry"]
        composition = {}
        if operation != "file":
            check(operation in {"replace_rgba", "source_over"} and set(parts) == {"base", "patch"},
                  f"Unknown HD recipe at {use_id}")
            left, top, right, bottom = geometry["patch_rect"]
            w, h = parts["base"].size
            check((0 <= left < right <= w and 0 <= top < bottom <= h)
                  and (right - left, bottom - top) == parts["patch"].size
                  and (w, h) == tuple(geometry["raster_size"]), f"Invalid HD patch geometry {use_id}")
            composition = {name: geometry[name] for name in ("patch_rect", "coordinate_space", "composition")}
        else:
            check(set(parts) == {"main"} and parts["main"].size == tuple(geometry["raster_size"]),
                  f"HD raster size mismatch {use_id}")
        self.hd_bound.add(str(use_id))
        if operation == "source_over":
            evidence = {
                "binding": ref["binding"], "reason": "original_offscreen_lighting_not_preserved",
                "review": input_path(SCREEN_REVIEW),
                "asset_recipe": {**recipe, "files": {part: {
                    "path": input_path(blob.path), "bytes": blob.bytes,
                    "sha256": blob.sha256, "size": blob.size,
                } for part, blob in parts.items()}},
            }
            return (None, None, None, None, evidence)
        token = self.media.register("image", operation, parts, composition)
        evidence = {k: v for k, v in recipe.items() if k not in {"files", "geometry"}}
        return ("selected_hd", "verified_hd_original_site", token, geometry,
                {"binding": ref["binding"], **evidence})

    def choose(self, source, scene, use_id, asset_key, kind):
        key = source, asset_key
        asset = self.original.get(key)
        geometry = original_geometry(asset)
        if key in self.movies:
            token, row = self.movies[key]
            geometry = {**(geometry or {}), "raster_size": row["size"],
                        "preserve_video_aspect": True, "video_fit": "contain"}
            return "selected_user_movie", "approved_subtitled_master", token, geometry, row
        screened = None
        if kind == "image":
            hd = self.choose_hd(source, scene, use_id, asset_key)
            if hd:
                state, reason, token, hd_geometry, evidence = hd
                if state:
                    return state, reason, token, {**(geometry or {}), **hd_geometry}, evidence
                screened = evidence
        if key in self.g850_originals:
            blob, archive_record = self.g850_originals[key]
            if blob is not None:
                token = self.media.register(kind, "file", {"main": blob})
                return ("selected_original", "verified_g850_exact_archive_member", token,
                        original_geometry(archive_record), archive_record)
        if not asset or asset["status"] != "available":
            reason = asset["reason"] if asset else "original_key_absent_from_manifest"
            state = "source_program_reference" if reason == "source_program_outside_media" else "missing"
            return state, reason, None, geometry, None
        if kind == "video" or asset.get("requires_format_adapter"):
            listed = next((row for row in self.movie_mappings["unbound"]
                           if (row["source"], row["asset_key"]) == key), None)
            return "format_or_final_undecided", "original_available_only", None, geometry, listed
        blob = original_blob(asset)
        token = self.media.register(kind, "file", {"main": blob})
        geometry = {**(geometry or {}), "raster_size": blob.size}
        state = "selected_source_data" if kind == "other" else "selected_original"
        evidence = {
            "original_sha256": asset["original_sha256"], "representation": asset["representation"],
            "evidence": asset["evidence"], "input_byte_sha256": asset["sha256"],
        }
        if screened:
            evidence["preserved_exact_original_state_instead_of_screen_overlay"] = screened
        return state, "verified_exact_original_file", token, geometry, evidence


def read_g850_members(selection, native, scratch):
    sounds = read_json(OT / "对白音效原档-r01.json")["members"]
    sys.path.insert(0, str(OT_ASSETS))
    open_catalog = runpy.run_path(str(OT_ASSETS / "ot_asset_catalog.py"))["Catalog"]
    ogg_info = runpy.run_path(str(OT_ASSETS / "build_ot_assets.py"))["ogg_info"]
    paths = {Path(locator["path"]) for locator in sounds.values()}
    check(len(paths) == 1, "Expected one G850 source archive")
    path = paths.pop()
    archive_hash = file_sha(path)
    cache = scratch / "g850"
    cache.mkdir()
    with open_catalog(source=path.parent) as catalog:
        for asset_key, locator in sorted(sounds.items()):
            key = "OT", asset_key
            check(catalog.locator(asset_key) == locator, f"Original G850 archive layout drift at {asset_key}")
            payload = catalog.read(asset_key)
            parsed = ogg_info(payload)
            payload_hash = digest(payload)
            check(len(payload) == locator["stored_bytes"], f"G850 member size ambiguous: {asset_key}")
            archive_record = {
                **parsed, "key": asset_key, "kind": "audio", "locator": locator,
                "raw_sha256": payload_hash, "archive_sha256": archive_hash,
                "evidence": "original_archive_extent_and_complete_vorbis_stream",
            }
            indexed = native.get(key)
            if indexed and indexed["raw_sha256"]:
                check(indexed["raw_sha256"] == payload_hash, f"G850 member SHA-256 mismatch {asset_key}")
            if not indexed:
                native[key] = {"kind": "audio", "raw_sha256": payload_hash,
                               "entity_id": None, "record_json": json_text(archive_record)}
            existing = selection.original.get(key, {})
            blob = None
            if existing.get("status") == "available":
                check(existing["sha256"] == payload_hash, f"G850 materialized bytes differ {asset_key}")
            else:
                member = cache / locator["member"]
                member.write_bytes(payload)
                provenance = f"{path.as_posix()}::{locator['member']}@{locator['offset']}"
                blob = Blob(member, payload_hash, len(payload), "audio", "ogg", provenance=provenance)
            selection.g850_originals[key] = blob, archive_record
    return {"path": input_path(path), "sha256": archive_hash}


def original_pc(site, record):
    if type(site) is int:
        return site
    if isinstance(site, dict):
        return site.get("offset")
    return next((record[key] for key in ("code_pc", "file_pc")
                 if type(record.get(key)) is int), None)


def row_data(selection, row):
    scope = source_catalog.scoped(row)
    use = source_catalog.use_data(row, scope)
    source, scene, key, use_id = row["source"], row["scene"], use["asset_key"], use["use_id"]
    site, native = use["site"], use["native"]
    pc = original_pc(site, native)
    state = use["product_status"]
    reason = use["product_reason"]
    scope_status = state
    token = geometry = selection_evidence = None
    if state == "selected":
        state, reason, token, geometry, selection_evidence = selection.choose(
            source, scene, use_id, key, use["kind"])
    elif use_id == KNOWN_STOP["use_id"]:
        check((source, scene, pc, native["source_sha256"]) == (
            KNOWN_STOP["source"], KNOWN_STOP["scene"], KNOWN_STOP["pc"], KNOWN_STOP["source_sha256"]
        ) and [(x["tag"], x.get("signed")) for x in native["operands"]] == [(0, None), (1, 0), (1, 1)],
              "OTA stop proof no longer matches its exact original site")
        state, reason, selection_evidence = ("no_media_action_pending_review", "observed_ota_stop_now",
                                             KNOWN_STOP)
    elif state == "missing" and scope.get("use_policy") != "scene_uses" and not any(
            note["status"] == "selected" and note.get("admit_assets") for note in use["product_scope_notes"]):
        state, reason = "candidate", "site_outside_media_admission"
    elif state == "candidate" and scope.get("use_policy") == "scene_uses" and not use["is_resolved"]:
        state = "dynamic_unresolved"
    return (f"index:{use_id}", source, scene, use_id, row["site_json"], pc, key, use["kind"],
            use["role"], use["status"], scope_status, state, reason, token, json_text(native),
            json_text(geometry) if geometry else None,
            json_text(selection_evidence) if selection_evidence else None)


def g850_rows(selection):
    version = read_json(OT / "版本-r01.json")
    sounds = read_json(OT / "对白音效原档-r01.json")
    check(version["version"] == "FIVE-SEM-20261128/ot-r01" and len(sounds["members"]) == 339,
          "Unexpected frozen OT sound evidence")
    count = 0
    for item in source_catalog.read_rows(OT / "逐场索引-r01.jsonl"):
        filename = item["file"]
        path = OT / filename
        raw = path.read_bytes()
        check(digest(raw) == version["fingerprints"][filename], f"OT scene SHA-256 drift {filename}")
        doc = json.loads(raw)
        check((doc["source"], doc["scene"]) == (item["source"], item["scene"]),
              f"OT G850 scene mismatch {filename}")
        for sound in doc.get("indirect_line_sound_requests", []):
            source, scene, pc, key = "OT", doc["scene"], sound["pc"], sound.get("asset_key")
            check(sound["formal_use_id"] is None and sound["audio_slot"] == 7, (scene, pc, sound))
            ref = {"request": sound, "helper": sounds["helper"],
                   "original_member": sounds["members"].get(key), "source_sha256": item["source_sha256"]}
            if key in sounds["members"] and sound["state"] == "confirmed_archive_member":
                state, reason, token, geometry, evidence = selection.choose(source, scene, None, key, "audio")
            else:
                state, reason, token, geometry, evidence = (
                    "dynamic_unresolved", "g850_unconfirmed_member_or_expression", None, None, None)
            yield (f"g850:{scene}:{pc}:{key or ''}", source, scene, None, json_text(pc), pc, key, "audio",
                   "G850_line_sound", sound["state"], "selected", state, reason, token, json_text(ref),
                   json_text(geometry) if geometry else None, json_text(evidence) if evidence else None)
            count += 1
    check(count == version["totals"]["line_sound_requests"], f"Incomplete OT G850 site projection: {count}")


def build(target, workers):
    check(not target.exists(), f"Frozen candidate already exists: {target}")
    target.mkdir()
    with tempfile.TemporaryDirectory(dir=HERE, prefix=f".{target.name}-") as scratch:
        # An unpublished version is recoverable if Windows temporarily locks a
        # newly copied file. The small verification receipt is the publish marker.
        stage = target
        with closing(source_catalog.open_catalog(
                argparse.Namespace(catalog=source_catalog.CATALOG, upstream=source_catalog.UPSTREAM))) as read:
            pins = input_pins(read)
            native = origin_assets(read)
            media = Media()
            selection = Selection(media, native)
            pins["ot_g850_archive"] = read_g850_members(selection, native, Path(scratch))
            query = source_catalog.USE_QUERY + """
                WHERE sc.status='selected' OR EXISTS (
                    SELECT 1 FROM scope_use su WHERE su.use_id=u.use_id
                    AND json_extract(su.record_json,'$.admit_assets')=1
                    AND json_extract(su.record_json,'$.status')='selected')
                ORDER BY u.use_id
            """
            rows = [row_data(selection, row) for row in read.execute(query)]
            rows.extend(g850_rows(selection))
        check(set(selection.hd["by_use_id"]) == selection.hd_bound,
              "HD use manifest contains a site without current admission")
        aliases = {(row[1], row[6]) for row in rows if row[6] is not None} | selection.movies.keys()
        database = stage / "catalog.sqlite3"
        with closing(sqlite3.connect(database)) as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.executescript(SQL)
            db.executemany("INSERT INTO metadata VALUES(?,?)",
                           [("schema", json_text(SCHEMA)), ("inputs", json_text(pins))])
            for key in sorted(aliases):
                asset = native[key]
                supplemental = selection.g850_originals.get(key)
                file = selection.original.get(key) or (supplemental[1] if supplemental else None)
                db.execute("INSERT INTO asset_alias VALUES(?,?,?,?,?,?,?)",
                           (*key, asset["kind"], asset["entity_id"], asset["raw_sha256"],
                            asset["record_json"], json_text(file) if file else None))
            print(f"{len(rows)} original call rows; verifying {len(media.inputs)} physical inputs", flush=True)
            ids, storage = media.seal(db, stage, workers)
            db.executemany("INSERT INTO approved_movie VALUES(?,?,?,?)",
                           ((*key, ids[token], json_text(row))
                            for key, (token, row) in sorted(selection.movies.items())))
            db.executemany("INSERT INTO asset_call VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (row[:13] + (ids.get(row[13]),) + row[14:] for row in rows))
            db.commit()
        print("Reading back the candidate bytes and verifying the call catalogue", flush=True)
        receipt = verify(stage, workers)
        receipt["storage"] = storage
        receipt["inputs"] = pins
        pending = stage / ".verification.pending.json"
        pending.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        pending.rename(stage / "verification.json")
    return receipt


def verify_object(root, record, baseline=None):
    obj, kind, fmt, relative, sha, size, image_json = record
    image = json.loads(image_json) if image_json else None
    blob = Blob(root / relative, sha, size, kind, fmt, tuple(image["size"]) if image else None,
                image["rgba8_sha256"] if image else None)
    stat = blob.path.stat()
    check(stat.st_size == size, f"Byte count changed: {relative}")
    if baseline:
        check(blob.path.samefile(baseline / relative), f"Reused file differs from prior payload: {relative}")
    else:
        actual_id, actual_image = inspect(blob)
        check((actual_id, json_text(actual_image)) == (obj, json_text(image)),
              f"Physical identity mismatch {relative}")
    return relative, (stat.st_dev, stat.st_ino)


def verify(root, workers, baseline=None, new_payloads=()):
    database = root / "catalog.sqlite3"
    with closing(sqlite3.connect(source_catalog.readonly(database), uri=True)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity failure")
        check(db.execute("PRAGMA foreign_key_check").fetchone() is None, "Invalid database references")
        objects = list(db.execute("SELECT * FROM media_object ORDER BY relative_path"))
        new_paths = frozenset(new_payloads)
        check(new_paths <= {row[3] for row in objects}, "Unknown new payload path")
        with ThreadPoolExecutor(max_workers=workers) as pool:
            actual = dict(pool.map(
                lambda row: verify_object(root, row, None if row[3] in new_paths else baseline), objects))
        files = {p.relative_to(root).as_posix() for p in (root / "objects").rglob("*") if p.is_file()}
        check(actual.keys() == files, "Unlisted or missing files under objects/")
        check(len(set(actual.values())) == len(actual), "A file has multiple paths inside the same version")
        check(not db.execute("""
            SELECT object_id FROM media_object
            EXCEPT SELECT object_id FROM asset_part
        """).fetchone(), "Orphan physical object")
        destination_tables = {row[0] for row in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        extra_destinations = ("EXCEPT SELECT canonical_id FROM asset_use_target"
                              if "asset_use_target" in destination_tables else "")
        check(not db.execute("""
            SELECT canonical_id FROM canonical_asset
            EXCEPT SELECT canonical_id FROM asset_call WHERE canonical_id IS NOT NULL
            EXCEPT SELECT canonical_id FROM approved_movie
        """ + extra_destinations).fetchone(), "Orphan canonical object")
        check(not db.execute("""
            SELECT 1 FROM asset_call
            WHERE (selection_status LIKE 'selected_%') != (canonical_id IS NOT NULL)
        """).fetchone(), "Selection without canonical object or inverse")
        check(not db.execute("""
            SELECT source,scene,pc,asset_key FROM asset_call WHERE use_id IS NULL
            GROUP BY source,scene,pc,asset_key HAVING count(*) > 1
        """).fetchone(), "Ambiguous G850 lookup")
        pins = json.loads(db.execute("SELECT value_json FROM metadata WHERE key='inputs'").fetchone()[0])
        check(json.loads(db.execute("SELECT value_json FROM metadata WHERE key='schema'").fetchone()[0])
              == SCHEMA, "Unknown catalogue schema")
        op1 = db.execute("""
            SELECT c.use_id,c.canonical_id,m.byte_sha256 FROM asset_call c
            JOIN asset_part p USING(canonical_id) JOIN media_object m USING(object_id)
            WHERE use_id IN (4751,4946) AND c.selection_status='selected_user_movie'
            ORDER BY use_id
        """).fetchall()
        check(len(op1) == 2 and op1[0][1:] == op1[1][1:]
              and op1[0][2] == "caaec10bbfa7877aa8a0bbccd651f5ee1a1d916f7bf8d6bb1fa5df39169d0e76",
              "OP1 original dispatch or final MP4 mismatch")
        g850 = db.execute("""
            SELECT selection_status,canonical_id FROM asset_call WHERE source='OT'
                AND scene='s01_02a.sob' AND use_id IS NULL AND pc=14012 AND asset_key='OT:SE.LPK/se623.ogg'
        """).fetchall()
        check(len(g850) == 1 and g850[0][0] == "selected_original", "SE623 G850 original file missing")
        pair = db.execute("""
            SELECT json_extract(original_ref_json,'$.subslot'), canonical_id
            FROM asset_call WHERE source='OTA' AND scene='11_1b' AND pc=1595
              AND asset_key IN ('ota:bgm.lpk:bgm01a.ogg','ota:bgm.lpk:bgm01b.ogg')
        """).fetchall()
        check({r[0] for r in pair} == {"intro", "loop_body"} and None not in {r[1] for r in pair}
              and len({r[1] for r in pair}) == 2,
              "OTA intro/loop pair lost or collapsed")
        alpha_review = db.execute("""
            SELECT count(*) FROM (
                SELECT json_extract(image_json,'$.alpha_window_rgba8_sha256') AS signature
                FROM media_object WHERE signature IS NOT NULL
                GROUP BY signature HAVING count(*)>1
            )
        """).fetchone()[0]
        count = defaultdict(dict)
        for source, state, total in db.execute("""
            SELECT source,selection_status,count(*) FROM asset_call
            GROUP BY source,selection_status ORDER BY source,selection_status
        """):
            count[source][state] = total
        reasons = defaultdict(dict)
        for source, reason, total in db.execute("""
            SELECT source,reason,count(*) FROM asset_call WHERE canonical_id IS NULL
            GROUP BY source,reason ORDER BY source,reason
        """):
            reasons[source][reason] = total
        paths_used = db.execute("SELECT count(DISTINCT object_id) FROM approved_movie JOIN asset_part USING(canonical_id)").fetchone()[0]
        check(paths_used == 12, "Expected 12 distinct approved final MP4 objects")
        receipt = {
            "schema": SCHEMA, "catalog_sha256": file_sha(database), "object_files_verified": len(objects),
            "object_bytes_verified": sum(row[5] for row in objects),
            "approval_alias_count": db.execute("SELECT count(*) FROM approved_movie").fetchone()[0],
            "original_asset_alias_count": db.execute("SELECT count(*) FROM asset_alias").fetchone()[0],
            "original_call_rows": sum(sum(states.values()) for states in count.values()),
            "selected_by_source": count, "unbound_reasons_by_source": reasons,
            "alpha_window_matches_retained_as_distinct": alpha_review,
            "object_format_counts": dict(Counter((row[3].rsplit(".", 1)[-1] for row in objects))),
            "probes": {"ot_op1_use_ids": [r[0] for r in op1], "ot_g850_se623_pc": 14012,
                       "ota_11_1b_1595_subslots": sorted(r[0] for r in pair)},
            "inputs": pins,
        }
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["build", "verify"])
    parser.add_argument("--version", default="r01")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if not re.fullmatch(r"r[0-9]+", args.version) or not 1 <= args.workers <= 8:
        parser.error("Expected a version rNN and 1–8 workers")
    target = HERE / args.version
    if args.mode == "build":
        report = build(target, args.workers)
    else:
        expected = read_json(target / "verification.json")
        report = verify(target, args.workers)
        check(all(expected[key] == value for key, value in report.items()), "Frozen candidate receipt drift")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
