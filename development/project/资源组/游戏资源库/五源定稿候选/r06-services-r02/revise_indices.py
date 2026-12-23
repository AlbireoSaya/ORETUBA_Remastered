"""Restore existing OTA ordinary staff indices to the frozen service binding shape."""

import argparse
from collections import Counter
from contextlib import closing
from hashlib import file_digest
import json
import os
from pathlib import Path
import sqlite3

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "r06-services"
BASE = HERE.parent / "r05"
REVIEW = HERE.parents[1] / "验收/独审-五源定稿候选-r06-services.md"
EXPECTED = {
    BASE / "catalog.sqlite3": "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93",
    PREVIOUS / "service-catalog.sqlite3": "9f0178b4f3e0e941dcab1076278eba231f702f67ef98649a90f50358cb21b222",
    PREVIOUS / "冻结清单.json": "b126f72bf6d2d4c268c9f5fac2073514ca67aab5e451ffa4e2a7b1b6fa754863",
    REVIEW: "8cb7e1fe66da721b5d993798942596cff5ce48abc2ce2fce5bf1aefcbb4e063a",
}
PREFIX = "service:OTA:24_5b:10467:sr.dat:"
DAT = PREFIX + "load"
LOGO = PREFIX + "L346:gtext"
REPLAY = "service:OTA:sr:79:sr.dat:"
EXPR = "tob:10467:expr:10545"
PNG = Path("objects/b1/b14bea848ecc12d2ce1cc51398e2f32e0cd578ed5546d9fccd77bd8155fb50d2.png")
TABLES = ("asset_alias", "asset_part", "canonical_asset", "media_object", "object_provenance", "service_field")


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def write(path, data):
    raw = (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    with path.open("xb") as stream:
        stream.write(raw)


def dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def fingerprint_baseline():
    current = {}
    for path, expected in EXPECTED.items():
        require(sha(path) == expected, path)
        current[os.path.relpath(path, HERE).replace(os.sep, "/")] = expected
    manifest = read(PREVIOUS / "冻结清单.json")
    for path, expected in manifest["files_sha256"].items():
        require(sha(PREVIOUS / path) == expected, path)
    return current


def readonly(path):
    return closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True))


def bindings(db):
    return {key: json.loads(row) for key, row in db.execute(
        "SELECT binding_key,payload_json FROM service_binding ORDER BY binding_key")}


def correction(base, previous):
    base.row_factory = sqlite3.Row
    original_calls = base.execute("""
        SELECT call_id,site_json,use_id,asset_key,canonical_id,role,scope_status,selection_status
        FROM asset_call
        WHERE source='OTA' AND scene='24_5b' AND site_json=?
          AND role IN ('system.credits_recipe','system.credits_recipe_image')
        ORDER BY use_id
    """, (dump(EXPR),)).fetchall()
    require([row["use_id"] for row in original_calls] == list(range(79720, 79745)), original_calls)
    rows = {row["asset_key"]: dict(row) for row in original_calls}
    before = bindings(previous)
    ordinary = [r for k, r in before.items() if k == DAT or (k.startswith(PREFIX + "L") and k.endswith(":grp"))]
    require(len(rows) == len(ordinary) == 25, "exact source and old binding match count")
    out = {}
    for old in ordinary:
        key = old["binding_key"]
        call = rows.pop(old["asset_key"])
        require(old["source"] == "OTA" and old["scene"] == "24_5b" and
                old["original_parent"]["entry"]["offset"] == 10467 and
                old["original_parent"]["consumer"]["offset"] == 10545 and
                old["original_parent"]["gate"]["guard"] == 10308, key)
        require(old["original_use_id"] is None and old["original_call_id"] is None, key)
        require(old["canonical_id"] == call["canonical_id"] and old["status"] == call["selection_status"]
                and call["scope_status"] == "selected", call)
        require(call["role"] == ("system.credits_recipe" if key == DAT else "system.credits_recipe_image"), call)
        if key != DAT:
            native = old["original_request_and_gate"]["native_recipe_line"]
            require(native["command"] == "grp" and native["asset_key"] == call["asset_key"], key)
        out[key] = {**old, "original_use_id": call["use_id"], "original_call_id": call["call_id"]}
    require(not rows and out[DAT]["original_use_id"] == 79744, "unmatched original identity")
    require(before[LOGO]["original_use_id"] is None and before[REPLAY + "L346:gtext"]["original_use_id"] is None, LOGO)
    return before, out


def build(out):
    fixed = fingerprint_baseline()
    target = out / "service-catalog.sqlite3"
    require(not target.exists(), target)
    with readonly(BASE / "catalog.sqlite3") as base, readonly(PREVIOUS / "service-catalog.sqlite3") as previous:
        _, patch = correction(base, previous)
        with closing(sqlite3.connect(target)) as new, new:
            previous.backup(new)
            new.executemany("UPDATE service_binding SET payload_json=? WHERE binding_key=?",
                            [(dump(r), key) for key, r in sorted(patch.items())])
    for relative in (Path("service_library.py"), PNG):
        destination = out / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        os.link(PREVIOUS / relative, destination)
    write(out / "source-receipt.json", {
        "schema": "wingless-r06-services-ordinary-index-correction/1", "version": out.name,
        "fixed_input_sha256": fixed, "original_expression_site": EXPR,
        "corrected_rows": [
            {k: row[k] for k in ("binding_key", "original_use_id", "original_call_id", "asset_key", "site", "canonical_id")}
            for row in sorted(patch.values(), key=lambda r: r["original_use_id"])
        ],
        "shared_gtext_binding_keys": [LOGO, REPLAY + "L346:gtext"],
        "new_source_calls_allocated": 0, "media_payload_bytes_copied": 0,
    })


