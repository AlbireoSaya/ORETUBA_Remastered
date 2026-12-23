"""Read candidate Ogg variants with one source identity and compare playback evidence."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import json
import runpy
import sqlite3
import sys

from materialize import HERE, OT_ASSETS, check, file_sha, source_catalog


def audio_groups(db):
    db.execute("PRAGMA temp_store=MEMORY")
    encoded_variants = [row[0] for row in db.execute("""
        SELECT a.source_entity_id
        FROM asset_alias a JOIN asset_call c USING(source,asset_key) JOIN asset_part p USING(canonical_id)
        WHERE a.kind='audio' AND a.source_entity_id IS NOT NULL
        GROUP BY a.source_entity_id HAVING count(DISTINCT p.object_id)>1
    """)]
    groups = defaultdict(list)
    if not encoded_variants:
        return groups
    parameters = ",".join("?" for _ in encoded_variants)
    rows = db.execute(f"""
        SELECT source_entity_id,source,asset_key,original_asset_json
        FROM asset_alias WHERE kind='audio' AND source_entity_id IN ({parameters})
        ORDER BY source_entity_id,source,asset_key
    """, encoded_variants).fetchall()
    for entity, source, key, native in rows:
        source_record = json.loads(native)
        playback = {k: source_record.get(k) for k in (
            "loop_enabled", "loops", "trim_start", "trim_end", "playback_metadata")}
        for obj, relative, sha, size, fmt in db.execute("""
            SELECT DISTINCT o.object_id,o.relative_path,o.byte_sha256,o.bytes,o.format
            FROM asset_call c INDEXED BY call_alias JOIN asset_part p USING(canonical_id)
            JOIN media_object o USING(object_id) WHERE c.source=? AND c.asset_key=?
            ORDER BY o.relative_path
        """, (source, key)):
            groups[entity].append({
                "source": source, "asset_key": key, "object_id": obj, "relative_path": relative,
                "sha256": sha, "bytes": size, "format": fmt, "original_playback_metadata": playback,
            })
    return groups


def ogg_data_signature(data):
    """Hash complete Ogg pages modulo stream serial and their checksums."""
    digest = hashlib.sha256()
    pos = 0
    pages = 0
    while pos < len(data):
        check(data[pos:pos + 5] == b"OggS\0" and pos + 27 <= len(data), "Malformed Ogg page")
        segment_end = pos + 27 + data[pos + 26]
        end = segment_end + sum(data[pos + 27:segment_end])
        check(segment_end <= len(data) and end <= len(data), "Truncated Ogg page")
        digest.update(data[pos:pos + 14])
        digest.update(bytes(4))
        digest.update(data[pos + 18:pos + 22])
        digest.update(bytes(4))
        digest.update(data[pos + 26:end])
        pages += 1
        pos = end
    check(pages > 0, "Missing Ogg page")
    return {"pages": pages, "ogg_sha256_without_serial_and_crc": digest.hexdigest()}


def read_audio_functions():
    sys.path.insert(0, str(OT_ASSETS))
    return runpy.run_path(str(OT_ASSETS / "build_ot_assets.py"))


def ogg_pcm_population(version, db, workers):
    """Reuse original PCM fingerprints and decode files without a complete index proof."""
    db.execute("PRAGMA temp_store=MEMORY")
    objects = dict(db.execute("SELECT object_id,relative_path FROM media_object WHERE format='ogg'"))
    evidence = defaultdict(set)
    fields = ("pcm_format", "pcm_sha256", "sample_rate", "samples", "channel_layout")
    for obj, *values in db.execute("""
        SELECT DISTINCT c.canonical_id,
          json_extract(a.original_asset_json,'$.pcm_format'),json_extract(a.original_asset_json,'$.pcm_sha256'),
          json_extract(a.original_asset_json,'$.sample_rate'),json_extract(a.original_asset_json,'$.samples'),
          json_extract(a.original_asset_json,'$.channel_layout')
        FROM asset_call c JOIN asset_alias a USING(source,asset_key)
        JOIN media_object m ON m.object_id=c.canonical_id
        WHERE m.format='ogg' AND json_extract(a.original_asset_json,'$.pcm_sha256') IS NOT NULL
    """):
        if None not in values:
            evidence[obj].add(tuple(values))
    usable_index = {obj: next(iter(proofs)) for obj, proofs in evidence.items() if len(proofs) == 1}
    require_decode = sorted(objects.keys() - usable_index.keys())
    identity = read_audio_functions()["audio_identity"]
    def decode(obj):
        signal = identity(version / objects[obj])
        return obj, tuple(signal[k] for k in fields)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        observed = dict(pool.map(decode, require_decode))
    variants = defaultdict(list)
    for obj, signal in (usable_index | observed).items():
        variants[signal].append(obj)
    groups = {frozenset(members) for members in variants.values() if len(members) > 1}
    return groups, {
        "ogg_physically_present": len(objects), "ogg_original_pcm_fingerprints_reused": len(usable_index),
        "ogg_without_unique_indexed_pcm_decoded": len(observed), "equal_pcm_ogg_groups": len(groups),
    }


def ogg_inventory(version, db, workers):
    objects = db.execute("""
        SELECT object_id,relative_path,byte_sha256,bytes
        FROM media_object WHERE format='ogg' ORDER BY object_id
    """).fetchall()

    def identity(row):
        obj, relative, expected_sha, size = row
        raw = (version / relative).read_bytes()
        check(len(raw) == size and hashlib.sha256(raw).hexdigest() == expected_sha,
              f"Audio candidate drift {obj}")
        return ogg_data_signature(raw)["ogg_sha256_without_serial_and_crc"], row

    signatures = defaultdict(list)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for key, row in pool.map(identity, objects):
            signatures[key].append(row)
    groups = {}
    for key, candidates in signatures.items():
        if len(candidates) < 2:
            continue
        aliases = []
        for obj, relative, sha, size in candidates:
            origins = db.execute("""
                SELECT DISTINCT a.source,a.asset_key,a.source_entity_id,a.original_asset_json
                FROM asset_call c INDEXED BY call_canonical JOIN asset_alias a USING(source,asset_key)
                WHERE c.canonical_id=? ORDER BY a.source,a.asset_key
            """, (obj,)).fetchall()
            check(origins, f"No original alias for physical Ogg {obj}")
            for source, asset_key, entity, native in origins:
                asset = json.loads(native)
                playback = {k: asset.get(k) for k in (
                    "loop_enabled", "loops", "trim_start", "trim_end", "playback_metadata")}
                aliases.append({
                    "source": source, "asset_key": asset_key, "source_entity_id": entity,
                    "object_id": obj, "relative_path": relative, "sha256": sha, "bytes": size,
                    "format": "ogg", "original_playback_metadata": playback,
                })
        groups[key] = aliases
    return groups, {"checked_ogg_physical_files": len(objects),
                    "checked_ogg_physical_bytes": sum(row[3] for row in objects),
                    "equal_serial_normalized_ogg_groups": len(groups)}


def compare(version, groups, *, check_serial_only=False):
    functions = read_audio_functions()
    identity, ogg_info = functions["audio_identity"], functions["ogg_info"]
    results = []
    for key, aliases in groups.items():
        objects = {row["object_id"]: row for row in aliases}
        timeline = {}
        stream_signatures = {}
        for obj, row in objects.items():
            check(row["format"] == "ogg", f"Unsupported audio comparison {obj}")
            path = version / row["relative_path"]
            check(file_sha(path) == row["sha256"], f"Audio candidate drift {obj}")
            pcm = identity(path)
            raw = path.read_bytes()
            metadata = ogg_info(raw)
            if check_serial_only:
                stream_signatures[obj] = ogg_data_signature(raw)
            fields = ["pcm_format", "pcm_sha256", "samples", "sample_rate", "channel_layout"]
            timeline[obj] = {**{name: pcm[name] for name in fields}, **metadata["bindings"]}
        signals = {json.dumps(item, sort_keys=True) for item in timeline.values()}
        source_playback = {json.dumps(row["original_playback_metadata"], sort_keys=True) for row in aliases}
        chosen = min(objects, key=lambda obj: (objects[obj]["bytes"], objects[obj]["sha256"]))
        equivalent = len(signals) == len(source_playback) == 1
        serial_only = False
        if check_serial_only and len(signals) == 1:
            tags = {json.dumps(x, sort_keys=True) for x in stream_signatures.values()}
            actual = [row["original_playback_metadata"] for row in aliases]
            maps = {json.dumps({**entry, "playback_metadata": entry["playback_metadata"] or {}}, sort_keys=True)
                    for entry in actual}
            serial_only = (len(tags) == len(maps) == 1 and
                           all(entry["playback_metadata"] in (None, {}) for entry in actual))
            equivalent |= serial_only
        bytes_skipped = sum(row["bytes"] for row in objects.values()) - objects[chosen]["bytes"]
        reason = "byte_variants_playback_equivalent" if equivalent else "preserve_original_playback_metadata"
        from_inventory = all("source_entity_id" in row for row in aliases)
        result = {
            "source_entity_id": None if from_inventory else key,
            "aliases": aliases, "decoded_playback_by_object": timeline,
            "status": "ogg_stream_serial_only_and_empty_playback_metadata" if serial_only else reason,
            "proposed_shared_object": chosen if equivalent else None,
            "bytes_potentially_avoided": bytes_skipped if equivalent else 0,
        }
        if check_serial_only:
            result["encoded_pages_by_object"] = stream_signatures
        if from_inventory:
            result["ogg_sha256_without_serial_and_crc"] = key
        results.append(result)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=["r01", "r03"])
    args = parser.parse_args()
    version = HERE / args.version
    database = version / "catalog.sqlite3"
    sha = file_sha(database)
    published = json.loads((version / "verification.json").read_bytes())
    check(sha == published["catalog_sha256"], "Frozen candidate SHA-256 drift")
    with closing(sqlite3.connect(source_catalog.readonly(database), uri=True)) as db:
        groups = audio_groups(db)
    results = compare(version, groups, check_serial_only=args.version == "r03")
    print(json.dumps({
        "catalog_sha256": sha, "compared_groups": len(results),
        "equivalent_groups": sum(row["proposed_shared_object"] is not None for row in results),
        "bytes_potentially_avoided": sum(row["bytes_potentially_avoided"] for row in results),
        "groups": results,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
