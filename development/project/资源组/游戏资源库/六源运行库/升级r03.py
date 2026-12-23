"""Freeze the r03 source/media index as a bounded delta from r02 and the actual r06 package."""
import argparse
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import stat
from tempfile import TemporaryDirectory

import 编制原位索引 as gen
import 升级r02 as baseline
from 入库实物 import AV_FORMAT, LIB, ROOT, INPUT, digest, load, walk
from 图像闭包 import RELEASES, R10_INDEX, R10_PLAN, R01_CATALOG, release_input, verify_hash
from 接入r11 import INDEX, PLAN, PRELUDE, prelude_inputs

R02_CATALOG = "d80a6e60249d1625f2bc80f964fef5f31e5682a217f5c2e71aa51692f655cc30"
PCK = "93c1b2fe6f0135ddf14b3330465fae8a38974bd26d7a169d479332c2b9a1bcfb"
PACKAGE = baseline.PACKAGE.with_name("windows-common-r06")
EVIDENCE, AUDIT = baseline.EVIDENCE, baseline.AUDIT
RELEASE = LIB / "r03"
EXPECTED_KINDS = {"image": 4410, "audio": 36507, "video": 12, "runtime_auxiliary": 2, "packaged_text_sidecar": 12}
SQL = """
CREATE TABLE image_r03_delta(
    lane TEXT NOT NULL, source TEXT NOT NULL, scene TEXT NOT NULL, row_key TEXT NOT NULL,
    request_json TEXT NOT NULL, old_status TEXT NOT NULL, new_status TEXT NOT NULL,
    old_parts_json TEXT NOT NULL, new_parts_json TEXT NOT NULL, PRIMARY KEY(lane,source,scene,row_key)
) WITHOUT ROWID;
"""


def media_identity(a, b, size):
    left, right = a.stat(follow_symlinks=False), b.stat(follow_symlinks=False)
    if (left.st_file_attributes | right.st_file_attributes) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f"package or formal object depends on a reparse link: {a}")
    if left.st_size != size or right.st_size != size or not left.st_ino or not os.path.samestat(left, right):
        raise ValueError(f"package does not share the frozen formal object: {a}")


def apply_image_object_delta(db, current, prior, *, delta=(97,143)):
    old_images = {sha:path for sha,path in db.execute("SELECT sha256,path FROM object WHERE kind='image'")}
    assert set(old_images) == set(prior)
    admitted = set(current) - set(old_images)
    retired = set(old_images) - set(current)
    assert (len(admitted),len(retired)) == delta
    assert all((LIB / old_images[sha]).is_file() for sha in retired)
    for sha in sorted(admitted):
        row = current[sha]
        db.execute("INSERT INTO object VALUES (?,?,?,?,?,?,?)",(
            sha,row["path"],"image",row["bytes"],row.get("rgba8_sha256"),*row["raster_size"]))
        db.execute("""INSERT INTO package_file(package_path,object_sha256,initial_hard_link,delivery_scope)
            VALUES (?,?,0,'runtime_media')""",("formal_data/image-library/"+row["path"],sha))
    db.executemany("DELETE FROM package_file WHERE object_sha256=?",((sha,) for sha in sorted(retired)))
    return admitted, retired


