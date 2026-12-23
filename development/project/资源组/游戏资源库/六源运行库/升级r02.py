"""Upgrade the immutable r01 catalog to the fixed, validated Windows common-r05 closure."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import 编制原位索引 as previous
from 入库实物 import LIB, ROOT, INPUT, PACKAGE as OLD_PACKAGE, digest, identity, load, walk, AV_FORMAT
from 图像闭包 import (
    INDEX_SHA, PLAN_SHA, R10_INDEX, R10_PLAN, R01_CATALOG, RELEASES, release_input, verify_hash,
)

PACKAGE = OLD_PACKAGE.with_name("windows-common-r05")
WINDOWS = "windows-common-r05"
PCK = "cf6cf482704f1dfa4c3516ac0eef331a747da83fb6b22f4f86059ddf5034ece8"
RELEASE = LIB / "r02"
EVIDENCE = OLD_PACKAGE.parent / "evidence"
AUDIT = INPUT / "验收"
EXACT_COUNT = {
    "image": 4456, "audio": 36507, "video": 12,
    "runtime_auxiliary": 2, "packaged_text_sidecar": 12,
}
R05_OBJECT_AUDIT = "8f8879e0d78a6ff87cafd5d1262b960f14294854e6e24aba7052caf213d1c91a"
R05_PAIRS = "92e5a76150d436fd39d8d9d8651dc9f3ca5b95607e90d1854eeda2805d63c1c3"
R05_ORIGINALS = "b0f45fafbeb635931a51e55a377e2149aecf0fcfd4cb6185f9e23252736dbb9a"
R10_REMAINING = "512b237357dc7c163c6162d08bf26f023fd98c2c007a23f0b040cecfb0098dc0"
TEXT_SCHEMA = """
ALTER TABLE package_file ADD COLUMN delivery_scope TEXT NOT NULL DEFAULT 'runtime_media';
CREATE TABLE image_upgrade_delta (
    source TEXT NOT NULL, scene TEXT NOT NULL, row_key TEXT NOT NULL,
    request_json TEXT NOT NULL, old_status TEXT NOT NULL, new_status TEXT NOT NULL,
    old_parts_json TEXT NOT NULL, new_parts_json TEXT NOT NULL,
    PRIMARY KEY (source, scene, row_key)
) WITHOUT ROWID;
"""


def db_read(path):
    return sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)


def root_rel(path):
    return path.relative_to(ROOT).as_posix()



def replace_note(db, label, document):
    row = db.execute("UPDATE index_note SET details_json=? WHERE key=?", (previous.encode(document), label))
    if row.rowcount != 1:
        raise ValueError(f"missing parent note: {label}")


def require_same_file(package_path, local_path, size):
    if not package_path.is_file() or package_path.is_symlink() or not local_path.is_file() or local_path.is_symlink():
        raise ValueError(f"missing file or unexpected path link: {package_path}")
    if package_path.stat().st_size != size or local_path.stat().st_size != size or identity(package_path) != identity(local_path):
        raise ValueError(f"packaged file does not use the frozen object pool: {package_path}")


def package_inventory(db, active_images):
    old_pkg = dict(db.execute("SELECT package_path, object_sha256 FROM package_file"))
    old_objects = {row[0]: row[1:] for row in db.execute(
        "SELECT sha256,path,kind,bytes,rgba_sha256,width,height FROM object")}
    old_images = {sha for sha, row in old_objects.items() if row[1] == "image"}
    incoming = set(active_images) - old_images
    retired = old_images - set(active_images)
    assert (len(incoming), len(retired)) == (26, 59)
    expected_media = {"formal_data/image-library/" + row["path"]: sha for sha, row in active_images.items()}
    discovered, counts, additions = {}, Counter(), []
    for file in walk(PACKAGE):
        ext = file.suffix.lower()
        rel = file.relative_to(PACKAGE).as_posix()
        if ext in AV_FORMAT:
            kind, bucket = AV_FORMAT[ext], AV_FORMAT[ext]
        elif ext in {".dat", ".txt"} and rel.startswith("formal_data/media/"):
            kind = "auxiliary_media_data"
            bucket = "runtime_auxiliary" if ext == ".dat" else "packaged_text_sidecar"
        elif ext == ".png" and rel in expected_media:
            kind, bucket = "image", "image"
        elif ext in {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gmp", ".elg", ".g00", ".tga", ".ctex"}:
            raise ValueError(f"image outside signed r10 closure: {rel}")
        else:
            continue
        sha = expected_media.get(rel) if kind == "image" else old_pkg.get(rel)
        if not sha:
            raise ValueError(f"new unsanctioned package path: {rel}")
        if kind == "image":
            row = active_images[sha]
            object_path, size = row["path"], row["bytes"]
        else:
            object_path, recorded_kind, size, *_ = old_objects[sha]
            assert recorded_kind == kind
        require_same_file(file, LIB / object_path, size)
        if sha in incoming:
            verify_hash(file, sha)
            additions.append((sha, object_path, kind, size, row.get("rgba8_sha256"), *row["raster_size"]))
        discovered[rel] = (sha, "packaged_text_sidecar" if bucket == "packaged_text_sidecar" else "runtime_media")
        counts[bucket] += 1
    if dict(counts) != EXACT_COUNT or len({sha for sha, _ in discovered.values()}) != sum(counts.values()):
        raise ValueError(f"wrong or duplicate official package closure: {counts}")
    path_drops = set(old_pkg) - set(discovered)
    path_additions = set(discovered) - set(old_pkg)
    assert len(path_drops) == 59 and len(path_additions) == 26
    assert all(path.startswith("formal_data/image-library/objects/") for path in path_drops | path_additions)
    db.executemany("INSERT INTO object VALUES (?,?,?,?,?,?,?)", additions)
    db.executemany("DELETE FROM package_file WHERE package_path=?", ((path,) for path in sorted(path_drops)))
    db.executemany(
        "INSERT INTO package_file(package_path,object_sha256,initial_hard_link,delivery_scope) VALUES (?,?,0,?)",
        ((path, *discovered[path]) for path in sorted(path_additions)),
    )
    db.executemany("UPDATE package_file SET delivery_scope=? WHERE package_path=?",
                   ((scope, path) for path, (_, scope) in discovered.items() if scope != "runtime_media"))
    return discovered, counts, incoming, retired, old_objects


def verify_unchanged_source_programs(db):
    """Carry only AV/Prelude records whose current package-side evidence has the same full hash."""
    leafs = db.execute("""
        SELECT DISTINCT e.label,e.workspace_path,e.sha256 FROM original_use u
        JOIN evidence_input e ON u.evidence_label=e.label WHERE u.domain!='image_r09'
        ORDER BY e.label""").fetchall()
    carried = []
    for label, leaf, sha in leafs:
        old = ROOT / leaf
        if not old.is_relative_to(OLD_PACKAGE):
            verify_hash(old, sha)
            continue
        new = PACKAGE / old.relative_to(OLD_PACKAGE)
        verify_hash(new, sha)
        db.execute("UPDATE evidence_input SET workspace_path=? WHERE label=?", (root_rel(new), label))
        carried.append(label)
    return carried


def source_site(req):
    site = req.get("site")
    # Keep the original site string; add a browseable numeric column for known OTA records.
    if req["source"] == "OTA" and isinstance(site, str) and site.startswith("sob:"):
        suffix = site.removeprefix("sob:")
        if suffix.isdecimal():
            return "SOB_CODE", int(suffix)
    if req["source"] == "OTA" and isinstance(site, str) and site.startswith("native:0x"):
        try:
            return "NATIVE_VA", int(site.removeprefix("native:"), 16)
        except ValueError:
            pass
    return previous.entry_pc(req["source"], site)


def parts_of(row):
    rendition = row.get("rendition") or {}
    return {part["role"]: part["sha256"] for part in rendition.get("parts", [])}


def store_image(index, n, coll, i, row, source_calls, inactive, evidence_label):
    req, proof = row["request"], row.get("evidence") or {}
    rendition = row.get("rendition")
    geometry = None
    source_id = proof.get("call_key")
    orig = source_calls.get(source_id)
    if orig and (req["source"], req["scene"], req.get("asset_key")) == orig[:3]:
        geometry = json.loads(orig[3]) if orig[3] else None
        proof = dict(proof, original_catalog_gate=json.loads(orig[4]) if orig[4] else None)
    new_status, formula = row["status"], None
    if inactive:
        assert inactive["request"] == req and inactive["runtime_lookup_admitted"] is False
        assert rendition is None and new_status == "held_no_current_consumer"
        proof = dict(proof, inactive_policy=inactive)
    elif rendition:
        formula = index.recipe(rendition["operation"], parts_of(row), rendition.get("composition"))
        if formula is None:
            raise ValueError(f"r10 choice not in frozen media closure: {req}")
        proof = dict(proof, binding_provider=rendition.get("binding_provider"),
                     selection_grade=row.get("selection_grade"), target_id=rendition.get("target_id"))
    key = f"{n}/{coll}/{i}"
    index.use("image_r10", key, req, "image", new_status, formula,
              evidence_label, native=proof.get("native_identity"), crop=row.get("source_crop"),
              geometry=geometry, gate=row.get("gate_policy"), proof=proof)
    coordinate, pc = source_site(req)
    if pc is not None:
        index.db.execute("UPDATE original_use SET coordinate=?,pc=? WHERE domain='image_r10' AND record_key=?",
                         (coordinate, pc, key))


def image_upgrade(index, archival, active_images):
    db = index.db
    old_root, _, _ = release_input("r09", INDEX_SHA, PLAN_SHA)
    new_root, _, runtime_leaves = release_input("r10", R10_INDEX, R10_PLAN)
    old_root, new_root = old_root / "runtime", new_root / "runtime"
    installed = PACKAGE / "formal_data/image-library"
    for path, sha in runtime_leaves.items():
        verify_hash(new_root / path, sha)
        require_same_file(installed / path, new_root / path, (new_root / path).stat().st_size)
    image_new, image_old = [load(p / "index.json") for p in (new_root, old_root)]
    side_old, side_new = (
        load(root / data["r09_non_dispatch_queries"]["file"])
        for root, data in ((old_root, image_old), (new_root, image_new))
    )
    assert side_new["active_dispatch"] is False
    old_items, new_items = side_old["items"], side_new["items"]
    assert all(new_items[k] == row for k, row in old_items.items())
    held = {key: v for key, v in new_items.items() if key not in old_items}
    assert len(held) == 32 and all(row["request"]["source"] == "OTA" for row in held.values())
    retire_history = {row["lower"]["sha256"] for row in archival["pairs"]}
    assert len(retire_history) == 33 and not retire_history & set(active_images)

    if db.execute("SELECT count(*) FROM original_use WHERE domain='image_r09_non_dispatch'").fetchone()[0]:
        raise ValueError("r01 archived references must be verified individually before transferring them")
    legacy_art = {row[0] for row in db.execute("SELECT item_key FROM backlog WHERE group_key='art_identity'")}
    changed_scenes, actual_held = [], set()
    counts = Counter()
    pins0, pins1 = image_old["scenes"], image_new["scenes"]
    assert len(pins0) == len(pins1) == 766
    db.executemany("INSERT INTO evidence_input VALUES (?,?,?)", (
        (f"r10_image_scene:{n}", root_rel(new_root / item["file"]), item["sha256"])
        for n, item in enumerate(pins1)))
    db.execute("""
        UPDATE original_use SET domain='image_r10', evidence_label=replace(evidence_label,'r09_image_scene:','r10_image_scene:')
        WHERE domain='image_r09'
    """)
    for n, (old, new) in enumerate(zip(pins0, pins1, strict=True)):
        assert (old["source"],old["scene"],old["file"]) == (new["source"],new["scene"],new["file"])
        label = f"r10_image_scene:{n}"
        new_path = new_root / new["file"]

        if old["sha256"] == new["sha256"]:
            continue
        old_shard, new_shard = load(old_root / old["file"]), load(new_path)
        changed_scenes.append({"source": new["source"], "scene": new["scene"], "filename": new["file"],
                               "from_sha256": old["sha256"], "to_sha256": new["sha256"]})
        calls = {
            proof["call_key"]
            for coll in ("selections", "diagnostics") for entry in new_shard[coll]
            if (proof := entry.get("evidence")) and proof.get("call_key")
        }
        if calls:
            with closing(db_read(previous.CATALOG)) as native:
                args = ",".join("?" for _ in calls)
                matches = {
                    call: (source, scene, key, geo, gate)
                    for call, source, scene, key, geo, gate in native.execute(
                        f"SELECT call_key,source,scene,asset_key,geometry_json,gate_json FROM source_call WHERE call_key IN ({args})",
                        sorted(calls),
                    )
                }
        else:
            matches = {}
        for coll in ("selections", "diagnostics"):
            assert len(old_shard[coll]) == len(new_shard[coll])
            for i, (before, after) in enumerate(zip(old_shard[coll], new_shard[coll], strict=True)):
                assert before["request"] == after["request"]
                if before == after:
                    continue
                req = after["request"]
                native = (after.get("evidence") or {}).get("native_identity")
                assert native not in legacy_art, "reconcile changed original art backlog before freezing"
                hold = held.get(str(req.get("use_id")))
                if hold:
                    actual_held.add(str(req["use_id"]))
                counts[(req["source"], after["status"])] += 1
                key = f"{n}/{coll}/{i}"
                old_index_row = db.execute("SELECT id FROM original_use WHERE domain='image_r10' AND record_key=?", (key,))
                if old_index_row.fetchone() is None:
                    raise ValueError(f"r01 lacks the addressed image record: {req}")
                db.execute("DELETE FROM original_use WHERE domain='image_r10' AND record_key=?", (key,))
                store_image(index, n, coll, i, after, matches, hold, label)
                db.execute("INSERT INTO image_upgrade_delta VALUES (?,?,?,?,?,?,?,?)", (
                    req["source"], req["scene"], key, previous.encode(req), before["status"], after["status"],
                    previous.encode(parts_of(before)), previous.encode(parts_of(after)),
                ))
    assert counts == {("OTA", "admitted_rendition"): 48, ("OTA", "held_no_current_consumer"): 32,
                      ("NP", "admitted_rendition"): 2}
    assert actual_held == set(held)
    return changed_scenes, [{"source": s, "new_status": st, "count": n} for (s, st), n in sorted(counts.items())]


def migrate_aliases(index, retired):
    aliases = RELEASES / "r10/runtime/restore-aliases.json"
    installed = PACKAGE / "formal_data/image-library/restore-aliases.json"
    require_same_file(installed, aliases, aliases.stat().st_size)
    index.pin("r10_image_restore_aliases", aliases)
    current = load(aliases)
    assert len(current["aliases"]) == 20 and not current["pending_exact_scoped_aliases"]
    scoped = current["scoped_hd_aliases"]
    assert len(scoped) == 2 and len({row["old_uri"] for row in scoped}) == 2
    assert len({row["old_sha256"] for row in scoped}) == len({row["target_sha256"] for row in scoped}) == 1
    for alias in scoped:
        req = alias["expected_request"]
        assert alias["original_fingerprint_proof_sha256"] in retired
        assert alias["old_sha256"] not in index.known and alias["target_sha256"] in index.known
        assert alias["old_sha256"] != alias["original_fingerprint_proof_sha256"]
        assert alias["requires_verified_snapshot_origin"] and alias["requires_current_original_selection_gate"]
        assert req["source"] == "OTR" and req["use_id"] == 702793
        picked = index.db.execute("""
            SELECT p.object_sha256 FROM original_use u JOIN recipe_part p USING(recipe_id)
            WHERE u.domain='image_r10' AND u.source=? AND u.scene=? AND u.use_id=? AND u.asset_key=? AND u.role=?""",
            (req["source"], req["scene"], str(req["use_id"]), req["asset_key"], req["role"]),
        ).fetchall()
        assert picked == [(alias["target_sha256"],)]
    replace_note(index.db, "image_restore_aliases", current)
    return current


def backlog_and_variants(index, history, current_audit, retired):
    file = AUDIT / "r10-known-hd-remaining.json"
    index.pin("r10_special_consumers", file, R10_REMAINING)
    report = load(file)
    assert report["index_sha256"] == R10_INDEX
    index.db.execute("DELETE FROM backlog WHERE group_key='special_consumer'")
    for row in report["calls"]:
        req = row["request"]
        index.backlog("special_consumer", previous.encode(
            [req["source"], req["scene"], req["use_id"], req["site"], req.get("role")]), row["result"], row)
    index.note("r10_special_consumer_totals", report["totals"])
    assert current_audit["passed"] and not current_audit["known_variant_pairs_present"] and not current_audit["known_lower_variant_only"]
    pairs = history["pairs"]
    assert len(pairs) == 33 and all(pair["lower"]["sha256"] in retired for pair in pairs)
    index.note("r05_resolution_remediation", {
        "r04_historical_pairs": 33, "r05_known_pairs_present": 0,
        "r05_ota_native_ui_holds": 32, "r05_otr_two_spelling_restore_aliases": 2,
        "lower_shas_retained_in_pool_but_not_r05": [pair["lower"]["sha256"] for pair in pairs],
        "scope": "33 fixed r04 compared pairs only, active visual choices and saves use original guards",
    })
    return report["totals"]


def actual_package_evidence(index):
    pins = [
        ("r05_pck", PACKAGE / "Wingless.pck", PCK),
        ("r05_windows_build", EVIDENCE / "windows-common-r05-build/receipt.json", None),
        ("r05_package_data", EVIDENCE / "windows-common-r05-data.json", "67f75b5b643eada5735c63865ce1955d0b11abe02962799cf2d0b9fb12f3cf5d"),
        ("r05_repository_payload_identity", EVIDENCE / "windows-common-r05-repository-media-post-admission.json", R05_OBJECT_AUDIT),
        ("r05_actual_size_pairs", AUDIT / "windows-common-r05-actual-size-pairs.json", R05_PAIRS),
        ("r05_originals_crops", AUDIT / "windows-common-r05-originals-and-crops.json", R05_ORIGINALS),
        ("r05_embedded_readback", AUDIT / "windows-common-r05-embedded.json", None),
        ("r05_production_smoke", EVIDENCE / "production-smoke-r05/receipt.json", "1da45791960737d113752e4761f7645775f90f58789b2b3c9a86bb018b82c29c"),
        ("r05_ota_staff_np_face", EVIDENCE / "windows-common-r05-ota-staff-np-face-av-r02/result.json", "cd4a03bf21c5f6814deed6e353eff21d519b94390d7234b31684469d17a34c78"),
        ("r05_ota_saved_slot_av", EVIDENCE / "windows-common-r05-ota-key-av-r01/result.json", "5ce53853ce1b979d20d0912bab6f9492b949b90ee3dbcd8acb8c219ac00c38b3"),
        ("r05_otr_saved_slot_av", INPUT / "实机-OTR联合旧档-r02/direct-r05/receipt.json", "ed02953271711559549856ef7bd17217508beefcf45534e954d731c9f5a17465"),
        ("r05_otr_saved_slot_readback", INPUT / "实机-OTR联合旧档-r02/direct-r05/run.json", "9f76ce074a5672aa9069ef6df69f224d4e7d0b87092c322d4e6f336d57a6773b"),
        ("r10_formal_closure", RELEASES / "r10/release.json", "3806caf5164457d0db9837fe4b80635f70524852e96097d75b3652fd1de3487d"),
        ("r10_formal_closure_assembly", RELEASES / "r10/assembly-verification.json", "89ce0143cfac32674e55952eec5cb782543d8b474bcc7684b1fe2cf03ad265f4"),
        ("r01_catalog_predecessor", LIB / "r01/catalog.sqlite3", R01_CATALOG),
    ]
    records = {}
    for label, file, hash in pins:
        records[label] = {"path": root_rel(file), "sha256": index.pin(label, file, hash)}
    assert load(pins[1][1])["output"]["Wingless.pck"] == PCK
    assert all(row["exit"] == 0 and not row["errors"] for row in load(pins[1][1])["steps"])
    assert load(pins[2][1])["image_index_sha256"] == R10_INDEX
    copies = load(pins[3][1])
    assert copies["totals"] == {"paths": 40977, "shared_object": 40977, "distinct_addresses": 40977,
                               "missing_from_canonical": 0, "inconsistent": 0}
    assert not copies["missing"] and not copies["inconsistent"]
    comparisons = load(pins[5][1])
    assert comparisons["package_sha256"] == PCK and comparisons["image_index_sha256"] == R10_INDEX
    assert not comparisons["multi_target_originals"] and not comparisons["multi_raster_originals"]
    assert load(pins[6][1])["pck_sha256"] == PCK and load(pins[6][1])["embedded_media"] == []
    assert load(pins[7][1])["pass"] and load(pins[10][1])["ok"] and load(pins[11][1])["pinned_bytes_unchanged"]
    index.note("r05_package_acceptance_pins", records)
    return records


def verify_final(db, retired):
    assert db.execute("SELECT count(*) FROM object").fetchone()[0] == 40989
    assert db.execute("SELECT count(*) FROM package_file WHERE delivery_scope='runtime_media'").fetchone()[0] == 40977
    assert db.execute("SELECT count(*) FROM package_file WHERE delivery_scope='packaged_text_sidecar'").fetchone()[0] == 12
    assert db.execute("SELECT count(DISTINCT source) FROM original_use").fetchone()[0] == 6
    assert db.execute("SELECT count(*) FROM image_upgrade_delta").fetchone()[0] == 82
    assert db.execute("SELECT count(*) FROM original_use WHERE status='held_no_current_consumer' AND recipe_id IS NOT NULL").fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM archive_alias").fetchone()[0] == 29
    assert db.execute("SELECT count(*) FROM archive_alias a JOIN original_use u ON a.source=u.source AND a.asset_key=u.asset_key").fetchone()[0] == 0
    assert db.execute("SELECT count(*) FROM recipe WHERE recipe_id NOT IN (SELECT recipe_id FROM original_use WHERE recipe_id IS NOT NULL)").fetchone()[0] == 0
    assert not any(db.execute("SELECT 1 FROM object WHERE sha256=?", (sha,)).fetchone() for sha in retired)
    assert not list(db.execute("PRAGMA foreign_key_check"))
    assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def run(release=RELEASE):
    if release.exists() or release.is_symlink():
        raise FileExistsError(f"catalog destination already exists: {release.name}")
    verify_hash(PACKAGE / "Wingless.pck", PCK)
    verify_hash(PACKAGE / "formal_data/image-library/index.json", R10_INDEX)
    verify_hash(LIB / "r01/catalog.sqlite3", R01_CATALOG)
    _, active_images, _ = release_input("r10", R10_INDEX, R10_PLAN)
    with TemporaryDirectory(prefix="r02-compile-", dir=LIB) as directory:
        stage = Path(directory) / "release"
        stage.mkdir()
        candidate = stage / "catalog.sqlite3"
        with closing(db_read(LIB / "r01/catalog.sqlite3")) as source, closing(sqlite3.connect(candidate)) as db:
            source.backup(db)
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                db.executescript("BEGIN; " + TEXT_SCHEMA)
                runtime_pins = actual_package_evidence(previous.Index(db))
                _, counts, incoming, retired, historical_objects = package_inventory(db, active_images)
                print(f"Verified {sum(counts.values())} actual package identity links", flush=True)
                evidence = verify_unchanged_source_programs(db)
                catalog = previous.Index(db)
                catalog.recipes = {row[0] for row in db.execute("SELECT recipe_id FROM recipe")}
                # Recipes may only acquire current package payloads. Historical SHA stays in the shared pool.
                catalog.known = {sha: kind for sha, kind in catalog.known.items() if sha not in retired}
                old_pairs = json.loads(db.execute("SELECT details_json FROM index_note WHERE key='r04_known_size_pairs'").fetchone()[0])
                scenes, replacements = image_upgrade(catalog, old_pairs, active_images)
                restore = migrate_aliases(catalog, retired)
                specialties = backlog_and_variants(catalog, old_pairs, load(AUDIT / "windows-common-r05-actual-size-pairs.json"), retired)
                referenced = "SELECT recipe_id FROM original_use WHERE recipe_id IS NOT NULL"
                db.execute(f"DELETE FROM recipe_part WHERE recipe_id NOT IN ({referenced})")
                db.execute(f"DELETE FROM recipe WHERE recipe_id NOT IN ({referenced})")
                db.executemany("DELETE FROM object WHERE sha256=?", ((sha,) for sha in sorted(retired)))
                active_size = dict(db.execute("SELECT p.delivery_scope,SUM(o.bytes) FROM package_file p JOIN object o ON p.object_sha256=o.sha256 GROUP BY p.delivery_scope"))
                per_source = {src: {"rows": n, "with_recipe": with_recipe} for src, n, with_recipe in db.execute(
                    "SELECT source,COUNT(*),COUNT(recipe_id) FROM original_use GROUP BY source ORDER BY source")}
                migration = {
                    "schema": "wingless-six-source-catalog-upgrade/1", "current": "r02", "predecessor": "r01",
                    "previous_catalog_sha256": R01_CATALOG,
                    "windows_baseline": WINDOWS, "pck_sha256": PCK, "image_index_sha256": R10_INDEX,
                    "image_plan_sha256": R10_PLAN, "previous_image_index_sha256": INDEX_SHA,
                    "runtime_objects_same_file_id": 40977, "sidecar_text_files_same_file_id": 12,
                    "scope_counts": dict(counts), "size_bytes_by_delivery_scope": active_size,
                    "new_r10_pool_objects": sorted(incoming), "retired_from_this_closure": sorted(retired),
                    "r02_created_media_links": 0, "r02_media_bytes_copied": 0,
                    "historical_objects_retained": sum((LIB / historical_objects[sha][0]).is_file() for sha in retired),
                    "changed_image_shards": scenes, "changed_source_requests": replacements,
                    "unchanged_image_shards_inherited": 766 - len(scenes),
                    "unchanged_non_image_input_pins": len(evidence),
                    "archive_aliases_no_activation": {"approved_aliases": 27, "native_only": 2},
                    "art_request_baseline": {"original_size_choices": 229, "lr201_already_resolved": 3, "delta_hits": 0},
                    "special_consumers": specialties, "scoped_restore_aliases": len(restore["scoped_hd_aliases"]),
                    "source_queries": per_source, "prior_runtime_evidence": runtime_pins,
                }
                assert migration["historical_objects_retained"] == 59
                replace_note(db, "scope", {
                    "release": "six-source-runtime-library/r02", "windows_baseline": WINDOWS,
                    "pck_sha256": PCK, "image_index_sha256": R10_INDEX, "image_plan_sha256": R10_PLAN,
                    "closed_runtime_objects": 40977, "packaged_text_sidecars_excluded_from_runtime_count": 12,
                    "same_content_pool": True, "new_media_copies": 0, "new_media_links_in_catalog_update": 0,
                    "source_queries": per_source, "case_scope": "database choice, previous Windows acceptance sampled only",
                })
                catalog.note("r02_upgrade", migration)
                payload_row = {"current_release": "r02", "runtime_paths": 40977, "packaged_text_sidecars": 12,
                               "checked_against_actual_same_file_ids": 40989,
                               "media_bytes_copied": 0, "new_hard_links_created_in_this_upgrade": 0}
                db.execute("UPDATE inventory_info SET value=? WHERE key='readback'", (previous.encode(payload_row),))
                verify_final(db, retired)
                print("Reconciled image changes, archive-only choices and guarded old saves", flush=True)
            db.execute("VACUUM")
        verify_hash(LIB / "r01/catalog.sqlite3", R01_CATALOG)
        migration["catalog_sha256"] = digest(candidate)
        (stage / "upgrade-receipt.json").write_text(json.dumps(migration, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        stage.rename(release)
    print(json.dumps({key: migration[key] for key in ("catalog_sha256","runtime_objects_same_file_id",
        "sidecar_text_files_same_file_id","unchanged_image_shards_inherited","changed_source_requests",
        "source_queries","special_consumers")}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-output", metavar="r02-review-NAME", help="build an independent, unused review directory under the formal library")
    opts = parser.parse_args()
    if opts.review_output:
        name = opts.review_output
        suffix = name.removeprefix("r02-review-")
        if not name.startswith("r02-review-") or not suffix.replace("-", "").isalnum():
            parser.error("use a new local r02-review-NAME directory")
        run(LIB / name)
    else:
        run()




