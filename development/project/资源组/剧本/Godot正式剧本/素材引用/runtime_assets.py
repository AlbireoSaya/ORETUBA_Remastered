"""Resolve exact media references and stage explicitly requested project files."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import runpy
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import zipfile

from asset_variants import HERE, LIBRARY, VIDEO_POLICY, file_record, jsonl, load_images


SCHEMA = "vn-media-plan/1"
DIRECT_FORMATS = {"png", "jpg", "jpeg", "webp", "ogg", "wav", "ogv", "mp3"}
VIDEO_INPUTS = {"mp4", "mpg", "mpeg", "mpegps", "ogv"}
LEGACY_GAME = HERE.parents[5] / "成品/我们没有翅膀——格雷塔迦露德与柳木原/game"
OTV_VOICE_KEY = "VOICE.AWB::@id="


def file_sha(path):
    with Path(path).open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def write_json(path, value):
    text = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if path is None:
        print(text, end="")
        return
    path = Path(path)
    with tempfile.TemporaryDirectory(prefix=".media-json-", dir=path.parent) as scratch:
        temporary = Path(scratch) / "data.json"
        temporary.write_text(text, encoding="utf-8", newline="\n")
        if os.name == "nt":
            temporary.rename(path.resolve())
        else:
            os.link(temporary, path)


def media_file(row):
    file = file_record(Path(row["path"]), row["sha256"], row.get("media_format"))
    shape = media_size(row)
    if shape:
        file["raster_size"] = shape
    return file


def media_size(row):
    if row.get("width") and row.get("height"):
        return [row["width"], row["height"]]
    for stream in (row.get("bindings") or {}).get("streams", []):
        if stream.get("codec_type") == "video" and stream.get("width") and stream.get("height"):
            return [stream["width"], stream["height"]]
    return row.get("pixel_size")


def descriptor(file, kind, *, adapter_flag=False):
    result = dict(file)
    media_format = result["format"]
    if kind == "video":
        adapter = None if media_format == "ogv" else (
            "theora" if media_format in VIDEO_INPUTS else "unsupported_video")
    elif adapter_flag or media_format not in DIRECT_FORMATS:
        adapter = "project_data" if kind == "other" else "unsupported_media"
    else:
        adapter = None
    result["adapter"] = adapter
    return result


def single_file(file, kind, **details):
    return {
        "operation": "file", "files": {"main": descriptor(file, kind, **details)},
    }


def plugin_movie(file):
    return {"operation": "file", "backend": "mp4_plugin", "runtime_binding": "mp4_plugin_pending",
            "files": {"main": {**file, "adapter": None, "backend": "mp4_plugin"}}}


def load_policy():
    policy = json.loads(VIDEO_POLICY.read_bytes())
    return {(row["source"], row["asset_key"]): row for row in policy["movies"]}


def load_final_movies():
    manifest = HERE / "最终字幕映射.json"
    if not manifest.is_file():
        return {}
    policy = json.loads(manifest.read_bytes())
    if policy["schema"] != "vn-final-oped-mapping/1":
        raise ValueError("unsupported final OP/ED mapping")
    stages = Path(policy["stage_root"])
    receipt = stages / "最终字幕物化回执.json"
    portable = {}
    if receipt.is_file():
        proof = json.loads(receipt.read_bytes())
        resources = stages / "oped-resources.json"
        if proof["mapping_sha256"] != file_sha(manifest) or proof["oped_resources_sha256"] != file_sha(resources):
            raise ValueError("final OP/ED staging and adopted source mapping differ")
        portable = {(row["source"], row["asset_key"]): row
                    for row in json.loads(resources.read_bytes())["movies"]}
    movies = {}
    for row in policy["movies"]:
        key = row["source"], row["asset_key"]
        if key in movies:
            raise ValueError(f"duplicate final OP/ED source key: {key}")
        movies[key] = row, stages, portable.get(key)
    return movies


def read_documents(path, scene_trees=None):
    if path.is_dir():
        return [doc for child in sorted(path.glob("*.json")) for doc in read_documents(child, scene_trees)]
    if path.suffix.casefold() == ".jsonl":
        return jsonl(path)
    data = json.loads(path.read_bytes())
    if isinstance(data, dict) and data.get("schema") == "vn-execution/1" and "scenes" in data:
        parent = path.resolve().parent
        documents = []
        tree_rows = []
        for entry in data["scenes"]:
            child = (parent / entry["file"]).resolve()
            if not child.is_relative_to(parent):
                raise ValueError(f"scene manifest file escapes its directory: {child}")
            contents = child.read_bytes()
            digest = hashlib.sha256(contents).hexdigest()
            if entry.get("sha256", digest) != digest:
                raise ValueError(f"scene content fingerprint differs: {child}")
            tree_rows.append((entry["file"], digest))
            document = json.loads(contents)
            if (document["source"], document["scene"]) != (entry["source"], entry["scene"]):
                raise ValueError(f"scene manifest identity differs: {child}")
            documents.append(document)
        tree = hashlib.sha256("".join(f"{file}\t{digest}\n" for file, digest in sorted(tree_rows)).encode()).hexdigest()
        if data.get("scene_tree_sha256", tree) != tree:
            raise ValueError(f"scene-tree fingerprint differs: {path}")
        if scene_trees is not None:
            scene_trees[path.resolve()] = {"scene_tree_sha256": tree, "scene_count": len(documents)}
        return documents
    return data if isinstance(data, list) else [data]


def native_requests(document, context, audit):
    for control in document.get("native_controls", []):
        source = control.get("source", context.get("source"))
        counts = audit[source] if audit is not None else Counter()
        counts["controls"] += 1
        if control.get("status") != "selected":
            counts["controls_not_selected"] += 1
            continue
        step = control["step"]
        resources = list(step.get("args", {}).get("resources", []))
        if step.get("media"):
            resources.append(step["media"])
        seen = set()
        for resource in resources:
            counts["resource_records"] += 1
            status = resource.get("status")
            key = resource.get("asset_key")
            use_id = resource.get("use_id")
            if not key or type(use_id) is not int or status not in {None, "direct", "conditional", "indirect"}:
                if status == "missing":
                    counts["missing_in_original_index"] += 1
                elif status == "dynamic":
                    counts["dynamic_candidates"] += 1
                else:
                    counts["without_exact_material_key"] += 1
                continue
            tag = resource.get("source", source), key, use_id
            if tag in seen:
                counts["duplicate_refs_in_control"] += 1
                continue
            seen.add(tag)
            counts["exact_refs"] += 1
            yield {
                **context, "source": source, "scene": control.get("scene", context.get("scene")),
                **resource, "step_id": step["id"],
                "native_dependency": {
                    "command": step["command"], "requires_original_dispatch": True,
                    "host_handler": control.get("host_handler"),
                    "registration": control.get("registration"),
                    "when": step.get("when", control.get("trigger")),
                },
            }


def collect_references(document, context, native_audit=None):
    if "source" in document and ("asset_key" in document or "product_asset" in document):
        yield {**context, **document}
        return
    if "product_asset" in document and "asset_key" not in document:
        if isinstance(document["product_asset"], (str, dict)) and not any(
                key in document for key in ("media", "voice", "steps", "actions")):
            yield {**context, **document}
            return
    nested_context = dict(context)
    for key in ("source", "scene", "use_id", "site", "priority", "legacy_seq", "presentation_class"):
        if key in document:
            nested_context[key] = document[key]
    if "id" in document:
        nested_context["step_id"] = document["id"]
    if "line_ref" in document and isinstance(document["line_ref"], dict):
        nested_context["legacy_seq"] = document["line_ref"].get("seq")
    for key in ("media", "voice"):
        if key in document and document[key] is not None:
            child = document[key]
            if isinstance(child, dict):
                request = {**nested_context, **child}
                if key == "voice" and document.get("voice_request"):
                    request["voice_request"] = document["voice_request"]
                yield request
            elif child:
                yield {**nested_context, "asset_key": None, "unresolved_request": child}
    if document.get("voice_request") and not document.get("voice"):
        yield {**nested_context, "asset_key": None, "voice_request": document["voice_request"]}
    if isinstance(document.get("step"), dict):
        yield from collect_references(document["step"], nested_context, native_audit)
    if isinstance(document.get("exit"), dict) and document["exit"].get("media"):
        exit_context = dict(nested_context, step_id=document["exit"].get("id", "scene-exit"))
        yield from collect_references(document["exit"], exit_context, native_audit)
    scheduled_lines = {step["id"]: step["voice"] for step in document.get("steps", [])
                       if step.get("presentation_class") == "admitted_site_only" and step.get("voice")}
    for line in document.get("native_lines", []):
        if line.get("presentation_class") != "admitted_site_only":
            continue
        voice = line.get("voice")
        if not isinstance(voice, dict) or not voice.get("asset_key") or type(voice.get("use_id")) is not int:
            raise ValueError(f"admitted native line has no exact voice use: {line.get('id')}")
        if line["id"] in scheduled_lines:
            if scheduled_lines[line["id"]] != voice:
                raise ValueError(f"admitted native line alias differs: {line['id']}")
            continue
        yield {**nested_context, **voice, "step_id": line["id"],
               "presentation_class": "admitted_site_only"}
    yield from native_requests(document, nested_context, native_audit)
    for key in ("steps", "actions"):
        for child in document.get(key, []):
            yield from collect_references(child, nested_context, native_audit)


class Resolver:
    def __init__(self, db, library, product_assets=None, line_fallbacks=None):
        self.db = db
        self.library = library
        self.images = load_images(db)
        self.image_aliases = defaultdict(dict)
        for identity, variants in self.images.items():
            for variant in variants:
                for use in variant.get("uses", []):
                    related = use["source"], use["asset_key"]
                    if related != identity:
                        self.image_aliases[related][variant["job_id"]] = {
                            "source": identity[0], "asset_key": identity[1],
                            "job_id": variant["job_id"], "relation": "cutin_atlas_family",
                            "files": variant["files"], "geometry": variant["geometry"],
                        }
        self.policy = load_policy()
        self.final_movies = load_final_movies()
        self.product_assets = product_assets or {}
        self.line_fallbacks = line_fallbacks or {}
        self.scene_voices = {}

    def bind_voice(self, reference):
        source, scene = reference.get("source"), reference.get("scene")
        if not source or not scene or not isinstance(reference.get("voice_request"), str):
            return reference
        result = dict(reference)
        fallback_key = (source, scene, reference.get("legacy_seq"))
        fallback = self.line_fallbacks.get(fallback_key)
        if fallback and "product_asset" not in result:
            result["product_asset"] = fallback["voice"]["product_asset"]
        if result.get("asset_key"):
            return result
        scene = self.library["scene_record"](self.db, source, scene)["scene"]
        identity = source, scene
        if identity not in self.scene_voices:
            identities = defaultdict(lambda: defaultdict(list))
            for row in self.db.execute("""
                SELECT use_id,name,asset_key,record_json FROM origin.asset_use
                WHERE source=? AND scene=? AND kind='audio' AND resolved=1
            """, identity):
                role = str(json.loads(row["record_json"]).get("role", "")).casefold()
                if "voice" in role:
                    request = voice_name(row["name"], source)
                    if source == "OTV" and row["asset_key"].startswith(OTV_VOICE_KEY):
                        asset_number = row["asset_key"].removeprefix(OTV_VOICE_KEY)
                        if asset_number.isascii() and asset_number.isdecimal():
                            request = str(int(asset_number))
                    identities[request][row["asset_key"]].append(row["use_id"])
            self.scene_voices[identity] = identities
        candidates = self.scene_voices[identity].get(voice_name(reference["voice_request"], source), {})
        if len(candidates) == 1:
            key, use_ids = next(iter(candidates.items()))
            result.update(scene=scene, asset_key=key, voice_binding="unique_bound_original_request_in_scene")
            result["voice_use_ids"] = use_ids
            if len(use_ids) == 1:
                result["use_id"] = use_ids[0]
        return result

    def uses(self, reference, source, key):
        scene_name = reference.get("scene")
        use_id = reference.get("use_id")
        site = reference.get("site")
        explicit = use_id is not None or site is not None
        if not scene_name and not explicit:
            return []
        scene = self.library["scene_record"](self.db, source, scene_name)["scene"] if scene_name else None
        if use_id is None and scene is None:
            raise ValueError("a native site requires its source scene")
        query = self.library["USE_QUERY"] + " WHERE u.source=? AND u.asset_key=?"
        params = [source, key]
        if scene:
            query += " AND u.scene=?"
            params.append(scene)
        if use_id is not None:
            query += " AND u.use_id=?"
            params.append(use_id)
        rows = []
        for row in self.db.execute(query + " ORDER BY u.use_id", params):
            if site is not None and json.loads(row["site_json"]) != site:
                continue
            rows.append(self.library["use_data"](row, self.library["scoped"](row)))
        if not rows and explicit:
            raise ValueError(f"reference does not match an original use: {reference}")
        return rows

    def scope_status(self, reference, uses):
        scene = reference.get("scene")
        explicit = reference.get("use_id") is not None or reference.get("site") is not None
        if not scene and not explicit:
            return "detached"
        if scene and not explicit:
            if self.scene_scope(reference["source"], scene).get("use_policy") == "site_only":
                return "exact_site_required"
        return "selected" if uses and all(item["product_status"] == "selected" for item in uses) else "unselected"

    def scene_scope(self, source, scene):
        native_scene = self.library["scene_record"](self.db, source, scene)["scene"]
        row = self.db.execute(
            "SELECT record_json FROM scope_scene WHERE source=? AND scene=?", (source, native_scene)
        ).fetchone()
        return json.loads(row[0]) if row else {}

    def video(self, ref, variants, original, profile):
        key = ref["source"], ref["asset_key"]
        policy = self.policy.get(key, {})
        final = self.final_movies.get(key)
        choices = []
        for candidate in policy.get("external", []):
            media = file_record(Path(candidate["path"]), candidate["sha256"])
            media["raster_size"] = candidate["size"]
            choices.append({**candidate, "media": media})
        approved = [item for item in choices if item["decision"] == "selected"
                    and Path(item["media"]["path"]).is_file()]
        if len(approved) > 1:
            raise ValueError(f"multiple adopted movies for {ref}")
        theora = next((v for v in variants if v["applies_to_exact_key"] and v["file_exists"]
                       and v["representation"] == "godot_theora"
                       and v["runtime_binding"] == "verified"), None)
        prior_representations = ("psv_h264_transcode", "psv_mpegps")
        old = next((v for representation in prior_representations for v in variants
                    if v["applies_to_exact_key"] and v["file_exists"]
                    and v["representation"] == representation), None)
        original_file = original["files"]["main"] if original else None
        if profile == "preferred" and final:
            approved_final, stage_root, staged = final
            movie_path = Path(approved_final["master"])
            master_digest = approved_final["source_movie_sha256"]
            if staged:
                resource = staged["resource_path"]
                expected = f"res://media/{master_digest[:2]}/{master_digest}.mp4"
                if (resource != expected or staged["source_movie_sha256"] != master_digest
                        or staged["sha256"] != master_digest or staged.get("backend") != "mp4_plugin"):
                    raise ValueError(f"approved movie destination differs: {key}")
                file = stage_root / resource.removeprefix("res://")
                if file.is_file():
                    if file_sha(file) != staged["sha256"]:
                        raise ValueError(f"approved staged movie fingerprint differs: {file}")
                    descriptor = file_record(file, staged["sha256"], "mp4")
                    descriptor["raster_size"] = staged["raster_size"]
                    choice = plugin_movie(descriptor)
                    return choice, "final_subtitled_movie", choices, {
                        "hd_status": "ready", "note": approved_final["note"],
                    }
            if movie_path.is_file():
                if file_sha(movie_path) != master_digest:
                    raise ValueError(f"approved movie fingerprint differs: {movie_path}")
                descriptor = file_record(movie_path, master_digest, "mp4")
                descriptor["raster_size"] = approved_final["size"]
                return plugin_movie(descriptor), "final_subtitled_movie", choices, {
                    "hd_status": "ready", "note": approved_final["note"],
                }
            raise ValueError(f"approved movie file is missing: {movie_path}")
        if profile == "preferred" and policy.get("hd_status") != "pending" and approved:
            return single_file(approved[0]["media"], "video"), "adopted_external_movie", choices, policy
        if theora:
            choice = single_file(media_file(theora), "video")
            choice["runtime_binding"] = "verified"
            return choice, "verified_original_theora", choices, policy
        if original_file and original_file["format"] in VIDEO_INPUTS:
            return original, "source_movie", choices, policy
        if old:
            return single_file(media_file(old), "video"), "documented_original_video_adapter", choices, policy
        return original, "source_movie_adapter_unavailable", choices, policy

    def equivalent_movie_original(self, raw_evidence):
        if not raw_evidence:
            return None
        for row in self.db.execute("""
            SELECT v.* FROM origin.asset a
            JOIN variant v ON v.source=a.source AND v.asset_key=a.asset_key
            WHERE a.kind='video' AND a.raw_evidence=? AND v.category='original'
              AND v.status='available' AND json_extract(v.record_json,'$.sha256')=?
            ORDER BY v.source,v.asset_key
        """, (raw_evidence, raw_evidence)):
            original = self.library["parse_variant"](row)
            if original["file_exists"]:
                return original
        return None

    def product_fallback(self, reference):
        item = reference.get("product_asset")
        if isinstance(item, str):
            item = self.product_assets.get(item)
        elif isinstance(item, dict) and "path" not in item:
            item = self.product_assets.get(item.get("product_asset"))
        if not item:
            return None
        if item["path_root"] != "legacy_game":
            raise ValueError(f"unknown production fallback path root: {item['path_root']}")
        path = (LEGACY_GAME / item["path"]).resolve()
        if not path.is_relative_to(LEGACY_GAME.resolve()):
            raise ValueError(f"production fallback escapes legacy game: {path}")
        choice = single_file(media_file({**item, "path": path}), item["kind"])
        return choice, item["kind"]

    def resolve(self, reference, profile):
        if reference.get("voice_request"):
            reference = self.bind_voice(reference)
        source, key = reference.get("source"), reference.get("asset_key")
        result = {
            "reference": reference, "original": None, "resolved": None,
            "dependencies": [], "alternatives": [], "geometry": {},
            "origin_uses": [], "status": "missing", "reason": "unresolved_asset_key",
        }
        indexed = self.db.execute(
            "SELECT * FROM origin.asset WHERE source=? AND asset_key=?", (source, key)
        ).fetchone() if source and key else None
        if not indexed and key:
            result["reason"] = "exact_source_key_not_registered"
        resolved = None
        if indexed:
            uses = self.uses(reference, source, key)
            result["origin_uses"] = uses
            result["scope_status"] = self.scope_status(reference, uses)
            if result["scope_status"] in {"unselected", "exact_site_required"}:
                result["status"] = "scope_unselected"
                result["reason"] = result["scope_status"]
                return result
            binding_uses = uses if reference.get("use_id") is not None or reference.get("site") is not None else []
            data = self.library["asset_data"](self.db, indexed, binding_uses, profile)
            result["kind"] = data["kind"]
            result["geometry"] = {
                "native_size": [data["native"].get("width"), data["native"].get("height")],
                "native_bindings": data["native"].get("bindings"),
                "source_locator": data["locator"],
            }
            baseline = data["original"]
            if not baseline and data["kind"] == "video":
                baseline = self.equivalent_movie_original(indexed["raw_evidence"])
                if baseline:
                    result["original_file_alias"] = {
                        "source": baseline["source"], "asset_key": baseline["asset_key"],
                        "basis": "exact_original_bytes",
                    }
            original = single_file(media_file(baseline), data["kind"],
                                   adapter_flag=baseline.get("requires_format_adapter", False)) if baseline else None
            options = self.images.get((source, key), [])
            review_original = False
            if not original:
                originals = {file["sha256"]: file for item in options
                             if (file := item.get("original_file")) and Path(file["path"]).is_file()}
                if len(originals) == 1:
                    original = single_file(next(iter(originals.values())), data["kind"])
                    review_original = True
            result["original"] = original
            if baseline and not all(result["geometry"]["native_size"]):
                result["geometry"]["native_size"] = media_size(baseline) or [None, None]
            result["alternatives"] = [
                {k: item[k] for k in ("job_id", "intent", "operation", "status", "runtime_binding",
                                       "geometry", "files", "evidence")}
                for item in options
            ] + list(self.image_aliases.get((source, key), {}).values())
            result["catalog_art_variants"] = [
                {k: v.get(k) for k in ("job_id", "representation", "path", "sha256",
                                       "status", "runtime_binding", "applies_to_exact_key")}
                for v in data["variants"] if v["category"] == "art" and v["status"] == "selected"
            ]
            resolved, result["reason"] = original, (
                "exact_reviewed_original" if review_original else
                "exact_original" if original else "original_file_unavailable")
            if data["kind"] == "video":
                resolved, result["reason"], result["alternatives"], policy = self.video(
                    reference, data["variants"], original, profile
                )
                result["movie_policy"] = {"hd_status": policy.get("hd_status", "unselected"),
                                          "note": policy.get("note")}
                if result["reason"].startswith("final_subtitled_movie"):
                    result["geometry"]["preserve_video_aspect"] = True
                    result["geometry"]["video_fit"] = "contain"
            elif profile == "preferred":
                requested_job = reference.get("job_id")
                intent = reference.get("intent")
                match = [item for item in options if
                         (requested_job is None or item["job_id"] == requested_job)
                         and (intent == item["intent"] or (requested_job and intent is None))]
                if not intent and not requested_job and binding_uses and len(options) == 1:
                    option = options[0]
                    if option["intent"] == "cutin":
                        full_texture = [0, 0, *option["geometry"]["native_size"]]
                        use_ids = {row["use_id"] for row in option["uses"]
                                   if (row["source"], row["asset_key"]) == (source, key)
                                   and row["texture_rect"] == full_texture}
                        if all(use["use_id"] in use_ids for use in binding_uses):
                            match = [option]
                if len(match) > 1:
                    raise ValueError(f"ambiguous component or cut-in, provide job_id: {reference}")
                catalog_job = any(v["job_id"] == requested_job and v["applies_to_exact_key"]
                                  for v in result["catalog_art_variants"])
                if requested_job and not match and not catalog_job:
                    raise ValueError(f"job does not apply to this source key: {reference}")
                if match:
                    item = match[0]
                    resolved = {k: v for k, v in item.items()
                                if k not in {"uses", "source", "asset_key", "original_file"}}
                    result["geometry"].update(item["geometry"])
                    result["reason"] = "exact_approved_media_recipe"
                elif (preferred := data["preferred"]) and preferred is not baseline:
                    resolved = single_file(media_file(preferred), data["kind"])
                    resolved["runtime_binding"] = preferred.get("effective_runtime_binding")
                    result["geometry"]["texture_scale"] = preferred.get("texture_scale")
                    result["reason"] = "bound_at_original_use"
        fallback = self.product_fallback(reference) if not resolved else None
        if fallback:
            if source and reference.get("scene"):
                scope = self.scene_scope(source, reference["scene"])
                if scope.get("status") != "selected" or scope.get("use_policy") != "scene_uses":
                    result.update(scope_status="unselected", status="scope_unselected",
                                  reason="product_fallback_outside_selected_full_scene")
                    return result
                result["scope_status"] = "selected_production_fallback"
            else:
                result["scope_status"] = "detached"
            resolved, result["kind"] = fallback
            result["reason"] = "explicit_product_fallback"
        result["resolved"] = resolved
        if resolved:
            state = media_state(resolved)
            if state != "missing" or result["reason"] != "exact_approved_media_recipe" or not result["original"]:
                result["status"] = state
            else:
                result["resolved"] = result["original"]
                result["reason"] = "missing_derived_file_original_fallback"
                result["status"] = media_state(result["original"])
            result["dependencies"] = list(result["resolved"]["files"])
            main = result["resolved"]["files"].get("main")
            if main and main.get("raster_size"):
                result["geometry"]["raster_size"] = main["raster_size"]
        return result


def media_state(choice):
    files = choice["files"].values()
    if any(not Path(file["path"]).is_file() for file in files):
        return "missing"
    adapters = {file.get("adapter") for file in files} - {None}
    if adapters - {"theora"}:
        return "adapter_required"
    return "conversion_planned" if adapters else "ready"


def voice_name(value, source):
    name = PurePosixPath(value.strip().replace("\\", "/")).name.casefold()
    name = name.removesuffix(".ogg").removesuffix(".wav").removesuffix(".at9")
    if source == "OTV":
        number = name.removeprefix("voice ")
        if number.isascii() and number.isdecimal():
            return str(int(number))
    return name


def target_path(file):
    digest = file["sha256"]
    extension = "ogv" if file.get("adapter") == "theora" else file["format"]
    if (len(digest) != 64 or any(value not in "0123456789abcdef" for value in digest)
            or (extension not in DIRECT_FORMATS
                and not (extension == "mp4" and file.get("backend") == "mp4_plugin"))):
        raise ValueError("invalid runtime media file identity")
    return f"media/{digest[:2]}/{digest}.{extension}"


def package_plan(resolver, references, profile, native_audit=None):
    assets = []
    suppressed = []
    for ref in references:
        asset = resolver.resolve(ref, profile)
        if ref.get("native_dependency"):
            if native_audit is not None:
                native_audit[ref["source"]][asset["status"]] += 1
            if asset["status"] == "scope_unselected":
                suppressed.append({
                    key: ref.get(key) for key in ("source", "scene", "step_id", "asset_key", "use_id")
                } | {"reason": asset["reason"]})
                continue
        assets.append(asset)
    files = {}
    for asset in assets:
        if asset["status"] not in {"ready", "conversion_planned"}:
            continue
        for file in asset["resolved"]["files"].values():
            target = target_path(file)
            file["resource_path"] = f"res://{target}"
            files.setdefault(target, dict(file, target=target))
    counts = {}
    for asset in assets:
        status = asset["status"]
        counts[status] = counts.get(status, 0) + 1
    return {"schema": SCHEMA, "profile": profile, "counts": counts, "assets": assets,
            "files": [files[key] for key in sorted(files)],
            "native_controls": {
                "sources": {source: dict(counter) for source, counter in (native_audit or {}).items()},
                "suppressed_refs": suppressed,
            }}


@contextmanager
def media_stream(file):
    if file.get("member"):
        with zipfile.ZipFile(file["path"]) as archive, archive.open(file["member"]) as stream:
            yield stream
    else:
        with Path(file["path"]).open("rb") as stream:
            yield stream


def copy_verified(file, target):
    digest = hashlib.sha256()
    with media_stream(file) as source, target.open("xb") as destination:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
            destination.write(chunk)
    if digest.hexdigest() != file["sha256"]:
        raise ValueError(f"media fingerprint changed: {file['path']}")


def portable_geometry(value):
    if isinstance(value, dict):
        return {key: portable_geometry(item) for key, item in value.items()
                if key not in {"source_locator", "decode_provenance"}}
    if isinstance(value, list):
        return [portable_geometry(item) for item in value]
    if isinstance(value, str) and (
            PureWindowsPath(value).drive or PureWindowsPath(value).root or value.startswith("file:")):
        return None
    return value


def stage(args):
    plan = json.loads(args.plan.read_bytes())
    if plan["schema"] != SCHEMA:
        raise ValueError("media plan schema differs")
    if not args.partial and any(status not in {"ready", "conversion_planned"} for status in plan["counts"]):
        raise ValueError("plan has unresolved media; inspect assets or use --partial for a deliberate subset")
    ffmpeg = args.ffmpeg or shutil.which("ffmpeg")
    output = args.out.resolve()
    if output.exists():
        raise ValueError(f"fresh stage directory required: {output}")
    with tempfile.TemporaryDirectory(prefix=".media-stage-", dir=output.parent) as scratch:
        stage_dir = Path(scratch) / "payload"
        stage_dir.mkdir()
        passed = []
        for file in plan["files"]:
            relative = target_path(file)
            if file["target"] != relative:
                raise ValueError(f"invalid stage target {file['target']}")
            target = stage_dir / PurePosixPath(relative)
            target.parent.mkdir(parents=True, exist_ok=True)
            if file.get("adapter") == "theora":
                if not ffmpeg or file.get("member"):
                    raise ValueError("video conversion requires ffmpeg and a direct input file")
                if file_sha(file["path"]) != file["sha256"]:
                    raise ValueError(f"video fingerprint changed: {file['path']}")
                subprocess.run([
                    ffmpeg, "-nostdin", "-v", "error", "-i", file["path"], "-map", "0:v:0",
                    "-map", "0:a:0?", "-pix_fmt", "yuv420p", "-c:v", "libtheora", "-q:v", "8",
                    "-c:a", "libvorbis", "-q:a", "6", str(target),
                ], check=True)
            else:
                copy_verified(file, target)
            passed.append({"path": file["target"], "source_sha256": file["sha256"],
                           "output_sha256": file_sha(target), "bytes": target.stat().st_size})
        write_json(stage_dir / "media-stage.json", {"schema": SCHEMA, "files": passed})
        runtime_assets = []
        for asset in plan["assets"]:
            geometry = portable_geometry(asset["geometry"])
            runtime = {key: asset[key] for key in ("status", "reason", "reference")}
            runtime["scope_status"] = asset.get("scope_status")
            runtime["reference"] = {key: value for key, value in runtime["reference"].items()
                                    if key in {"source", "asset_key", "scene", "use_id", "site",
                                               "intent", "job_id", "step_id", "priority", "legacy_seq",
                                               "presentation_class"}}
            product = asset["reference"].get("product_asset")
            if isinstance(product, dict):
                product = product.get("product_asset")
            if product:
                runtime["reference"]["product_asset"] = product
            if asset["reference"].get("native_dependency"):
                runtime["native_dependency"] = portable_geometry(asset["reference"]["native_dependency"])
            runtime["geometry"] = geometry
            runtime["kind"] = asset.get("kind")
            if asset["status"] in {"ready", "conversion_planned"}:
                choice = asset["resolved"]
                runtime["operation"] = choice["operation"]
                runtime["runtime_binding"] = choice.get("runtime_binding")
                if choice.get("backend") == "mp4_plugin":
                    runtime["backend"] = choice["backend"]
                    runtime["file_relative_path"] = target_path(choice["files"]["main"])
                runtime["files"] = {
                    name: f"res://{target_path(file)}" for name, file in choice["files"].items()
                }
                if not all((stage_dir / target_path(file)).is_file() for file in choice["files"].values()):
                    raise ValueError("plan runtime reference is missing from its file table")
                runtime["status"] = "staged"
            runtime_assets.append(runtime)
        write_json(stage_dir / "media-resources.json",
                   {"schema": SCHEMA, "profile": plan["profile"], "planned_counts": plan["counts"],
                    "native_controls": plan.get("native_controls", {}).get("sources", {}),
                    "assets": runtime_assets})
        stage_dir.rename(output)
    return {"stage": str(output), "files": len(passed)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=LIBRARY / "catalog-r02.sqlite3")
    sub = parser.add_subparsers(dest="command", required=True)
    select = sub.add_parser("resolve")
    select.add_argument("source")
    select.add_argument("asset_key")
    select.add_argument("--scene")
    select.add_argument("--use-id", type=int)
    select.add_argument("--intent", choices=("cutin", "overlay", "component"))
    select.add_argument("--job-id")
    make_plan = sub.add_parser("plan")
    make_plan.add_argument("--input", type=Path, action="append", required=True)
    make_plan.add_argument("--product-assets", type=Path)
    make_plan.add_argument("--line-media", type=Path)
    for command in (select, make_plan):
        command.add_argument("--profile", choices=("original", "preferred"), default="preferred")
        command.add_argument("--out", type=Path)
    inventory = sub.add_parser("inventory")
    inventory.add_argument("--out", type=Path)
    materialize = sub.add_parser("stage")
    materialize.add_argument("--plan", type=Path, required=True)
    materialize.add_argument("--out", type=Path, required=True)
    materialize.add_argument("--ffmpeg")
    materialize.add_argument("--partial", action="store_true")
    args = parser.parse_args()
    if args.command == "stage":
        write_json(None, stage(args))
        return
    library = runpy.run_path(str(LIBRARY / "asset_library.py"))
    options = SimpleNamespace(catalog=args.catalog, upstream=library["UPSTREAM"])
    product_assets = {}
    line_fallbacks = {}
    if args.command == "plan" and args.product_assets:
        rows = jsonl(args.product_assets)
        product_assets = {row["product_asset"]: row for row in rows}
        if len(rows) != len(product_assets):
            raise ValueError("production fallback IDs must be unique")
    if args.command == "plan" and args.line_media:
        rows = jsonl(args.line_media)
        line_fallbacks = {(row["source"], row["scene"], row["legacy_seq"]): row for row in rows
                          if row["priority"] == "production_fallback"}
        if len(rows) != len(line_fallbacks):
            raise ValueError("line fallback records must be unique and explicitly prioritized")
    with closing(library["open_catalog"](options)) as db:
        resolver = Resolver(db, library, product_assets, line_fallbacks)
        if args.command == "inventory":
            result = {"schema": SCHEMA, "images": [x for rows in resolver.images.values() for x in rows],
                      "video_policy": list(resolver.policy.values())}
        elif args.command == "resolve":
            reference = {k: getattr(args, k) for k in ("source", "asset_key", "scene", "use_id",
                                                      "intent", "job_id") if getattr(args, k) is not None}
            result = resolver.resolve(reference, args.profile)
        else:
            scene_trees = {}
            native_audit = defaultdict(Counter)
            refs = [ref for path in args.input for doc in read_documents(path, scene_trees)
                    for ref in collect_references(doc, {}, native_audit)]
            if not refs:
                raise ValueError("no scene media or voice references found")
            result = package_plan(resolver, refs, args.profile, native_audit)
            result["inputs"] = [{"path": str(path.resolve()), "sha256": file_sha(path),
                                 **scene_trees.get(path.resolve(), {})}
                                for path in (args.catalog, *args.input, args.product_assets, args.line_media)
                                if path and path.is_file()]
    write_json(args.out, result)


if __name__ == "__main__":
    main()