def verify_package_media(db, admitted, *, package=PACKAGE, expected=EXPECTED_KINDS):
    available = {route:(sha,path,kind,size,scope)
        for route,sha,path,kind,size,scope in db.execute("""
        SELECT p.package_path,o.sha256,o.path,o.kind,o.bytes,p.delivery_scope
        FROM package_file p JOIN object o ON p.object_sha256=o.sha256""")}
    seen, counts = set(), Counter()
    for file in walk(package):
        ext = file.suffix.lower()
        rel = file.relative_to(package).as_posix()
        if ext in AV_FORMAT:
            bucket = AV_FORMAT[ext]
        elif ext in {".dat", ".txt"} and rel.startswith("formal_data/media/"):
            bucket = "runtime_auxiliary" if ext == ".dat" else "packaged_text_sidecar"
        elif ext == ".png" and rel.startswith("formal_data/image-library/objects/"):
            bucket = "image"
        elif ext in {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gmp", ".elg", ".g00", ".tga", ".ctex"}:
            raise ValueError(f"image outside r11 closure: {rel}")
        else:
            continue
        if rel not in available:
            raise ValueError(f"unapproved package path: {rel}")
        sha,pool_path,kind,size,scope = available[rel]
        assert kind == (bucket if bucket in {"image","audio","video"} else "auxiliary_media_data")
        assert scope == ("packaged_text_sidecar" if bucket == "packaged_text_sidecar" else "runtime_media")
        media_identity(file,LIB / pool_path,size)
        if sha in admitted:
            verify_hash(file,sha)
        seen.add(rel)
        counts[bucket] += 1
    assert dict(counts) == expected and seen == set(available)
    assert len({sha for sha,*_ in available.values()}) == len(available)
    return counts


def note(db, key):
    return json.loads(db.execute("SELECT details_json FROM index_note WHERE key=?", (key,)).fetchone()[0])


def write_delta(db, lane, row_key, req, old_status, new_status, old, new):
    db.execute("INSERT INTO image_r03_delta VALUES (?,?,?,?,?,?,?,?,?)", (
        lane, req["source"], req["scene"], row_key, gen.encode(req), old_status, new_status, gen.encode(old), gen.encode(new)))


def pin_delivery(index, label, folder, installed, files):
    for rel, sha in files.items():
        file = folder / rel
        verify_hash(file, sha)
        media_identity(installed / rel, file, file.stat().st_size)
    index.pin(label, folder / "index.json", files[Path("index.json")])


def carry_other_programs(index, *, predecessor=baseline.PACKAGE, package=PACKAGE, image_domain="image_r10"):
    db = index.db
    rows = db.execute("""SELECT DISTINCT e.label,e.workspace_path,e.sha256 FROM evidence_input e
        JOIN original_use u on u.evidence_label=e.label
        WHERE u.domain NOT IN (?,'prelude_image_admission','prelude_image_control') ORDER BY e.label""",(image_domain,)).fetchall()
    count = 0
    for label, leaf, sha in rows:
        before = ROOT / leaf
        if not before.is_relative_to(predecessor):
            verify_hash(before, sha)
            continue
        after = package / before.relative_to(predecessor)
        verify_hash(after, sha)
        db.execute("UPDATE evidence_input SET workspace_path=? WHERE label=?", (baseline.root_rel(after), label))
        count += 1
    return count


def keep_geometry(row, source_calls):
    req = row["request"]
    evidence = dict(row.get("evidence") or {})
    original = source_calls.get(evidence.get("call_key"))
    geometry = None
    if original and (req["source"],req["scene"],req.get("asset_key")) == original[:3]:
        geometry = json.loads(original[3]) if original[3] else None
        evidence["original_catalog_gate"] = json.loads(original[4]) if original[4] else None
    return geometry, evidence


def replace_main_row(index, key, req, row, source_calls, hold, label, *, domain="image_r11"):
    db = index.db
    old = db.execute("SELECT id FROM original_use WHERE domain=? AND record_key=?", (domain,key)).fetchall()
    if len(old) != 1:
        raise ValueError(f"no unique predecessor request: {req}")
    geometry, evidence = keep_geometry(row, source_calls)
    formula = None
    rendition = row.get("rendition")
    status = row["status"]
    if hold:
        assert hold["request"] == req and hold["runtime_lookup_admitted"] is False
        assert status == "held_no_current_consumer" and not rendition
        evidence["inactive_policy"] = hold
    elif rendition:
        formula = index.recipe(rendition["operation"], baseline.parts_of(row), rendition.get("composition"))
        if formula is None:
            raise ValueError(f"active recipe has no present package file: {req}")
        evidence.update(binding_provider=rendition.get("binding_provider"), selection_grade=row.get("selection_grade"),
                        target_id=rendition.get("target_id"))
    coordinate, pc = baseline.source_site(req)
    db.execute("""UPDATE original_use SET status=?,recipe_id=?,original_identity=?,source_crop_json=?,geometry_json=?,
        coordinate=?,pc=?,gate_json=?,evidence_label=?,provenance_json=? WHERE id=?""", (
        status,formula,evidence.get("native_identity"),gen.encode(row.get("source_crop")),gen.encode(geometry),
        coordinate,pc,gen.encode(row.get("gate_policy")),label,gen.encode(evidence),old[0][0]))


def common_updates(index, olddir, newdir, source_calls, old_art, *, old_version="r10", version="r11",
                   expected_shards=136, expected_selected=None, expected_holds=(921,230),
                   reinstated_ids=(), record=write_delta):
    if expected_selected is None:
        expected_selected = {("OT","admitted_rendition"):325,("OT","held_no_current_consumer"):230,("OTR","admitted_rendition"):31}
    old_domain, domain = f"image_{old_version}", f"image_{version}"
    db = index.db
    old, new = (load(folder / "index.json") for folder in (olddir, newdir))
    no_dispatch_old = load(olddir / old["r09_non_dispatch_queries"]["file"])
    no_dispatch_now = load(newdir / new["r09_non_dispatch_queries"]["file"])
    assert no_dispatch_old.get("active_dispatch") is False or all(
        item["runtime_lookup_admitted"] is False for item in no_dispatch_old["items"].values())
    assert no_dispatch_now["schema"] == "wingless-unified-image-reference-only/1"
    assert all(item["runtime_lookup_admitted"] is False for item in no_dispatch_now["items"].values())
    old_holds, holds = no_dispatch_old["items"], no_dispatch_now["items"]
    reinstated = no_dispatch_now.get("reinstated_original_dispatch", {}) if reinstated_ids else {}
    assert set(reinstated) == set(reinstated_ids) == set(old_holds) - set(holds)
    for uid, item in old_holds.items():
        if uid in reinstated:
            proof = reinstated[uid]
            assert proof["previous_r12_query"] == item and proof["requires_original_gate"]
            continue
        assert {k: v for k,v in item.items() if k != "approved_same_art_candidate"} == {
            k: v for k,v in holds[uid].items() if k != "approved_same_art_candidate"}
    held_added = set(holds) - set(old_holds)
    assert (len(holds),len(held_added)) == expected_holds
    pins0, pins1 = old["scenes"], new["scenes"]
    assert len(pins0) == len(pins1) == 766
    db.executemany("INSERT INTO evidence_input VALUES (?,?,?)", (
        (f"{version}_image_scene:{n}",baseline.root_rel(newdir / leaf["file"]),leaf["sha256"]) for n,leaf in enumerate(pins1)))
    db.execute("""UPDATE original_use SET domain=?,evidence_label=replace(evidence_label,?,?) WHERE domain=?""",
        (domain,f"{old_version}_image_scene:",f"{version}_image_scene:",old_domain))
    changes, counts, hit_art, new_holds_seen, resumed = [], Counter(), set(), set(), set()
    for n, (a, z) in enumerate(zip(pins0, pins1, strict=True)):
        assert (a["source"],a["scene"],a["file"]) == (z["source"],z["scene"],z["file"])
        if a["sha256"] == z["sha256"]:
            continue
        verify_hash(olddir / a["file"], a["sha256"])
        x, y = load(olddir / a["file"]), load(newdir / z["file"])
        changes.append({"source":z["source"],"scene":z["scene"],"old_sha256":a["sha256"],"sha256":z["sha256"]})
        for coll in ("selections","diagnostics"):
            for k, (bef, nxt) in enumerate(zip(x[coll], y[coll], strict=True)):
                assert bef["request"] == nxt["request"]
                if bef == nxt:
                    continue
                key = f"{n}/{coll}/{k}"
                req = nxt["request"]
                uid = str(req.get("use_id"))
                candidate = holds.get(uid)
                hold = candidate if candidate and candidate["request"] == req else None
                if uid in reinstated:
                    proof = reinstated[uid]
                    assert proof["previous_r12_query"]["request"] == req
                    assert bef["status"] == "held_no_current_consumer" and nxt["status"] == "admitted_rendition"
                    assert nxt["rendition"] == proof["new_binding"] and nxt["gate_policy"]["requires_original_gate"]
                    resumed.add(uid)
                replace_main_row(index, key, req, nxt, source_calls, hold, f"{version}_image_scene:{n}", domain=domain)
                record(db, "common", key, req, bef["status"], nxt["status"],baseline.parts_of(bef),baseline.parts_of(nxt))
                if uid in held_added:
                    new_holds_seen.add(uid)
                counts[(req["source"],nxt["status"])] += 1
                if (nid := (nxt.get("evidence") or {}).get("native_identity")) in old_art:
                    hit_art.add(nid)
    assert len(changes) == expected_shards and new_holds_seen == held_added and resumed == set(reinstated)
    assert counts == expected_selected
    for uid, item in holds.items():
        req = item["request"]
        row = db.execute("""SELECT id,provenance_json,recipe_id,status FROM original_use
          WHERE domain=? AND source=? AND use_id=? AND scene=? AND asset_key=? AND role=?""",
          (domain,req["source"],uid,req["scene"],req["asset_key"],req["role"])).fetchall()
        if len(row) != 1 or row[0][2] or row[0][3] != "held_no_current_consumer":
            raise ValueError(f"archival-only entry outside exact hold: {req}")
        row_id, payload, *_ = row[0]
        prior = json.loads(payload)
        prior["inactive_policy"] = item
        db.execute("UPDATE original_use SET provenance_json=? WHERE id=?", (gen.encode(prior),row_id))
    return changes, counts, hit_art


def prelude_parts(entry):
    return {role: part["sha256"] for role, part in entry["parts"].items()}


def prelude_updates(index, olddir, newdir, old_art, *, predecessor_prefix="prelude_admission_scene:",
                    next_prefix="r11_prelude_admission_scene:", expected=(13,46), record=write_delta):
    db = index.db
    old, now = (load(root / "index.json") for root in (olddir,newdir))
    assert len(old["scenes"]) == len(now["scenes"]) == 62
    series, total, art = [], 0, {}
    for i, (before, after) in enumerate(zip(old["scenes"], now["scenes"], strict=True)):
        assert (before["scene"],before["source_sha256"],before["file"]) == (
            after["scene"],after["source_sha256"],after["file"])
        label = f"{next_prefix}{i}"
        path = newdir / after["file"]
        db.execute("INSERT INTO evidence_input VALUES (?,?,?)",(label,baseline.root_rel(path),after["sha256"]))
        if before["sha256"] != after["sha256"]:
            verify_hash(olddir / before["file"],before["sha256"])
            series.append({"scene":after["scene"],"old_sha256":before["sha256"],"sha256":after["sha256"]})
            a, z = load(olddir / before["file"]), load(path)
            assert a["calls"].keys() == z["calls"].keys()
            for pc, call in z["calls"].items():
                prior = a["calls"][pc]
                if prior == call:
                    continue
                assert {k:v for k,v in prior.items() if k!="rows"} == {k:v for k,v in call.items() if k!="rows"}
                for j, (prev,next_row) in enumerate(zip(prior["rows"],call["rows"],strict=True)):
                    if prev == next_row:
                        continue
                    req = next_row["request"]
                    assert req == prev["request"]
                    key = f"{i}/{pc}/{j}"
                    old_parts, new_parts = prelude_parts(prev), prelude_parts(next_row)
                    formula = index.recipe(next_row["operation"],new_parts,{"patch_rect":next_row.get("patch_rect")})
                    if not formula:
                        raise ValueError(f"Prelude recipe escapes current paired closure: {req}")
                    previous_geometry = db.execute("""SELECT geometry_json FROM original_use
                        WHERE domain='prelude_image_admission' AND record_key=? AND source='Prelude' AND scene=?""",
                        (key,req["scene"])).fetchone()
                    assert previous_geometry and json.loads(previous_geometry[0]) == prev.get("geometry")
                    db.execute("""UPDATE original_use SET recipe_id=?,geometry_json=?,source_crop_json=?,provenance_json=?,evidence_label=?
                        WHERE domain='prelude_image_admission' AND record_key=?""",(
                            formula,gen.encode(next_row.get("geometry")),gen.encode(next_row.get("crop")),
                            gen.encode({"scope":next_row.get("scope"),"proof":next_row.get("proof"),
                                "stage_method":next_row.get("stage_method"),"stage_id":call.get("stage_id"),
                                "raw_sha256":call.get("raw_sha256"),"raw_span_sha256":call.get("raw_span_sha256"),
                                "source_sha256":z.get("source_sha256")}),label,key))
                    record(db,"prelude",key,req,"guarded_prelude_admission","guarded_prelude_admission",old_parts,new_parts)
                    if found := db.execute("SELECT native_identity FROM original_asset WHERE source='Prelude' AND asset_key=?",
                                           (req["asset_key"],)).fetchone():
                        if found[0] in old_art:
                            art[found[0]] = (req,old_parts,new_parts)
                    total += 1
    db.execute("""UPDATE original_use SET evidence_label=replace(evidence_label,?,?)
          WHERE domain IN ('prelude_image_admission','prelude_image_control') AND evidence_label LIKE ?""",
          (predecessor_prefix,next_prefix,predecessor_prefix+"%"))
    assert (len(series),total) == expected
    return series, total, art



def reconcile_art(index, edits):
    assert len(edits) == 3 and {entry[0]["asset_key"] for entry in edits.values()} == {
        "Prelude:PIC.LPK/sl_01.elg","Prelude:PIC.LPK/sl_02.elg","Prelude:PIC.LPK/sl_03.elg"}
    db = index.db
    for native_identity, (req, old_parts, new_parts) in edits.items():
        assert req["scene"] == "staff.sob" and len(new_parts) == len(old_parts) == 1
        old_state, old_record = db.execute("""SELECT status,details_json FROM backlog
            WHERE group_key='art_identity' AND item_key=?""",(native_identity,)).fetchone()
        details = json.loads(old_record)
        prior = details["r04_static_readback"]["selected"]
        assert old_state == "no_larger_selection" and len(prior) == 1
        current_old, example = next(iter(prior.items()))
        assert current_old in old_parts.values() and example["count"] == 1 and example["example"] == req
        target = next(iter(new_parts.values()))
        assert db.execute("SELECT width,height FROM object WHERE sha256=?",(target,)).fetchone() == (1600,1200)
        details["r06_static_readback"] = {"request":req,"native_size":[800,600],"target_size":[1600,1200],
                                         "original_gate_retained":True,"sha256":target}
        db.execute("UPDATE backlog SET status='resolved_prelude_confirmed_2x', details_json=? WHERE group_key='art_identity' AND item_key=?",
                   (gen.encode(details),native_identity))
    counts = dict(db.execute("SELECT status,count(*) FROM backlog WHERE group_key='art_identity' GROUP BY status"))
    assert counts == {"no_larger_selection":226,"resolved_prelude_confirmed_2x":3,"resolved_shared_lr201_crop":3}
    return counts

def package_evidence(index):
    files = {
        "r06_pck":(PACKAGE / "Wingless.pck",PCK),
        "r06_build":(EVIDENCE / "windows-common-r06-build/receipt.json","9ad8dcce0d4ff4a1152fa0cbebd8f3602a4263495f30131ee063bc5182a9052a"),
        "r06_data":(EVIDENCE / "windows-common-r06-data.json","4f24671aa0841b36c3314bacc82756752234cb99ac4c59ed0fa80a59a479cb1a"),
        "r06_physical_variants":(AUDIT / "windows-common-r06-actual-size-pairs.json","3399bc54eb0c139c39369e220ed3831cb3b2c5fd08e0ef92fef4929870d92845"),
        "r06_originals_crops":(AUDIT / "windows-common-r06-originals-and-crops.json","227e4823e938bfc1aa0018aa2b1aa22098a5b61bcd372f97577cdda8f46d4e17"),
        "r06_embedded":(AUDIT / "windows-common-r06-embedded.json",None),
        "r06_ot_native_eye":(PACKAGE / "formal_data/presentation-ot-native-eyecatch-r01.json","ff38fc6f4c221b501e7117fbb9984dadeb2ed48bbb141c02141db9e050aa2cbb"),
        "r06_otr_source_visual":(PACKAGE / "formal_data/presentation-otr-live-visual-r04.json","e35629ec37bdd107f305c3a88bb19bc018168fb6ad3a40e276d9e1c466265e60"),
        "r06_otr_reel_source_probe":(EVIDENCE / "source-otr-reel-last-card-r11.json","57964ba901f404104caf238e5ab3efd4e96c549fb854fbb3c3d4a7b3fef161f5"),
        "r11_assembly":(RELEASES / "r11/assembly-verification.json","7aada0a1e0fb8cc6646e0c998ed7496a86e13fc83c28bf8f3afd6230c6f8a4c2"),
        "r02_catalog_predecessor":(LIB / "r02/catalog.sqlite3",R02_CATALOG),
        "r11_catalog_authority":(gen.CATALOG,"b18f1f63fee1043d604b3b21852fb5c4a4ec89bfedc1933de057bf458bddb704"),
    }
    pins = {key:{"sha256":index.pin(key, file, wanted),"path":baseline.root_rel(file)} for key,(file,wanted) in files.items()}
    build = load(files["r06_build"][0])
    assert build["output"]["Wingless.pck"] == PCK
    assert all(step["exit"] == 0 and not step["errors"] for step in build["steps"])
    data = load(files["r06_data"][0])
    assert (data["image_index_sha256"],data["image_plan_sha256"],data["prelude_index_sha256"]) == (INDEX,PLAN,PRELUDE)
    assert data["runtime_media_from_common_repository"] == 36521
    actual = load(files["r06_physical_variants"][0])
    assert actual["passed"] and actual["expected_objects"]==4410 and not actual["known_variant_pairs_present"]
    comparisons = load(files["r06_originals_crops"][0])
    assert (comparisons["package_sha256"],comparisons["image_index_sha256"],comparisons["prelude_index_sha256"]) == (PCK,INDEX,PRELUDE)
    assert comparisons["compared_originals"] == 4028 and not comparisons["multi_target_originals"] and not comparisons["multi_raster_originals"]
    scan = load(files["r06_embedded"][0])
    assert scan["pck_sha256"] == PCK and not scan["embedded_media"]
    index.note("r06_package_evidence", pins)
    return pins


def reconcile_backlog(index):
    f = AUDIT / "r11-known-hd-remaining.json"
    index.pin("r11_special_consumer_rows",f,"78b9ff4112ae17a7cbc86ee911e121f764c1cbae3d56cbf4a15c6d98d291b9cd")
    report = load(f)
    assert report["index_sha256"] == INDEX
    index.db.execute("DELETE FROM backlog WHERE group_key='special_consumer'")
    for row in report["calls"]:
        req = row["request"]
        index.backlog("special_consumer",gen.encode([req["source"],req["scene"],req["use_id"],req["site"],req.get("role")]),row["result"],row)
    index.note("r11_special_consumer_totals",report["totals"])
    return report["totals"]


def finalize_checks(db, retired, aliases):
    assert len(aliases["scoped_hd_aliases"]) == 2
    for row in aliases["scoped_hd_aliases"]:
        req = row["expected_request"]
        assert row["requires_verified_snapshot_origin"] and row["requires_current_original_selection_gate"]
        actual = db.execute("""SELECT p.object_sha256 FROM original_use u JOIN recipe_part p USING(recipe_id)
            WHERE u.domain='image_r11' AND u.source=? AND u.scene=? AND u.use_id=? AND u.asset_key=? AND u.role=?""",
            (req["source"],req["scene"],str(req["use_id"]),req["asset_key"],req["role"])).fetchall()
        assert actual == [(row["target_sha256"],)]
    assert db.execute("SELECT count(*) FROM object").fetchone() == (40943,)
    assert dict(db.execute("SELECT delivery_scope,count(*) FROM package_file GROUP BY delivery_scope")) == {
        "runtime_media":40931,"packaged_text_sidecar":12}
    assert db.execute("SELECT count(*) FROM image_r03_delta").fetchone() == (632,)
    assert db.execute("SELECT count(*) FROM archive_alias").fetchone() == (29,)
    assert db.execute("""SELECT count(*) FROM archive_alias a JOIN original_use u ON u.source=a.source AND u.asset_key=a.asset_key""").fetchone() == (0,)
    assert db.execute("""SELECT count(*) FROM original_use WHERE status='held_no_current_consumer' AND recipe_id IS NOT NULL""").fetchone() == (0,)
    assert not any(db.execute("SELECT 1 FROM object WHERE sha256=?",(sha,)).fetchone() for sha in retired)
    assert not list(db.execute("PRAGMA foreign_key_check")) and db.execute("PRAGMA integrity_check").fetchone() == ("ok",)


def run(output=RELEASE):
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"catalog destination already exists: {output.name}")
    verify_hash(LIB / "r02/catalog.sqlite3",R02_CATALOG)
    verify_hash(PACKAGE / "Wingless.pck",PCK)
    old_root, old_objects, _ = release_input("r10",R10_INDEX,R10_PLAN)
    current_root, current_objects, main_files = release_input("r11",INDEX,PLAN)
    companion_files, _, prelude_objects = prelude_inputs(current_root / "prelude",PRELUDE,INDEX,current_objects)
    assert prelude_objects == 739
    manifest = load(current_root / "release.json")
    with TemporaryDirectory(prefix="r03-compile-",dir=LIB) as temporary:
        stage = Path(temporary) / "release"
        stage.mkdir()
        destination = stage / "catalog.sqlite3"
        with closing(baseline.db_read(LIB / "r02/catalog.sqlite3")) as source, closing(sqlite3.connect(destination)) as db:
            source.backup(db)
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                db.executescript("BEGIN; "+SQL)
                index = gen.Index(db)
                pins = package_evidence(index)
                package_data = PACKAGE / "formal_data"
                pin_delivery(index,"r11_common_image_index",current_root / "runtime",package_data / "image-library",main_files)
                pin_delivery(index,"r11_prelude_image_index",current_root / "prelude",package_data / "prelude-image-admission",companion_files)
                admitted, retired = apply_image_object_delta(db,current_objects,old_objects)
                assert admitted == {row["sha256"] for row in manifest["new_admitted_objects"]}
                assert retired == set(manifest["historical_r10_only_objects"])
                unchanged = carry_other_programs(index)
                index = gen.Index(db)
                index.known = {sha:kind for sha,kind in index.known.items() if sha not in retired}
                index.recipes = {row[0] for row in db.execute("SELECT recipe_id FROM recipe")}
                with closing(baseline.db_read(gen.CATALOG)) as native:
                    source_calls = {key:(src,scn,asset,geom,gate) for key,src,scn,asset,geom,gate in native.execute(
                        "SELECT call_key,source,scene,asset_key,geometry_json,gate_json FROM source_call")}
                old_art = {row[0] for row in db.execute("SELECT item_key FROM backlog WHERE group_key='art_identity'")}
                common_shards, common_counts, art1 = common_updates(index,old_root / "runtime",current_root / "runtime",
                                                                      source_calls,old_art)
                prelude_shards, prelude_count, art2 = prelude_updates(index,
                    baseline.PACKAGE / "formal_data/prelude-image-admission",current_root / "prelude",old_art)
                if art1:
                    raise ValueError(f"changed main-program art identities require separate backlink review: {sorted(art1)}")
                art_reconciled = reconcile_art(index,art2)
                active = db.execute("""SELECT count(*) FROM recipe_part p JOIN original_use u USING(recipe_id)
                    WHERE p.object_sha256 IN (SELECT value FROM json_each(?))""",(gen.encode(sorted(retired)),)).fetchone()[0]
                assert not active, "retired object still selected by a current original or restore recipe"
                referenced = "SELECT recipe_id FROM original_use WHERE recipe_id IS NOT NULL"
                db.execute(f"DELETE FROM recipe_part WHERE recipe_id NOT IN ({referenced})")
                db.execute(f"DELETE FROM recipe WHERE recipe_id NOT IN ({referenced})")
                db.executemany("DELETE FROM object WHERE sha256=?",((sha,) for sha in sorted(retired)))
                specialties = reconcile_backlog(index)
                restored = load(current_root / "runtime/restore-aliases.json")
                assert restored == note(db,"image_restore_aliases")
                index.pin("r11_restore_aliases",current_root / "runtime/restore-aliases.json")
                finalize_checks(db,retired,restored)
                print("Verified 632 source changes and scoped restores, reading back packaged file IDs",flush=True)
                counts = verify_package_media(db,admitted)
                sources = {s:{"rows":n,"with_recipe":r} for s,n,r in db.execute(
                    "SELECT source,count(*),count(recipe_id) FROM original_use GROUP BY source ORDER BY source")}
                assert len(sources) == 6
                receipt = {
                    "schema":"wingless-six-source-catalog-upgrade/1","current":"r03","predecessor":"r02",
                    "previous_catalog_sha256":R02_CATALOG,"windows_baseline":"windows-common-r06","pck_sha256":PCK,
                    "image_index_sha256":INDEX,"prelude_index_sha256":PRELUDE,"image_plan_sha256":PLAN,
                    "scope_counts":dict(counts),"runtime_objects_same_file_id":40931,"sidecar_text_files_same_file_id":12,
                    "new_already_admitted_objects":sorted(admitted),"retired_from_this_closure":sorted(retired),
                    "runtime_retired_references":0,"historical_objects_retained":len(retired),
                    "r03_new_media_links":0,"r03_media_bytes_copied":0,
                    "common_delta_shards":common_shards,"common_unchanged_shards":630,
                    "common_delta_options":[{"source":s,"new_status":t,"count":n} for (s,t),n in sorted(common_counts.items())],
                    "prelude_delta_shards":prelude_shards,"prelude_unchanged_shards":49,"prelude_delta_options":prelude_count,
                    "prelude_media_in_common_pool":prelude_objects,"unchanged_other_source_pins":unchanged,
                    "old_scope_restore_rows":len(restored["scoped_hd_aliases"]),"unchanged_archive_only_otr_assets":29,
                    "guarded_art_identity_baseline":art_reconciled,
                    "special_consumers":specialties,"source_queries":sources,"package_readback_pins":pins,
                    "application_runtime_acceptance_in_this_task":False,
                }
                baseline.replace_note(db,"scope",{
                    "release":"six-source-runtime-library/r03","windows_baseline":"windows-common-r06","pck_sha256":PCK,
                    "image_index_sha256":INDEX,"prelude_index_sha256":PRELUDE,"image_plan_sha256":PLAN,
                    "closed_runtime_objects":40931,"packaged_text_sidecars_excluded_from_runtime_count":12,
                    "source_queries":sources,"case_scope":"release and catalog audit only; see program-owner runtime records",
                })
                index.note("r03_upgrade",receipt)
                db.execute("UPDATE inventory_info SET value=? WHERE key='readback'",(gen.encode({
                    "current_release":"r03","runtime_paths":40931,"packaged_text_sidecars":12,
                    "checked_against_actual_same_file_ids":40943,"media_bytes_copied":0,
                    "new_hard_links_created_in_this_upgrade":0,
                }),))
                print("Verified actual 40931 shared media plus 12 text sidecars; no new payload links",flush=True)
            db.execute("VACUUM")
        for old,sha in (("r01",R01_CATALOG),("r02",R02_CATALOG)):
            verify_hash(LIB / old / "catalog.sqlite3",sha)
        receipt["catalog_sha256"] = digest(destination)
        (stage / "upgrade-receipt.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        stage.rename(output)
    print(json.dumps({k:receipt[k] for k in ("catalog_sha256","runtime_objects_same_file_id",
          "prelude_delta_options","common_delta_options","special_consumers")},ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-output",metavar="r03-review-NAME")
    args = parser.parse_args()
    if args.review_output:
        name = args.review_output
        if not name.startswith("r03-review-") or not name.removeprefix("r03-review-").replace("-","").isalnum():
            parser.error("use a new local r03-review-NAME directory")
        run(LIB / name)
    else:
        run()

