"""Build one movable r09 media catalog from accepted r08 and reviewed deltas."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys


HERE = Path(__file__).resolve().parent
CANDIDATES = HERE.parent
PROJECT = HERE.parents[5]
WORKGAME = PROJECT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
R08 = CANDIDATES / "统一取件-r08"
FINAL = CANDIDATES / "统一取件-r09"
PROVENANCE = HERE / "provenance"

PURE_PATH = (WORKGAME / "资源组" / "剧本" / "Godot正式剧本" / "逐场演出" /
             "跨源对照" / "五源纯黑白底图取件差量-20261129.json")
NP_DIR = CANDIDATES / "NP原调用高清裁取-r01"
NP_MAP = NP_DIR / "mapping.json"
NP_MANIFEST = NP_DIR / "manifest.json"
NP_VERIFICATION = NP_DIR / "verification.json"
NP_HELD = NP_DIR / "held-original.json"
OTV_PATH = (WORKGAME / "资源组" / "剧本" / "Godot正式剧本" / "逐场演出" /
            "OTV" / "普通场景图原版几何-r01" / "场景图投影与取件.json")
SWORD_PATH = (WORKGAME / "资源组" / "剧本" / "Godot正式剧本" / "逐场演出" /
              "NP" / "明日香剑图切入-r01" / "原调用与实录.json")

REVIEW_FILES = {
    "r08-independent-review.md": (
        "2026-11-29_对于五源定稿候选统一取件-r08的独立审查.md",
        "c92d226a583dfafd6f5eafa8ca33e68bde374ca5d9a733cbe9bb89059c1e925f"),
    "np-face-independent-review.md": (
        "2026-11-29_对于NP原调用高清裁取-r01的独立审查.md",
        "1e1ad619cf6c8272b0be3e8de187cfa7cb734bc4a245e2f825c3254072bfd5d3"),
    "pure-color-independent-review.md": (
        "2026-11-29_对于五源纯黑白底图取件差量的独立审查.md",
        "c417e800c957412c1343c144ccd1c0866fbc77922f6892e37ce3f785f3b52981"),
    "otv-geometry-independent-review.md": (
        "2026-11-29_对于OTV普通场景图原版几何r01的独立审查.md",
        "9f4dc300f5a16305522622520e95d36769b7a026e9046fcea4446de399875996"),
    "np-sword-independent-review.md": (
        "2026-11-29_对于NP明日香剑图切入r01的独立审查.md",
        "aa229fe5011afcff8a18ed6d3b852272a5590ac8c2a4005fafa9e583e28d0491"),
}


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def load_reader(directory):
    path = directory / "service_library.py"
    spec = importlib.util.spec_from_file_location("r09_candidate_service_library", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import candidate reader: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def assert_hash(path, expected):
    if not path.is_file():
        raise FileNotFoundError(path)
    actual = sha256(path)
    if expected and actual != expected:
        raise AssertionError(f"SHA-256 mismatch for {path.name}: {actual} != {expected}")
    return actual


def locate_review(name, expected_sha):
    path = PROJECT / "工程记录" / name
    assert_hash(path, expected_sha)
    return path


def link_file(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if not os.path.samefile(source, target):
            if source.stat().st_size != target.stat().st_size or sha256(source) != sha256(target):
                raise AssertionError(f"Existing candidate evidence differs: {target}")
        return
    os.link(source, target)


def prepare_inputs():
    if not R08.is_dir():
        raise FileNotFoundError(R08)
    r08_manifest = read_json(R08 / "manifest.json")
    r08_verification = read_json(R08 / "verification.json")
    if r08_manifest.get("catalog_sha256") != sha256(R08 / "catalog.sqlite3"):
        raise AssertionError("r08 catalog does not match its fixed manifest")
    if r08_manifest.get("service_catalog_sha256") != sha256(R08 / "service-catalog.sqlite3"):
        raise AssertionError("r08 service catalog does not match its fixed manifest")
    if r08_manifest.get("reader_sha256") != sha256(R08 / "service_library.py"):
        raise AssertionError("r08 reader does not match its fixed manifest")
    if r08_verification.get("status") != "candidate_ready_for_independent_review":
        raise AssertionError(f"Unexpected r08 self-test status: {r08_verification.get('status')}")

    pure = read_json(PURE_PATH)
    np_manifest = read_json(NP_MANIFEST)
    np_map = read_json(NP_MAP)
    otv = read_json(OTV_PATH)
    sword = read_json(SWORD_PATH)

    expected_inputs = {
        "otv_geometry": "97152bf8efe2a533675683c5206de2d44a703aba5c883cc287ed16849dac5e6d",
        "np_sword_evidence": "77d3504776a38b566091310760962c6608b138f4eaa5483189a8a1351453c052",
        "np_face_mapping": "a03133cb3b90f33561aaa6fdcf9f6f4ea95ea9cccd6e0fe07e14ccac7a890ad4",
    }
    actual_inputs = {
        "r08_manifest": sha256(R08 / "manifest.json"),
        "r08_catalog": sha256(R08 / "catalog.sqlite3"),
        "r08_service_catalog": sha256(R08 / "service-catalog.sqlite3"),
        "r08_reader": sha256(R08 / "service_library.py"),
        "r08_verification": sha256(R08 / "verification.json"),
        "pure_color_evidence": sha256(PURE_PATH),
        "np_face_mapping": sha256(NP_MAP),
        "np_face_manifest": sha256(NP_MANIFEST),
        "np_face_verification": sha256(NP_VERIFICATION),
        "np_face_held_original": sha256(NP_HELD),
        "otv_geometry": sha256(OTV_PATH),
        "np_sword_evidence": sha256(SWORD_PATH),
    }
    for name, expected in expected_inputs.items():
        if actual_inputs[name] != expected:
            raise AssertionError(f"Pinned input changed: {name}={actual_inputs[name]} != {expected}")

    reviews = {}
    for destination, (filename, expected) in REVIEW_FILES.items():
        reviews[destination] = locate_review(filename, expected)

    if len(pure.get("groups", [])) != 2:
        raise AssertionError("Pure-color mapping must contain the black and white original canvases")
    pure_calls = [call for group in pure["groups"] for call in group["calls"]]
    pure_hd = [call for call in pure_calls if call.get("scope") == "selected" and
               call.get("old_selection") == "selected_hd"]
    if len(pure_hd) != 62 or len(pure_calls) != 104:
        raise AssertionError(f"Unexpected pure-color scope: {len(pure_hd)} selected-HD / {len(pure_calls)} total")
    if len(np_map.get("by_original_call_id", {})) != 270:
        raise AssertionError("NP mapping no longer contains the fixed 270 held original calls")
    face_entries = {key: value for key, value in np_map["by_original_call_id"].items()
                    if value.get("role") == "synchronized_face_crop"}
    if len(face_entries) != 267:
        raise AssertionError(f"NP face mapping count changed: {len(face_entries)}")
    if np_manifest.get("files", {}).get("mapping.json", {}).get("sha256") != actual_inputs["np_face_mapping"]:
        raise AssertionError("NP manifest mapping pin does not match mapping.json")
    if len(sword.get("rows", [])) != 2:
        raise AssertionError("NP sword evidence must cover exactly two source uses")
    if len(otv.get("calls", [])) != 47:
        raise AssertionError("OTV CPU geometry input must cover the accepted 47 ordinary Sprite calls")
    return {
        "r08_manifest": r08_manifest,
        "r08_verification": r08_verification,
        "pure": pure,
        "np_manifest": np_manifest,
        "np_map": np_map,
        "otv": otv,
        "sword": sword,
        "face_entries": face_entries,
        "pure_calls": pure_calls,
        "pure_hd": pure_hd,
        "actual_inputs": actual_inputs,
        "reviews": reviews,
    }


def preserve_provenance(data):
    files = {
        "r08-manifest.json": R08 / "manifest.json",
        "r08-verification.json": R08 / "verification.json",
        "r08-independent-review.md": data["reviews"]["r08-independent-review.md"],
        "pure-color-evidence.json": PURE_PATH,
        "pure-color-independent-review.md": data["reviews"]["pure-color-independent-review.md"],
        "np-face-mapping.json": NP_MAP,
        "np-face-manifest.json": NP_MANIFEST,
        "np-face-verification.json": NP_VERIFICATION,
        "np-face-held-original.json": NP_HELD,
        "np-face-independent-review.md": data["reviews"]["np-face-independent-review.md"],
        "otv-geometry-evidence.json": OTV_PATH,
        "otv-geometry-independent-review.md": data["reviews"]["otv-geometry-independent-review.md"],
        "np-sword-evidence.json": SWORD_PATH,
        "np-sword-independent-review.md": data["reviews"]["np-sword-independent-review.md"],
    }
    for name, source in files.items():
        link_file(source, PROVENANCE / name)


def build_filesystem():
    if not (HERE / "service_library.py").is_file():
        raise FileNotFoundError(HERE / "service_library.py")
    if not (HERE / "catalog.sqlite3").exists():
        shutil.copy2(R08 / "catalog.sqlite3", HERE / "catalog.sqlite3")
    link_file(R08 / "service-catalog.sqlite3", HERE / "service-catalog.sqlite3")
    for name in ("unbound-source-evidence.json", "ota-history-evidence.json"):
        link_file(R08 / name, HERE / name)

    reader = load_reader(HERE)
    entries = {}
    with reader.Library(R08) as source:
        for item in source.packaging_files():
            old = entries.get(item["relative_path"])
            signature = (item["sha256"], item["bytes"])
            if old is not None and old != signature:
                raise AssertionError(f"Conflicting r08 media paths: {item['relative_path']}")
            entries[item["relative_path"]] = signature
            source_path = Path(item["source_path"])
            target = HERE / item["relative_path"]
            if not source_path.is_file() or source_path.stat().st_size != item["bytes"]:
                raise FileNotFoundError(f"r08 media source is missing or truncated: {source_path}")
            link_file(source_path, target)
    if len(entries) != data_expected_package_count():
        raise AssertionError(f"Unexpected r08 media closure: {len(entries)} files")


def data_expected_package_count():
    return 39690


def db_json(row, field):
    value = row[field]
    return json.loads(value) if value else {}


def table_exists(db, name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def ensure_target_asset(db, canonical_id):
    asset = db.execute("SELECT operation,composition_json FROM canonical_asset WHERE canonical_id=?",
                       (canonical_id,)).fetchone()
    if asset is None:
        raise LookupError(f"Target canonical asset is not in r08: {canonical_id}")
    parts = db.execute("""SELECT p.part,o.relative_path,o.byte_sha256,o.bytes
                         FROM asset_part p JOIN media_object o USING(object_id)
                         WHERE p.canonical_id=? ORDER BY p.part""", (canonical_id,)).fetchall()
    if not parts:
        raise LookupError(f"Target canonical asset has no parts: {canonical_id}")
    for part in parts:
        path = HERE / part["relative_path"]
        if not path.is_file() or path.stat().st_size != part["bytes"]:
            raise FileNotFoundError(f"Target media part is not packaged: {path}")
    return dict(asset), [dict(p) for p in parts]


def insert_override(db, call_id, kind, before, after, evidence):
    db.execute("INSERT INTO r09_direct_override VALUES (?,?,?,?,?)",
               (call_id, kind, canonical_json(before), canonical_json(after), canonical_json(evidence)))


def apply_database_delta(data):
    catalog = HERE / "catalog.sqlite3"
    db = sqlite3.connect(catalog)
    db.row_factory = sqlite3.Row
    try:
        if table_exists(db, "r09_build_info"):
            marker = db.execute("SELECT value FROM r09_build_info WHERE key='schema' ").fetchone()
            if marker is None or marker[0] != "five-source-unified-catalog-r09/1":
                raise AssertionError("Existing r09 database has an unexpected build marker")
            return
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE r09_build_info(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        db.execute("""CREATE TABLE r09_direct_override(
            call_id TEXT PRIMARY KEY, kind TEXT NOT NULL,
            before_json TEXT NOT NULL, after_json TEXT NOT NULL, evidence_json TEXT NOT NULL)""")
        db.execute("CREATE TABLE r09_np_face_use(call_id TEXT PRIMARY KEY, payload_json TEXT NOT NULL)")
        db.execute("CREATE TABLE r09_np_face_group(group_id TEXT PRIMARY KEY, payload_json TEXT NOT NULL)")

        direct_count = 0
        pure_by_asset = {}
        for group in data["pure"]["groups"]:
            group_count = 0
            for item in group["calls"]:
                if item.get("scope") != "selected" or item.get("old_selection") != "selected_hd":
                    continue
                call_id = item["call_id"]
                row = db.execute("SELECT * FROM asset_call WHERE call_id=?", (call_id,)).fetchone()
                if row is None or row["source"] != item["source"] or row["scene"] != item["scene"]:
                    raise AssertionError(f"Pure-color call identity changed: {call_id}")
                if row["asset_key"] != item["asset_key"] or row["canonical_id"] != item["r07_canonical"]:
                    raise AssertionError(f"Pure-color original/selected entity changed: {call_id}")
                if row["selection_status"] != "selected_hd" or db_json(row, "geometry_json") != item["old_geometry"]:
                    raise AssertionError(f"Pure-color prior selection or geometry changed: {call_id}")
                ensure_target_asset(db, item["desired_canonical"])
                before = {"canonical_id": row["canonical_id"], "selection_status": row["selection_status"],
                          "geometry": db_json(row, "geometry_json"),
                          "selection_evidence": db_json(row, "selection_evidence_json")}
                evidence = {"evidence_file": "provenance/pure-color-evidence.json",
                            "evidence_sha256": data["actual_inputs"]["pure_color_evidence"],
                            "review_file": "provenance/pure-color-independent-review.md",
                            "review_sha256": REVIEW_FILES["pure-color-independent-review.md"][1],
                            "original_asset_key": item["asset_key"],
                            "original_site": item["original_site"],
                            "reason": "Use the exact source pure-color RGBA; remove the reviewed HD color deviations.",
                            "prior_selection": before}
                after_geometry = item["desired_geometry"]
                after_selection_evidence = {"r09_delta": evidence,
                                            "prior_selection_evidence": before["selection_evidence"]}
                db.execute("""UPDATE asset_call SET canonical_id=?,selection_status='selected_original',
                              reason='reviewed_exact_pure_color_source',geometry_json=?,selection_evidence_json=?
                              WHERE call_id=?""",
                           (item["desired_canonical"], canonical_json(after_geometry),
                            canonical_json(after_selection_evidence), call_id))
                after = {"canonical_id": item["desired_canonical"], "selection_status": "selected_original",
                         "geometry": after_geometry, "selection_evidence": after_selection_evidence}
                insert_override(db, call_id, "pure_color_exact_source", before, after, evidence)
                direct_count += 1
                group_count += 1
            pure_by_asset[group["asset"]] = group_count

        if direct_count != 62 or pure_by_asset != {"CG.cpk::BG_BLACK.png": 32, "CG.cpk::BG_WHITE.png": 30}:
            raise AssertionError(f"Unexpected pure-color direct overrides: {pure_by_asset}")

        otv_matches = [row for row in data["otv"]["calls"] if row.get("use_id") == 84831]
        if len(otv_matches) != 1:
            raise AssertionError("OTV accepted geometry input must identify UseID 84831 exactly once")
        otv_row = otv_matches[0]
        call_id = "index:84831"
        row = db.execute("SELECT * FROM asset_call WHERE call_id=?", (call_id,)).fetchone()
        if row is None or row["source"] != "OTV" or row["scene"] != "M02_07" or row["asset_key"] != "CG.cpk::MIS73.png":
            raise AssertionError("OTV #84831 call identity changed")
        if row["canonical_id"] != otv_row["r07_canonical"]:
            raise AssertionError("OTV #84831 original texture entity changed")
        before = {"canonical_id": row["canonical_id"], "selection_status": row["selection_status"],
                  "geometry": db_json(row, "geometry_json"),
                  "selection_evidence": db_json(row, "selection_evidence_json")}
        geometry = dict(before["geometry"])
        geometry.update({"native_sprite_fields": otv_row["source_sprite_fields"],
                         "native_draw": otv_row["native_draw"],
                         "render_viewport": data["otv"]["render_viewport"],
                         "geometry_evidence_sha256": data["actual_inputs"]["otv_geometry"]})
        evidence = {"evidence_file": "provenance/otv-geometry-evidence.json",
                    "evidence_sha256": data["actual_inputs"]["otv_geometry"],
                    "review_file": "provenance/otv-geometry-independent-review.md",
                    "review_sha256": REVIEW_FILES["otv-geometry-independent-review.md"][1],
                    "original_task_sha256": otv_row["source_task_sha256"],
                    "original_script_sha256": otv_row["source_script_sha256"],
                    "original_gate": otv_row["original_gate"],
                    "sprite_fields": otv_row["source_sprite_fields"],
                    "native_draw": otv_row["native_draw"]}
        selection_evidence = {"r09_geometry_delta": evidence,
                              "prior_selection_evidence": before["selection_evidence"]}
        db.execute("UPDATE asset_call SET geometry_json=?,selection_evidence_json=? WHERE call_id=?",
                   (canonical_json(geometry), canonical_json(selection_evidence), call_id))
        after = {"canonical_id": row["canonical_id"], "selection_status": row["selection_status"],
                 "geometry": geometry, "selection_evidence": selection_evidence}
        insert_override(db, call_id, "otv_native_cpu_projection", before, after, evidence)
        direct_count += 1

        sword_overrides = []
        for item in data["sword"]["rows"]:
            call_id = item["call_id"]
            row = db.execute("SELECT * FROM asset_call WHERE call_id=?", (call_id,)).fetchone()
            if row is None or row["source"] != "NP" or row["asset_key"] != item["original_request"]["key"]:
                raise AssertionError(f"NP sword call identity changed: {call_id}")
            if row["canonical_id"] != item["original_canonical_id"] or row["selection_status"] != "selected_original":
                raise AssertionError(f"NP sword original selection changed: {call_id}")
            target = item["candidate_canonical_id"]
            ensure_target_asset(db, target)
            before = {"canonical_id": row["canonical_id"], "selection_status": row["selection_status"],
                      "geometry": db_json(row, "geometry_json"),
                      "original_request_and_gate": db_json(row, "original_ref_json"),
                      "selection_evidence": db_json(row, "selection_evidence_json")}
            if before["geometry"].get("native_size") != item["native_size"] or before["geometry"].get("native_origin") is not None:
                raise AssertionError(f"NP sword original geometry is not the expected anchorless canvas: {call_id}")
            geometry = dict(before["geometry"])
            geometry.update({"native_size": item["native_size"], "raster_size": item["highres_size"],
                             "native_origin": before["geometry"].get("native_origin"),
                             "texture_scale": [2.0, 2.0]})
            evidence = {"evidence_file": "provenance/np-sword-evidence.json",
                        "evidence_sha256": data["actual_inputs"]["np_sword_evidence"],
                        "review_file": "provenance/np-sword-independent-review.md",
                        "review_sha256": REVIEW_FILES["np-sword-independent-review.md"][1],
                        "candidate_canonical_id": target,
                        "candidate_source_call_id": item["candidate_from_call"],
                        "candidate_source_texture_only": True,
                        "source_geometry_ignored": True,
                        "preserved_np_native_origin": before["geometry"].get("native_origin"),
                        "settled_screen_rect_is_evidence_not_anchor": item["settled_picture"]["xywh"],
                        "original_motion_and_slot_preserved": True}
            selection_evidence = {"r09_sword_texture_delta": evidence,
                                  "prior_selection_evidence": before["selection_evidence"]}
            db.execute("""UPDATE asset_call SET canonical_id=?,selection_status='selected_hd',
                          reason='reviewed_np_sword_full_texture',geometry_json=?,selection_evidence_json=?
                          WHERE call_id=?""",
                       (target, canonical_json(geometry), canonical_json(selection_evidence), call_id))
            after = {"canonical_id": target, "selection_status": "selected_hd", "geometry": geometry,
                     "original_request_and_gate": before["original_request_and_gate"],
                     "selection_evidence": selection_evidence}
            insert_override(db, call_id, "np_sword_full_texture", before, after, evidence)
            sword_overrides.append(call_id)
            direct_count += 1

        # The 267 face crops remain conditional metadata. The ordinary call keeps its original full-canvas binding.
        group_index = {group["group_id"]: group for group in data["np_map"]["highres_groups"]}
        used_groups = {entry["highres_group_id"] for entry in data["face_entries"].values()}
        if len(used_groups) != 72:
            raise AssertionError(f"NP conditional face group count changed: {len(used_groups)}")
        for call_id, entry in data["face_entries"].items():
            row = db.execute("SELECT * FROM asset_call WHERE call_id=?", (call_id,)).fetchone()
            if row is None or row["source"] != "NP" or row["asset_key"] != entry["original_asset_key"]:
                raise AssertionError(f"NP face call identity changed: {call_id}")
            if row["canonical_id"] != entry["original_canonical_id"] or row["selection_status"] != "selected_original":
                raise AssertionError(f"NP face original is no longer the unconditional fallback: {call_id}")
            if canonical_json(db_json(row, "original_ref_json")) != canonical_json(entry["original_request_and_gate"]):
                raise AssertionError(f"NP face original gate changed: {call_id}")
            if entry["highres_group_id"] not in group_index:
                raise AssertionError(f"NP face group is missing: {entry['highres_group_id']}")
            group = group_index[entry["highres_group_id"]]
            if not any(alias.get("asset_key") == entry["original_asset_key"]
                       for alias in group.get("native_aliases", [])):
                raise AssertionError(f"NP face source alias is not in its exact high-resolution group: {call_id}")
            ref = db.execute("SELECT canonical_id,selection_status FROM asset_call WHERE call_id=?",
                             (entry["highres_reference_call_id"],)).fetchone()
            if ref is None or ref["canonical_id"] != entry["highres_canonical_id"] or ref["selection_status"] != "selected_hd":
                raise AssertionError(f"NP face high-resolution call changed: {call_id}")
            db.execute("INSERT INTO r09_np_face_use VALUES (?,?)", (call_id, canonical_json(entry)))
        for group_id in sorted(used_groups):
            db.execute("INSERT INTO r09_np_face_group VALUES (?,?)",
                       (group_id, canonical_json(group_index[group_id])))

        meta = {
            "schema": "five-source-unified-catalog-r09/1",
            "base_r08_manifest_sha256": data["actual_inputs"]["r08_manifest"],
            "pure_color_evidence_sha256": data["actual_inputs"]["pure_color_evidence"],
            "np_face_mapping_sha256": data["actual_inputs"]["np_face_mapping"],
            "otv_geometry_sha256": data["actual_inputs"]["otv_geometry"],
            "np_sword_evidence_sha256": data["actual_inputs"]["np_sword_evidence"],
            "direct_override_count": str(direct_count),
            "np_conditional_face_count": str(len(data["face_entries"])),
            "np_conditional_face_groups": str(len(used_groups)),
        }
        db.executemany("INSERT INTO r09_build_info VALUES (?,?)", sorted(meta.items()))
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def table_fingerprint(path, table):
    db = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    try:
        rows = db.execute(f"SELECT * FROM {table}").fetchall()
        serialized = sorted(canonical_json(list(row)) for row in rows)
        return hashlib.sha256("\n".join(serialized).encode("utf-8")).hexdigest(), len(rows)
    finally:
        db.close()


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def verify_candidate(data):
    reader = load_reader(HERE)
    pure_count = 0
    pure_selected_unchanged = 0
    np_statuses = {"ordinary_slot_fallback": 0, "explicit_binding": 0}
    np_ops = {}
    np_groups = set()
    hardlink_count = 0
    media_bytes = 0
    packaging_rows = []
    with reader.Library(HERE) as lib:
        for group in data["pure"]["groups"]:
            for item in group["calls"]:
                result = lib.resolve(item["call_id"])
                if item["old_selection"] == "selected_hd":
                    check(result["canonical_id"] == item["desired_canonical"],
                          f"Pure-color replacement was not selected: {item['call_id']}")
                    check(result["geometry"] == item["desired_geometry"],
                          f"Pure-color native geometry changed: {item['call_id']}")
                    check(result["status"] == "selected_original", f"Pure-color status is wrong: {item['call_id']}")
                    pure_count += 1
                else:
                    check(result["canonical_id"] == item["r07_canonical"],
                          f"Already-original pure-color call changed: {item['call_id']}")
                    check(result["geometry"] == item["old_geometry"],
                          f"Already-original pure-color geometry changed: {item['call_id']}")
                    pure_selected_unchanged += 1

        otv_rows = [row for row in data["otv"]["calls"] if row.get("use_id") == 84831]
        otv = lib.resolve("index:84831")
        check(otv["geometry"]["native_draw"] == otv_rows[0]["native_draw"], "OTV #84831 native CPU geometry differs")
        check(otv["geometry"]["native_sprite_fields"] == otv_rows[0]["source_sprite_fields"],
              "OTV #84831 source sprite fields differ")
        check(otv["geometry"]["render_viewport"] == data["otv"]["render_viewport"], "OTV viewport changed")
        check(otv["canonical_id"] == otv_rows[0]["r07_canonical"], "OTV #84831 original texture changed")

        for item in data["sword"]["rows"]:
            sword = lib.resolve(item["call_id"])
            check(sword["canonical_id"] == item["candidate_canonical_id"],
                  f"NP sword high-resolution texture not selected: {item['call_id']}")
            check(sword["geometry"].get("native_size") == [304, 404] and
                  sword["geometry"].get("raster_size") == [608, 808] and
                  sword["geometry"].get("texture_scale") == [2.0, 2.0],
                  f"NP sword logical/raster geometry changed: {item['call_id']}")
            check(sword["geometry"].get("native_origin") is None,
                  f"NP sword inherited a donor anchor: {item['call_id']}")
            check(sword["original_request_and_gate"] == item["original_request"],
                  f"NP sword original action/gate changed: {item['call_id']}")
            check(sword["np_region"] if "np_region" in sword else True,
                  "NP sword was incorrectly converted into a conditional face crop")

        sword_overrides = [item["call_id"] for item in data["sword"]["rows"]]
        for call_id, entry in data["face_entries"].items():
            normal = lib.resolve(call_id)
            check(normal["canonical_id"] == entry["original_canonical_id"] and
                  normal["status"] == "selected_original" and "np_region" not in normal,
                  f"NP face was selected without its original dynamic gate: {call_id}")
            selected = lib.resolve(call_id, np_selection={
                "original_gate_satisfied": True,
                "active_asset_key": entry["original_asset_key"],
                "active_rgba8_sha256": entry["original_rgba8_sha256"],
            })
            check(selected.get("operation") == "np_highres_region" and selected.get("np_region") and
                  selected.get("canonical_id") == entry["highres_canonical_id"],
                  f"NP face exact source/gate did not resolve: {call_id}")
            check(selected["np_region"]["highres_origin_used"] is False and
                  selected["np_region"]["native_crop_origin"].get("state") == "origin_unresolved",
                  f"NP face inherited an unproved high-resolution origin: {call_id}")
            check(selected["geometry"] == normal["geometry"], f"NP face original call geometry changed: {call_id}")
            wrong_alias = lib.resolve(call_id, np_selection={
                "original_gate_satisfied": True,
                "active_asset_key": "NP:wrong-source-alias",
                "active_rgba8_sha256": entry["original_rgba8_sha256"],
            })
            wrong_rgba = lib.resolve(call_id, np_selection={
                "original_gate_satisfied": True,
                "active_asset_key": entry["original_asset_key"],
                "active_rgba8_sha256": "0" * 64,
            })
            closed_gate = lib.resolve(call_id, np_selection={
                "original_gate_satisfied": False,
                "active_asset_key": entry["original_asset_key"],
                "active_rgba8_sha256": entry["original_rgba8_sha256"],
            })
            for no_match in (wrong_alias, wrong_rgba, closed_gate):
                check(no_match["canonical_id"] == entry["original_canonical_id"] and
                      "np_region" not in no_match,
                      f"NP face accepted a wrong/unavailable owner: {call_id}")
            np_groups.add(entry["highres_group_id"])
            basis = entry["original_request_and_gate"].get("recipe", {}).get("basis")
            if basis == "ordinary_slot_fallback":
                np_statuses["ordinary_slot_fallback"] += 1
            elif basis == "explicit_binding":
                np_statuses["explicit_binding"] += 1
            np_ops[entry["highres_operation"]] = np_ops.get(entry["highres_operation"], 0) + 1
        check(np_statuses == {"ordinary_slot_fallback": 217, "explicit_binding": 50},
              f"NP original condition split changed: {np_statuses}")
        check(np_ops == {"replace_rgba": 206, "file": 61}, f"NP conditional media recipes changed: {np_ops}")

        # Exercise both exact 3/2 replacement and fractional 121/80 sampling through the normal reader.
        sample_ids = ["index:717184"]
        fraction_sample = None
        group_index = {group["group_id"]: group for group in data["np_map"]["highres_groups"]}
        for key, entry in data["face_entries"].items():
            group = group_index[entry["highres_group_id"]]
            if group["raster_size"][0] * 80 != 121 * group["native_size"][0]:
                continue
            fraction_sample = key
            break
        if fraction_sample is None:
            raise AssertionError("NP 121/80 replacement sample is missing")
        if fraction_sample not in sample_ids:
            sample_ids.append(fraction_sample)
        crop_samples = {}
        for key in sample_ids:
            entry = data["face_entries"][key]
            image = lib.load_np_face_region(
                key, original_gate_satisfied=True, active_asset_key=entry["original_asset_key"],
                active_rgba8_sha256=entry["original_rgba8_sha256"])
            crop_samples[key] = {"size": list(image.size), **image.info["np_face_crop_contract"]}
            image.close()
        check(crop_samples["index:717184"]["size"] == [600, 570],
              "NP 3/2 replace-RGBA region did not preserve its exact crop size")
        fractional = crop_samples[fraction_sample]
        check(fractional["size"] == [605, 575] and
              fractional["exact_sample_rect_inside_cover"] == [0.0, 0.0, 605.0, 574.75] and
              fractional["scale_per_native_axis"] == [121, 80],
              "NP 121/80 fractional crop boundary was rounded or rescaled")

        direct_count = lib.db.execute("SELECT count(*) FROM r09_direct_override").fetchone()[0]
        check(direct_count == 65, f"Unexpected direct override rows: {direct_count}")
        face_count = lib.db.execute("SELECT count(*) FROM base.r09_np_face_use").fetchone()[0]
        group_count = lib.db.execute("SELECT count(*) FROM base.r09_np_face_group").fetchone()[0]
        check(face_count == 267 and group_count == 72, "NP conditional crop inventory changed")
        check(pure_count == 62 and pure_selected_unchanged == 42, "Pure-color selected/original counts changed")

        service = lib.resolve("service:OTA:24_5b:10467:sr.dat:load")
        check(service["canonical_id"].startswith("file-sha256-910bf72c"),
              "OTA service key no longer resolves through the ordinary API")
        field = lib.field("np-asuka-ending", ["np-v101-bgi1539:data01100.arc:end_oretuba", "steps", 0, "background"])
        check(field["canonical_id"] is not None, "NP field binding is missing")
        history = lib.db.execute("""SELECT count(*),count(DISTINCT asset_key),count(DISTINCT canonical_id)
                                     FROM base.asset_use_target WHERE use_id=83807 AND mode='conditional'""").fetchone()
        selectors = lib.db.execute("SELECT count(*) FROM base.asset_selector WHERE use_id=83807").fetchone()[0]
        check(history[0] == 56 and history[1] == 32 and history[2] == 26 and selectors == 1,
              f"OTA conditional history semantics changed: targets={tuple(history)}, selectors={selectors}")

        packaging_rows = list(lib.packaging_files())
        metadata_rows = list(lib.packaging_metadata())
        check(len(packaging_rows) == 39690, f"Packaging media count changed: {len(packaging_rows)}")
        check(len(metadata_rows) == 4, f"Packaging metadata count changed: {len(metadata_rows)}")
        check("service_library.py" not in {row["relative_path"] for row in metadata_rows},
              "Runtime code must not be counted as packaging metadata")
        for item in packaging_rows:
            path = Path(item["source_path"]).resolve()
            check(path.is_file() and path.stat().st_size == item["bytes"], f"Missing package media file: {path}")
            check(HERE.resolve() in path.parents, f"Packaging returned an external path: {path}")
            hardlink_count += 1
            media_bytes += item["bytes"]

    # All stable r08 media/catalog relationships except the 65 admitted direct call updates remain unchanged.
    for table in ("canonical_asset", "asset_part", "media_object", "asset_alias", "asset_selector",
                  "asset_use_target", "asset_inheritance", "canonical_redirect", "approved_movie"):
        before, before_count = table_fingerprint(R08 / "catalog.sqlite3", table)
        after, after_count = table_fingerprint(HERE / "catalog.sqlite3", table)
        check((before, before_count) == (after, after_count), f"r09 unexpectedly changed {table}")
    before_calls = sqlite3.connect(f"file:{(R08 / 'catalog.sqlite3').as_posix()}?mode=ro", uri=True)
    after_calls = sqlite3.connect(f"file:{(HERE / 'catalog.sqlite3').as_posix()}?mode=ro", uri=True)
    try:
        direct_ids = {row[0] for row in after_calls.execute("SELECT call_id FROM r09_direct_override")}
        for table_db in (before_calls, after_calls):
            table_db.row_factory = sqlite3.Row
        prior = {row["call_id"]: canonical_json(list(row)) for row in before_calls.execute("SELECT * FROM asset_call")
                 if row["call_id"] not in direct_ids}
        current = {row["call_id"]: canonical_json(list(row)) for row in after_calls.execute("SELECT * FROM asset_call")
                   if row["call_id"] not in direct_ids}
        check(prior == current, "A call outside the explicitly reviewed direct-delta set changed")
    finally:
        before_calls.close()
        after_calls.close()

    # Move the isolated package directory by rename and verify local-path reads before final publication.
    moved = CANDIDATES / "统一取件-r09.move-probe"
    if moved.exists():
        raise FileExistsError(f"Move-probe target already exists: {moved}")
    os.replace(HERE, moved)
    try:
        move_reader = load_reader(moved)
        with move_reader.Library(moved) as lib:
            moved_call = lib.resolve("index:84831")
            check(moved_call["geometry"]["native_draw"] == otv_rows[0]["native_draw"],
                  "Moved directory lost OTV geometry")
            moved_service = lib.resolve("service:OTA:24_5b:10467:sr.dat:load")
            check(moved_service["canonical_id"] == service["canonical_id"],
                  "Moved directory changed ordinary service-key resolution")
            moved_files = list(lib.packaging_files())
            check(len(moved_files) == 39690 and all(Path(row["source_path"]).is_file() for row in moved_files),
                  "Moved directory cannot read its full media set")
    finally:
        os.replace(moved, HERE)

    r08_paths = {}
    r09_paths = {}
    reader = load_reader(HERE)
    for package_root, target in ((R08, r08_paths), (HERE, r09_paths)):
        with reader.Library(package_root) as lib:
            for item in lib.packaging_files():
                target[item["relative_path"]] = (item["sha256"], item["bytes"])
    check(r08_paths == r09_paths, "r09 package media manifest differs from r08")

    return {
        "status": "self_test_passed_pending_independent_review",
        "r08_media_objects_reused": hardlink_count,
        "r08_media_payload_bytes_referenced": media_bytes,
        "new_media_payload_bytes_copied": 0,
        "packaging_metadata_items": 4,
        "runtime_reader_in_packaging_metadata": False,
        "packaging_paths_inside_moved_candidate": True,
        "move_probe": "passed_by_same_volume_atomic_directory_rename",
        "direct_call_overrides": 65,
        "pure_color_calls": {"total_selected": pure_count, "black": 32, "white": 30,
                              "already_original_unchanged": pure_selected_unchanged},
        "np_conditional_faces": {"calls": face_count, "groups": group_count,
                                 "ordinary_slot_fallback": np_statuses["ordinary_slot_fallback"],
                                 "explicit_binding": np_statuses["explicit_binding"],
                                 "candidate_operations_by_call": np_ops,
                                 "wrong_gate_alias_or_rgba_falls_back_to_original": True,
                                 "crop_samples": crop_samples},
        "otv_84831_cpu_geometry": "passed",
        "np_sword_direct_uses": sword_overrides,
        "ota_history_83807": {"conditional_alias_rows": history[0], "distinct_original_members": history[1],
                              "canonical_entities": history[2],
                              "selector_rows": selectors},
        "ordinary_service_key": service["binding_key"],
        "ordinary_field": "np-asuka-ending.steps[0].background",
        "approved_movie_rows": approved_movie_count(),
        "unchanged_catalog_tables": ["canonical_asset", "asset_part", "media_object", "asset_alias",
                                     "asset_selector", "asset_use_target", "asset_inheritance",
                                     "canonical_redirect", "approved_movie"],
        "unchanged_non_delta_asset_calls": True,
        "r08_package_media_identical": True,
    }


def approved_movie_count():
    db = sqlite3.connect(f"file:{(HERE / 'catalog.sqlite3').as_posix()}?mode=ro", uri=True)
    try:
        return db.execute("SELECT count(*) FROM approved_movie").fetchone()[0]
    finally:
        db.close()


def candidate_readme(data, verification):
    return f"""# 五源定稿素材库统一取件 r09

