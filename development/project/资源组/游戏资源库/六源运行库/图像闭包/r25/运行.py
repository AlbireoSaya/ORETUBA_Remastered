"""Read and stage the explicitly chosen r25 Windows picture pair."""

import argparse
from functools import lru_cache
from itertools import islice
import json
from pathlib import Path
import re
import sys


HERE = Path(__file__).resolve().parent
LIB = next(p for p in HERE.parents if (p / "成对组包实测版.py").is_file())
sys.path.insert(0, str(LIB))

from 成对组包 import check_prelude
from 成对组包实测版 import NP, PRELUDE, PRELUDE_TITLE, PUBLIC, audit, audio_sources, image_sources, materialize
from 图像闭包 import HEX, open_plan, load, real_dirs, real_relative, verify_hash, verify_png


FACE = Path("np-media/native-face-r18.json")
SERVICE = Path("formal_data/presentation-services.json")
PC = PUBLIC / "pc-native-portraits-r16.json"
HISTORY = PUBLIC / "pc-native-portrait-receipt-history-r17.json"
ARCHIVE = PUBLIC / "r20-non-dispatch-gallery-and-ui.json"
URI_SHA = re.compile(r"/([0-9a-f]{64})\.png$")
SOURCES = ("OT", "OTA", "OTR", "OTV", "NP", "Prelude")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def use_key(row):
    return json.dumps({k: row.get(k) for k in ("source", "scene", "site", "use_id", "asset_key", "role")},
                      ensure_ascii=False, sort_keys=True)


def same_scene(text):
    return str(text or "").split(":")[-1].lower().removesuffix(".sob").removesuffix(".tob")


def number(site):
    if isinstance(site, dict):
        return site.get("pc", site.get("CODE", site.get("offset")))
    return site


def matches(row, scope):
    for field in ("source", "asset_key", "role"):
        value = getattr(scope, field, None)
        if value is not None and str(row.get(field)).casefold() != value.casefold():
            return False
    if scope.use is not None and str(scope.use) != str(row.get("use_id")):
        return False
    if scope.scene is not None and same_scene(scope.scene) != same_scene(row.get("scene")):
        return False
    return scope.site is None or str(scope.site) == str(number(row.get("site")))