def portable(out):
    from tempfile import TemporaryDirectory
    from service_library import Library

    # Only DAT, first grp, and last gtext are used in this re-location test.
    keys = (DAT, PREFIX + "L23:grp", LOGO)
    with Library(out) as real:
        sample = [real.resolve(key) for key in keys]
    with TemporaryDirectory(prefix=".index-check-", dir=out) as pending:
        test = Path(pending)
        root = test / "first"
        root.mkdir()
        target = (root / "catalog.sqlite3").resolve().as_uri() + "?mode=rwc"
        with closing(sqlite3.connect(target, uri=True)) as small, small:
            small.execute("ATTACH DATABASE ? AS old", ((BASE / "catalog.sqlite3").resolve().as_uri() + "?mode=ro&immutable=1",))
            for name, column in (("canonical_asset", "canonical_id"), ("asset_part", "canonical_id"), ("media_object", "object_id")):
                small.execute(small.execute("SELECT sql FROM old.sqlite_master WHERE name=?", (name,)).fetchone()[0])
                small.execute(f"INSERT INTO {name} SELECT * FROM old.{name} WHERE {column} IN (?,?)",
                              [row["canonical_id"] for row in sample[:2]])
        os.link(out / "service-catalog.sqlite3", root / "service-catalog.sqlite3")
        for item in sample:
            part, = item["parts"]
            local = root / part["relative_path"]
            local.parent.mkdir(parents=True, exist_ok=True)
            os.link(part["path"], local)
        moved = test / "moved"
        root.rename(moved)
        require(not (test / "r05").exists(), test)
        with Library(moved) as check:
            for key, expected in zip(keys, sample, strict=True):
                actual = check.resolve(key)
                part, = actual["parts"]
                require(actual["original_use_id"] == expected["original_use_id"] and
                        part["path"].is_relative_to(moved) and sha(part["path"]) == part["sha256"], key)
    return {"lookup_sample_rows": list(keys), "independent_of_base_version_directory": True}


def verify(out):
    from service_library import Library

    fixed = fingerprint_baseline()
    with readonly(BASE / "catalog.sqlite3") as base, readonly(PREVIOUS / "service-catalog.sqlite3") as previous, readonly(out / "service-catalog.sqlite3") as new:
        before, patch = correction(base, previous)
        require(bindings(new) == before | patch, "rows changed beyond the two selected identity fields")
        for table in TABLES:
            require(new.execute(f"SELECT * FROM {table}").fetchall() ==
                    previous.execute(f"SELECT * FROM {table}").fetchall(), table)
        require(new.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and
                new.execute("PRAGMA foreign_key_check").fetchall() == [], "SQLite integrity")
    for relative in (Path("service_library.py"), PNG):
        require(os.path.samefile(PREVIOUS / relative, out / relative), relative)
    source = read(out / "source-receipt.json")
    require(source["fixed_input_sha256"] == fixed, "source receipt baseline")
    readback = []
    with Library(out) as new, Library(PREVIOUS) as old:
        for leaf in source["corrected_rows"]:
            key = leaf["binding_key"]
            selected = new.resolve(key)
            indexed = new.resolve(leaf["original_call_id"])
            historic = old.resolve(key)
            require(selected["canonical_id"] == indexed["canonical_id"] == historic["canonical_id"] and
                    selected["parts"] == indexed["parts"] == historic["parts"], key)
            require(selected["original_use_id"] == indexed["original_use_id"] == leaf["original_use_id"] and
                    selected["original_call_id"] == indexed["binding_key"], key)
            for part in selected["parts"]:
                require(sha(part["path"]) == part["sha256"], part["relative_path"])
            readback.append({"binding_key": key, "original_use_id": leaf["original_use_id"],
                             "relative_paths": [part["relative_path"] for part in selected["parts"]]})
        for service_key in (LOGO, REPLAY + "L346:gtext"):
            result = new.resolve(service_key)
            require(result["original_use_id"] is None and result["original_call_id"] is None and
                    result["parts"][0]["relative_path"] == PNG.as_posix(), service_key)
        aliases = [new.field("ota-story-credits", ["24_5b", "original_program", "groups", i, "file"])
                   for i in range(24)]
        require([r["original_use_id"] for r in aliases] == list(range(79720, 79744)), "actual loader field readback")
        expect = {r["relative_path"] for r in new.packaging_files()}
        require(len(expect) == 40701 and expect == {r["relative_path"] for r in old.packaging_files()},
                "the thin update leaves delivery paths and populations unchanged")
        require(new.field("ota-story-credits", ["24_5b", "original_program", "bgm"])["may_dispatch_original_audio"] is False,
                "service music ownership")
        require(new.field("otr-04c-open", ["s03c_04c.tob", "bgm", "intro"])["parts"] == [],
                "site-only respects admission")
    return {"schema": "wingless-r06-services-correction-readback/1", "version": out.name,
            "corrected_leaf_count": len(readback), "actual_file_lookup": readback,
            "compared_service_binding_rows": len(before), "other_tables_exactly_equal": list(TABLES),
            "portable_sample": portable(out), "physical_media_copies": 0,
            "release_objects_or_scope_changed": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write", action="store_true")
    action.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    target = HERE / "consumer-receipt.json"
    if args.write:
        build(HERE)
        write(target, verify(HERE))
    else:
        require(read(target) == verify(HERE), "consumer receipt changed")
    print(sha(HERE / "service-catalog.sqlite3"), sha(target))


if __name__ == "__main__":
    main()

