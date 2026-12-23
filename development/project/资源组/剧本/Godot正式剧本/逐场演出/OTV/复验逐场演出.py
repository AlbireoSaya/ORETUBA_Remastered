"""Check every published original coordinate and representative native joins."""
import argparse
from collections import Counter
import hashlib

from 构建逐场演出 import (
    G05, ROOT, SOURCES, WORKSPACE, RELEASE, fingerprint, read, rows, stable, write,
)


def verify():
    matched = defaultdict_counter()
    scenes = {}
    references = {(row["source"], row["scene"]): row for row in rows(G05 / "逐场索引.jsonl")
                  if row["source"] in SOURCES}
    for source in SOURCES:
        directory = ROOT / source
        summary = read(directory / "摘要.json")
        assert summary["release"] == RELEASE
        for name, expected in summary["outputs_sha256"].items():
            assert fingerprint(directory / name) == expected, name
        declared = {(r["source"], r["asset_key"]) for r in rows(directory / "资源身份.jsonl")}
        asset_uses = set()
        for row in rows(directory / "逐场索引.jsonl"):
            key = source, row["scene"]
            assert key not in scenes
            source_row = references[key]
            assert row["use_policy"] == source_row["use_policy"]
            assert row["counts"]["calls"] == source_row["native_records"]
            assert row["counts"]["media_uses"] == source_row["resources"]
            assert row["counts"]["body_matches"] == source_row["body_refs"]
            for file, sha in (("path", "sha256"), ("readme", "readme_sha256")):
                assert fingerprint(directory / row[file]) == row[sha], row[file]
            scene = read(directory / row["path"])
            original = read(G05 / source_row["path"])
            raw = (WORKSPACE / scene["original_scene_reference"]["source_path"]).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == source_row["source_sha256"]
            scenes[key] = scene
            assert [call["original"] for call in scene["calls"]] == original["original"], key
            assert {r["use_id"] for r in original["resource_uses"]} == {
                r["use_id"] for call in scene["calls"] for r in call["resources"]
            } | {r["use_id"] for r in scene["unplaced_resources"]}, key
            for call in scene["calls"]:
                site = call["coordinate"]
                assert (call["source"], call["scene"]) == key
                assert hashlib.sha256(raw[site["start"]:site["end"]]).hexdigest() == site["sha256"]
                for member in call["parameters"].get("members", []):
                    start, end = member["range"]
                    assert hashlib.sha256(raw[start:end]).hexdigest() == member["sha256"]
                    matched[source]["members"] += 1
                for ref in call["resources"]:
                    if ref["asset_key"]:
                        asset_uses.add((ref["source"], ref["asset_key"]))
                if not call["operation"]["command"]:
                    raise ValueError(f"unclassified operation: {key} {site}")
                if call["operation"]["native"] == "op8" and call["original"]["items"][0]["tag"] == 255:
                    branch = call["original_control_decoding"]["jump_candidate"]
                    assert any(edge["kind"] == "local_jump_on_true" and
                               edge["target"]["offset"] == branch["raw_target"] and
                               edge["target_is_source_boundary"] for edge in call["next"]["control"])
                    matched[source]["relative_op8"] += 1
                if call["operation"]["status"] == "conditional_host_candidate":
                    assert call["unresolved"] and call["host_dispatch"]["status"] == "candidate"
                matched[source]["calls"] += 1
            assert not scene["unplaced_resources"]
            matched[source]["scenes"] += 1
        assert asset_uses == declared, source
        matched[source]["asset_keys"] = len(declared)
    assert set(references) == set(scenes)

    def at(source, scene, pc):
        document = scenes[source, scene]
        return next(call for call in document["calls"] if call["coordinate"]["start"] == pc)

    j2 = scenes["OTV", "S01_14J2"]
    assert len(j2["calls"]) == len(j2["approved_sites"]) == 11
    j2_tail = at("OTV", "S01_14J2", 18919)
    assert j2_tail["condition"]["host_gate"]["requires_cross_source_entry"]["before_ot_terminal"] == 6644
    assert j2_tail["next"]["control"][0]["target"]["scene"] == "M01_01"
    misaki = at("OTV", "M09_01", 147019)
    assert misaki["film_contracts"] == ["otv.misaki.ed"]
    assert at("OTV", "M01_01", 3216)["audio"]["play_cue"] == 13
    assert at("OTV", "M01_01", 13440)["audio"]["fade_ms_if_positive"] == 1200
    r_branch = at("OTR", "s03c_06a.tob", 1358)
    assert r_branch["next"]["control"][0]["target"]["offset"] == 14384
    assert {r["phase"] for r in at("OTR", "s03c_06a.tob", 2352)["audio"]["playlist"]} == {"intro", "loop"}
    assert at("OTR", "s03c_19a.tob", 24735)["film_contracts"] == ["otr.credits.sr_05"]
    assert any(r["literal_child"] == "SR_05" for r in at("OTR", "s03c_19a.tob", 24735)["system_service_calls"])
    refuse = at("OTR", "s03c_01d2.tob", 2077)
    assert [r["asset_key"] for r in refuse["resources"]] == ["OTR:voice.lpk:ai_5001.ogg"]
    assert at("OTR", "s03c_01d2.tob", 2140)["host_dispatch"]["step"]["wait"] == "complete"
    return {"release": RELEASE, "passed": True, "verified": matched,
            "key_cases": ["OTV_J2_same_epoch", "OTV_misaki_native_film", "OTV_BGM_cue_and_div",
                          "OTR_06A_relative_control_and_BGM_pair", "OTR_SR05_native_child",
                          "OTR_AI_5001_refusal_voice_wait"],
            "scope": "original_binary_coordinates_resource_closure_and_native_contracts"}


def defaultdict_counter():
    return {source: Counter() for source in SOURCES}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = verify()
    if args.write:
        for source in SOURCES:
            write(ROOT / source / "复验.json", stable(result) + "\n", False)
    print(stable(result))