class Pair:
    def __init__(self, expected):
        real_dirs(HERE)
        file = HERE / "paired-snapshot.json"
        verify_hash(file, expected)
        self.data = load(file)
        self.sha = expected
        doc = self.data
        require(doc["version"] == "r25" and doc["schema"] == "wingless-tested-window-image-pair/2"
                and doc["activation"] is False and doc["development_current_changed"] is False,
                "r25 data is not the approved isolated pair format")
        self.paths = {real_relative(rel): sha for rel, sha in doc["metadata"].items()}
        self.objects, self.needed = open_plan(HERE / "metadata" / PUBLIC / "index.json",
                                              HERE / "portable-objects-plan.json", doc["index_sha256"], doc["plan_sha256"])
        require(len(self.paths) == len(doc["metadata"]) and len(self.objects) == doc["portable_objects"] == 4069,
                "Duplicate metadata names or incomplete r25 object closure")
        require(not self.objects.keys() & set(doc["retired_picture_sha256"]), "A proof-only image unexpectedly re-entered the plan")

    @lru_cache(maxsize=24)
    def table(self, rel):
        file = HERE / "metadata" / rel
        real_dirs(file.parent)
        verify_hash(file, self.paths[rel])
        return load(file)

    def verify_tables(self):
        doc = self.data
        pair = doc["runtime_pair"]
        index = self.table(PUBLIC / "index.json")
        for path, sha in self.needed.items():
            require(self.paths.get(PUBLIC / path) == sha, f"Image metadata mismatch: {path}")
        for key in ("r16_pc_native_portrait_overlay", "r17_pc_receipt_history", "retired_portrait_recipes", "objects_plan"):
            leaf = index[key]
            require(self.paths.get(PUBLIC / leaf["file"]) == leaf["sha256"], f"Missing exact companion: {key}")
        prelude = self.table(PRELUDE / "index.json")
        actual, inventory, count = check_prelude(HERE / "metadata" / PRELUDE, pair["prelude"], self.objects)
        for file, sha in actual.items():
            require(self.paths.get(PRELUDE / file) == sha, f"Wrong Prelude shard: {file}")
        require(len(actual) == 63 and count == 691 and
                self.paths.get(PRELUDE / inventory) == prelude["objects"]["sha256"], "Wrong Prelude object census")
        pins = {PC: "pc", HISTORY: "history", NP: "np", PRELUDE_TITLE: "prelude_title",
                PRELUDE / "r19-prelude-service-material.json": "prelude_runtime",
                PUBLIC / "r21-aki02-source-and-physical-r01.json": "aki_and_miy"}
        require(all(self.paths.get(path) == pair[key] for path, key in pins.items()), "Actor, NP, title or AKI pair mismatch")
        shared = prelude["r17_master_rebase_pair"]
        require(shared["picture_library_sha256"] == pair["library"] and shared["np_index_sha256"] == pair["np"]
                and shared["pc_sidecar_sha256"] == pair["pc"], "Wrong Prelude source pair")
        title = self.table(PRELUDE_TITLE)
        mirror = PRELUDE / prelude["prelude_title_logo_shared_view"]["file"]
        require(title["library_sha256"] == pair["library"] and len(title["bindings"]) == 61 and
                self.paths.get(mirror) == pair["prelude_title"] == prelude["prelude_chapter_finish_runtime"]["source_admission_sha256"],
                "The actual title and source registry mismatch")
        for bind in title["bindings"].values():
            part = bind["part"]
            require(all(part[k] == self.objects[part["sha256"]][k] for k in ("path", "bytes", "raster_size")),
                    "A title uses images from a different object plan")
        self.verify_np_faces()
        for path, sha in self.paths.items():
            file = HERE / "metadata" / path
            real_dirs(file.parent)
            verify_hash(file, sha)

    def verify_np_faces(self):
        face = self.table(FACE)
        index = self.table(NP)
        allowed = {"717159", "717165", "717166", "717170"}
        require(face["rows"].keys() == allowed and len(face["masks"]) == 2 and self.paths.get(FACE) == self.data["np_face_sha256"],
                "The policy protects only the four existing original snapshots")
        public = self.table(PUBLIC / "index.json")
        actual = {}
        for item in public["scenes"]:
            if item.get("source") != "NP" or same_scene(item["scene"]) != "a02_b0":
                continue
            for row in self.table(PUBLIC / item["file"])["selections"]:
                key = str(row["request"].get("use_id"))
                if key in allowed:
                    actual[key] = row
        require(actual.keys() == allowed, "Missing a protected NP call")
        for key, proof in face["rows"].items():
            row = actual[key]
            material = index["by_use_id"][key]
            require(row["request"] == proof["request"] and row["rendition"]["parts"] == proof["rendition_parts"]
                    and row["rendition"]["target_id"] == proof["highres_target_id"] and
                    material["canonical_id"] == proof["source_canonical_id"] and proof["alpha_mask"] in face["masks"],
                    f"The source role or physical crop changed: {key}")
            for p in row["rendition"]["parts"]:
                item = self.objects[p["sha256"]]
                require(item["path"] == p["path"] and item["bytes"] == p["bytes"], f"Scoped source part missing: {key}")

    def object(self, sha, verify=False):
        row = self.objects.get(sha)
        if row is None:
            return None
        leaf = LIB / real_relative(row["path"])
        verify_png(leaf, row, full=verify)
        return {k: row[k] for k in ("sha256", "path", "bytes", "raster_size")} | {"game_path": (PUBLIC / row["path"]).as_posix()}

    def parts(self, pieces):
        return [{**p, "package_object": self.object(p["sha256"])} for p in pieces]

    def uses(self, scope):
        index = self.table(PUBLIC / "index.json")
        side = self.table(PC)
        scoped = {(use_key(x["request"]), x["original_sha256"]): x for x in side["rows"]}
        archive = self.table(ARCHIVE)
        disabled = {(x["request"]["source"], x["request"]["use_id"])
                    for k, x in archive["items"].items() if k not in archive["reinstated_original_dispatch"]}
        chapter = self.table(Path("formal_data/presentation-ot-14a-eye-r01.json"))["recipe"]
        special = {use_key(p["request"]): p for p in chapter["loaded_layers"]}
        for entry in index["scenes"]:
            if scope.source != entry["source"] or scope.scene is not None and same_scene(scope.scene) != same_scene(entry["scene"]):
                continue
            for row in self.table(PUBLIC / entry["file"])["selections"]:
                req = row["request"]
                if not matches(req, scope):
                    continue
                req_id = use_key(req)
                if (req["source"], req["use_id"]) in disabled and req_id not in special:
                    continue
                rend = row.get("rendition") or {}
                parts = rend.get("parts", [])
                observed = scoped.get((req_id, parts[0]["sha256"])) if len(parts) == 1 else None
                if observed:
                    view = side["views"][observed["recipe"]]
                    pieces = view["parts"] + view["fragments"].get(observed["original_sha256"], [])
                    yield {"table": "paired_pc_view", "state": "requires_exact_old_identity_and_geometry",
                           "row": observed, "original_condition": row["gate_policy"], "view": view, "parts": self.parts(pieces)}
                else:
                    yield {"table": "source_picture", "state": row["status"], "row": row,
                           "parts": self.parts(parts), "chapter_condition": special.get(req_id)}
        for row in archive["items"].values():
            if matches(row["request"], scope):
                state = "historical_after_narrow_dispatch" if use_key(row["request"]) in special else "reference_only"
                yield {"table": "archived_original_request", "state": state, "row": row}
        if scope.source == "NP":
            face = self.table(FACE)["rows"]
            for use, row in self.table(NP)["by_use_id"].items():
                if matches(row, scope):
                    kind = "existing_scoped_original_alpha_fallback" if use in face else row["selection_status"]
                    yield {"table": "np_native_material", "state": kind, "row": row, "parts": self.parts(row.get("parts") or []),
                           "scoped_fallback": face.get(use)}
        if scope.source == "Prelude":
            for entry in self.table(PRELUDE / "index.json")["scenes"]:
                if scope.scene is not None and same_scene(scope.scene) != same_scene(entry["scene"]):
                    continue
                for call in self.table(PRELUDE / entry["file"]).get("calls", {}).values():
                    for row in call["rows"]:
                        if matches(row["request"], scope):
                            yield {"table": "prelude_native_stage", "state": "requires_same_original_call", "row": row,
                                   "source_condition": call["source_condition"], "parts": self.parts(row["parts"].values())}
            for key, data in self.table(PRELUDE_TITLE)["bindings"].items():
                for use in data["uses"]:
                    req = {"source": "Prelude", "asset_key": key, "scene": use.get("scene") or use.get("title_scene"),
                           "site": use.get("parent_pc"), "role": "title_or_logo"}
                    if matches(req, scope):
                        yield {"table": "prelude_title_logo", "state": "requires_actual_parent", "request": req,
                               "row": use, "parts": self.parts([data["part"]])}
        if scope.source == "OTR":
            row = self.table(SERVICE)["services"]["otr-23a-open"]["s03_23a.tob"]["background"]
            req = {"source": "OTR", "scene": "s03_23a.tob", "role": "fresh_service_background", **row}
            if matches(req, scope):
                sha = URI_SHA.search(req["file"])[1]
                yield {"table": "otr_23a_fresh_source", "state": "requires_same_generation_and_g734_zero",
                       "row": req, "package_object": self.object(sha)}

    def restores(self, sha, scope):
        require(HEX.fullmatch(sha), "A valid historical SHA-256 is required")
        for filename, groups in (
            ("restore-aliases.json", ("aliases", "scoped_hd_aliases", "held", "excluded")),
            ("platform-view-restore.json", ("aliases",)),
        ):
            for group in groups:
                for row in self.table(PUBLIC / filename).get(group, []):
                    uris = row.get("old_uris", [row.get("old_uri")])
                    if row.get("old_sha256") != sha or scope.old_uri is not None and scope.old_uri not in uris:
                        continue
                    contexts = [row.get("expected_request")] + [x["request"] for x in row.get("original_producers", [])]
                    specific = any(getattr(scope, k) is not None for k in ("source", "scene", "site", "use", "asset_key", "role"))
                    if specific and not any(matches(context, scope) for context in contexts if context):
                        continue
                    if scope.channel is not None and scope.channel not in row.get("channels", []):
                        continue
                    state = ("reference_only" if group in ("held", "excluded") else
                             "exact_bytes" if row.get("relation") == "byte_equal" else "requires_verified_snapshot_context")
                    yield {"table": filename, "state": state, "row": row,
                           "target": self.object((row.get("target") or {}).get("sha256", row.get("target_sha256")))}
        if scope.old_uri is None and scope.channel is None:
            for row in self.table(HISTORY)["original_rows"]:
                if row["original_sha256"] == sha and matches(row["request"], scope):
                    yield {"table": "pc_history", "state": "requires_pinned_receipt_and_exact_geometry", "row": row}
            for row in self.table(FACE)["rows"].values():
                if row.get("raw_member") == sha and matches(row["request"], scope):
                    yield {"table": "np_native_face_history", "state": "requires_signed_original_snapshot", "row": row}
        archive = HERE / "evidence/retired-full-view-contracts.json"
        verify_hash(archive, self.data["query_archive_contract_sha256"])
        for name, row in load(archive).items():
            if row["old_sha256"] != sha or scope.channel is not None:
                continue
            allowed = [x for x in row["current"] if matches(x["request"], scope)]
            if allowed and (scope.old_uri is None or scope.old_uri == row["proof"].get("legacy_uri")):
                yield {"table": f"{name}_scoped_programme_migration",
                       "state": "requires_verified_original_or_saved_owner_no_global_alias",
                       "selected_contexts": allowed, "original_proof": row["proof"]}

    def summary(self):
        return {"version": self.data["version"], "snapshot_sha256": self.sha, "pck_sha256": self.data["source_windows_baseline_pck_sha256"],
                "images": len(self.objects), "metadata_files": len(self.paths), "runtime_pair": self.data["runtime_pair"],
                "scope": self.data["scope"], "deployment_authorized": False}


