"""Recompute the audited r04-to-r05 migration within the shared media library."""

import json
import sqlite3
from contextlib import closing


R04_SHA = "8b78923712f650aa6df56aaed03f6ce6dfb355d6b9e049b415c1e96b539e8c94"
R05_SHA = "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93"


def catalog(audit, version, expected):
    path = audit["MEDIA"] / version / "catalog.sqlite3"
    audit["check"](audit["sha"](path) == expected, f"Catalog differs: {version}")
    database = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    database.row_factory = sqlite3.Row
    return path, closing(database)


FIELDS = ("call_id", "use_id", "source", "scene", "site_json", "asset_key", "geometry_json",
          "canonical_id", "selection_status", "reason")


def calls(database):
    return {row["call_id"]: tuple(row) for row in database.execute("SELECT " + ",".join(FIELDS) + " FROM asset_call")}


def migration(audit):
    _, source = catalog(audit, "r04", R04_SHA)
    path, target = catalog(audit, "r05", R05_SHA)
    with source as old, target as new:
        before, after = calls(old), calls(new)
        audit["check"](before.keys() == after.keys() and len(after) == 133314, "Original CallIDs differ")
        changed = []
        geometry_updates = set()
        for key in sorted(before):
            a, b = before[key], after[key]
            audit["check"](a[:6] == b[:6], f"Original request identity changed: {key}")
            if a != b:
                if a[6] != b[6]:
                    geometry_updates.add(b[1])
                changed.append({"source_call": dict(zip(FIELDS[:6], b[:6])),
                                "r04": dict(zip(FIELDS[6:], a[6:])), "r05": dict(zip(FIELDS[6:], b[6:]))})
        audit["check"](len(changed) == 13 and geometry_updates == {2646, 2668, 83804}, "Unexpected r05 changes")
        targets = [dict(row) for row in new.execute("SELECT * FROM asset_use_target ORDER BY use_id,mode,selector")]
        selectors = [dict(row) for row in new.execute("SELECT * FROM asset_selector ORDER BY use_id")]
        audit["check"]([row["use_id"] for row in selectors] == [83807], "Unexpected r05 selector")
        portrait_rows = [row for row in targets if row["use_id"] == 83807 and row["mode"] == "conditional"]
        audit["check"](len(portrait_rows) == 56 and len({row["asset_key"] for row in portrait_rows}) == 32 and
                       sorted(row["use_id"] for row in targets if row["mode"] == "source_only") == [83703, 83704],
                       "Conditional portraits or source-only videos differ")
        audit["check"](all(new.execute("SELECT 1 FROM canonical_asset WHERE canonical_id=?",
                                       (row["canonical_id"],)).fetchone() for row in targets),
                       "r05 conditional target lacks canonical asset")
        declaration = json.loads(selectors[0]["evidence_json"])
        audit["check"](set(declaration["negative_paths"]) == {"no_voice_name", "no_alias_prefix_match", "voice_table_missing"}
                       and all(item["request"] is None for item in declaration["negative_paths"].values()),
                       "OTA portrait negative paths changed")
        for row in selectors + targets:
            row["evidence"] = json.loads(row.pop("evidence_json"))
    return {"from": R04_SHA, "to": audit["file_ref"](path, R05_SHA), "same_original_calls": len(after),
            "geometry_updates": sorted(geometry_updates), "changes": changed, "selectors": selectors, "targets": targets}


def lookup(audit, field, value):
    path, context = catalog(audit, "r05", R05_SHA)
    with context as database:
        row = database.execute(f"SELECT * FROM asset_call WHERE {field}=?", (value,)).fetchone()
        audit["check"](row is not None, f"Unrecognized r05 call: {value}")
        parts = database.execute(
            "SELECT part,relative_path,byte_sha256 FROM asset_part JOIN media_object USING(object_id)"
            " WHERE canonical_id=? ORDER BY part", (row["canonical_id"],)).fetchall()
        alternatives = database.execute(
            "SELECT * FROM asset_use_target WHERE use_id=? ORDER BY mode,selector", (row["use_id"],)).fetchall()
        inheritance = database.execute("SELECT * FROM asset_inheritance WHERE use_id=?", (row["use_id"],)).fetchone()
        return {"catalog": audit["file_ref"](path, R05_SHA), "request": dict(row),
                "parts": [dict(part) for part in parts], "declared_targets": [dict(item) for item in alternatives],
                "conditional_inheritance": dict(inheritance) if inheritance else None}
