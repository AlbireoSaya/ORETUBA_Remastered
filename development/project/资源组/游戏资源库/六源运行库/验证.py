"""Read back the local catalog and, optionally, prove every r04 file ID is shared."""
import argparse
from collections import Counter
from contextlib import closing
from hashlib import file_digest
import json
from pathlib import Path, PurePosixPath

from 查询 import LIB, load_db, object_info
from 入库实物 import PACKAGE, PCK_SHA, INDEX_SHA, digest, identity, walk

CASE_CALLS = [
    ("OT portrait", "OT", "s01_02a.sob", 40940, "5267", "image_r09"),
    ("OTA shared crop", "OTA", "13_2b", 48345, "67099", "image_r09"),
    ("NP synchronous face", "NP", "np-v101-bgi1539:data01100.arc:a02_b0", 11524, "717184", "image_r09"),
    ("OTR BGM intro", "OTR", "s03c_06a.tob", 2352, "699812", "otr_audio_original_program"),
    ("OTV SE", "OTV", "M01_01", 13223, "550830", "otv_se_program"),
    ("Prelude guarded portrait", "Prelude", "buru02.sob", 10044, None, "prelude_image_admission"),
    ("OT OP1", "OT", "s00_00.sob", 756, "4946", "film_trigger"),
    ("OTR optional subtitles", "OTR", "s03c_19a.tob", 24735, None, "film_trigger_adapter"),
]


