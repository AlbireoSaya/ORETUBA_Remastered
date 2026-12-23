"""Verify OTA image-call origins against the normal r07 dispatch and source LPKs.

This script reads all source evidence in place, decodes ELG members in memory,
and writes only origin-overlay.json and verification.json beside this file.
It never invokes the bulk LPK extractor and never writes/copies media payloads.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import mmap
import os
import runpy
import sqlite3
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterator


sys.dont_write_bytecode = True

SCHEMA = "ota-original-elg-origin-overlay/1"
EXPECTED_CATALOG_SHA256 = "d7c9627a1814d8cd97f7711d4f74325b57911a34f8034acdd2208205f84819b9"
EXPECTED_USE_COUNT = 8799
EXCLUDED_LAG_USE_ID = 83804


def find_project_root() -> Path:
    for candidate in Path(__file__).resolve().parents:
        if (candidate / ".git").exists() and (candidate / "工程").is_dir():
            return candidate
    raise RuntimeError("Cannot locate Galgame project root from this package")


ROOT = find_project_root()
PACKAGE = Path(__file__).resolve().parent
PROJECT = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
CATALOG_DIR = PROJECT / "资源组" / "游戏资源库" / "五源定稿候选" / "统一取件-r07"
CATALOG = CATALOG_DIR / "catalog.sqlite3"
CATALOG_MANIFEST = CATALOG_DIR / "manifest.json"
SOURCE_DIR = PROJECT / "资源组" / "剧本" / "Godot正式剧本" / "逐场演出" / "OTA" / "ota-reading-r07"
LPK_READER = ROOT / "工具" / "lucifen" / "Lucifen-Tools" / "lpk_extractor.py"
ELG_READER = ROOT / "工具" / "lucifen" / "Lucifen-Tools" / "elg2png.py"
LPK_KEYS = ROOT / "工具" / "lucifen" / "Lucifen-Tools" / "LPK-Keys.json"


def load_readers() -> tuple[dict[str, Any], type]:
    lpk = runpy.run_path(str(LPK_READER), run_name="ota_origin_lpk_reader")
    elg = runpy.run_path(str(ELG_READER), run_name="ota_origin_elg_reader")
    return lpk, elg["Reader"]


def open_readonly_db() -> sqlite3.Connection:
    uri = CATALOG.resolve().as_uri() + "?mode=ro&immutable=1"
    db = sqlite3.connect(uri, uri=True)
    db.row_factory = sqlite3.Row
    return db


def json_load(value: str | None) -> Any:
    return None if value is None else json.loads(value)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def walk_dicts(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk_dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_dicts(child)


def load_r07_and_calls() -> tuple[dict[str, Any], list[dict[str, Any]], dict[int, dict[str, Any]]]:
    manifest = json.loads(CATALOG_MANIFEST.read_text(encoding="utf-8"))
    if manifest.get("version") != "统一取件-r07" or manifest.get("catalog_sha256") != EXPECTED_CATALOG_SHA256:
        raise AssertionError("r07 identity differs from the fixed task baseline")
    if not CATALOG.is_file():
        raise FileNotFoundError(CATALOG)

    db = open_readonly_db()
    try:
        rows = [dict(row) for row in db.execute(
            """SELECT call_id,source,scene,site_json,pc,use_id,asset_key,kind,role,
                      selection_status,original_ref_json,geometry_json
               FROM asset_call
               WHERE source='OTA' AND kind='image' AND geometry_json IS NOT NULL
                 AND json_extract(geometry_json,'$.native_origin') IS NULL
               ORDER BY use_id"""
        )]
        all_by_use = {int(row["use_id"]): row for row in rows if row["use_id"] is not None}
        lag = all_by_use.get(EXCLUDED_LAG_USE_ID)
        if lag is None or lag["asset_key"] != "ota:sys.lpk:logo.lag":
            raise AssertionError("expected single OTA logo LAG use_id=83804 was not found")
        eligible = [row for row in rows if int(row["use_id"]) != EXCLUDED_LAG_USE_ID]
        if len(rows) != EXPECTED_USE_COUNT + 1 or len(eligible) != EXPECTED_USE_COUNT:
            raise AssertionError(f"unexpected null-origin call counts: rows={len(rows)}, eligible={len(eligible)}")
        if len({int(row["use_id"]) for row in eligible}) != EXPECTED_USE_COUNT:
            raise AssertionError("eligible use_id values are not unique")
        lag_geometry = json.loads(lag["geometry_json"])
        if "native_origin" in lag_geometry:
            raise AssertionError("LAG is not expected to have an ELG native_origin field")
        return manifest, eligible, all_by_use
    finally:
        db.close()


def verify_normal_dispatch(eligible: list[dict[str, Any]]) -> dict[str, Any]:
    """Bind every eligible use_id to the frozen OTA normal source dispatch records."""
    index_path = SOURCE_DIR / "逐场索引.jsonl"
    index_bytes = index_path.read_bytes()
    index_rows = [json.loads(line) for line in index_bytes.splitlines() if line.strip()]
    ota_rows = [row for row in index_rows if row.get("source") == "OTA"]
    if len(ota_rows) != 187:
        raise AssertionError(f"expected 187 OTA indexed machine scenes, found {len(ota_rows)}")

    dispatch: dict[int, dict[str, Any]] = {}
    scene_hashes: dict[str, str] = {}
    file_bytes = 0
    for entry in ota_rows:
        path = SOURCE_DIR / entry["machine"]
        raw = path.read_bytes()
        file_bytes += len(raw)
        actual_sha = sha256(raw)
        if actual_sha != entry["machine_sha256"]:
            raise AssertionError(f"r07 machine digest mismatch: {entry['machine']}")
        doc = json.loads(raw)
        scene = str(doc.get("scene", entry["scene"]))
        original_hash = (doc.get("original_scene") or {}).get("source_sha256")
        if scene != entry["scene"] or original_hash != entry["original_sha256"]:
            raise AssertionError(f"normal dispatch scene identity mismatch: {entry['machine']}")
        scene_hashes[scene] = original_hash
        for item in walk_dicts(doc):
            if (item.get("source") != "OTA" or item.get("kind") != "image" or
                    item.get("use_id") is None or item.get("asset_key") is None):
                continue
            use_id = int(item["use_id"])
            fact = {
                "source": "OTA",
                "scene": item.get("scene", scene),
                "site": item.get("site"),
                "asset_key": item.get("asset_key"),
                "role": item.get("role"),
                "kind": item.get("kind"),
            }
            previous = dispatch.get(use_id)
            if previous is not None and previous != fact:
                raise AssertionError(f"conflicting normal dispatch records for use_id={use_id}")
            dispatch[use_id] = fact

    eligible_ids = {int(row["use_id"]) for row in eligible}
    missing = sorted(eligible_ids - dispatch.keys())
    if missing:
        raise AssertionError(f"normal source dispatch is missing {len(missing)} eligible use IDs; first={missing[:8]}")
    compared = 0
    for row in eligible:
        use_id = int(row["use_id"])
        machine = dispatch[use_id]
        ref = json.loads(row["original_ref_json"])
        expected_site = json.loads(row["site_json"])
        fact = (machine["source"], machine["scene"], machine["site"], machine["asset_key"], machine["role"])
        expected = (row["source"], row["scene"], expected_site, row["asset_key"], row["role"])
        if fact != expected:
            raise AssertionError(f"normal use-point mismatch at use_id={use_id}: {fact!r} != {expected!r}")
        if ref.get("source") != "OTA" or ref.get("scene") != row["scene"] or ref.get("site") != expected_site:
            raise AssertionError(f"original_ref anchor mismatch at use_id={use_id}")
        if ref.get("source_sha256") != scene_hashes.get(row["scene"]):
            raise AssertionError(f"original script SHA anchor mismatch at use_id={use_id}")
        compared += 1

    return {
        "source_index": str(index_path.relative_to(ROOT)),
        "source_index_sha256": sha256(index_bytes),
        "machine_scene_count": len(ota_rows),
        "machine_scene_bytes_read": file_bytes,
        "machine_scenes_sha256_verified": len(ota_rows),
        "eligible_call_anchors_matched": compared,
        "eligible_use_ids": len(eligible_ids),
        "dispatch_resource_ids_observed": len(dispatch),
        "statement": "All eligible use_id/source/scene/site/asset_key/role fields match the frozen OTA normal resource dispatch, and original_ref source SHA matches each indexed source script.",
    }


def load_afterstory_aux_keys() -> dict[str, tuple[int, int]]:
    # This project utility file is a JSON object-member fragment without outer braces.
    source_text = LPK_KEYS.read_text(encoding="utf-8")
    try:
        config = json.loads(source_text)
    except json.JSONDecodeError:
        config = json.loads("{" + source_text + "}")
    known = config["LPK-Keys"]["KnownKeys"]["Ore-tachi ni Tsubasa wa Nai AfterStory"]
    return {name.upper(): (int(row["Key1"]), int(row["Key2"])) for name, row in known.items()}


def derive_lpk_keys(path: Path, aux: tuple[int, int], lpk: dict[str, Any]) -> tuple[int, int]:
    stem = os.path.splitext(os.path.basename(str(path)))[0]
    name_bytes = stem.encode("cp932", errors="ignore")
    k1, k2 = lpk["BASE_KEY1"], lpk["BASE_KEY2"]
    for i, byte in enumerate(name_bytes):
        k1 ^= name_bytes[len(name_bytes) - 1 - i]
        k2 ^= byte
        k1 = lpk["rotr32"](k1, 7)
        k2 = lpk["rotl32"](k2, 7)
    return k1 ^ aux[0], k2 ^ aux[1]


def parse_archive_index(mm: mmap.mmap, path: Path, aux: tuple[int, int], lpk: dict[str, Any]) -> dict[str, Any]:
    k1, k2 = derive_lpk_keys(path, aux, lpk)
    if struct.unpack_from("<I", mm, 0)[0] != 0x314B504C:
        raise AssertionError(f"not an LPK1 source archive: {path.name}")
    header_x = struct.unpack_from("<I", mm, 4)[0] ^ k2
    flags = (header_x >> 24) & 0xFF
    table_size = header_x & 0xFFFFFF
    if flags & lpk["ALIGNED_OFFSET"]:
        table_size = (table_size << 11) - 8
    if table_size < 12 or 8 + table_size > len(mm):
        raise AssertionError(f"invalid decoded table range in {path.name}: {table_size}")
    table = bytearray(mm[8:8 + table_size])
    lpk["decrypt_table"](table, k2, lpk["ROTATE_PATTERN"])
    off = 0
    file_count = struct.unpack_from("<I", table, off)[0]
    off += 4
    prefix_len = table[off]
    off += 1
    prefix = bytes(table[off:off + prefix_len])
    off += prefix_len
    offset_width = 4 if table[off] != 0 else 2
    off += 1
    letter_table_len = struct.unpack_from("<I", table, off)[0]
    off += 4
    entries_off = off + letter_table_len
    entry_size = 13 if flags & lpk["IS_COMPRESSED"] else 9
    indexed = lpk["traverse_index"](table, off, offset_width, entries_off, entry_size)
    if len(indexed) != file_count:
        raise AssertionError(f"LPK table file count mismatch in {path.name}: {file_count} != {len(indexed)}")

    entries: dict[str, dict[str, Any]] = {}
    for entry_pos, member in indexed:
        pos = entry_pos
        entry_flags = 0
        if entry_size & 1:
            entry_flags = table[pos]
            pos += 1
        offset = struct.unpack_from("<I", table, pos)[0]
        pos += 4
        if flags & lpk["ALIGNED_OFFSET"]:
            offset <<= 11
        size_comp = struct.unpack_from("<I", table, pos)[0]
        pos += 4
        size_orig = size_comp
        if flags & lpk["IS_COMPRESSED"]:
            size_orig = struct.unpack_from("<I", table, pos)[0]
        normalized = member.replace("\\", "/").casefold()
        if normalized in entries:
            raise AssertionError(f"duplicate LPK member name in {path.name}: {member}")
        entries[normalized] = {
            "name": member,
            "entry_flags": entry_flags,
            "offset": offset,
            "size_comp": size_comp,
            "size_orig": size_orig,
        }
    return {
        "path": path,
        "flags": flags,
        "table_bytes": table_size,
        "file_count": file_count,
        "prefix": prefix,
        "entries": entries,
        "k1": k1,
        "k2": k2,
    }


def read_source_header(mm: mmap.mmap, alias: dict[str, Any], archive: dict[str, Any], lpk: dict[str, Any], elg_reader: type) -> dict[str, Any]:
    path = Path(alias["locator"]["archive"])
    member = str(alias["locator"]["entry"])
    entry = archive["entries"].get(member.replace("\\", "/").casefold())
    if entry is None:
        raise AssertionError(f"original LPK member not found: {path.name}/{member}")
    prefix = archive["prefix"]
    stored_bytes = entry["size_comp"] - len(prefix)
    if stored_bytes < 0:
        raise AssertionError(f"LPK member smaller than table prefix: {path.name}/{member}")
    if (entry["offset"] != int(alias["storage_offset"]) or
            stored_bytes != int(alias["storage_bytes"]) or
            entry["size_comp"] != int(alias["raw_bytes"])):
        raise AssertionError(f"r07 locator does not match actual LPK table entry: {path.name}/{member}")

    body = bytearray(mm[entry["offset"]:entry["offset"] + stored_bytes])
    if len(body) != stored_bytes:
        raise AssertionError(f"short LPK member read: {path.name}/{member}")
    if archive["flags"] & lpk["IS_COMPRESSED"]:
        body = lpk["lzss_decompress"](bytes(body), entry["size_orig"])
    if archive["flags"] & lpk["IS_ENCRYPTED2"]:
        lpk["decrypt_content_2_full"](body, lpk["CONTENT_XOR"])
    if archive["flags"] & lpk["IS_ENCRYPTED1"]:
        lpk["decrypt_content_1_first_256"](body, archive["k1"], lpk["ROTATE_PATTERN"])
    raw = prefix + bytes(body)
    raw_sha = sha256(raw)
    if len(raw) != int(alias["raw_bytes"]) or raw_sha != alias["raw_sha256"]:
        raise AssertionError(f"decoded source payload differs from original alias evidence: {path.name}/{member}")
    reader = elg_reader(raw)
    reader.read_header()
    origin = [int(reader.offset_x), int(reader.offset_y)]
    native_size = [int(reader.w), int(reader.h)]
    actual = {
        "native_origin": origin,
        "native_size": native_size,
        "elg_header": {
            "type": int(reader.type),
            "bpp": int(reader.bpp),
            "width": int(reader.w),
            "height": int(reader.h),
            "header_size": int(reader.header_size),
            "signature_hex": raw[:4].hex(),
        },
        "raw_sha256": raw_sha,
        "archive": path.name,
        "member": member,
        "table_offset": int(entry["offset"]),
        "table_size_comp": int(entry["size_comp"]),
        "table_entry_flags": int(entry["entry_flags"]),
    }
    expected = {
        "native_origin": [int(value) for value in alias["origin"]],
        "native_size": [int(alias["width"]), int(alias["height"])],
        "elg_header": {
            "type": int(alias["native_elg_type"]),
            "bpp": int(alias["native_bpp"]),
            "width": int(alias["width"]),
            "height": int(alias["height"]),
        },
        "raw_sha256": str(alias["raw_sha256"]),
    }
    actual_header = {k: actual["elg_header"][k] for k in expected["elg_header"]}
    if (actual["native_origin"] != expected["native_origin"] or
            actual["native_size"] != expected["native_size"] or
            actual_header != expected["elg_header"] or actual["raw_sha256"] != expected["raw_sha256"]):
        raise AssertionError(f"ELG header / source alias mismatch: {path.name}/{member}")
    return actual


def build_overlay() -> tuple[dict[str, Any], dict[str, Any]]:
    manifest, calls, all_by_use = load_r07_and_calls()
    dispatch_report = verify_normal_dispatch(calls)
    lpk, elg_reader = load_readers()
    aux_keys = load_afterstory_aux_keys()

    unique_keys = sorted({row["asset_key"] for row in calls})
    if len(unique_keys) != 1733:
        raise AssertionError(f"unexpected unique OTA ELG key count: {len(unique_keys)}")
    db = open_readonly_db()
    try:
        aliases = {
            row["asset_key"]: dict(row)
            for row in db.execute(
                "SELECT source,asset_key,source_entity_id,original_asset_json,original_file_json "
                "FROM asset_alias WHERE source='OTA'"
            )
            if row["asset_key"] in set(unique_keys)
        }
        hd_selected_calls = db.execute(
            """SELECT count(*) FROM asset_call WHERE source='OTA' AND kind='image'
               AND json_extract(geometry_json,'$.native_origin') IS NULL
               AND selection_status='selected_hd'"""
        ).fetchone()[0]
    finally:
        db.close()
    if set(aliases) != set(unique_keys):
        raise AssertionError(f"OTA source alias coverage mismatch: {len(aliases)} != {len(unique_keys)}")

    decoded_aliases: dict[str, dict[str, Any]] = {}
    grouped_paths: dict[str, Path] = {}
    for key in unique_keys:
        row = aliases[key]
        asset = json.loads(row["original_asset_json"])
        file_info = json.loads(row["original_file_json"])
        if asset.get("kind") != "image" or asset.get("decode_status") != "complete":
            raise AssertionError(f"source alias is not a decoded image: {key}")
        required_fields = ("origin", "width", "height", "native_elg_type", "native_bpp", "raw_sha256", "raw_bytes", "storage_offset", "storage_bytes", "locator")
        if any(field not in asset for field in required_fields):
            raise AssertionError(f"source asset alias lacks original ELG fields: {key}")
        for info_name, info in (("original_asset_json", asset), ("original_file_json", file_info)):
            if any(field not in info for field in ("origin", "width", "height")):
                raise AssertionError(f"{info_name} lacks origin/width/height for {key}")
        triple_asset = (tuple(asset["origin"]), int(asset["width"]), int(asset["height"]))
        triple_file = (tuple(file_info["origin"]), int(file_info["width"]), int(file_info["height"]))
        if triple_asset != triple_file:
            raise AssertionError(f"original_asset_json/original_file_json disagree for {key}")
        path = Path(asset["locator"]["archive"])
        if not path.is_file():
            raise FileNotFoundError(path)
        archive_name = path.name.upper()
        if archive_name not in aux_keys:
            raise AssertionError(f"no AfterStory LPK key entry for {archive_name}")
        if path.name.casefold() != str(asset["archive"]).casefold():
            raise AssertionError(f"source archive name mismatch for {key}")
        grouped_paths[archive_name] = path
        decoded_aliases[key] = asset

    calls_by_key: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in calls:
        calls_by_key[row["asset_key"]].append(row)
        geometry = json.loads(row["geometry_json"])
        if geometry.get("native_origin") is not None:
            raise AssertionError(f"eligible call unexpectedly has a current origin: {row['use_id']}")

    archive_summaries: dict[str, Any] = {}
    output_entries: dict[str, Any] = {}
    archive_groups: dict[str, list[str]] = defaultdict(list)
    for key, alias in decoded_aliases.items():
        archive_groups[str(alias["archive"]).upper()].append(key)

    for archive_name, keys in sorted(archive_groups.items()):
        path = grouped_paths[archive_name]
        with open(path, "rb") as stream:
            with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as mm:
                archive = parse_archive_index(mm, path, aux_keys[archive_name], lpk)
                if archive["flags"] != 0x06:
                    raise AssertionError(f"unexpected OTA {archive_name} flags: 0x{archive['flags']:02x}")
                archive_summaries[archive_name] = {
                    "source_path": str(path),
                    "file_size": len(mm),
                    "flags": f"0x{archive['flags']:02x}",
                    "table_bytes": archive["table_bytes"],
                    "member_count": archive["file_count"],
                    "table_prefix_hex": archive["prefix"].hex(),
                    "image_keys_verified": len(keys),
                    "source_key_provenance": str(LPK_KEYS.relative_to(ROOT)),
                }
                for key in keys:
                    alias = decoded_aliases[key]
                    actual = read_source_header(mm, alias, archive, lpk, elg_reader)
                    original_file = json.loads(aliases[key]["original_file_json"])
                    if ([int(v) for v in original_file["origin"]] != actual["native_origin"] or
                            [int(original_file["width"]), int(original_file["height"])] != actual["native_size"]):
                        raise AssertionError(f"original_file_json differs from actual ELG header for {key}")
                    roles = sorted({str(row["role"]) for row in calls_by_key[key]})
                    output_entries[key] = {
                        "native_origin": actual["native_origin"],
                        "native_size": actual["native_size"],
                        "source_archive": actual["archive"],
                        "source_member": actual["member"],
                        "original_raw_sha256": actual["raw_sha256"],
                        "elg_header": actual["elg_header"],
                        "table_offset": actual["table_offset"],
                        "table_size_comp": actual["table_size_comp"],
                        "table_entry_flags": actual["table_entry_flags"],
                        "call_count": len(calls_by_key[key]),
                        "roles": roles,
                    }

    if len(output_entries) != len(unique_keys):
        raise AssertionError(f"output origin coverage mismatch: {len(output_entries)} != {len(unique_keys)}")

    origin_counts = Counter(tuple(entry["native_origin"]) for entry in output_entries.values())
    call_origin_counts = Counter()
    role_counts = Counter()
    selection_counts = Counter()
    key_negative_x = key_negative_y = 0
    for key, rows in calls_by_key.items():
        origin = tuple(output_entries[key]["native_origin"])
        call_origin_counts[origin] += len(rows)
        if origin[0] < 0:
            key_negative_x += 1
        if origin[1] < 0:
            key_negative_y += 1
        for row in rows:
            role_counts[row["role"]] += 1
            selection_counts[row["selection_status"]] += 1
    if sum(call_origin_counts.values()) != EXPECTED_USE_COUNT:
        raise AssertionError("call origin counts do not cover the eligible table")
    nonzero_key_count = sum(1 for entry in output_entries.values() if tuple(entry["native_origin"]) != (0, 0))
    zero_key_count = sum(1 for entry in output_entries.values() if tuple(entry["native_origin"]) == (0, 0))
    if nonzero_key_count != 1064 or zero_key_count != 669:
        raise AssertionError(f"unexpected unique zero/nonzero key distribution: nonzero={nonzero_key_count}, zero={zero_key_count}")
    if call_origin_counts[(0, 0)] != 2456 or EXPECTED_USE_COUNT - call_origin_counts[(0, 0)] != 6343:
        raise AssertionError(f"unexpected zero/nonzero call distribution: {call_origin_counts}")

    # Import the callable reader after the unique origin map has been computed.
    overlay_doc = {
        "schema": SCHEMA,
        "baseline": {
            "version": "统一取件-r07",
            "catalog_sha256": manifest["catalog_sha256"],
            "reader_sha256": manifest["reader_sha256"],
        },
        "scope": {
            "source": "OTA",
            "image_calls_with_missing_native_origin": EXPECTED_USE_COUNT,
            "unique_source_asset_keys": len(output_entries),
            "join_key": ["source", "asset_key"],
            "geometry_field_changed": "native_origin",
            "origin_source": "actual OTA original ELG member header parsed by Lucifen-Tools/elg2png.py Reader",
            "excluded_use_id": EXCLUDED_LAG_USE_ID,
            "excluded_asset_key": "ota:sys.lpk:logo.lag",
        },
        "entries": output_entries,
    }

    overlay_bytes = (json.dumps(overlay_doc, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    (PACKAGE / "origin-overlay.json").write_bytes(overlay_bytes)

    # Exercise the public reader over every eligible call and confirm only the
    # intended geometry field changes; also test the excluded LAG and other sources.
    if str(PACKAGE) not in sys.path:
        sys.path.insert(0, str(PACKAGE))
    import origin_overlay
    origin_overlay.load_origin_map.cache_clear()
    composed_by_use: dict[int, dict[str, Any]] = {}
    for row in calls:
        before = json.loads(row["geometry_json"])
        after = origin_overlay.compose_call_geometry(row)
        if after.get("native_origin") != output_entries[row["asset_key"]]["native_origin"]:
            raise AssertionError(f"composed origin mismatch for use_id={row['use_id']}")
        before_rest = dict(before)
        after_rest = dict(after)
        before_rest.pop("native_origin", None)
        after_rest.pop("native_origin", None)
        if before_rest != after_rest:
            raise AssertionError(f"non-origin geometry changed for use_id={row['use_id']}")
        composed_by_use[int(row["use_id"])] = after

    lag = all_by_use[EXCLUDED_LAG_USE_ID]
    lag_before = json.loads(lag["geometry_json"])
    lag_after = origin_overlay.compose_call_geometry(lag)
    if lag_after != lag_before or "native_origin" in lag_after:
        raise AssertionError("LAG geometry was altered or assigned an ELG origin")

    # Existing non-null OTA geometry is authoritative and must not be overwritten.
    retained = origin_overlay.compose_geometry("OTA", unique_keys[0], {"native_origin": [9, -3], "position": [40, 50]})
    if retained != {"native_origin": [9, -3], "position": [40, 50]}:
        raise AssertionError("composition overwrote an existing non-null origin or position field")
    cross_source = {}
    db = open_readonly_db()
    try:
        for source in ("OT", "OTA", "OTR", "OTV", "NP"):
            if source == "OTA":
                continue
            sample = db.execute(
                """SELECT source,asset_key,geometry_json FROM asset_call
                   WHERE source=? AND geometry_json IS NOT NULL LIMIT 1""", (source,)
            ).fetchone()
            if sample is None:
                raise AssertionError(f"missing representative source call for {source}")
            row = dict(sample)
            before = json.loads(row["geometry_json"])
            after = origin_overlay.compose_call_geometry(row)
            if before != after:
                raise AssertionError(f"OTA overlay changed non-OTA source geometry for {source}")
            cross_source[source] = {"asset_key": row["asset_key"], "geometry_unchanged": True}
    finally:
        db.close()

    samples: dict[str, Any] = {}
    for label, predicate in (
        ("zero", lambda origin: origin == (0, 0)),
        ("negative_x", lambda origin: origin[0] < 0),
        ("negative_y", lambda origin: origin[1] < 0),
        ("nonzero_positive", lambda origin: origin[0] > 0 and origin[1] >= 0),
    ):
        key = next((key for key in unique_keys if predicate(tuple(output_entries[key]["native_origin"]))), None)
        if key is not None:
            call = calls_by_key[key][0]
            samples[label] = {
                "use_id": int(call["use_id"]),
                "scene": call["scene"],
                "site": json.loads(call["site_json"]),
                "role": call["role"],
                "asset_key": key,
                "native_origin": output_entries[key]["native_origin"],
                "source_archive": output_entries[key]["source_archive"],
                "source_member": output_entries[key]["source_member"],
            }
    for required_sample in ("zero", "negative_y", "nonzero_positive"):
        if required_sample not in samples:
            raise AssertionError(f"could not find required representative origin sample: {required_sample}")

    role_samples: dict[str, Any] = {}
    for role in (
        "background_image",
        "foreground_image",
        "portrait_image",
        "system.eye_draw_recipe_image",
        "transition_rule",
    ):
        call = next((row for row in calls if row["role"] == role), None)
        if call is None:
            raise AssertionError(f"required role sample is absent: {role}")
        role_samples[role] = {
            "use_id": int(call["use_id"]),
            "scene": call["scene"],
            "asset_key": call["asset_key"],
            "native_origin": output_entries[call["asset_key"]]["native_origin"],
            "selection_status": call["selection_status"],
        }

    shared_role_key = next(
        (key for key in unique_keys if len(output_entries[key]["roles"]) > 1), None
    )
    if shared_role_key is None:
        raise AssertionError("expected at least one source image key reused across roles")
    shared_role_calls = {}
    for role in output_entries[shared_role_key]["roles"]:
        call = next(row for row in calls_by_key[shared_role_key] if row["role"] == role)
        if composed_by_use[int(call["use_id"])]["native_origin"] != output_entries[shared_role_key]["native_origin"]:
            raise AssertionError(f"shared source-key origin differs by role: {shared_role_key}/{role}")
        shared_role_calls[role] = int(call["use_id"])

    verification = {
        "schema": "ota-original-elg-origin-verification/1",
        "package": "OTA原图调用原点-r01",
        "baseline": {
            "catalog_version": manifest["version"],
            "catalog_sha256": manifest["catalog_sha256"],
            "catalog_path": str(CATALOG.relative_to(ROOT)),
        },
        "dispatch": dispatch_report,
        "counts": {
            "null_origin_image_calls_including_lag": EXPECTED_USE_COUNT + 1,
            "eligible_image_calls": EXPECTED_USE_COUNT,
            "excluded_lag_use_id": EXCLUDED_LAG_USE_ID,
            "excluded_lag_key": "ota:sys.lpk:logo.lag",
            "eligible_unique_asset_keys": len(output_entries),
            "calls_by_current_selection_status": dict(sorted(selection_counts.items())),
            "selected_hd_calls_in_eligible_scope": int(hd_selected_calls),
            "unique_keys_nonzero_origin": nonzero_key_count,
            "unique_keys_zero_origin": zero_key_count,
            "calls_nonzero_origin": EXPECTED_USE_COUNT - int(call_origin_counts[(0, 0)]),
            "calls_zero_origin": int(call_origin_counts[(0, 0)]),
            "keys_with_negative_x": key_negative_x,
            "keys_with_negative_y": key_negative_y,
            "roles_by_call_count": dict(sorted(role_counts.items())),
            "source_keys_by_archive": {name: info["image_keys_verified"] for name, info in archive_summaries.items()},
            "original_asset_json_original_file_json_geometry_agreements": len(output_entries),
            "actual_lpk_member_and_elg_header_checks": len(output_entries),
            "original_raw_sha256_checks": len(output_entries),
            "public_reader_calls_composed_without_other_field_changes": len(composed_by_use),
        },
        "source_archives": archive_summaries,
        "representative_calls": samples,
        "representative_role_calls": role_samples,
        "same_source_key_multiple_roles": {
            "asset_key": shared_role_key,
            "native_origin": output_entries[shared_role_key]["native_origin"],
            "roles": shared_role_calls,
            "all_roles_share_one_origin_entry": True,
        },
        "excluded_lag": {
            "use_id": EXCLUDED_LAG_USE_ID,
            "asset_key": "ota:sys.lpk:logo.lag",
            "geometry": json.loads(all_by_use[EXCLUDED_LAG_USE_ID]["geometry_json"]),
            "result": "left unchanged; not an ELG header-origin entry",
        },
        "non_ota_source_checks": cross_source,
        "composition_invariants": {
            "only_native_origin_is_added_to_null_OTA_geometry": True,
            "existing_non_null_origin_preserved": True,
            "non_ota_source_geometry_preserved": True,
            "LAG_geometry_preserved": True,
            "call_site_position_and_other_fields_not_written": True,
            "catalog_and_original_archives_opened_read_only": True,
            "media_files_copied_or_written": 0,
        },
        "overlay_sha256": sha256(overlay_bytes),
    }
    verification_bytes = (json.dumps(verification, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    (PACKAGE / "verification.json").write_bytes(verification_bytes)
    print(json.dumps({
        "eligible_calls": EXPECTED_USE_COUNT,
        "unique_keys": len(output_entries),
        "nonzero_calls": EXPECTED_USE_COUNT - int(call_origin_counts[(0, 0)]),
        "zero_calls": int(call_origin_counts[(0, 0)]),
        "nonzero_keys": nonzero_key_count,
        "zero_keys": zero_key_count,
        "high_resolution_selected_calls": int(hd_selected_calls),
        "source_dispatch_matched": dispatch_report["eligible_call_anchors_matched"],
        "actual_headers_checked": len(output_entries),
        "output": str(PACKAGE),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    build_overlay()
