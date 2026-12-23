"""Compare build16 read paths to the independently reviewed r05 asset catalog."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys


OUT = Path(__file__).resolve().parent
LIB = OUT.parents[1] / "五源定稿候选"
R05 = LIB / "r05"
ROOT = next(path for path in OUT.parents if (path / "Galgame.md").is_file())
PROJECT = OUT.parents[3]
PROGRAM = ROOT / "临时/Godot-build16-r04-素材接入-r01"
INSTALLED = ROOT / "成品/我们没有翅膀_Godot试玩/formal_data"
CANDIDATE = PROGRAM / "runtime/formal_data-r02"
INDEX = "presentation-media-index-visual-v2.json"
sys.path.insert(0, str(LIB))
from materialize import image_facts
from audio_equivalence import ogg_data_signature

R05_SHA = "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93"
PATH_PATTERN = re.compile(r"res://media/(?:(r04/objects)/)?([0-9a-f]{2})/([0-9a-f]{64})\.([a-z0-9]+)$")
APPROVED = {"selected_original", "selected_hd", "selected_user_movie"}
GEOMETRY = ("native_size", "native_origin", "raster_size", "texture_scale", "patch_rect",
            "coordinate_space", "target_rect", "source_clip", "video_fit", "base_size",
            "native_patch_rect", "native_anchor_policy", "native_container_canvas",
            "preserve_video_aspect", "composition")


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def encoded(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def rows(path):
    with path.open(encoding="utf-8-sig") as stream:
        yield from map(json.loads, stream)


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def line(stream, value):
    stream.write(encoded(value) + "\n")


def path_digest(path):
    result = PATH_PATTERN.fullmatch(path or "")
    if result:
        require(result[2] == result[3][:2], path)
        return result[3]
    return None


def geometry_deltas(old, new, kind):
    result = {k: [old.get(k), new.get(k)] for k in GEOMETRY if old.get(k) != new.get(k)}
    # A stock audio row may carry a null-by-null image-size placeholder.
    if kind == "audio" and result.get("native_size") == [[None, None], None]:
        del result["native_size"]
    return result


def dereference(value, location):
    for part in location:
        value = value[part]
    return value


def image_key(facts):
    return tuple(facts["size"]), facts["rgba8_sha256"]


def window_key(facts):
    bbox = facts["alpha_bbox"]
    if bbox and facts["alpha_window_rgba8_sha256"]:
        return (bbox[2] - bbox[0], bbox[3] - bbox[1]), facts["alpha_window_rgba8_sha256"]
    return None


class Audit:
    def __init__(self, db):
        db.row_factory = sqlite3.Row
        self.db = db
        self.objects = {x["object_id"]: dict(x) for x in db.execute("SELECT * FROM media_object")}
        self.by_sha = {x["byte_sha256"]: x for x in self.objects.values()}
        require(len(self.by_sha) == len(self.objects) == 40700, "r05 object cardinality")
        self.local = {}
        self.category = Counter()
        self.scene = Counter()
        self.voice = Counter()
        self.chapter = Counter()
        self.service = Counter()
        self.old_usage = defaultdict(list)
        self.missing_installed_registrations = []
        self.new_paths = set()
        self.known_images = {}
        self.full_images = defaultdict(list)
        self.alpha_windows = defaultdict(list)
        self.call_parts = defaultdict(list)
        for row in db.execute("SELECT canonical_id,part,object_id FROM asset_part"):
            self.call_parts[row["object_id"]].append((row["canonical_id"], row["part"]))
        for obj in self.objects.values():
            if obj["image_json"]:
                image = json.loads(obj["image_json"])
                self.known_images[obj["byte_sha256"]] = image
                self.full_images[image_key(image)].append(obj["byte_sha256"])
                if window_key(image):
                    self.alpha_windows[window_key(image)].append(obj["byte_sha256"])

    def inventory(self, known):
        digest = hashlib.sha256()
        for file in sorted((INSTALLED / "media").glob("**/*")):
            if file.is_file():
                relative = file.relative_to(INSTALLED).as_posix()
                uri = "res://" + relative
                key = path_digest(uri)
                require(key == file.stem and key not in self.local, str(file))
                size = file.stat().st_size
                self.local[key] = (uri, size)
                digest.update(f"{relative}\t{size}\t{key}\n".encode())
        require(digest.hexdigest() == known["install_inventory_sha256"], "installed inventory drift")
        require(len(self.local) == known["install_files"] == 38122, "installed inventory count")
        require(all(self.local[key][1] == self.by_sha[key]["bytes"] for key in self.local.keys() & self.by_sha.keys()),
                "size differs for matching installed and r05 digest")
        self.only_old = self.local.keys() - self.by_sha.keys()
        self.only_new = self.by_sha.keys() - self.local.keys()
        require((len(self.only_old), len(self.only_new)) == (3122, 5700), "candidate population changed")

    @lru_cache(maxsize=None)
    def call(self, call_id):
        row = self.db.execute("SELECT * FROM asset_call WHERE call_id=?", (call_id,)).fetchone()
        require(row is not None, call_id)
        return row

    @lru_cache(maxsize=None)
    def asset(self, canonical_id):
        asset = self.db.execute("SELECT * FROM canonical_asset WHERE canonical_id=?", (canonical_id,)).fetchone()
        require(asset is not None, canonical_id)
        parts = {row["part"]: self.objects[row["object_id"]] for row in self.db.execute(
            "SELECT part,object_id FROM asset_part WHERE canonical_id=? ORDER BY part", (canonical_id,))}
        require(parts, canonical_id)
        return asset, parts

    def target(self, call):
        asset, parts = self.asset(call["canonical_id"])
        require(call["kind"] == asset["kind"], call["call_id"])
        geometry = json.loads(call["geometry_json"] or "{}") or {}
        composition = json.loads(asset["composition_json"])
        for key, value in composition.items():
            require(geometry.get(key, value) == value, call["call_id"])
            geometry[key] = value
        return {
            "call_id": call["call_id"], "source": call["source"], "scene": call["scene"], "site": json.loads(call["site_json"]),
            "pc": call["pc"], "use_id": call["use_id"], "asset_key": call["asset_key"], "kind": call["kind"], "role": call["role"],
            "selection_status": call["selection_status"], "canonical_id": call["canonical_id"],
            "operation": asset["operation"], "geometry": geometry,
            "parts": {part: {"r05_relative_path": obj["relative_path"], "sha256": obj["byte_sha256"], "bytes": obj["bytes"]}
                      for part, obj in parts.items()},
        }

    def image_delta(self, key):
        uri, size = self.local[key]
        path = INSTALLED / uri.removeprefix("res://")
        require(sha(path) == key and path.stat().st_size == size, uri)
        return key, image_facts(path)

    def images(self):
        inputs = sorted(key for key in self.only_old if self.local[key][0].endswith((".png", ".jpg")))
        with ThreadPoolExecutor(max_workers=4) as pool:
            self.known_images.update(pool.map(self.image_delta, inputs))
        self.decoded_install_only_images = len(inputs)

    @lru_cache(maxsize=None)
    def ogg(self, key, installed):
        path = (INSTALLED / self.local[key][0].removeprefix("res://") if installed
                else R05 / self.by_sha[key]["relative_path"])
        payload = path.read_bytes()
        require(hashlib.sha256(payload).hexdigest() == key, str(path))
        return ogg_data_signature(payload)

    def equivalence(self, old, target):
        before = path_digest(old)
        after = target["sha256"]
        if not before:
            return "old_path_not_a_loose_media_object"
        if before == after:
            return "same_payload"
        previous = self.known_images.get(before)
        next_image = self.known_images.get(after)
        if previous and next_image:
            if image_key(previous) == image_key(next_image):
                return "same_rgba_different_encoding"
            if window_key(previous) and window_key(previous) == window_key(next_image):
                return "same_alpha_window_different_canvas"
            return "different_decoded_rgba"
        if old.endswith(".ogg") and target["r05_relative_path"].endswith(".ogg"):
            if self.ogg(before, True) == self.ogg(after, False):
                return "same_ogg_pages_clock_comments_and_signal"
            return "different_ogg_pages_no_equivalence_proof"
        return "different_payload"

    @lru_cache(maxsize=None)
    def current_r05_usage(self, digest):
        obj = self.by_sha[digest]
        preserved_uses = []
        for canonical, part in self.call_parts[obj["object_id"]]:
            for row in self.db.execute("""
                    SELECT source,scene,asset_key,call_id,site_json,use_id
                    FROM asset_call WHERE canonical_id=?
                    AND selection_status IN ('selected_original','selected_hd','selected_user_movie')
                    ORDER BY source,scene,call_id""", (canonical,)):
                preserved_uses.append({**dict(row), "site": json.loads(row["site_json"]), "part": part})
                del preserved_uses[-1]["site_json"]
        return {"relative_path": obj["relative_path"], "admitted_call_parts": len(preserved_uses),
                "admitted_original_uses_sample": preserved_uses[:6]}

    def audit_playback_row(self, channel, where, old_files, old_geometry, old_operation, target, active_paths=None):
        active_paths = active_paths or {}
        before = {role: path_digest(path) for role, path in old_files.items()}
        after = {role: part["sha256"] for role, part in target["parts"].items()}
        differences = geometry_deltas(old_geometry, target["geometry"], target["kind"])
        relations = {part: self.equivalence(old_path, target["parts"][part])
                     for part, old_path in old_files.items() if part in target["parts"]}
        old_resident = {part: self.current_r05_usage(key) for part, key in before.items()
                        if key in self.by_sha and before.get(part) != after.get(part)}
        if before == after and old_operation == target["operation"] and not differences:
            return {"proven_relation": "same_bytes_and_visible_geometry", "target": target}
        if before == after:
            label = "same_bytes_use_geometry_delta"
        elif old_operation != target["operation"] or before.keys() != after.keys():
            label = "exact_site_operation_or_part_set_delta"
        elif len(set(relations.values())) == 1 and relations:
            label = next(iter(relations.values()))
        else:
            label = "exact_site_mixed_part_deltas"
        self.category[channel, label] += 1
        return {"entry": channel, "location": where, "installed_files": old_files,
                "installed_geometry": old_geometry, "installed_operation": old_operation,
                "isolated_candidate_paths": active_paths, "target": target, "proven_relation": label,
                "part_relations": relations, "geometry_deltas": differences,
                "old_payload_also_in_r05": old_resident}

    def register(self, path, category, locator, optional=False):
        key = path_digest(path)
        if key:
            if optional and key not in self.local:
                self.missing_installed_registrations.append({"path": path, "class": category, **locator})
                return
            require(key in self.local and self.local[key][0] == path, (path, locator))
            if key in self.only_old:
                self.old_usage[key].append({"class": category, **locator})

    def shards(self, stack, manifest):
        fixed_requests = PROGRAM / "mapping/active-r01/build16-requests.jsonl"
        fixed_stock = read(PROGRAM / "mapping/active-r01/summary.json")
        fixed_projected = read(PROGRAM / "projection-readback-r02.json")
        pins = fixed_stock["input_data_sha256"]
        for path, pin in pins.items():
            require(sha(INSTALLED / path) == pin, (path, "old input pin"))
        require(sha(CANDIDATE / INDEX) == fixed_projected["index_sha256"], "projected index pin")
        stock_index = {x["file"]: x for x in read(INSTALLED / INDEX)["scenes"]}
        projection_index = {x["file"]: x for x in read(CANDIDATE / INDEX)["scenes"]}
        require(stock_index.keys() == projection_index.keys() == fixed_projected["shard_hashes"].keys(), "shard sets")
        request_by_position = {(x["scene_file"], x["scene_row"]): x for x in rows(fixed_requests)}
        require(len(request_by_position) == manifest["stock_scene_requests"] == 89070, "request count")
        link_by_position = {}
        for name, identity in (("mapping/active-r01/strict-links.jsonl", "strict_mapping_sha256"),
                               ("mapping/extended-r01/line-voice-links.jsonl", "voice_mapping_sha256")):
            light = "voice" in identity
            path = PROGRAM / name
            require(sha(path) == fixed_projected[identity], identity)
            for link in rows(path):
                loc = link["scene_file"], link["scene_row"]
                require(loc not in link_by_position, (identity, loc))
                link_by_position[loc] = link, light
        require(len(link_by_position) == 51927, "strict + 1424 count")
        changes = stack.enter_context((OUT / "原位图声差量.jsonl").open("w", encoding="utf-8", newline="\n"))

        for name, scene in stock_index.items():
            old_rows = read(INSTALLED / name)
            candidate_path = CANDIDATE / name
            require(sha(candidate_path) == fixed_projected["shard_hashes"][name], name)
            new_rows = read(candidate_path)
            require(len(old_rows) == scene["assets"] and len(new_rows) == projection_index[name]["assets"], name)
            new_index = 0
            for n, old in enumerate(old_rows):
                request = request_by_position[name, n]
                ref = old["reference"]
                require(request["reference"] == ref and request["build16_files"] == (old.get("files") or {}), (name, n))
                old_files = old.get("files") or {}
                link, light = link_by_position.get((name, n), (None, False))
                location = {"scene_file": name, "installed_row": n, "installed_reference": ref}
                if request["build16_movie_fallback"]:
                    self.register(request["build16_movie_fallback"], "legacy_movie_standby", location, optional=True)
                if link and link["runtime_replace"] and link["kind"] in ("image", "audio"):
                    candidate = new_rows[new_index]
                    location["isolated_candidate_row"] = new_index
                    new_index += 1
                    call = self.call(link["call_id"])
                    require((call["source"], call["scene"], call["asset_key"], call["use_id"]) ==
                            (scene["source"], scene["scene"], link["asset_key"], link["use_id"]), location)
                    require(call["selection_status"] in APPROVED and candidate["reference"] == ref, location)
                    target = self.target(call)
                    paths = {role: "res://media/r04/" + part["r05_relative_path"]
                             for role, part in target["parts"].items()}
                    require((candidate["r04_canonical_id"], candidate["kind"], candidate["geometry"],
                             candidate["operation"], candidate["files"]) ==
                            (target["canonical_id"], target["kind"], target["geometry"],
                             target["operation"], paths), location)
                    self.new_paths.update(paths.values())
                    self.scene[scene["source"]] += 1
                    result = self.audit_playback_row("scene", location, old_files, old.get("geometry") or {},
                                                     old.get("operation"), target, paths)
                    label = result["proven_relation"]
                    if "entry" in result:
                        result["native_dependency"] = link.get("native_dependency")
                        line(changes, result)
                    if light:
                        require({role: path_digest(path) for role, path in old_files.items()} ==
                                {role: part["sha256"] for role, part in target["parts"].items()}, location)
                        self.voice[scene["source"]] += 1
                elif request["build16_reason"] == "explicit_product_fallback" or ref.get("priority") == "production_fallback":
                    label = "old_fallback_no_original_admission"
                elif link:
                    label = "linked_separate_or_no_new_load"
                else:
                    label = "no_unique_original_link"
                for part, path in old_files.items():
                    self.register(path, label, {"part": part, **location})
            require(new_index == len(new_rows), (name, new_index, len(new_rows)))
        require(sum(self.scene.values()) == 50786 and len(self.new_paths) == 35245, dict(self.scene))
        require(dict(self.voice) == {"OT": 36, "OTA": 2, "OTV": 1386}, self.voice)
        for path in self.new_paths:
            digest = path_digest(path)
            obj = self.by_sha[digest]
            shared_path = R05 / obj["relative_path"]
            actual_path = CANDIDATE / path.removeprefix("res://")
            require(shared_path.stat().st_size == actual_path.stat().st_size == obj["bytes"], path)
        require((CANDIDATE / "media/r04/objects").resolve() == (LIB / "r04/objects").resolve(),
                "actual projected directory no longer points to the fixed shared r04 payload tree")

    def direct_chapter(self, stack):
        old = PROGRAM / "chapter-direct-bindings.json"
        data = read(old)
        pictures = read(INSTALLED / "presentation-visual-chapter01-media-v2.json")["assets"]
        real_chapter = {}
        for manifest_name in ("presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json"):
            for scene in read(INSTALLED / manifest_name)["scenes"]:
                for slot in scene["before"]:
                    for item in slot["actions"]:
                        loc = scene["scene"], item["id"], item["origin"]["site"]["offset"]
                        real_chapter[loc] = (manifest_name, slot["anchor"], item["args"])
        delta = stack.enter_context((OUT / "首章专用入口差量.jsonl").open("w", encoding="utf-8", newline="\n"))
        for row in data["calls"]:
            location = {k: row[k] for k in ("scene", "action", "pc", "field", "key")}
            old_files = row["installed_files"]
            manifest_name, anchor, args = real_chapter[row["scene"], row["action"], row["pc"]]
            require(args[row["field"]] == row["key"], location)
            if row["field"] == "asset_key":
                descriptor = pictures[row["key"]]
                require(descriptor["files"] == old_files and descriptor["geometry"] == row["installed_geometry"], location)
                location["media_manifest"] = "presentation-visual-chapter01-media-v2.json"
            else:
                require({"main": args[row["field"].removesuffix("_asset_key")]} == old_files, location)
            location.update({"action_manifest": manifest_name, "anchor": anchor})
            self.chapter[row["field"], row["state"]] += 1
            if row["state"] == "no_unique_admitted_same_pc_key":
                label = row["state"]
                line(delta, {"entry": "chapter", "location": location, "installed_files": old_files,
                             "installed_geometry": row["installed_geometry"], "proven_relation": label,
                             "target": None})
            else:
                choices = {}
                for item in row["r04_calls"]:
                    call = self.call(item["call_id"])
                    target = self.target(call)
                    require(call["selection_status"] in APPROVED and call["scene"] == row["scene"]
                            and call["asset_key"] == row["key"], location)
                    descriptor = encoded([target["canonical_id"], target["geometry"]])
                    choices[descriptor] = target
                require(len(choices) == 1, (location, choices))
                target = next(iter(choices.values()))
                require({part: rec["sha256"] for part, rec in target["parts"].items()} == row["r04_parts"], location)
                result = self.audit_playback_row("chapter", location, old_files, row["installed_geometry"] or {},
                                                 "file", target)
                label = result["proven_relation"]
                if "entry" in result:
                    line(delta, result)
            for part, path in old_files.items():
                self.register(path, label, {"entry": "chapter", "part": part, **location})
        require(sum(self.chapter.values()) == 120, dict(self.chapter))

    def services(self, stack):
        installed_services = read(INSTALLED / "presentation-services.json")["services"]
        candidate_services = read(CANDIDATE / "presentation-services.json")["services"]
        assigned = {}
        for x in rows(PROGRAM / "mapping/services-admitted/service-admission.jsonl"):
            locator = ([x["scene"]] if x["service"] in {"np-asuka-ending", "ot-credits"} else []) + x["locator"]
            require(dereference(candidate_services[x["service"]], locator) == x["candidate_path"], x)
            assigned[x["service"], tuple(locator)] = x
        confirmed = read(PROGRAM / "services-readback.json")
        require(sha(CANDIDATE / "presentation-services.json") == confirmed["services_sha256"], "service readback pin")
        delta = stack.enter_context((OUT / "专用服务入口差量.jsonl").open("w", encoding="utf-8", newline="\n"))
        for item in rows(PROGRAM / "mapping/extended-r01/build16-service-files.jsonl"):
            location = {"service": item["service"], "locator": item["locator"]}
            old_path = item["file"]
            require(dereference(installed_services[item["service"]], item["locator"]) == old_path, location)
            binding = assigned.get((item["service"], tuple(item["locator"])))
            if binding is None:
                self.service["unadmitted_field"] += 1
                label = "no_unique_admitted_service_call"
                line(delta, {"entry": "service", "location": location,
                             "installed_path": old_path, "proven_relation": label, "target": None})
            else:
                self.service["admitted_field"] += 1
                call = self.call(binding["call_id"])
                target = self.target(call)
                require(call["selection_status"] in APPROVED and old_path == binding["installed_path"], location)
                part = target["parts"]["main"]
                require((part["r05_relative_path"], part["sha256"], target["geometry"]) ==
                        (binding["object_path"], binding["object_sha256"], binding["geometry"]), location)
                relation = self.equivalence(old_path, part)
                label = relation
                self.service[relation] += 1
                if relation != "same_payload":
                    line(delta, {"entry": "service", "location": location, "installed_path": old_path,
                                 "proven_relation": relation, "candidate_path": binding["candidate_path"],
                                 "target": target})
            self.register(old_path, label, {"entry": "service", **location}, optional=not item["exists"])
        require((self.service["admitted_field"], self.service["unadmitted_field"]) == (275, 33), self.service)

    def movies(self, stock, projected):
        selected = read(PROGRAM / "mapping/extended-r01/movie-site-links.json")["selected_movie_calls"]
        require(len(selected) == 11, "approved source movie sites")
        for row in selected:
            target = self.target(self.call(row["call_id"]))
            require((target["canonical_id"], target["parts"]["main"]["sha256"],
                     target["geometry"]["video_fit"]) == (row["canonical_id"], row["sha256"], "contain"), row)
        for row in stock["approved_movie_rows"]:
            key = row["sha256"]
            require(self.local[key][0] == "res://" + row["path_build16"] and
                    self.by_sha[key]["relative_path"] == row["path_r04"] and row["approved_original_equal"], row)
        require(len(projected["movies"]) == 4, "scoped host movie positions")
        movie_manifest = CANDIDATE / "presentation-movies.json"
        require(sha(movie_manifest) == read(PROGRAM / "projection-readback-r02.json")["movie_index_sha256"],
                "candidate movie index fingerprint")
        for row in projected["movies"]:
            key = path_digest(row["path"])
            obj = self.by_sha[key]
            require(key == row["sha256"] and (CANDIDATE / row["file_relative_path"]).stat().st_size == obj["bytes"], row)
        return {"approved_alias_rows": stock["approved_movie_rows"], "original_admitted_sites": selected,
                "isolated_candidate_host_positions": projected["movies"]}

    def physical_delta(self, stack):
        delta = stack.enter_context((OUT / "安装独有实体与现用路径.jsonl").open("w", encoding="utf-8", newline="\n"))
        counts = Counter()
        for key in sorted(self.only_old):
            uri, size = self.local[key]
            fmt = uri.rsplit(".", 1)[-1]
            image = self.known_images.get(key)
            comparable = self.full_images[image_key(image)] if image else []
            alpha = self.alpha_windows[window_key(image)] if image and window_key(image) else []
            window_only = sorted(set(alpha) - set(comparable))
            if comparable:
                relation = "same_rgba_different_encoding"
            elif window_only:
                relation = "same_alpha_window_different_canvas"
            else:
                relation = "no_r05_pixel_identity" if image else "audio_equivalence_only_at_exact_link"
            counts[fmt, relation] += 1
            uses = self.old_usage.get(key, [])
            if not uses:
                counts["coverage", "no_registration_in_audited_channels"] += 1
            for category in {row["class"] for row in uses}:
                counts["use", category] += 1
            line(delta, {"installed_path": uri, "sha256": key, "bytes": size,
                         "decoded_image": image, "physical_relation": relation,
                         "r05_same_rgba_paths": [self.by_sha[x]["relative_path"] for x in comparable],
                         "r05_alpha_window_only_paths": [self.by_sha[x]["relative_path"] for x in window_only],
                         "registrations_in_audit": uses})
        return dict(sorted(("/".join(k), v) for k, v in counts.items()))


def main():
    stock = read(PROGRAM / "install-bytes.json")
    runtime = read(PROGRAM / "runtime/runtime-receipt-r02-verified.json")
    projected = read(CANDIDATE / "projected-validation.json")
    pinned_pck = INSTALLED.parent / "Wingless.pck"
    require(sha(pinned_pck) == stock["pck_sha256"], "installed PCK changed")
    require(sha(R05 / "catalog.sqlite3") == R05_SHA, "r05 catalog changed")
    with closing(sqlite3.connect((R05 / "catalog.sqlite3").as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        audit = Audit(db)
        audit.inventory(stock)
        audit.images()
        with ExitStack() as stack:
            manifest = {"stock_scene_requests": 89070}
            audit.shards(stack, manifest)
            audit.direct_chapter(stack)
            audit.services(stack)
            physical = audit.physical_delta(stack)
        pinned_movies = audit.movies(stock, projected)
        write(OUT / "批准影片与宿主路径.json", pinned_movies)
        required_inputs = [
            "install-bytes.json", "projection-readback-r02.json", "chapter-direct-bindings.json",
            "mapping/active-r01/summary.json", "mapping/active-r01/strict-links.jsonl",
            "mapping/active-r01/build16-requests.jsonl", "mapping/aliases-r02/fallback-by-scene.jsonl",
            "mapping/extended-r01/line-voice-links.jsonl", "mapping/extended-r01/build16-service-files.jsonl",
            "mapping/extended-r01/movie-site-links.json", "mapping/services-admitted/service-admission.jsonl",
            "mapping/services-admitted/summary.json", "mapping/services-admitted/headless-service-readback.json",
            "services-readback.json", "runtime/runtime-receipt-r02-verified.json", "runtime/formal_data-r02/projected-validation.json",
        ]
        write(OUT / "发行核对回执.json", {
            "schema": "wingless-build16-r05-actual-media-path-delta/1",
            "inputs_sha256": {path: sha(PROGRAM / path) for path in required_inputs},
            "installed_manifest_sha256": {name: sha(INSTALLED / name) for name in (
                INDEX, "presentation-services.json", "presentation-visual-chapter01-v2.json",
                "presentation-visual-chapter01-media-v2.json", "presentation-audio-chapter01.json", "oped-resources.json")},
            "pck_sha256": stock["pck_sha256"], "r05_catalog_sha256": R05_SHA,
            "inventory_sha256": stock["install_inventory_sha256"],
            "physical_counts": {"installed": len(audit.local), "r05": len(audit.by_sha), "same_bytes": 35000,
                                "installed_only": len(audit.only_old), "r05_only": len(audit.only_new),
                                "installed_only_image_payloads_read_and_decoded": audit.decoded_install_only_images},
            "registered_only_physical_classes": physical, "fixed_candidate_by_source": audit.scene,
            "missing_installed_registration_paths": audit.missing_installed_registrations,
            "by_use_deltas": {"/".join(k): v for k, v in sorted(audit.category.items())},
            "chapter": {"/".join(k): v for k, v in sorted(audit.chapter.items())}, "service": audit.service,
            "line_voice_same_bytes_by_source": audit.voice,
            "unique_fixed_candidate_audio_image_paths": len(audit.new_paths),
            "fixed_headless_runtime_evidence": {k: runtime[k] for k in (
                "strict_find_and_physical_path_total", "unique_file_paths_found", "scene_count",
                "distinct_file_hashes_verified", "entire_scene_decode_count", "entire_scene_decode_by_kind", "audio", "display")},
            "media_copied_bytes": 0,
        })


if __name__ == "__main__":
    main()