def query_scope(parser, source_required):
    parser.add_argument("--source", choices=SOURCES, required=source_required)
    parser.add_argument("--scene")
    parser.add_argument("--use", type=int)
    location = parser.add_mutually_exclusive_group()
    location.add_argument("--pc", type=int, dest="site")
    location.add_argument("--coordinate", dest="site")
    parser.add_argument("--asset", dest="asset_key")
    parser.add_argument("--role")
    parser.add_argument("--limit", type=int, default=30, choices=range(1, 501), metavar="1..500")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release-sha", help="expected paired-snapshot SHA-256. Use the frozen SHA256SUMS by default")
    modes = parser.add_subparsers(dest="command", required=True)
    for name in ("describe", "materialize", "audit"):
        cmd = modes.add_parser(name)
        if name != "describe":
            cmd.add_argument("--destination", type=Path, required=True)
        cmd.add_argument("--full", action="store_true")
    query_scope(modes.add_parser("use"), True)
    obj = modes.add_parser("object")
    obj.add_argument("sha256")
    obj.add_argument("--verify", action="store_true")
    restore = modes.add_parser("restore")
    restore.add_argument("sha256")
    restore.add_argument("--old-uri")
    restore.add_argument("--channel")
    query_scope(restore, False)
    args = parser.parse_args()
    expected = args.release_sha
    if expected is None:
        expected = next(sha for sha, name in (x.split("  ", 1) for x in (HERE / "SHA256SUMS").read_text(encoding="utf8").splitlines())
                        if name == "paired-snapshot.json")
    package = Pair(expected)
    value = package.summary()
    if args.command in ("describe", "materialize", "audit"):
        package.verify_tables()
        if args.command == "describe":
            if args.full:
                for _ in image_sources(package.objects, True):
                    pass
            for _ in audio_sources(package.data):
                pass
        else:
            action = materialize if args.command == "materialize" else audit
            action(HERE, package.data, package.objects, package.paths, args.destination, args.full)
        value.update({"permanent_only_supply": True, "new_media_payload_bytes": 0, "checked_full_png_sha": args.full})
    elif args.command == "object":
        require(HEX.fullmatch(args.sha256), "A valid object SHA-256 is required")
        value["result"] = package.object(args.sha256, args.verify)
    elif args.command == "use":
        value["result"] = list(islice(package.uses(args), args.limit))
    else:
        value["result"] = list(islice(package.restores(args.sha256, args), args.limit))
    print(json.dumps(value, ensure_ascii=False, indent=2))
    return 1 if args.command == "object" and value["result"] is None else 0


if __name__ == "__main__":
    raise SystemExit(main())
