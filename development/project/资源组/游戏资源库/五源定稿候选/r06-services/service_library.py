"""One reader for the r05 media catalog and its admitted service descendants."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import sqlite3


def key_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def readonly(path):
    return path.resolve().as_uri() + "?mode=ro&immutable=1"


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


class Library:
    """Open the same catalog layout in the workspace or an exported package."""

    def __init__(self, candidate):
        self.root = Path(candidate).resolve()
        self.base = self.root if (self.root / "catalog.sqlite3").is_file() else self.root.parent / "r05"
        self.db = sqlite3.connect(readonly(self.root / "service-catalog.sqlite3"), uri=True)
        self.db.row_factory = sqlite3.Row
        self.db.execute("ATTACH DATABASE ? AS base", (readonly(self.base / "catalog.sqlite3"),))
        self.db.executescript("""
            CREATE TEMP VIEW available_objects AS
                SELECT 'base' AS location, * FROM base.media_object
                UNION ALL SELECT 'delta', * FROM main.media_object;
            CREATE TEMP VIEW available_part_paths AS
                SELECT 'base' AS location, p.canonical_id, p.part, o.relative_path, o.byte_sha256, o.bytes
                FROM base.asset_part p JOIN base.media_object o USING(object_id)
                UNION ALL
                SELECT 'delta', p.canonical_id, p.part, o.relative_path, o.byte_sha256, o.bytes
                FROM main.asset_part p JOIN main.media_object o USING(object_id);
            CREATE TEMP VIEW available_assets AS
                SELECT * FROM base.canonical_asset UNION ALL SELECT * FROM main.canonical_asset;
            CREATE TEMP VIEW available_aliases AS
                SELECT * FROM base.asset_alias UNION ALL SELECT * FROM main.asset_alias;
            CREATE TEMP VIEW packaging_paths AS
                SELECT relative_path, byte_sha256, bytes, location FROM available_objects;
        """)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.db.close()

    def _physical(self, location, relative):
        return (self.base if location == "base" else self.root) / relative

    def _parts(self, canonical):
        if canonical is None:
            return []
        parts = []
        for row in self.db.execute("""
            SELECT part, relative_path, location, byte_sha256, bytes
            FROM available_part_paths WHERE canonical_id=? ORDER BY part
        """, (canonical,)):
            rel = row["relative_path"]
            actual = self._physical(row["location"], rel)
            if not actual.is_file():
                raise FileNotFoundError(actual)
            parts.append({"part": row["part"], "path": actual, "relative_path": rel,
                          "sha256": row["byte_sha256"], "bytes": row["bytes"]})
        if not parts:
            raise LookupError(f"Canonical entity has no parts: {canonical}")
        return parts

    def resolve(self, key):
        """Return native identity, gate, and actual parts for a call ID or a service leaf key."""
        row = self.db.execute("SELECT payload_json FROM service_binding WHERE binding_key=?", (key,)).fetchone()
        if row is not None:
            binding = json.loads(row[0])
        else:
            call = self.db.execute("SELECT * FROM base.asset_call WHERE call_id=?", (key,)).fetchone()
            if call is None:
                raise KeyError(key)
            binding = {
                "binding_key": key, "source": call["source"], "scene": call["scene"],
                "site": json.loads(call["site_json"]), "original_use_id": call["use_id"],
                "asset_key": call["asset_key"], "status": call["selection_status"],
                "canonical_id": call["canonical_id"], "geometry": json.loads(call["geometry_json"] or "{}"),
                "original_request_and_gate": json.loads(call["original_ref_json"]),
                "dispatch_mode": "existing_original_call",
            }
        canonical = binding["canonical_id"]
        if canonical:
            asset = self.db.execute("SELECT operation,composition_json FROM available_assets WHERE canonical_id=?",
                                    (canonical,)).fetchone()
            if asset is None:
                raise LookupError(f"Unknown canonical asset: {canonical}")
            binding.update(operation=asset["operation"], composition=json.loads(asset["composition_json"]))
        return {**binding, "parts": self._parts(canonical)}

    def source_alias(self, source, asset_key):
        row = self.db.execute(
            "SELECT * FROM available_aliases WHERE source=? AND asset_key=?", (source, asset_key)).fetchone()
        return dict(row) if row else None

    def field(self, service, locator):
        row = self.db.execute("SELECT binding_key FROM service_field WHERE service=? AND locator_json=?",
                              (service, key_json(locator))).fetchone()
        if row is None:
            raise KeyError((service, locator))
        return self.resolve(row[0])

    def packaging_files(self):
        """Yield each media object once, with portable relative target and current physical source."""
        for row in self.db.execute("SELECT * FROM packaging_paths ORDER BY relative_path"):
            yield {"relative_path": row["relative_path"], "sha256": row["byte_sha256"], "bytes": row["bytes"],
                   "source_path": self._physical(row["location"], row["relative_path"])}

    def packaging_metadata(self):
        baseline = ((self.base, name) for name in (
            "catalog.sqlite3", "unbound-source-evidence.json", "ota-history-evidence.json"))
        for base, name in (*baseline, (self.root, "service-catalog.sqlite3")):
            path = base / name
            yield {"relative_path": name, "sha256": sha(path), "bytes": path.stat().st_size, "source_path": path}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--binding")
    mode.add_argument("--field", nargs=2, metavar=("SERVICE", "LOCATOR_JSON"))
    mode.add_argument("--packaging-paths", action="store_true")
    args = parser.parse_args()
    with Library(args.candidate) as library:
        if args.packaging_paths:
            for listings in (library.packaging_metadata(), library.packaging_files()):
                for row in listings:
                    print(json.dumps(row, ensure_ascii=False, default=str))
        else:
            row = library.resolve(args.binding) if args.binding else library.field(args.field[0], json.loads(args.field[1]))
            print(json.dumps(row, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()