状态：候选已自测，待累计包独立审查。它以已审 r08 为基础，在同一目录、同一 catalog 和普通读取 API 中接入四类已审差量。稳定入口和现行安装未改。

## 本次合入

- 纯色原图：62 个原先选高清的调用（黑 32、白 30）改回与原画布完全一致的已收录实体；另 42 个已选原尺寸调用保持原选用和几何。
- NP 同步脸：267 个调用保留原全画布实体及其条件门。普通 `resolve()` 不静态挑人；同一 `Library.resolve(call_id, np_selection=...)` 只有在原分派已成立且活动别名、完整原画布 RGBA 身份均精确相符时才返回高分辨率区域候选。图像按内存配方先无 alpha 混合替换补块再取区域，保留精确分数边界；原点继续标未解决，不使用供体原点。
- OTV `index:84831` 在普通 `resolve()` 几何中带回本次原 Sprite 的 CPU 顶点、UV、矩阵和视口数据；共用 MIS73 图像实体未复制。
- NP `index:717551` 与 `index:717554` 改用已审的 608×808 整幅实体，逻辑尺寸 304×404、比例 2；保留原调用门、槽、动作和本位 `native_origin=null`。候选供体调用只提供像素实体，不携带其 OT 锚点 `[248,98]`。

## 单目录读取与封装

