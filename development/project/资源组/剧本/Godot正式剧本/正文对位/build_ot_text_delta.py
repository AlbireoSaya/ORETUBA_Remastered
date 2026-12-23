"""Bind existing Chinese translation windows to OT source scripts omitted by the legacy scene table."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sqlite3
import sys
import unicodedata


HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[5]
SCRIPT_GROUP = HERE.parents[1]
SCOPE = HERE.parents[2] / "游戏资源库/收录范围/场景.jsonl"
INDEX = WORKSPACE / "工具/五源素材索引/asset-index.sqlite3"
OT = WORKSPACE / "工程/我们没有翅膀"
OUTPUT = HERE / "原场增量.jsonl"
RETAINED_OUTPUT = HERE / "OT既有场原样位.jsonl"


def digest(data):
    if isinstance(data, Path):
        data = data.read_bytes()
    return sha256(data).hexdigest()


def repo_path(path):
    return path.relative_to(WORKSPACE).as_posix()


def rows(path):
    with path.open(encoding="utf-8") as stream:
        yield from map(json.loads, stream)


def row_windows(path):
    offset = 0
    for lineno, line in enumerate(path.read_bytes().splitlines(keepends=True), 1):
        row = json.loads(line)
        yield row, {"lineno": lineno, "offset": offset, "length": len(line), "sha256": digest(line)}
        offset += len(line)


def extractor():
    # The original extractor imports an existing R helper through a historical E: path.
    sys.path.insert(0, str(WORKSPACE / "工程/我们没有翅膀R/工具"))
    path = OT / "工具/extract_sob0.py"
    spec = importlib.util.spec_from_file_location("g07_ot_sob0", path)
    parser = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(parser)
    return parser


def existing_retained(scene, source_record, parse):
    original = OT / "解包/SCRIPT" / scene
    packed = OT / "汉化/SCRIPT_CN" / scene
    translated = OT / "汉化/剧情汉化" / (scene + ".jsonl")
    corpus = OT / "语料/原文" / translated.name
    existing = {r["seq"] for r in rows(translated)}
    missing = [(row, window) for row, window in row_windows(corpus)
               if row["seq"] not in existing and row["kind"] != "ascii"]
    if not missing:
        return None
    source = original.read_bytes()
    assert digest(source) == source_record["sha256"]
    before, header = parse.parse_sob0(source)
    after, _header = parse.parse_sob0(packed.read_bytes())
    recovered = []
    for row, window in missing:
        seq = row["seq"]
        native, localized = before[seq], after[seq]
        assert row["kind"] == "other" and not row["sel"]
        assert (localized["addr"], localized["idx"], localized["raw"]) == (
            native["addr"], native["idx"], native["raw"]), (scene, seq)
        assert all(x.isascii() or unicodedata.category(x).startswith("P")
                   for x in unicodedata.normalize("NFKC", row["body"])), (scene, seq)
        ordinary = row["body"].endswith("$")
        recovered.append({
            **window, "seq": seq, "index": row["idx"], "kind": "narration" if ordinary else "metadata_unknown",
            "source_address": row["addr"], "source_file_address": header["header_end"] + row["addr"],
            "source_raw_sha256": digest(native["raw"]), "trim_trailing": "$" if ordinary else None,
        })
    return {
        "source": "OT", "scene": scene, "file": repo_path(corpus), "file_sha256": digest(corpus),
        "text_field": "body", "original": {"file": repo_path(original), "sha256": digest(source)},
        "localized": {"file": repo_path(packed), "sha256": digest(packed)}, "rows": recovered,
    }


def publish(path, result, verify):
    output = "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n"
                     for r in result).encode("utf-8")
    if verify:
        assert path.read_bytes() == output, path
    else:
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(output)
        temporary.replace(path)
    return digest(output)


def scene_delta(scene, source_record, parse):
    original = OT / "解包/SCRIPT" / scene
    translated = OT / "汉化/剧情汉化" / (scene + ".jsonl")
    decoded = original.read_bytes()
    assert digest(decoded) == source_record["sha256"], scene
    source_text, header = parse.parse_sob0(decoded)
    raw_corpus = OT / "语料/原文" / translated.name
    source_corpus = list(row_windows(raw_corpus))
    assert len(source_text) == len(source_corpus), scene
    result = []
    for tr, window in row_windows(translated):
        seq = tr["seq"]
        native = source_text[seq]
        entry, _ = source_corpus[seq]
        coordinate = tr["addr"], tr["idx"], tr["sel"]
        assert coordinate == (native["addr"], native["idx"], native["sel"]), (scene, seq)
        assert coordinate == (entry["addr"], entry["idx"], entry["sel"]), (scene, seq)
        kind, _speaker, _voice, body = parse.classify(native["raw"])
        assert kind == tr["kind"] and bool(tr["cn"]), (scene, seq)
        jp = body.decode("cp932", "replace")
        if tr["sel"]:
            role = "choice"
        elif kind == "dialogue":
            role = "dialogue"
        elif tr["td"]:
            assert jp.endswith("$"), (scene, seq)
            jp = jp[:-1]
            role = "narration"
        elif seq == 1 and not jp.startswith("\u3000"):
            role = "title"
        elif seq == 3 and jp.startswith("\u3000"):
            role = "summary"
        else:
            role = "metadata_unknown"
        assert jp == tr["jp"], (scene, seq)
        result.append({
            **window, "seq": seq, "index": tr["idx"], "kind": role, "source_address": tr["addr"],
            "source_file_address": header["header_end"] + tr["addr"],
            "source_raw_sha256": digest(native["raw"]),
        })

    included = {row["seq"] for row in result}
    omitted = [(row, window) for row, window in source_corpus
               if row["kind"] != "ascii" and row["seq"] not in included]
    if omitted:
        packed = OT / "汉化/SCRIPT_CN" / scene
        packed_slots, _ = parse.parse_sob0(packed.read_bytes())
        packed_locator = {"file": repo_path(packed), "sha256": digest(packed)}
        raw_file_sha = digest(raw_corpus)
        for row, window in omitted:
            seq = row["seq"]
            native = source_text[seq]
            localized = packed_slots[seq]
            assert row["kind"] == "other" and not row["sel"] and row["body"].endswith("$"), (scene, seq)
            assert all(x.isascii() or unicodedata.category(x).startswith("P")
                       for x in unicodedata.normalize("NFKC", row["body"])), (scene, seq)
            assert (localized["addr"], localized["idx"], localized["raw"]) == (
                native["addr"], native["idx"], native["raw"]), (scene, seq)
            result.append({
                **window, "seq": seq, "index": row["idx"], "kind": "narration",
                "source_address": row["addr"], "source_file_address": header["header_end"] + row["addr"],
                "source_raw_sha256": digest(native["raw"]),
                "file": repo_path(raw_corpus), "file_sha256": raw_file_sha,
                "text_field": "body", "trim_trailing": "$", "localization": "retained_in_chinese_sob",
                "localized_original": packed_locator,
            })
    result.sort(key=lambda row: row["seq"])
    assert len(result) == len({(row["source_address"], row["index"]) for row in result}), scene
    assert {row["seq"] for row in result} == {
        row["seq"] for row, _ in source_corpus if row["kind"] != "ascii"
    }, scene
    stats = Counter(row["kind"] for row in result)
    assert stats["title"] == stats["summary"] == 1 and not stats["metadata_unknown"], scene
    return {
        "source": "OT", "scene": scene, "file": repo_path(translated), "file_sha256": digest(translated),
        "original": {"file": repo_path(original), "sha256": source_record["sha256"], "coordinate": "SOB0_CODE"},
        "text_field": "cn", "source_speaker_field": "speaker", "rows": result, "counts": stats,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--verify", action="store_true")
    options = cli.parse_args()
    existing = {row["script"] + ".sob" for row in rows(SCRIPT_GROUP / "scene_ot.jsonl")}
    scope = {row["scene"] for row in rows(SCOPE) if row["source"] == "OT" and row["status"] == "selected"}
    with sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True) as con:
        intended = {scene: record for scene, raw in con.execute("select scene,record_json from scene where source='OT'")
                    if (record := json.loads(raw))["role"] == "plot" and scene in scope}
    delta = sorted(intended.keys() - existing)
    assert len(intended) == 388 and len(existing) == 367 and len(delta) == 21
    assert all(scene.startswith("s03c_") for scene in delta)
    parse = extractor()
    result = [scene_delta(scene, intended[scene], parse) for scene in delta]
    retained = [row for scene in sorted(existing) if (row := existing_retained(scene, intended[scene], parse))]
    manifest_sha256 = publish(OUTPUT, result, options.verify)
    retained_sha256 = publish(RETAINED_OUTPUT, retained, options.verify)
    counts = Counter()
    for scene in result:
        counts.update(scene["counts"])
    print(json.dumps({"scenes": len(result), "counts": counts, "manifest_sha256": manifest_sha256,
                      "retained_existing": Counter(r["kind"] for s in retained for r in s["rows"]),
                      "retained_manifest_sha256": retained_sha256}))


if __name__ == "__main__":
    main()
