"""Recover three stock Chapter 1 image references missed by the literal key join."""
from contextlib import closing

from compare_release import Audit, INSTALLED, OUT, PROJECT, R05, ROOT, read, require, sha, sqlite3, write


DIRECT = "presentation-visual-chapter01-v2.json"
PICTURES = "presentation-visual-chapter01-media-v2.json"
OT = PROJECT / "资源组/剧本/Godot正式剧本/逐场演出/OT/各场"
LOCATIONS = (
    ("s01_01a.sob", 772, 628, 4966, "OT:PIC.LPK/ef05a.elg", "consumer_uses_prepared_original"),
    ("s01_02a.sob", 12868, 12868, 5088, "OT:PIC.LPK/ec28.elg", "build_profile_pc_qualified_lookup_key"),
    ("s01_02a.sob", 13028, 13028, 5090, "OT:PIC.LPK/bg43.elg", "build_profile_pc_qualified_lookup_key"),
)


def main():
    active = read(INSTALLED / DIRECT)
    descriptors = read(INSTALLED / PICTURES)["assets"]
    result = []
    with closing(sqlite3.connect((R05 / "catalog.sqlite3").as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        audit = Audit(db)
        for scene, consumer_pc, source_pc, use_id, asset_key, basis in LOCATIONS:
            active_scene, = (s for s in active["scenes"] if s["scene"] == scene)
            installed_anchor, item = next((slot["anchor"], a) for slot in active_scene["before"] for a in slot["actions"]
                                          if a["origin"]["site"]["offset"] == consumer_pc and a["args"].get("asset_key"))
            product_key = item["args"]["asset_key"]
            expected_key = asset_key if consumer_pc != source_pc else f"{asset_key}@{source_pc}"
            require(product_key == expected_key, item)
            descriptor = descriptors[product_key]
            stock_file = INSTALLED / descriptor["files"]["main"].removeprefix("res://")
            require(sha(stock_file) == stock_file.stem, stock_file)
            source_path = OT / f'{scene.removesuffix(".sob")}.json'
            source = read(source_path)
            producer, = (c for c in source["calls"] if c["pc"] == source_pc)
            consumer, = (c for c in source["calls"] if c["pc"] == consumer_pc)
            usage, = (x for x in source["asset_uses"] if x["use_id"] == use_id)
            require(usage["key"] == asset_key and usage["site"] == source_pc and use_id in producer["use_ids"], usage)
            if consumer_pc != source_pc:
                require(producer["performance"]["operation"] == "background.prepare_named" and
                        consumer["performance"]["operation"] == "picture.present" and "use_ids" not in consumer, consumer)
                require(producer["next_line_by_address"] == consumer["next_line_by_address"] == installed_anchor, consumer)
            else:
                require(consumer["next_line_by_address"] == installed_anchor, consumer)
            call = audit.call(f"index:{use_id}")
            target = audit.target(call)
            require((target["source"], target["scene"], target["pc"], target["asset_key"],
                     target["use_id"], target["selection_status"]) ==
                    ("OT", scene, source_pc, asset_key, use_id, "selected_hd"), target)
            for part in target["parts"].values():
                target_file = R05 / part["r05_relative_path"]
                require(sha(target_file) == part["sha256"], target_file)
            result.append({
                "binding_basis": basis, "scene": scene, "installed_anchor": installed_anchor,
                "installed_action_field": [DIRECT, item["id"], "args", "asset_key"],
                "installed_asset_field": [PICTURES, "assets", product_key],
                "installed_action_args": item["args"], "installed_payload": descriptor,
                "installed_payload_sha256": stock_file.stem,
                "original_evidence_relative_path": source_path.relative_to(ROOT).as_posix(),
                "original_evidence_sha256": sha(source_path),
                "original_execution_bytes_sha256": source["source_sha256"],
                "original_resource_use": usage, "original_load_call": producer,
                "original_consumer_call": consumer, "r05_target": target,
                "candidate_projection_for_direct_host": None,
            })
        s02 = read(OT / "s01_02a.json")
        middle, = (c for c in s02["calls"] if c["pc"] == 12956)
        se = audit.target(audit.call("index:5089"))
        require(middle["use_ids"] == [5089] and se["asset_key"] == "OT:SE.LPK/se809.ogg", middle)
    write(OUT / "首章三处原位补证.json", {
        "schema": "wingless-build16-r05-chapter-site-identity-supplement/1",
        "installed_manifest_sha256": {name: sha(INSTALLED / name) for name in (DIRECT, PICTURES)},
        "prior_literal_site_key_unjoined": 3, "source_evidence_resolved": 3,
        "direct_candidates_rebuilt_or_executed_here": 0,
        "mappings": result, "preserved_12956_sound_between_shots": {"original_call": middle, "r05_target": se},
    })


if __name__ == "__main__":
    main()