def run(check_hardlinks, full_hash):
    result = {
        "schema": "wingless-six-source-media-library-verification/1",
        "baseline": {"pck_sha256": PCK_SHA, "image_index_sha256": INDEX_SHA},
        "local_catalog_sha256": digest(LIB / "r01/catalog.sqlite3"),
        "r04_file_identity_check_enabled": check_hardlinks,
        "local_media_full_sha_readback_enabled": full_hash,
    }
    with closing(load_db("r01")) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not list(db.execute("PRAGMA foreign_key_check"))
        objects = {r["path"]: r for r in db.execute("SELECT * FROM object")}
        assert len(objects) == 41022
        for item in objects.values():
            sha = item["sha256"]
            assert item["path"].startswith(f"objects/{sha[:2]}/{sha}.")
        actual = {file.relative_to(LIB).as_posix(): file for file in walk(LIB / "objects")}
        assert objects.keys() <= actual.keys()
        identities = set()
        source_ids = {row["object_sha256"]: row["package_path"] for row in db.execute("SELECT * FROM package_file")}
        assert len(source_ids) == len(objects)
        if check_hardlinks:
            assert digest(PACKAGE / "Wingless.pck") == PCK_SHA
        for local, row in objects.items():
            file = actual[local]
            st = file.stat()
            assert st.st_ino and st.st_size == row["bytes"]
            file_id = st.st_dev, st.st_ino
            assert file_id not in identities
            identities.add(file_id)
            if check_hardlinks:
                assert st.st_nlink >= 2 and file_id == identity(PACKAGE / source_ids[row["sha256"]])
            if full_hash:
                assert digest(file) == row["sha256"]
        result["local_unique_physical_ids"] = len(identities)
        result["confirmed_same_file_ids_with_r04"] = len(identities) if check_hardlinks else None
        result["total_logical_media_bytes"] = sum(r["bytes"] for r in objects.values())
        result["pak_path_counts"] = dict(Counter(r["kind"] for r in objects.values()))
        result["use_counts_by_source"] = {
            source: {"total": count, "with_recipe": mapped}
            for source, count, mapped in db.execute("SELECT source,COUNT(*),COUNT(recipe_id) FROM original_use GROUP BY source")
        }
        result["recipes"] = db.execute("SELECT count(*) FROM recipe").fetchone()[0]
        result["unique_objects_in_a_recipe"] = db.execute("SELECT COUNT(DISTINCT object_sha256) FROM recipe_part").fetchone()[0]
        result["sha_only_inventory_objects"] = [
            {"kind": row[0], "count": row[1]}
            for row in db.execute("""SELECT kind,COUNT(*) FROM object WHERE sha256 NOT IN
                                      (SELECT object_sha256 FROM recipe_part) GROUP BY kind""")
        ]
        result["exact_source_image_or_av_variant_conflicts"] = db.execute("""
            SELECT COUNT(*) FROM (SELECT source,scene,site_json,use_id,asset_key,role FROM original_use
            WHERE recipe_id IS NOT NULL AND asset_key IS NOT NULL AND (site_json != 'null' OR use_id IS NOT NULL)
            GROUP BY source,scene,site_json,use_id,asset_key,role HAVING COUNT(DISTINCT recipe_id)>1)""").fetchone()[0]
        assert result["exact_source_image_or_av_variant_conflicts"] == 0

        statuses = dict(db.execute("SELECT state,count(*) FROM archive_alias GROUP BY state"))
        assert statuses == {"archived_exact_hd_alias": 27, "archived_original_without_hd": 2}
        assert db.execute("""
            SELECT COUNT(*) FROM original_use u JOIN archive_alias a ON (a.source,a.asset_key)=(u.source,u.asset_key)
        """).fetchone()[0] == 0
        result["archive_only_otr"] = statuses
        variant_note = json.loads(db.execute("SELECT details_json FROM index_note WHERE key='r04_known_size_pairs'").fetchone()[0])
        result["r04_known_size_pairs"] = {key: variant_note[key] for key in ("pair_count", "ota_native_ui", "otr_legacy_restore")}
        assert result["r04_known_size_pairs"] == {"pair_count": 33, "ota_native_ui": 32, "otr_legacy_restore": 1}
        assert db.execute("""
            SELECT COUNT(*) FROM original_use WHERE status='held_no_current_consumer' AND recipe_id IS NOT NULL
        """).fetchone()[0] == 0
        result["art_backlog"] = dict(db.execute("SELECT status,count(*) FROM backlog WHERE group_key='art_identity' GROUP BY status"))
        assert result["art_backlog"] == {"no_larger_selection": 229, "resolved_shared_lr201_crop": 3}
        result["special_consumers"] = dict(db.execute("SELECT status,count(*) FROM backlog WHERE group_key='special_consumer' GROUP BY status"))
        result["case_queries"] = []
        walked = set()
        for label, source, scene, pc, uid, domain in CASE_CALLS:
            row = db.execute("""
                SELECT status,source_crop_json,geometry_json,gate_json,recipe_id
                FROM original_use WHERE source=? AND scene=? AND pc=? AND use_id IS ? AND domain=?
            """, (source, scene, pc, uid, domain)).fetchall()
            assert len(row) == 1, (source, scene, pc, uid, domain)
            status, crop, geometry, gate, recipe = row[0]
            assert recipe
            parts = [
                (slot, object_info(db, sha, True))
                for slot, sha in db.execute(
                    "SELECT slot,object_sha256 FROM recipe_part WHERE recipe_id=? ORDER BY slot", (recipe,))
            ]
            assert parts and all(obj["verified"] for _, obj in parts)
            walked.update(obj["sha256"] for _, obj in parts)
            record = {"label": label, "source": source, "scene": scene, "pc": pc, "use_id": uid,
                      "domain": domain, "status": status, "crop": json.loads(crop),
                      "geometry": json.loads(geometry), "gate": json.loads(gate), "parts": parts}
            if label == "OTA shared crop":
                assert record["crop"]["atlas_region_xywh"] == [0, 10, 1072, 1200]
                assert record["crop"]["filter_clip"]
            if label == "NP synchronous face":
                assert record["crop"]["source_rect_raster_exact"] == [720, 0, 600, 570]
            if label == "OTR optional subtitles":
                assert record["gate"]["profile"] == {"credits_presentation": "subtitled_mp4"}
            result["case_queries"].append(record)
        result["sample_payload_checks"] = len(walked)
        result["negative_query"] = db.execute("""
            SELECT COUNT(*) FROM original_use WHERE source='NP' AND use_id='717184' AND pc=11525
        """).fetchone()[0]
        assert result["negative_query"] == 0
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-r04-hardlinks", action="store_true")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--receipt", help="new base filename in the library r01 directory")
    args = parser.parse_args()
    checked = run(args.with_r04_hardlinks, args.full)
    out = json.dumps(checked, ensure_ascii=False, indent=2) + "\n"
    if args.receipt:
        basename = PurePosixPath(args.receipt)
        if len(basename.parts) != 1 or basename.suffix != ".json" or "\\" in args.receipt:
            parser.error("--receipt must be a local JSON filename")
        with (LIB / "r01" / basename).open("x", encoding="utf-8") as stream:
            stream.write(out)
    print(json.dumps({key: value for key, value in checked.items() if key != "case_queries"}, ensure_ascii=False))





