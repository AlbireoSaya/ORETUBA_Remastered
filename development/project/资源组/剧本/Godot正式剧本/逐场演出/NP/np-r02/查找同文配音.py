"""Report exact-text collision candidates without promoting unrelated recordings."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import sqlite3

from 核验原语音 import HERE, NP, SOURCE_DB, compact, digest, normalized, read, rows, write_artifact

SCRIPTS = NP.parents[2]


def text_hash(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def anchored_rows(scenes):
    for scene in scenes:
        text_rows = [r for r in scene["lines"] if r.get("jp")]
        for i, line in enumerate(text_rows):
            yield scene, line, [text_hash(text_rows[n]["jp"]) if 0 <= n < len(text_rows) else None
                                for n in (i - 1, i, i + 1)]


def match_same_text(missing_voice):
    np_docs = rows(SCRIPTS / "scene_np.jsonl")
    originals = {(doc["scene_id"], row["seq"]): (row, context) for doc, row, context in anchored_rows(np_docs)}
    raw_speaker = {(row["scene"], row["site"]["CODE"]): row["original_speaker"]
                   for row in rows(HERE / "原正文核对.jsonl")}
    source_calls = {}
    for use in missing_voice:
        ref = use["following_print"]["line_ref"]
        _, context = originals[(ref["scene"], ref["seq"])]
        assert context[1] == ref["jp_sha256"], use["use_id"]
        speaker = raw_speaker[(use["scene"], use["following_print"]["site"]["CODE"])]
        source_calls[use["use_id"]] = (use, speaker, context)
    searched_hashes = {context[1] for _, _, context in source_calls.values()}
    counts, matches = Counter(), defaultdict(list)
    script_paths = [SCRIPTS / f"scene_{source.lower()}.jsonl" for source in ("OT", "OTA", "OTR", "OTV")]
    for source, filename in zip(("OT", "OTA", "OTR", "OTV"), script_paths):
        for scene, line, context in anchored_rows(rows(filename)):
            if not line["voice"]:
                continue
            counts[source] += 1
            if context[1] in searched_hashes:
                matches[context[1]].append((source, scene["scene_id"], line["seq"],
                                            line["voice"], line["speaker_jp"], context))
    return source_calls, matches, counts, script_paths


def indexed_sound(sources):
    assets = defaultdict(list)
    required = {(src, normalized(voice)) for src, voice in sources}
    with sqlite3.connect(f"{SOURCE_DB.as_uri()}?mode=ro&immutable=1", uri=True) as db:
        for source, key, name, sha, entity in db.execute(
            "SELECT source,asset_key,name,raw_sha256,entity_id FROM asset WHERE kind='audio' ORDER BY source,asset_key"
        ):
            token = (source, normalized(name))
            if token in required:
                assets[token].append({"asset_key": key, "raw_sha256": sha, "entity_id": entity})
    return assets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    manifest = HERE / "原语音用点.jsonl"
    assert digest(manifest) == read(HERE / "原语音回执.json")["use_manifest_sha256"]
    print_manifest = HERE / "原正文核对.jsonl"
    assert digest(print_manifest) == read(HERE / "原成员复核.json")["print_sites_sha256"]
    missing = [r for r in rows(manifest) if not r["verified_retail_archive"] and r["following_print"]]
    source_calls, matches, counts, script_paths = match_same_text(missing)
    assets = indexed_sound((record[0], record[3]) for similar in matches.values() for record in similar)
    candidates, text_use_count, context_match_count = [], 0, 0
    for use, speaker, context in source_calls.values():
        hits = matches.get(context[1], ())
        if hits:
            text_use_count += 1
        for source, scene, lineno, voice, other_speaker, other_context in hits:
            if not speaker or speaker != other_speaker:
                continue
            overlap = sum(context[i] is not None and context[i] == other_context[i] for i in (0, 2))
            context_match_count += overlap > 0
            candidates.append({
                "np_scene": use["scene"], "np_site": use["site"], "np_use_id": use["use_id"],
                "np_requested_name": use["requested_name"], "np_print_site": use["following_print"]["site"],
                "speaker": speaker, "text_sha256": context[1], "candidate_source": source,
                "candidate_scene": scene, "candidate_line_seq": lineno, "candidate_voice": voice,
                "candidate_indexed_assets": assets[(source, normalized(voice))], "nonempty_equal_neighbors": overlap,
                "evidence_status": "same_text_same_speaker_only_original_recording_equivalence_unproven",
            })
    top = {
        "np_missing_dialogue_sites": len(source_calls),
        "source_voice_marked_lines_checked": dict(sorted(counts.items())),
        "np_sites_with_any_exact_text_match": text_use_count,
        "np_sites_with_same_text_and_same_jp_speaker": len({r["np_use_id"] for r in candidates}),
        "same_text_same_speaker_candidate_rows": len(candidates),
        "candidate_rows_with_equal_nonempty_adjacent_text": context_match_count,
        "substitutions": 0,
        "inputs": {str(path): digest(path)
                   for path in (manifest, print_manifest, SOURCE_DB, SCRIPTS / "scene_np.jsonl", *script_paths)},
    }
    top["rows_sha256"] = write_artifact("同文配音候选.jsonl", "".join(compact(r) + "\n" for r in candidates), args.write)
    out = json.dumps(top, ensure_ascii=False, indent=2) + "\n"
    print(compact({"candidate_rows": len(candidates), "candidate_call_sites": top["np_sites_with_same_text_and_same_jp_speaker"],
                   "context_neighbor_match": context_match_count,
                   "receipt_sha256": write_artifact("同文配音复核.json", out, args.write)}))


if __name__ == "__main__":
    main()
