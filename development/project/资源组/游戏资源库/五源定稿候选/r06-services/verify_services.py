"""Verify all service paths and move a tiny projection of the same reader offline."""

import argparse
from collections import Counter
from contextlib import closing
import ctypes
from ctypes import wintypes
import json
import msvcrt
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from build_services import BASE, BASE_SHA, BGM_KEY, HERE, LOGO_KEY, ROOT, lines, read, rel, require, write
from service_library import Library, readonly, sha

NORMAL_LOGO = "service:OTA:24_5b:10467:sr.dat:L346:gtext"
REPLAY_LOGO = "service:OTA:sr:79:sr.dat:L346:gtext"
NORMAL_DAT = "service:OTA:24_5b:10467:sr.dat:load"
SR01 = "service:OTA:24_5b:10467:sr.dat:L23:grp"


class FileStandardInfo(ctypes.Structure):
    _fields_ = [("allocated", ctypes.c_longlong), ("logical", ctypes.c_longlong),
                ("hardlinks", wintypes.DWORD), ("delete_pending", ctypes.c_ubyte), ("directory", ctypes.c_ubyte)]


def allocations(path):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    query = kernel.GetFileInformationByHandleEx
    query.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    query.restype = wintypes.BOOL
    info = FileStandardInfo()
    with path.open("rb") as file:
        if not query(msvcrt.get_osfhandle(file.fileno()), 1, ctypes.byref(info), ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
    return {"allocated_bytes": info.allocated, "logical_bytes": info.logical, "hardlinks": info.hardlinks}


def original_paths(library, receipt):
    fields = library.db.execute("SELECT service,locator_json FROM service_field ORDER BY service,locator_json").fetchall()
    status = Counter()
    links = {}
    for service, locator in fields:
        decoded = library.field(service, json.loads(locator))
        if decoded["canonical_id"] is None:
            require(decoded["parts"] == [] and decoded["status"] == "outside_site_admission" and decoded["source"] == "OTR",
                    decoded["binding_key"])
            require(library.resolve(decoded["original_call_id"])["parts"] == [], decoded["binding_key"])
            status[decoded["source"], "outside_site_admission"] += 1
            continue
        status[decoded["source"], "ready"] += 1
        require(decoded["original_request_and_gate"] and len(decoded["parts"]) == 1, decoded["binding_key"])
        part, = decoded["parts"]
        links[part["path"]] = part["sha256"]
    require(sum(status.values()) == receipt["build16_fields"] == 308, status)
    require(sum(n for (source, kind), n in status.items() if kind == "ready") == 302, status)
    require(all(sha(path) == digest for path, digest in links.items()), "service physical file expected SHA")
    return {"by_source": {"/".join(k): n for k, n in sorted(status.items())},
            "all_admitted_service_distinct_files_sha256_verified": len(links)}


def ota_query(library):
    dat = library.resolve(NORMAL_DAT)
    begin = library.resolve(SR01)
    a = library.resolve(NORMAL_LOGO)
    b = library.resolve(REPLAY_LOGO)
    require(a["parts"] == b["parts"] and a["canonical_id"] == b["canonical_id"] and a["scene"] != b["scene"], NORMAL_LOGO)
    require(a["original_use_id"] is None and b["original_use_id"] is None
            and a["original_parent"]["consumer"]["offset"] == 10545 and b["original_parent"]["consumer"]["offset"] == 157, a["asset_key"])
    require(a["original_request_and_gate"]["native_recipe_line"]["source_bytes"] == [7285, 7317]
            and a["geometry"]["elg_origin"] == [304, 264]
            and a["geometry"]["record_layout"]["y"] == 9372, a["geometry"])
    require(library.source_alias("OTA", LOGO_KEY)["source_entity_id"] == a["canonical_id"], LOGO_KEY)
    art_rows = library.db.execute("SELECT payload_json FROM service_binding WHERE service IN (?,?) "
                                  "AND binding_key GLOB '*:sr.dat:L[0-9]*'",
                                  ("ota-story-credits", "ota-gallery-credits-replay")).fetchall()
    require(len(art_rows) == 50, "ordinary and replay retain their own 25 rows")
    exact_art = [json.loads(row[0]) for row in art_rows]
    require(sum(x["original_use_id"] is not None for x in exact_art) == 24, "actual selected source UseIDs retained")
    artwork_parts = [library.resolve(r["binding_key"])["parts"][0]["relative_path"] for r in exact_art]
    require(len(set(artwork_parts)) == 25, "both parents share physical entity identities")
    native_bgm = library.resolve("index:79718")
    borrowed_bgm = library.field("ota-story-credits", ["24_5b", "original_program", "bgm"])
    require(native_bgm["canonical_id"] == borrowed_bgm["canonical_id"] and native_bgm["parts"] == borrowed_bgm["parts"],
            "BGM102 must resolve one constituent")
    require(native_bgm["asset_key"] == BGM_KEY and native_bgm["dispatch_mode"] == "existing_original_call"
            and borrowed_bgm["may_dispatch_original_audio"] is False
            and borrowed_bgm["dispatch_mode"] == "reuse_existing_original_audio_request_no_new_play", "one original playback action")
    return dat, begin, a, native_bgm, borrowed_bgm


def cover_logical_package(library):
    media = list(library.packaging_files())
    require(len(media) == len({r["relative_path"] for r in media}) == len({r["sha256"] for r in media}) == 40701,
            "unique relative candidate media paths and payloads")
    count_r05, = library.db.execute("SELECT count(*) FROM base.asset_call").fetchone()
    require(count_r05 == 133314, count_r05)
    for row in media:
        relative = Path(row["relative_path"])
        require(not relative.is_absolute() and row["source_path"].stat().st_size == row["bytes"], row["relative_path"])
    return {"media_relative_path_count": len(media),
            "metadata_relative_paths": [r["relative_path"] for r in library.packaging_metadata()],
            "media_manifest_logical_bytes": sum(r["bytes"] for r in media), "r05_direct_original_calls_unchanged": count_r05}


def write_tiny_base(target, projected):
    """Create only the base schema subset and copy selected rows, with the real indexes' keys."""
    wanted_objects = [r["canonical_id"] for r in projected]
    wanted_calls = [r["binding_key"] for r in projected if r["binding_key"].startswith("index:")]
    filters = {
        "media_object": ("object_id", wanted_objects),
        "canonical_asset": ("canonical_id", wanted_objects),
        "asset_part": ("canonical_id", wanted_objects),
        "asset_alias": ("asset_key", [r["asset_key"] for r in projected]),
        "asset_call": ("call_id", wanted_calls),
    }
    db = sqlite3.connect(target.resolve().as_uri() + "?mode=rwc", uri=True)
    with closing(db), db:
        db.execute("ATTACH DATABASE ? AS original", (readonly(BASE / "catalog.sqlite3"),))
        for table, (column, keys) in filters.items():
            schema, = db.execute("SELECT sql FROM original.sqlite_master WHERE name=?", (table,)).fetchone()
            db.execute(schema)
            placeholders = ",".join("?" for key in keys)
            db.execute(f"INSERT INTO {table} SELECT * FROM original.{table} WHERE {column} IN ({placeholders})", keys)


def portable_projection(dat, group, logo, native_bgm, adopted_bgm):
    no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    with TemporaryDirectory(prefix=".portable-check-", dir=HERE) as scratch:
        test = Path(scratch)
        fixture = test / "initial"
        fixture.mkdir()
        write_tiny_base(fixture / "catalog.sqlite3", (dat, group, native_bgm))
        os.link(HERE / "service-catalog.sqlite3", fixture / "service-catalog.sqlite3")
        os.link(HERE / "service_library.py", fixture / "service_library.py")
        for name in ("unbound-source-evidence.json", "ota-history-evidence.json"):
            os.link(BASE / name, fixture / name)
        material = {}
        for item in (dat, group, logo, native_bgm):
            part, = item["parts"]
            path = fixture / part["relative_path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            os.link(part["path"], path)
            material[part["relative_path"]] = part["sha256"]
        destination = test / "relocated"
        fixture.rename(destination)
        require(not (test / "r05").exists(), "test is separated from the historical version path")

        def invoke(options):
            raw = subprocess.run([sys.executable, "-B", "-X", "utf8", str(destination / "service_library.py"),
                                  str(destination), *options], cwd=test, capture_output=True, check=True, creationflags=no_window)
            return raw.stdout.decode("utf-8")

        proof = {}
        jobs = [
            ["--binding", NORMAL_DAT], ["--binding", SR01], ["--binding", NORMAL_LOGO],
            ["--binding", "index:79718"],
            ["--field", "ota-story-credits", '["24_5b","original_program","bgm"]'],
        ]
        expected = (dat, group, logo, native_bgm, adopted_bgm)
        for cmd, match in zip(jobs, expected, strict=True):
            entry = json.loads(invoke(cmd))
            part, = entry["parts"]
            location = Path(part["path"])
            require(location.is_relative_to(destination) and sha(location) == part["sha256"]
                    and part["sha256"] == material[part["relative_path"]] and entry["canonical_id"] == match["canonical_id"], entry)
            proof[entry["binding_key"]] = {"relative_path": part["relative_path"], "sha256": part["sha256"]}
        negative = json.loads(invoke(["--field", "otr-04c-open", '["s03c_04c.tob","bgm","intro"]']))
        require(negative["canonical_id"] is None and negative["parts"] == [], "portable OTR site denial")
        inventory = [json.loads(line) for line in invoke(["--packaging-paths"]).splitlines()]
        require(len(inventory) == 8 and len({r["relative_path"] for r in inventory}) == 8, inventory)
        require(all(sha(Path(r["source_path"])) == r["sha256"] for r in inventory), "relocated release item SHA")
        return {"relative_media_objects": len(material), "reader_executed_from_relocated_package": True,
                "optional_historical_r05_directory_available": False, "call_and_field_results": proof,
                "ot_r_site_only_negative_control": True}


def verify():
    receipt = read(HERE / "source-receipt.json")
    for path, digest in receipt["input_pins"].items():
        raw = Path(path)
        source = raw if raw.is_absolute() else ROOT / raw
        require(sha(source) == digest, source)
    require(sha(BASE / "catalog.sqlite3") == BASE_SHA, "read-only r05 SHA")
    with Library(HERE) as library:
        full_check = original_paths(library, receipt)
        dat, group, logo, native_bgm, adopted_bgm = ota_query(library)
        entire = cover_logical_package(library)
        moved = portable_projection(dat, group, logo, native_bgm, adopted_bgm)
    logo_part, = logo["parts"]
    source = ROOT / receipt["one_new_logical_object"]["source_png"]
    physical = allocations(logo_part["path"])
    require(os.path.samefile(source, logo_part["path"]) and physical == allocations(source)
            and physical["hardlinks"] >= 2, logo_part["path"])
    return {"schema": "wingless-r06-services-consumer-readback/1", "scope_records_changed": 0, "scope": full_check,
            "full_relative_packaging_view": entire, "portable_test": moved,
            "physical_storage": {"new_media_payload_allocated_bytes": 0, "hardlinked_logo_ntfs": physical,
                                 "actual_service_catalog_ntfs": allocations(HERE / "service-catalog.sqlite3")},
            "site_only_otr_assets_admitted": 0, "runtime_play_by_program_or_window": False,
            "base_catalog_sha256": BASE_SHA}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write", action="store_true")
    action.add_argument("--verify", action="store_true")
    arguments = parser.parse_args()
    result = verify()
    target = HERE / "consumer-receipt.json"
    if arguments.write:
        require(not target.exists(), target)
        write(target, result)
    else:
        frozen = read(target)
        storage_fields = "physical_storage"
        require({k: v for k, v in result.items() if k != storage_fields} ==
                {k: v for k, v in frozen.items() if k != storage_fields}, "consumer receipt drift")
    print(sha(target), "308 fields, complete logical package inventory, portable four-media projection")

