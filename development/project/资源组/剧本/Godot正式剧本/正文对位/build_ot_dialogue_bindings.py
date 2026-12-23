"""Resolve name display and source voice use for the 21 restored OT modules."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
import sqlite3

from build_ot_text_delta import HERE, INDEX, OUTPUT as DELTA, SCRIPT_GROUP, WORKSPACE, digest, extractor, repo_path, rows


OUTPUT = HERE / "OT增量台词附属.jsonl"
NAMES = WORKSPACE / "工程/我们没有翅膀R/参照/中日对照表.json"


def speaker_map():
    result = defaultdict(dict)
    legacy = SCRIPT_GROUP / "scene_ot.jsonl"
    for scene in rows(legacy):
        for line in scene["lines"]:
            if line["speaker_jp"] and line["speaker"]:
                result[line["speaker_jp"]].setdefault(
                    line["speaker"], {"file": repo_path(legacy), "scene_id": scene["scene_id"],
                                      "seq": line["seq"], "field": "speaker"})
    return result


def lookup_names(catalog):
    # This approved reference contributes only individual speaker names.
    result = defaultdict(dict)
    for i, row in enumerate(json.loads(catalog.read_bytes())):
        if row.get("speaker") and row.get("speaker_cn"):
            result[row["speaker"]].setdefault(row["speaker_cn"], f"/{i}/speaker_cn")
    return result


def dialogue_use_points(con, scene):
    result = {}
    for use_id, site_raw, key, status, resolved, record in con.execute(
        """select use_id,site_json,asset_key,status,resolved,record_json from asset_use
           where source='OT' and scene=? and kind='audio'""", (scene,),
    ):
        evidence = json.loads(record)
        if evidence.get("role") == "dialogue_voice":
            site = json.loads(site_raw)
            assert (site, key) not in result
            result[site, key] = {"use_id": use_id, "site": site, "asset_key": key, "status": status,
                                 "resolved": bool(resolved), "gate": evidence["condition"],
                                 "call": evidence["call"], "detail": evidence["detail"],
                                 "evidence": evidence["evidence"]}
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    names = speaker_map()
    d3 = lookup_names(NAMES)
    parse = extractor()
    manifest = SCRIPT_GROUP.parent / "游戏资源库/原始媒体/manifest.jsonl"
    available = {(row["source"], row["asset_key"]) for row in rows(manifest) if row["status"] == "available"}
    grouped = []
    proof_counts = Counter()
    with closing(sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True)) as con:
        for scene in rows(DELTA):
            native_path = WORKSPACE / scene["original"]["file"]
            raw = native_path.read_bytes()
            assert digest(raw) == scene["original"]["sha256"]
            slots, _info = parse.parse_sob0(raw)
            translation = list(rows(WORKSPACE / scene["file"]))
            voices = dialogue_use_points(con, scene["scene"])
            for link in scene["rows"]:
                if link["kind"] != "dialogue":
                    continue
                ordinal = link["seq"]
                native = slots[ordinal]
                source_text = translation[link["lineno"] - 1]
                assert source_text["seq"] == ordinal and digest(native["raw"]) == link["source_raw_sha256"]
                raw_header = native["raw"].split(b"$&", 1)[0].decode("cp932")
                assert raw_header.startswith("#")
                speaker, _slash, voice_id = raw_header[1:].partition("\\")
                if (speaker, voice_id) != (source_text["speaker"], source_text["voice"]):
                    proof_counts["cp932_header_repairs"] += 1
                if names[speaker]:
                    (speaker_cn, reference), = names[speaker].items()
                    proof_counts["curated_name"] += 1
                else:
                    (speaker_cn, pointer), = d3[speaker].items()
                    reference = {"file": repo_path(NAMES), "json_pointer": pointer, "scope": "individual_display_name"}
                    proof_counts["reference_name"] += 1
                voice = None
                if voice_id:
                    key = "OT:VOICE.LPK/" + voice_id.lower() + ".ogg"
                    voice = {"voice_id": voice_id, **voices[native["addr"] + 4, key]}
                    assert voice["resolved"] and ("OT", key) in available
                    proof_counts["exact_voice_use"] += 1
                grouped.append({"source": "OT", "scene": scene["scene"], "seq": ordinal,
                                "source_address": native["addr"], "index": link["index"],
                                "speaker_jp": speaker, "speaker_cn": speaker_cn, "speaker_proof": reference,
                                "voice": voice})
    assert len(grouped) == 1487 and proof_counts["exact_voice_use"] == 868
    target, = (row for row in grouped if row["scene"] == "s03c_01a.sob" and row["seq"] == 48)
    assert target["source_address"] == 2524 and target["voice"]["use_id"] == 44319
    assert target["voice"]["site"] == 2528 and target["voice"]["voice_id"] == "AI_1002"
    data = "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in grouped).encode("utf-8")
    if args.verify:
        assert OUTPUT.read_bytes() == data
    else:
        temporary = OUTPUT.with_suffix(".tmp")
        temporary.write_bytes(data)
        temporary.replace(OUTPUT)
    print(json.dumps({"dialogue": len(grouped), "proof_counts": proof_counts,
                      "sha256": digest(data), "sample": target}, ensure_ascii=False))


if __name__ == "__main__":
    main()