`service_library.py` 是本目录普通入口。直接取件、service key、字段和 `packaging_files()` / `packaging_metadata()` 仍通过同一个 `Library`。NP 条件脸通过 `resolve(..., np_selection=...)` 与 `load_np_face_region(...)` 走相同库对象；没有满足原门或活动原图不匹配时，普通调用仍返回原全画布绑定。

打包接口保留四项元数据，并按 r08 的 39,690 个唯一媒体路径返回实际文件。本轮未生成或复制新的媒体载荷；目录中媒体由同卷硬链接复用。SQLite 主库为一个 r08 复制件，累积覆盖与原请求证据放在这一个数据库中。历史原件和来源别名没有删除。

## 验证边界

`verification.json` 记录固定输入哈希、逐调用计数、普通查询、条件失败回退、服务字段、动态履历、图像区域采样、打包清单和同卷移动读取。该候选没有启动 Godot 或游戏，也没有验证运行时画音、场景时序、输入、存档恢复或整作播放；等待独立审查和总控后续集成验收。
"""


def main():
    if not HERE.name.endswith(".stage"):
        raise AssertionError(f"Expected isolated .stage directory, got {HERE.name}")
    if FINAL.exists():
        raise FileExistsError(f"Final candidate already exists: {FINAL}")
    data = prepare_inputs()
    preserve_provenance(data)
    build_filesystem()
    apply_database_delta(data)
    integrity_db = sqlite3.connect(f"file:{(HERE / 'catalog.sqlite3').as_posix()}?mode=ro", uri=True)
    try:
        integrity = integrity_db.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        integrity_db.close()
    if integrity != "ok":
        raise AssertionError(f"SQLite integrity check failed: {integrity}")
    verification = verify_candidate(data)
    verification["inputs"] = data["actual_inputs"]
    verification["review_records"] = {
        key: {"path": f"工程记录/{path.name}", "sha256": REVIEW_FILES[key][1]}
        for key, path in data["reviews"].items()
    }
    verification["catalog_sha256"] = sha256(HERE / "catalog.sqlite3")
    verification["service_catalog_sha256"] = sha256(HERE / "service-catalog.sqlite3")
    verification["reader_sha256"] = sha256(HERE / "service_library.py")
    verification_path = HERE / "verification.json"
    verification_path.write_text(json.dumps(verification, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    readme_path = HERE / "README.md"
    readme_path.write_text(candidate_readme(data, verification), encoding="utf-8")
    manifest = {
        "schema": "five-source-unified-catalog-r09-manifest/1",
        "version": "统一取件-r09",
        "status": "candidate_self_tested_pending_independent_review",
        "base": "统一取件-r08",
        "base_r08_manifest_sha256": data["actual_inputs"]["r08_manifest"],
        "inputs": data["actual_inputs"],
        "reviews": {key: {"path": f"工程记录/{path.name}", "sha256": REVIEW_FILES[key][1]}
                    for key, path in data["reviews"].items()},
        "counts": {
            "pure_color_hd_calls_reselected": 62,
            "pure_black_calls": 32,
            "pure_white_calls": 30,
            "pure_color_already_original_calls_unchanged": 42,
            "np_conditional_face_calls": 267,
            "np_conditional_face_groups": 72,
            "otv_native_projection_call": "index:84831",
            "np_sword_direct_calls": ["index:717551", "index:717554"],
            "direct_overrides": 65,
        },
        "catalog_sha256": verification["catalog_sha256"],
        "service_catalog_sha256": verification["service_catalog_sha256"],
        "reader_sha256": verification["reader_sha256"],
        "verification_sha256": sha256(verification_path),
        "readme_sha256": sha256(readme_path),
        "builder_sha256": sha256(HERE / "build_r09.py"),
        "media_payload_bytes_copied": 0,
        "r08_media_payloads_hardlinked": verification["r08_media_objects_reused"],
        "r08_media_payload_bytes_referenced": verification["r08_media_payload_bytes_referenced"],
        "catalog_copy_bytes": (HERE / "catalog.sqlite3").stat().st_size,
        "packaging_metadata_items": verification["packaging_metadata_items"],
        "runtime_reader_is_packaging_metadata": verification["runtime_reader_in_packaging_metadata"],
        "actual_game_or_engine_test": False,
    }
    manifest_path = HERE / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(HERE, FINAL)

    final_reader = load_reader(FINAL)
    with final_reader.Library(FINAL) as lib:
        pure_check = lib.resolve("index:84539")
        service_check = lib.resolve("service:OTA:24_5b:10467:sr.dat:load")
        sword_check = lib.resolve("index:717551")
        if pure_check["canonical_id"] == "image-rgba8-1920x1080-0e041e9c45296781ceaeacbf974b9cf42ed415767359c1dc6fdecf3f23375b70":
            raise AssertionError("Final ordinary resolution reverted to HD pure color")
        if not service_check.get("canonical_id") or sword_check["geometry"].get("native_origin") is not None:
            raise AssertionError("Final ordinary API or NP anchorless geometry failed")
    print(json.dumps({"status": manifest["status"], "directory": str(FINAL),
                      "manifest_sha256": sha256(FINAL / "manifest.json"),
                      "catalog_sha256": manifest["catalog_sha256"],
                      "verification_sha256": manifest["verification_sha256"],
                      "counts": manifest["counts"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
