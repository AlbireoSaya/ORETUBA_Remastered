"""Build the self-contained six-source catalog from the pinned r04 candidate."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path, PureWindowsPath
import re
import sqlite3

from 入库实物 import (
    LIB, ROOT, INPUT, PACKAGE, IMAGE, PROJECTION, PARTIAL, INDEX_SHA, PLAN_SHA, PCK_SHA,
    digest, load,
)

DATA = PACKAGE / "formal_data"
R01 = LIB / "r01"
R05 = LIB.parent / "五源定稿候选/r05/catalog.sqlite3"
SOURCES = {"OT", "OTA", "OTV", "OTR", "NP", "Prelude"}
CATALOG = INPUT / "同图对照-r01/catalog.sqlite3"
GAPS = INPUT / "可玩图像未有高清的缺口-r01"
AUDIT = INPUT / "验收"
SCHEMA = """
CREATE TABLE evidence_input (
    label TEXT PRIMARY KEY, workspace_path TEXT NOT NULL, sha256 TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE recipe (
    recipe_id TEXT PRIMARY KEY, operation TEXT NOT NULL, composition_json TEXT NOT NULL
) WITHOUT ROWID;
CREATE TABLE recipe_part (
    recipe_id TEXT NOT NULL REFERENCES recipe(recipe_id),
    slot TEXT NOT NULL, object_sha256 TEXT NOT NULL REFERENCES object(sha256),
    PRIMARY KEY (recipe_id, slot)
) WITHOUT ROWID;
CREATE TABLE original_use (
    id INTEGER PRIMARY KEY,
    domain TEXT NOT NULL, record_key TEXT NOT NULL,
    source TEXT NOT NULL, scene TEXT NOT NULL, site_json TEXT,
    coordinate TEXT, pc INTEGER, use_id TEXT, asset_key TEXT, role TEXT,
    kind TEXT NOT NULL, status TEXT NOT NULL, recipe_id TEXT REFERENCES recipe(recipe_id),
    original_identity TEXT, source_crop_json TEXT, geometry_json TEXT, gate_json TEXT,
    evidence_label TEXT NOT NULL REFERENCES evidence_input(label),
    provenance_json TEXT NOT NULL,
    UNIQUE (domain, record_key)
);
CREATE TABLE original_asset (
    source TEXT NOT NULL, asset_key TEXT NOT NULL, kind TEXT NOT NULL,
    native_identity TEXT, raw_sha256 TEXT, details_json TEXT NOT NULL,
    PRIMARY KEY (source, asset_key)
) WITHOUT ROWID;
CREATE TABLE archive_alias (
    source TEXT NOT NULL, asset_key TEXT NOT NULL, native_identity TEXT NOT NULL,
    state TEXT NOT NULL, object_sha256 TEXT REFERENCES object(sha256),
    details_json TEXT NOT NULL, PRIMARY KEY (source, asset_key),
    CHECK ((state = 'archived_exact_hd_alias' AND object_sha256 IS NOT NULL)
        OR (state = 'archived_original_without_hd' AND object_sha256 IS NULL))
) WITHOUT ROWID;
CREATE TABLE backlog (
    group_key TEXT NOT NULL, item_key TEXT NOT NULL, status TEXT NOT NULL,
    details_json TEXT NOT NULL, PRIMARY KEY (group_key,item_key)
) WITHOUT ROWID;
CREATE TABLE index_note (key TEXT PRIMARY KEY, details_json TEXT NOT NULL) WITHOUT ROWID;
CREATE INDEX original_at_site ON original_use(source, scene, pc);
CREATE INDEX original_at_use_id ON original_use(source, use_id);
CREATE INDEX original_by_asset ON original_use(source, asset_key);
CREATE INDEX recipes_using_object ON recipe_part(object_sha256);
"""

WIN_ABS = re.compile(r"^[A-Za-z]:[\\/]")
NUMERIC_SITE = re.compile(r"^(?:tob:|.+\.tob@)(\d+)(?::|$)", re.I)
STEP_SITE = re.compile(r"@([A-Z_]+):(\d+)(?::|$)")
HEX = re.compile(r"^[0-9a-f]{64}$")


def root_rel(path):
    return path.relative_to(ROOT).as_posix()


def clean(value):
    if isinstance(value, list):
        return [clean(x) for x in value]
    if isinstance(value, dict):
        return {clean(k): clean(v) for k, v in value.items()}
    if isinstance(value, str) and WIN_ABS.match(value):
        path = Path(value)
        if path.is_relative_to(ROOT):
            return root_rel(path)
        return "external-original/" + PureWindowsPath(value).name
    return value


def encode(value):
    return json.dumps(clean(value), sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def json_stream(path):
    with path.open(encoding="utf-8-sig") as file:
        for line in file:
            yield json.loads(line)


def read_db(path):
    return sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)


def entry_pc(source, site):
    if isinstance(site, dict):
        pc = next((site[key] for key in ("offset", "pc", "start", "site", "CODE") if isinstance(site.get(key), int)), None)
        site_coordinate = site.get("coordinate")
        return site_coordinate, pc
    if isinstance(site, int):
        return {"OT": "SOB_CODE", "OTR": "TOB_FILE", "OTV": "PSV_BYTE", "Prelude": "SOB_CODE"}.get(source), site
    if isinstance(site, str):
        match = NUMERIC_SITE.match(site)
        if match:
            return "TOB_FILE", int(match[1])
        match = STEP_SITE.search(site)
        if match:
            return match[1], int(match[2])
    return None, None


class Index:
    def __init__(self, db):
        self.db = db
        self.known = dict(db.execute("SELECT sha256, kind FROM object"))
        self.paths = dict(db.execute("SELECT package_path, object_sha256 FROM package_file"))
        self.runtime_alias = {}
        self.recipes = set()
        self.assets = set()
        self.coverage = Counter()
        self.missing = Counter()

    def pin(self, label, path, expected=None):
        actual = digest(path)
        if expected and actual != expected:
            raise ValueError(f"upstream recorded checksum differs: {label}")
        self.db.execute("INSERT INTO evidence_input VALUES (?,?,?)", (label, root_rel(path), actual))
        return actual

    def decode_uri(self, uri, expected=None, *, np=False):
        if isinstance(uri, str):
            handle = uri.removeprefix("res://").replace("\\", "/")
            aliases = self.runtime_alias.get(uri)
            if aliases:
                handle, declared = aliases
                if expected and expected != declared:
                    return None
                expected = declared
            for search in (f"np-media/{handle}" if np else handle, f"formal_data/{handle}", handle):
                selected = self.paths.get(search)
                if selected:
                    if expected and selected != expected:
                        return None
                    return selected
        if expected in self.known:
            return expected
        return None

    def recipe(self, operation, parts, composition=None):
        if not parts or any(sha not in self.known for sha in parts.values()):
            return None
        signature = encode([operation, parts, composition or {}])
        key = sha256(signature.encode()).hexdigest()
        if key not in self.recipes:
            self.db.execute("INSERT INTO recipe VALUES (?,?,?)", (key, operation, encode(composition or {})))
            self.db.executemany("INSERT INTO recipe_part VALUES (?,?,?)", (
                (key, role, sha) for role, sha in sorted(parts.items())))
            self.recipes.add(key)
        return key

    def use(self, domain, key, request, kind, status, recipe_id, label,
            *, native=None, crop=None, geometry=None, gate=None, proof=None):
        source = request.get("source")
        scene = request.get("scene")
        if source not in SOURCES or not isinstance(scene, str) or not scene:
            self.missing[f"{domain}:no_source_scope"] += 1
            return
        site, uid, asset = request.get("site"), request.get("use_id"), request.get("asset_key")
        coord, pc = entry_pc(source, site)
        self.db.execute("""
            INSERT INTO original_use (
                domain,record_key,source,scene,site_json,coordinate,pc,use_id,asset_key,role,
                kind,status,recipe_id,original_identity,source_crop_json,geometry_json,gate_json,
                evidence_label,provenance_json
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (domain, str(key), source, scene, encode(site), coord, pc, None if uid is None else str(uid),
              asset, request.get("role"), kind, status, recipe_id, native, encode(crop), encode(geometry),
              encode(gate), label, encode(proof or {})))
        if asset:
            self.assets.add((source, asset))
        self.coverage[(domain, source, status)] += 1

    def backlog(self, group, key, status, detail):
        self.db.execute("INSERT INTO backlog VALUES (?,?,?,?)", (group, key, status, encode(detail)))

    def note(self, key, detail):
        self.db.execute("INSERT INTO index_note VALUES (?,?)", (key, encode(detail)))


def tracked_images(index):
    data = load(IMAGE / "index.json")
    index.pin("r09_image_index", IMAGE / "index.json", INDEX_SHA)
    index.pin("r09_portable_object_plan", PROJECTION / "portable-objects-plan.json", PLAN_SHA)
    inactive_path = IMAGE / "r09-non-dispatch-ot-gallery-and-ui.json"
    policy = load(inactive_path)
    index.pin("r09_inactive_sources", inactive_path, data["r09_non_dispatch_queries"]["sha256"])
    assert policy["active_dispatch"] is False
    held = policy["items"]
    legacy_gallery = PROJECTION / "r08-consumer-audit.json"
    index.pin("gallery_mode_7", legacy_gallery, data["new_r08_consumer_audit"]["sha256"])
    gallery_rules = load(legacy_gallery)["gallery"]
    assert gallery_rules["consumes_scene_replay_rows_only"] is True and gallery_rules["current_title_gallery_mode"] == 7
    stopped = {tuple(p) for p in gallery_rules["cg_viewer_original_sites"]}
    with read_db(CATALOG) as original:
        index.pin("original_same_image_catalog", CATALOG, data["catalog_sha256"])
        original_calls = {
            key: (source, scene, asset, geometry, gate)
            for key, source, scene, asset, geometry, gate in original.execute(
                "SELECT call_key,source,scene,asset_key,geometry_json,gate_json FROM source_call")
        }
        for n, item in enumerate(data["scenes"]):
            file = IMAGE / item["file"]
            label = f"r09_image_scene:{n}"
            index.pin(label, file, item["sha256"])
            scene = load(file)
            assert (item["source"], item["scene"]) == (scene["source"], scene["scene"])
            for collection in ("selections", "diagnostics"):
                for row_number, row in enumerate(scene[collection]):
                    req, proof = row["request"], row.get("evidence") or {}
                    rendition = row.get("rendition")
                    in_policy = held.get(str(req.get("use_id"))) if req["source"] == "OT" else None
                    if in_policy and in_policy["request"] != req:
                        raise ValueError(f"inactive OT request has different fields: {req}")
                    is_gallery_hold = (req["source"] == "OT" and req.get("role") == "gallery_viewer_layer"
                                       and isinstance(req.get("site"), int) and (req["scene"], req["site"]) in stopped)
                    geometry = None
                    orig = original_calls.get(proof.get("call_key"))
                    if orig and (req["source"], req["scene"], req.get("asset_key")) == orig[:3]:
                        geometry = json.loads(orig[3]) if orig[3] else None
                        proof = dict(proof, original_catalog_gate=json.loads(orig[4]) if orig[4] else None)
                    recipe_id = None
                    result = row["status"]
                    if in_policy or is_gallery_hold:
                        result = "held_no_current_consumer"
                        proof = dict(proof, inactive_policy=in_policy or {
                            "mode": "gallery text scene replay only", "reference": "gallery_mode_7",
                        })
                    elif rendition:
                        part_map = {part["role"]: part["sha256"] for part in rendition["parts"]}
                        recipe_id = index.recipe(rendition["operation"], part_map, rendition.get("composition"))
                        if not recipe_id:
                            raise ValueError(f"selected image lacks installed part: {req} {part_map}")
                        proof = dict(proof, binding_provider=rendition.get("binding_provider"),
                                     selection_grade=row.get("selection_grade"), target_id=rendition.get("target_id"))
                    index.use("image_r09", f"{n}/{collection}/{row_number}", req, "image", result, recipe_id, label,
                              native=proof.get("native_identity"), crop=row.get("source_crop"), geometry=geometry,
                              gate=row.get("gate_policy"), proof=proof)
        index.db.executemany("INSERT INTO original_asset VALUES (?,?,?,?,?,?)", (
            (source, key, "image", native, raw, encode({
                "source_catalog": "original_same_image_catalog",
                "original_geometry": json.loads(geometry) if geometry else None,
                "evidence": json.loads(proof) if proof else None,
            }))
            for source, key, native, geometry, raw, proof in original.execute(
                "SELECT source,asset_key,native_identity,original_geometry_json,raw_sha256,evidence_json FROM source_image")
            if (source, key) in index.assets
        ))
    for i, item in held.items():
        qry = index.db.execute("SELECT 1 FROM original_use WHERE source='OT' AND use_id=? AND status='held_no_current_consumer'", (i,))
        if qry.fetchone() is None:
            req = item["request"]
            index.use("image_r09_non_dispatch", i, req, "image", "held_no_current_consumer", None,
                      "r09_inactive_sources", native=item.get("original_identity"),
                      geometry=item.get("original_geometry"), gate=item.get("original_gate"),
                      proof={"mode": item["mode"], "runtime_lookup_admitted": False})
    for label, filename in (("image_restore_aliases", IMAGE / "restore-aliases.json"),
                            ("image_same_canvas_comparisons", PROJECTION / "same-source-canvas.json")):
        index.pin(label, filename)
        payload = load(filename)
        if label == "image_restore_aliases":
            index.note(label, payload)
        else:
            # Retain the current views and decision evidence even when an upstream comparison cites a retired file.
            index.note(label, payload)


def prelude_images(index):
    folder = DATA / "prelude-image-admission"
    base = folder / "index.json"
    index.pin("prelude_image_index", base)
    prelude = load(base)
    for n, row in enumerate(prelude["scenes"]):
        path = folder / row["file"]
        label = f"prelude_admission_scene:{n}"
        index.pin(label, path, row["sha256"])
        chapter = load(path)

        for n_control, reference in enumerate(chapter.get("control_rows", [])):
            index.use("prelude_image_control", f"{n}/{n_control}", reference["request"], "image",
                      reference["status"], None, label, gate=reference.get("gate_policy"), proof={
                          "source_evidence": reference.get("source_evidence"),
                          "original_site": reference.get("original_site"), "native_callee": reference.get("native_callee"),
                      })
        for pc, call in chapter.get("calls", {}).items():
            for n_order, entry in enumerate(call["rows"]):
                parts = {slot: part["sha256"] for slot, part in entry["parts"].items()}
                formula = index.recipe(entry["operation"], parts, {"patch_rect": entry.get("patch_rect")})
                if not formula:
                    raise ValueError(f"admitted Prelude part is missing: {entry['request']}")
                index.use("prelude_image_admission", f"{n}/{pc}/{n_order}", entry["request"], "image",
                          "guarded_prelude_admission", formula, label, crop=entry.get("crop"), geometry=entry.get("geometry"),
                          gate={"source_condition": call.get("source_condition"), "context": call.get("normal_context"),
                                "random_index": entry.get("random_index"), "callee": call.get("callee")},
                          proof={"scope": entry.get("scope"), "proof": entry.get("proof"),
                                 "stage_method": entry.get("stage_method"), "stage_id": call.get("stage_id"),
                                 "raw_sha256": call.get("raw_sha256"), "raw_span_sha256": call.get("raw_span_sha256"),
                                 "source_sha256": chapter.get("source_sha256")})



def baseline_variant_notes(index):
    proof_path = INPUT / "r09实际输出像素去重复核-r01/proved-physical-variants.json"
    readback_path = AUDIT / "windows-common-r04-known-size-pairs.json"
    audit = load(readback_path)
    proof = load(proof_path)
    index.pin("r04_known_size_pairs_readback", readback_path)
    index.pin("r04_known_size_pairs_proof", proof_path, audit["known_variant_proof_sha256"])
    pairs = {(row["lower"]["sha256"], row["preferred"]["sha256"]) for row in proof["pairs"]}
    assert pairs == {(row["lower"], row["preferred"]) for row in audit["known_variant_pairs_present"]}
    assert len(pairs) == 33 and proof["base_index_sha256"] == INDEX_SHA
    assert all(index.known[item] == "image" for pair in pairs for item in pair)
    index.note("r04_known_size_pairs", {
        "r04_baseline_reproduced_without_new_variants": True,
        "pair_count": len(pairs), "ota_native_ui": 32, "otr_legacy_restore": 1,
        "pairs": proof["pairs"], "higher_resolution_is_not_an_alternate_for_the_original_native_gate": True,
    })

def addon_evidence(index):
    archive = INPUT / "OTR二十九原图补核-r01"
    aliases = archive / "exact-hd-aliases-r01.json"
    originals = archive / "original-supplement-r01.json"
    index.pin("archived_otr_exact_aliases", aliases, "f97d22949f3d7338bb53d0c6d0198c171cf2d3c8b6b0b4804467363a5225eead")
    index.pin("archived_otr_originals", originals, "861cad772705c2e34b3966572c61283df5fe255cdcc62dd2685f04ffe21a9a9a")
    table = load(aliases)
    members = {row["asset_key"]: row for row in load(originals)["members"].values()}
    assert len(table["aliases"]) == 27 and len(table["native_only"]) == 2 and table["new_runtime_requests"] == 0
    for kind, rows in (("archived_exact_hd_alias", table["aliases"]),
                       ("archived_original_without_hd", table["native_only"])):
        for key, row in rows.items():
            sha = row["approved_existing_master"]["part"]["sha256"] if "approved_existing_master" in row else None
            if sha:
                assert index.known[sha] == "image"
            assert not index.db.execute("SELECT 1 FROM original_use WHERE source='OTR' AND asset_key=?", (key,)).fetchone()
            assert row["original_member_sha256"] == members[key]["original_member_sha256"]
            index.db.execute("INSERT INTO archive_alias VALUES (?,?,?,?,?,?)", (
                "OTR", key, row["native_identity"], kind, sha, encode({"alias_record": row, "source_member": members[key]})))

    art = GAPS / "tables-r06/art-batches.jsonl"
    pinned = AUDIT / "windows-common-r04-art-backlog.json"
    detail = load(pinned)
    index.pin("r04_art_backlog_readback", pinned)
    index.pin("art_request_baseline", art, detail["backlog_sha256"])
    assert detail["catalogs"]["image-library"] == INDEX_SHA
    art_requests = {row["native_identity"]: row for row in json_stream(art)}
    for row in detail["identities"]:
        status = "resolved_shared_lr201_crop" if row["status"] == "larger_selected_check_approval" else row["status"]
        index.backlog("art_identity", row["identity"], status,
                      {"initial_request": art_requests[row["identity"]], "r04_static_readback": row})
    assert detail["totals"] == {"no_larger_selection": 229, "larger_selected_check_approval": 3}
    pinned = AUDIT / "r09-known-hd-remaining.json"
    detail = load(pinned)
    index.pin("r09_special_consumers", pinned)
    assert detail["index_sha256"] == INDEX_SHA
    for row in detail["calls"]:
        req = row["request"]
        index.backlog("special_consumer", encode([req["source"], req["scene"], req["use_id"], req["site"], req.get("role")]),
                      row["result"], row)
    index.note("r09_special_consumer_totals", detail["totals"])


def full_av(index):
    path = DATA / "audio-exact-byte-aliases.json"
    index.pin("runtime_audio_uri_aliases", path)
    aliases = load(path)["aliases"]
    index.runtime_alias = {
        a["old_uri"]: (a["chosen_uri"].removeprefix("res://"), a["sha256"]) for a in aliases
    }
    index.note("audio_uri_aliases", aliases)

    path = DATA / "media-resources.json"
    index.pin("r04_media_resources", path)
    media = load(path)
    upstream = read_db(R05)
    index.pin("five_source_original_av_catalog", R05)
    original_calls = {
        uid: (source, scene, asset, role, site)
        for uid, source, scene, asset, role, site in upstream.execute(
            "SELECT use_id,source,scene,asset_key,role,site_json FROM asset_call WHERE kind IN ('audio','video') AND use_id IS NOT NULL")
    }
    for line, row in enumerate(media["assets"]):
        kind = row.get("kind")
        if kind == "image":
            continue
        req = dict(row["reference"])
        uid, asset = req.get("use_id"), req.get("asset_key")
        original = original_calls.get(uid)
        if original and (req.get("source"), req.get("scene"), asset) == original[:3]:
            req.update(role=original[3], site=json.loads(original[4]) if original[4] else None)
        elif row.get("native_dependency") and row["native_dependency"].get("when"):
            pc = row["native_dependency"]["when"].get("at_original_cursor")
            if isinstance(pc, int):
                req["site"] = {"coordinate": "CODE" if req.get("source") == "NP" else "native_dependency", "offset": pc}
            req["role"] = row["native_dependency"].get("command")
        elif (match := STEP_SITE.search(req.get("step_id", ""))):
            req["site"] = {"coordinate": match[1], "offset": int(match[2])}
        uris = row.get("files") or {}
        parts = {slot: index.decode_uri(uri) for slot, uri in uris.items()}
        formula = index.recipe(row.get("operation") or "file", parts, row.get("composition"))
        state = ("verified_package_reference" if formula or kind not in {"audio", "video"} and uris and all(parts.values())
                 else "unresolved_in_r04" if uris else row.get("status", "no_media"))
        if formula and req.get("site") is None and uid is None:
            state = "verified_package_step_only"
        if kind in {"audio", "video"} and not formula:
            index.missing[f"media_resources:{kind}"] += 1
        index.use("media_resources", line, req, kind or "unclassified", state, formula, "r04_media_resources",
                  geometry=row.get("geometry"), gate={"owner": row.get("native_dependency"), "scope": row.get("scope_status")},
                  proof={"step_id": req.get("step_id"), "status_from_plan": row.get("status"), "reason": row.get("reason"),
                         "playback_binding": row.get("runtime_binding"),
                         "unresolved_package_reference_roles": [slot for slot, sha in parts.items() if sha is None]})

    path = PACKAGE / "np-media/index.json"
    index.pin("np_media_bindings", path)
    data = load(path)
    for uid, entry in data["by_use_id"].items():
        if entry["kind"] not in {"audio", "video"}:
            continue
        parts = {}
        for part in entry.get("parts") or []:
            key = part["part"]
            parts[key] = index.decode_uri((entry.get("files") or {}).get(key), part.get("sha256"), np=True)
        formula = index.recipe(entry.get("operation", "file"), parts, entry.get("composition"))
        index.use("np_media", uid, entry, entry["kind"],
                  "verified_package_reference" if formula else "unresolved_in_r04", formula, "np_media_bindings",
                  geometry=entry.get("geometry"), proof={"runtime_node": entry.get("node"), "selection_status": entry.get("selection_status")})
    index.note("np_dialogue_voice_lookup", {
        "by_print_node": data["by_print_node"], "graph_sha256": data["graph_sha256"],
        "scope": "voice setup belongs to its original source node, not the text display",
    })

    path = DATA / "presentation-movies.json"
    index.pin("r04_approved_movie_edition", path)
    movies = load(path)
    edition = {(row["source"], row["asset_key"]): row for row in movies["movies"]}
    path = DATA / "影片合同-r01.json"
    index.pin("movie_original_trigger_contract", path)
    for contract_id, contract in load(path)["entries"].items():
        req, media = dict(contract["trigger"]), (contract.get("media") or {})
        req.update(asset_key=media.get("asset_key"), use_id=media.get("use_id"), role=contract.get("mode"))
        req["site"] = {"coordinate": req.pop("coordinate", None), "offset": req["site"]}
        source_key = (req["source"], req["asset_key"])
        selection = edition.get(source_key)
        proof = {
            "contract_id": contract_id, "native_scope": contract.get("scope"), "mode": contract.get("mode"),
            "predicates": contract.get("predicates"), "policy": contract.get("policy"), "original_use": media.get("original_use"),
            "original_resume": contract.get("resume"), "media_edition": selection,
        }
        if contract["scope"] == "out_of_product_reference":
            formula, status = None, "out_of_product_reference"
        elif contract.get("mode") == "native_credits":
            formula, status = None, "owned_native_credits_service"
        else:
            sha = index.decode_uri(selection.get("resource_path"), selection.get("sha256")) if selection else None
            formula = index.recipe("file", {"main": sha})
            if formula or contract_id in {"np.logo", "np.op"}:
                status = "verified_package_reference" if formula else "entry_variant_requires_source_gate"
            else:
                status = "unresolved_in_r04"
        index.use("film_trigger", contract_id, req, "video", status, formula, "movie_original_trigger_contract",
                  gate={"scope": contract.get("scope"), "predicates": contract.get("predicates"),
                        "requires": contract.get("requires")}, proof=proof)


        for adapter in contract.get("adapters", []):
            if adapter.get("activation") != "explicit_product_selection" or adapter.get("id") != "same_character_subtitled_ed":
                continue
            donor = adapter["media"]
            selection = edition.get((donor["source"], donor["asset_key"]))
            sha = index.decode_uri(selection.get("resource_path"), selection.get("sha256")) if selection else None
            formula = index.recipe("file", {"main": sha})
            if not formula:
                raise ValueError(f"explicit credits adapter lacks approved MP4: {contract_id}")
            request = dict(req, asset_key=donor["asset_key"], use_id=None, role="selected_subtitled_credits_replacement")
            index.use("film_trigger_adapter", contract_id, request, "video", "explicit_product_selection", formula,
                      "movie_original_trigger_contract",
                      gate={"profile": {"credits_presentation": "subtitled_mp4"}, "parent_contract": contract_id,
                            "predicates": contract.get("predicates"), "requires": contract.get("requires"),
                            "mixed_native_credits_audio": adapter.get("mixed_native_credits_audio")},
                      proof={"adapter_id": adapter["id"], "donor_original_use": donor, "edition": selection})

    index.db.executemany("INSERT OR IGNORE INTO original_asset VALUES (?,?,?,?,?,?)", (
        (source, key, kind, None, raw, encode({
            "source_catalog": "five_source_original_av_catalog",
            "original_asset": json.loads(original) if original else None,
            "original_payload_metadata": json.loads(file) if file else None,
        }))
        for source, key, kind, raw, original, file in upstream.execute("""
            SELECT source,asset_key,kind,raw_sha256,original_asset_json,original_file_json
            FROM asset_alias WHERE kind IN ('audio','video')""")
        if (source, key) in index.assets
    ))
    upstream.close()


def specific_av(index):
    proofs = {
        "prelude_audio_original_program": DATA / "audio-program.jsonl",
        "prelude_audio_binding": DATA / "prelude-buru01-audio-bindings.json",
        "otr_audio_original_program": DATA / "presentation-otr-audio-source-program-v1.json",
        "otv_bgm_program": DATA / "presentation-otv-bgm-program-v1.json",
        "otv_se_program": DATA / "presentation-otv-se-program-v1.json",
        "ot_ref_audio_program": DATA / "presentation-ot-reference-audio-v1.json",
        "ot_ref_audio_entry": DATA / "presentation-ot-reference-audio-entry-v1.json",
        "ot_ref_audio_residual": DATA / "presentation-ot-reference-audio-residual-v1.json",
        "ot_ref_audio_tail": DATA / "presentation-ot-reference-audio-tail-v1.json",
    }
    for label, file in proofs.items():
        index.pin(label, file)
    confirmed = {
        (key, row["source_asset_key"]): row["catalog_byte_sha256"]
        for row in load(proofs["prelude_audio_binding"])["bindings"] for key in row["uses"]
    }
    for row in json_stream(proofs["prelude_audio_original_program"]):
        for n, sound in enumerate(row.get("media") or []):
            asset_key = sound.get("source_asset_key")
            original_sha = sound.get("sha256")
            exact = confirmed.get((row["id"], asset_key))
            sha = index.decode_uri(sound.get("path"), exact or original_sha)
            formula = index.recipe("file", {"main": sha})
            req = {"source": row["source"], "scene": row["scene"], "site": row["origin_site"],
                   "asset_key": asset_key, "role": row.get("operation")}
            status = "verified_package_reference" if formula else "source_program_reference_only"
            index.use("prelude_audio_original_program", f"{row['id']}/{n}", req, "audio", status, formula,
                      "prelude_audio_original_program", gate={"activation": row.get("activation")},
                      proof={"original_asset_sha256": original_sha, "grade": row.get("grade"), "binding_approved": exact is not None,
                             "source_sha256": row.get("source_sha256")})

    data = load(proofs["otr_audio_original_program"])
    for row in data["rows"]:
        for n, sound in enumerate(row.get("media") or []):
            sha = index.decode_uri(sound.get("path"), sound.get("sha256"))
            formula = index.recipe("file", {"main": sha})
            req = {"source": "OTR", "scene": row["scene"], "site": row["origin_site"],
                   "asset_key": sound.get("asset_key"), "use_id": sound.get("use_id"), "role": sound.get("role")}
            index.use("otr_audio_original_program", f"{row['id']}/{n}", req, "audio",
                      "verified_package_reference" if formula else "source_program_reference_only", formula,
                      "otr_audio_original_program", gate={"condition": row.get("condition"), "activation": row.get("activation")},
                      proof={"method": row.get("method"), "source_sha256": row.get("source_sha256")})

    for key in ("otv_bgm_program", "otv_se_program"):
        doc = load(proofs[key])
        for scene in doc["scenes"]:
            for record in scene["rows"]:
                action = record["action"]
                cue = action.get("args", {}).get("cue")
                track = doc["tracks"].get(str(cue))
                req = action.get("media")
                if not req or not track:
                    continue
                req = dict(req, site=(action.get("origin") or {}).get("site"), role=action.get("command"))
                sha = index.decode_uri(track.get("path"), track.get("sha256"))
                formula = index.recipe("file", {"main": sha})
                index.use(key, action["id"], req, "audio",
                          "verified_package_reference" if formula else "source_program_reference_only", formula, key,
                          gate={"eligibility": record.get("eligibility"), "scope": doc.get("activation")},
                          proof={"cue": cue, "pcm_playback": {k: v for k, v in track.items() if k != "path"},
                                 "source_sha256": record.get("source_sha256"), "anchor": record.get("anchor")})

    for key in ("ot_ref_audio_program", "ot_ref_audio_entry", "ot_ref_audio_residual", "ot_ref_audio_tail"):
        for n, scene in enumerate(load(proofs[key]).get("scenes", [])):
            for i, owner in enumerate(scene.get("reference_audio_owners", [])):

                assets = owner.get("assets") or []
                if not assets:
                    continue
                roles = ["main"] if len(assets) == 1 else [f"source_order:{q:03d}" for q in range(len(assets))]
                parts = {slot: index.decode_uri(sound.get("path"), sound.get("sha256"))
                         for slot, sound in zip(roles, assets, strict=True)}
                formula = index.recipe("file" if len(parts) == 1 else "reference_audio_assets", parts)
                req = {"source": "OT", "scene": scene["scene"],
                       "site": {"coordinate": "SOB_CODE", "offset": owner.get("source_pc")},
                       "role": "reference_audio_owner"}
                index.use(key, f"{n}/{i}", req, "audio", "verified_package_reference" if formula else "unresolved_in_r04",
                          formula, key, gate={"group_id": owner.get("group_id"), "anchor": owner.get("anchor"),
                                              "scope": owner.get("scope")},
                          proof={"owner_action": owner.get("id"), "scene_sha256": scene.get("scene_sha256")})


def build():
    if not PARTIAL.is_file() or (R01 / "catalog.sqlite3").exists():
        raise FileNotFoundError("an unfinished r01 inventory is required")
    db = sqlite3.connect(PARTIAL)
    db.execute("PRAGMA foreign_keys=ON")
    inventory = json.loads(db.execute("SELECT value FROM inventory_info WHERE key='readback'").fetchone()[0])
    assert inventory["paths"] == 41022 and inventory["media_bytes_copied"] == 0
    with db:
        db.executescript("BEGIN; " + SCHEMA)
        index = Index(db)
        index.pin("r04_pck", PACKAGE / "Wingless.pck", PCK_SHA)
        for name in ("windows-common-r04-loose-av.json", "windows-common-r04-embedded.json",
                     "windows-common-r04-full-and-crops.json"):
            index.pin(name, AUDIT / name)
        tracked_images(index)
        print("Indexed r09 six-source start points and crops", flush=True)
        prelude_images(index)
        full_av(index)
        specific_av(index)
        print("Indexed known AV source points and exact package bindings", flush=True)
        addon_evidence(index)
        baseline_variant_notes(index)
        index.note("scope", {
            "release": "six-source-runtime-library/r01", "pck_sha256": PCK_SHA, "image_index_sha256": INDEX_SHA,
            "logical_media_volume": inventory,
            "runtime_status": "fixed current source-level catalog from Windows component package, not a production switch",
            "original_conditions_preserved": True,
            "frozen_known_resolution_pairs": 33,
            "new_historical_variants_admitted": 0,
            "physical_files_only_do_not_prove_consumer": True,
            "lookup_coverage": [
                {"domain": domain, "source": source, "status": state, "count": count}
                for (domain, source, state), count in sorted(index.coverage.items())
            ],
            "unresolved_reference_counts": dict(index.missing),
        })
        assert db.execute("SELECT COUNT(DISTINCT source) FROM original_use").fetchone()[0] == 6
        assert db.execute("SELECT COUNT(*) FROM archive_alias").fetchone()[0] == 29
        assert not list(db.execute("PRAGMA foreign_key_check"))
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        print("Validated SQLite integrity and complete object references", flush=True)
    db.execute("PRAGMA page_size=16384")
    db.execute("VACUUM")
    db.close()
    PARTIAL.rename(R01 / "catalog.sqlite3")


if __name__ == "__main__":
    build()




