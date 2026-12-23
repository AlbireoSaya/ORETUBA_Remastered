"""Read-only queries for the formal six-source runtime media catalog."""
import argparse
from hashlib import file_digest
import json
import re
from pathlib import Path, PurePosixPath
import sqlite3

LIB = Path(__file__).resolve().parent
SOURCE = ("OT", "OTA", "OTV", "OTR", "NP", "Prelude")
DB_NAME = "catalog.sqlite3"


def load_db(version):
    folder = LIB / version
    if folder.is_symlink() or folder.is_junction():
        raise ValueError("expected a real local version directory")
    db = sqlite3.connect((folder / DB_NAME).as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    return db


def current_pointer():
    path = LIB / "current.json"
    if path.is_symlink():
        raise ValueError("current catalog lock must be a real local file")
    pointer = json.loads(path.read_bytes())
    if not isinstance(pointer, dict) or pointer.get("schema") != "wingless-six-source-current/1":
        raise ValueError("invalid current catalog lock")
    version = pointer.get("version")
    if not isinstance(version, str) or not re.fullmatch(r"r[0-9]{2,}", version):
        raise ValueError("invalid current catalog version")
    if pointer.get("catalog_file") != f"{version}/{DB_NAME}":
        raise ValueError("current lock points outside its exact version")
    for key in ("pck_sha256", "image_index_sha256", "image_plan_sha256", "prelude_index_sha256", "catalog_sha256"):
        if not isinstance(pointer.get(key), str) or not re.fullmatch(r"[0-9a-f]{64}", pointer[key]):
            raise ValueError(f"invalid current catalog lock field: {key}")
    return pointer


def verify_current_scope(db, pointer):
    scope = summary(db)
    if scope.get("release") != f"six-source-runtime-library/{pointer['version']}":
        raise ValueError("current lock and catalog version disagree")
    keys = ("windows_baseline", "pck_sha256", "image_index_sha256", "image_plan_sha256", "prelude_index_sha256")
    if any(scope.get(key) != pointer.get(key) for key in keys):
        raise ValueError("current lock and catalog package disagree")


def unpack(row):
    result = {}
    for key, value in dict(row).items():
        if key.endswith("_json"):
            result[key[:-5]] = json.loads(value) if value else None
        else:
            result[key] = value
    return result


def object_info(db, sha, verify=False):
    row = db.execute("SELECT * FROM object WHERE sha256=?", (sha,)).fetchone()
    if not row:
        return None
    result = dict(row)
    relative = PurePosixPath(result["path"])
    if relative.is_absolute() or not relative.parts or relative.parts[0] != "objects" or ".." in relative.parts:
        raise ValueError("invalid object path in catalog")
    path = LIB / relative
    if verify:
        if path.parent.is_junction() or path.is_symlink():
            raise ValueError(f"object depends on a path link: {relative}")
        with path.open("rb") as stream:
            readback = file_digest(stream, "sha256").hexdigest()
        result["verified"] = readback == sha and path.stat().st_size == row["bytes"]
    return result


def recipe_details(db, recipe_id):
    if not recipe_id:
        return None
    recipe = unpack(db.execute("SELECT * FROM recipe WHERE recipe_id=?", (recipe_id,)).fetchone())
    rows = db.execute("""
        SELECT p.slot, o.* FROM recipe_part p JOIN object o ON o.sha256=p.object_sha256
        WHERE p.recipe_id=? ORDER BY p.slot""", (recipe_id,))
    recipe["parts"] = [dict(row) for row in rows]
    return recipe


def original_uses_for_object(db, sha, per_source):
    rows = db.execute("""
        WITH uses AS (
            SELECT u.source,u.scene,u.site_json,u.coordinate,u.pc,u.use_id,u.asset_key,
                   u.role,u.domain,u.status,u.gate_json,p.slot,e.sha256 AS evidence_sha256,
                   ROW_NUMBER() OVER(PARTITION BY u.source ORDER BY u.scene,u.pc,u.id,p.slot) AS sample_index,
                   COUNT(*) OVER(PARTITION BY u.source) AS source_count
            FROM recipe_part p JOIN original_use u ON p.recipe_id = u.recipe_id
            JOIN evidence_input e ON u.evidence_label = e.label
            WHERE p.object_sha256 = ? AND (u.site_json != 'null' OR u.use_id IS NOT NULL)
        )
        SELECT * FROM uses WHERE sample_index <= ? ORDER BY source,sample_index
    """, (sha, per_source))
    groups = {}
    for row in rows:
        item = unpack(row)
        item.pop("sample_index")
        count = item.pop("source_count")
        group = groups.setdefault(item["source"], {"source": item["source"], "count": count, "sample": []})
        group["sample"].append(item)
    return list(groups.values())


def rows_for_use(db, options):
    fields = {
        "source": options.source, "scene": options.scene, "pc": options.pc, "use_id": options.use,
        "coordinate": options.coordinate, "domain": options.domain, "status": options.status,
        "asset_key": options.asset, "role": options.role,
    }
    clauses = [(key, value) for key, value in fields.items() if value is not None]
    cond = " AND ".join("u." + key + "=?" for key, _ in clauses)
    query = f"""
        SELECT u.*, e.workspace_path AS evidence_path, e.sha256 AS evidence_sha256
        FROM original_use u JOIN evidence_input e ON e.label=u.evidence_label
        WHERE {cond} ORDER BY u.scene, coalesce(u.pc,-1), u.domain, u.use_id LIMIT ?"""
    result = []
    for row in db.execute(query, (*[v for _, v in clauses], options.limit)):
        item = unpack(row)
        item["recipe"] = recipe_details(db, row["recipe_id"])
        result.append(item)
    return result


def rows_for_restore(db, options):
    if not db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='legacy_media_link'").fetchone():
        return []
    fields = {
        "r.old_sha256": options.old_sha256.lower(), "u.source": options.source,
        "u.scene": options.scene, "u.pc": options.pc, "u.use_id": options.use,
        "u.asset_key": options.asset, "r.channel": options.channel, "r.old_uri": options.old_uri,
    }
    clauses = [(key, value) for key, value in fields.items() if value is not None]
    condition = " AND ".join(key + "=?" for key, _ in clauses)
    query = f"""
        SELECT u.source,u.scene,u.coordinate,u.pc,u.site_json,u.use_id,u.asset_key,u.role,u.status,
               r.old_sha256,r.channel,r.old_uri,r.scope,r.details_json,u.recipe_id,
               e.workspace_path AS evidence_path,e.sha256 AS evidence_sha256
        FROM legacy_media_link r JOIN original_use u ON u.id=r.original_use_id
          JOIN evidence_input e ON e.label=r.evidence_label
        WHERE {condition} ORDER BY u.source,u.scene,u.pc,u.id,r.channel,r.old_uri LIMIT ?"""
    result = []
    for row in db.execute(query, (*[v for _, v in clauses], options.limit)):
        item = unpack(row)
        item["recipe"] = recipe_details(db, row["recipe_id"])
        result.append(item)
    return result


def asset_info(db, options):
    source, key = options.source, options.asset_key
    original = db.execute("SELECT * FROM original_asset WHERE source=? AND asset_key=?", (source, key)).fetchone()
    archived = db.execute("SELECT * FROM archive_alias WHERE source=? AND asset_key=?", (source, key)).fetchone()
    usage_counts = [dict(row) for row in db.execute("""
        SELECT domain, status, COUNT(*) AS row_count FROM original_use WHERE source=? AND asset_key=?
        GROUP BY domain, status""", (source, key))]
    archived_record = unpack(archived) if archived else None
    if archived_record and archived_record["object_sha256"]:
        archived_record["object"] = object_info(db, archived_record["object_sha256"])
    return {"source": source, "asset_key": key, "original": unpack(original) if original else None,
            "archive_only": archived_record, "use_counts": usage_counts}


def backlog(db, options):
    if options.key:
        selected = db.execute("SELECT * FROM backlog WHERE group_key=? AND item_key=?", (options.group, options.key))
        return [unpack(row) for row in selected]
    return [dict(row) for row in db.execute("""
        SELECT group_key, status, count(*) AS count FROM backlog WHERE (? IS NULL OR group_key=?)
        GROUP BY group_key,status ORDER BY group_key,status""", (options.group, options.group))]


def summary(db):
    return json.loads(db.execute("SELECT details_json FROM index_note WHERE key='scope'").fetchone()[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="current")
    modes = parser.add_subparsers(dest="command", required=True)
    modes.add_parser("summary")
    who = modes.add_parser("use", help="read the original source point and the applicable conditions")
    who.add_argument("--source", required=True, choices=SOURCE)
    who.add_argument("--scene")
    who.add_argument("--pc", type=int)
    who.add_argument("--coordinate")
    who.add_argument("--use")
    who.add_argument("--domain")
    who.add_argument("--status")
    who.add_argument("--asset")
    who.add_argument("--role")
    who.add_argument("--limit", type=int, choices=range(1, 1001), metavar="1..1000", default=25)
    restore = modes.add_parser("restore", help="look up an old object fingerprint and the exact original-use requirements")
    restore.add_argument("old_sha256")
    restore.add_argument("--source",choices=SOURCE)
    restore.add_argument("--scene")
    restore.add_argument("--pc",type=int)
    restore.add_argument("--use")
    restore.add_argument("--asset")
    restore.add_argument("--channel")
    restore.add_argument("--old-uri")
    restore.add_argument("--limit",type=int,choices=range(1,1001),metavar="1..1000",default=25)
    asset = modes.add_parser("asset")
    asset.add_argument("source", choices=SOURCE)
    asset.add_argument("asset_key")
    obj = modes.add_parser("object")
    obj.add_argument("sha256")
    obj.add_argument("--verify", action="store_true")
    obj.add_argument("--uses", action="store_true", help="show original call samples across all sources")
    obj.add_argument("--limit-per-source", type=int, choices=range(1, 101), metavar="1..100", default=3)
    gap = modes.add_parser("backlog")
    gap.add_argument("--group", choices=("art_identity", "special_consumer"))
    gap.add_argument("--key")
    note = modes.add_parser("note", help="read a pinned cross-canvas or compatibility note")
    note.add_argument("key", choices=("image_same_canvas_comparisons", "image_restore_aliases",
                                      "r09_special_consumer_totals", "np_dialogue_voice_lookup", "r04_known_size_pairs",
                                      "r02_upgrade", "r05_resolution_remediation", "r05_package_acceptance_pins",
                                      "r10_special_consumer_totals", "r03_upgrade", "r06_package_evidence",
                                      "r11_special_consumer_totals", "r04_upgrade", "r07_package_evidence",
                                      "r05_upgrade", "r08_package_evidence", "r13_special_consumer_totals",
                                      "r13_ot_eye_registration", "r13_original_service_bindings",
                                      "r09_package_evidence", "r09_np_bg63_motion", "r09_audio_payloads", "r14_legacy_visual_restore",
                                      "r12_special_consumer_totals"))
    args = parser.parse_args()
    try:
        pointer = current_pointer() if args.version == "current" else None
        version = pointer["version"] if pointer else args.version
        if not re.fullmatch(r"r[0-9]{2,}", version):
            raise ValueError("version must be current or a local rNN directory")
    except (OSError, ValueError) as error:
        parser.error(str(error))
    with load_db(version) as db:
        if pointer:
            try:
                verify_current_scope(db, pointer)
            except ValueError as error:
                parser.error(str(error))
        if args.command == "use":
            result = rows_for_use(db, args)
        elif args.command == "restore":
            if not re.fullmatch(r"[0-9a-f]{64}",args.old_sha256.lower()):
                parser.error("restore requires a complete SHA-256")
            result = rows_for_restore(db, args)
        elif args.command == "asset":
            result = asset_info(db, args)
        elif args.command == "object":
            result = object_info(db, args.sha256.lower(), args.verify)
            if result and args.uses:
                result["original_uses_by_source"] = original_uses_for_object(
                    db, result["sha256"], args.limit_per_source)
        elif args.command == "backlog":
            if args.key and not args.group:
                parser.error("--key requires --group")
            result = backlog(db, args)
        elif args.command == "note":
            value = db.execute("SELECT details_json FROM index_note WHERE key=?", (args.key,)).fetchone()
            result = json.loads(value[0]) if value else None
        else:
            result = summary(db)
            if pointer:
                with (LIB / pointer["catalog_file"]).open("rb") as stream:
                    digest = file_digest(stream, "sha256").hexdigest()
                if digest != pointer["catalog_sha256"]:
                    parser.error("current catalog SHA-256 differs from its lock")
                result["current_pointer"] = pointer
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.command == "object" and (result is None or result.get("verified") is False):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())






