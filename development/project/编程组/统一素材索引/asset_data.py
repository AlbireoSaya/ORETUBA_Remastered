"""Build the five-source asset database from read-only source deliveries."""
from collections import defaultdict
from hashlib import sha256
import gzip
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

SOURCES = ("OT", "OTA", "OTV", "OTR", "NP")
KINDS = ("image", "audio", "video", "other")
USE_STATUSES = ("direct", "conditional", "indirect", "missing", "dynamic")
LINKED_STATUSES = USE_STATUSES[:3]
MISSING_ASSET_STATES = ("missing", "missing_original_member", "not_found")
INPUTS = ("scenes.jsonl.gz", "assets.jsonl.gz", "uses.jsonl.gz")
DATABASE = "asset-index.sqlite3"
SUMMARY = "summary.json"
SCHEMA_VERSION = 1
HASH_PATTERN = re.compile(r"[0-9a-fA-F]{64}")
RAW_ASSET_SCOPES = {"asset", "file", "member", "entry", "payload", "subresource"}
CHILD_LOCATOR_FIELDS = {
    "subresource", "subasset", "frame", "frame_index", "track", "track_index", "stream_index",
    "slice", "texture_index", "sample_start", "sample_end",
}
CHANNELS = set("FL FR FC LFE BL BR FLC FRC BC SL SR TC TFL TFC TFR TBL TBC TBR DL DR WL WR SDL SDR LFE2 TSL TSR BFC BFL BFR".split())

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE source (
    source TEXT PRIMARY KEY,
    input_path TEXT NOT NULL,
    files_json TEXT NOT NULL,
    manifest_json TEXT
);
CREATE TABLE scene (
    source TEXT NOT NULL REFERENCES source(source),
    scene TEXT NOT NULL,
    record_json TEXT NOT NULL,
    PRIMARY KEY(source, scene)
) WITHOUT ROWID;
CREATE TABLE entity (
    entity_id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    basis TEXT NOT NULL,
    canonical TEXT,
    asset_rows INTEGER NOT NULL,
    source_count INTEGER NOT NULL,
    has_raw_conflict INTEGER NOT NULL
);
CREATE TABLE asset (
    asset_id INTEGER PRIMARY KEY,
    source TEXT NOT NULL REFERENCES source(source),
    asset_key TEXT NOT NULL,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    name_folded TEXT NOT NULL,
    locator_json TEXT NOT NULL,
    presence TEXT NOT NULL,
    raw_sha256 TEXT,
    raw_evidence TEXT,
    raw_reason TEXT NOT NULL,
    decoded_evidence TEXT,
    decoded_reason TEXT NOT NULL,
    entity_id TEXT REFERENCES entity(entity_id),
    active_decoded_evidence TEXT,
    record_json TEXT NOT NULL,
    UNIQUE(source, asset_key)
);
CREATE TABLE asset_use (
    use_id INTEGER PRIMARY KEY,
    source TEXT NOT NULL,
    scene TEXT NOT NULL,
    site_json TEXT NOT NULL,
    site_coordinates TEXT NOT NULL,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    name_folded TEXT NOT NULL,
    asset_key TEXT,
    status TEXT NOT NULL,
    resolved INTEGER NOT NULL,
    input_line INTEGER NOT NULL,
    record_json TEXT NOT NULL,
    FOREIGN KEY(source, scene) REFERENCES scene(source, scene),
    FOREIGN KEY(source, asset_key) REFERENCES asset(source, asset_key)
);
CREATE TABLE name_group (
    kind TEXT NOT NULL,
    name_folded TEXT NOT NULL,
    asset_rows INTEGER NOT NULL,
    source_count INTEGER NOT NULL,
    entity_count INTEGER NOT NULL,
    exact_encoding_variant INTEGER NOT NULL,
    decoded_difference INTEGER NOT NULL,
    raw_difference_undecided INTEGER NOT NULL,
    insufficient_identity INTEGER NOT NULL,
    cross_source_exact_encoding_variant INTEGER NOT NULL,
    cross_source_decoded_difference INTEGER NOT NULL,
    cross_source_raw_difference_undecided INTEGER NOT NULL,
    cross_source_insufficient_identity INTEGER NOT NULL,
    PRIMARY KEY(kind, name_folded)
) WITHOUT ROWID;
CREATE TABLE art_group (
    art_id TEXT PRIMARY KEY,
    canonical_source TEXT NOT NULL,
    canonical_key TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    record_json TEXT NOT NULL,
    FOREIGN KEY(canonical_source, canonical_key) REFERENCES asset(source, asset_key)
) WITHOUT ROWID;
CREATE TABLE art_member (
    art_id TEXT NOT NULL REFERENCES art_group(art_id),
    source TEXT NOT NULL,
    asset_key TEXT NOT NULL,
    mapping_json TEXT NOT NULL,
    PRIMARY KEY(art_id, source, asset_key),
    FOREIGN KEY(source, asset_key) REFERENCES asset(source, asset_key)
) WITHOUT ROWID;
CREATE TABLE build_metadata (
    name TEXT PRIMARY KEY,
    document_json TEXT NOT NULL
) WITHOUT ROWID;
"""
INDEXES = """
CREATE INDEX asset_name ON asset(kind, name_folded);
CREATE INDEX asset_folded ON asset(name_folded);
CREATE INDEX asset_entity ON asset(entity_id, source);
CREATE INDEX asset_use_scene ON asset_use(source, scene, kind, status);
CREATE INDEX asset_use_key ON asset_use(source, asset_key, resolved);
CREATE INDEX asset_use_name ON asset_use(name_folded, kind, source);
CREATE INDEX art_member_asset ON art_member(source, asset_key);
"""


class DataError(ValueError):
    """An input row or publication cannot be accepted as supplied."""


def json_text(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def file_sha256(path):
    with path.open("rb") as file:
        checksum = sha256()
        for block in iter(lambda: file.read(1024 * 1024), b""):
            checksum.update(block)
        return checksum.hexdigest()


def folded_name(name):
    return name.replace("\\", "/").casefold()


def nonempty_string(value, field):
    if not isinstance(value, str) or not value.strip() or "\0" in value:
        raise DataError(f"{field} must be a nonempty string")
    return value


def scene_id(value):
    if type(value) is int:
        return str(value)
    return nonempty_string(value, "scene")


def enum(value, choices, field):
    if value not in choices:
        raise DataError(f"invalid {field}: {value!r}")
    return value


def digest(value, field):
    if value is None:
        return None
    if not isinstance(value, str) or not HASH_PATTERN.fullmatch(value):
        raise DataError(f"{field} must be a 64-digit SHA-256 or null")
    return value.lower()


def known_count(value, minimum):
    return type(value) is int and value >= minimum


def location_parts(locator):
    if isinstance(locator, dict):
        yield locator
        for value in locator.values():
            yield from location_parts(value)
    elif isinstance(locator, list):
        for value in locator:
            yield from location_parts(value)


def raw_identity(row, locator, raw_hash, policy):
    if raw_hash is None:
        return None, "no_fingerprint"
    parts = [row, *location_parts(locator)]
    scopes = {part["raw_scope"] for part in parts if part.get("raw_scope") is not None}
    if len(scopes) > 1:
        return None, "conflicting_raw_scope"
    scope = next(iter(scopes), None)
    child = any(CHILD_LOCATOR_FIELDS.intersection(part) for part in parts)
    if child and scope not in ("asset", "subresource", "payload"):
        return None, "parent_or_unspecified_child_scope"
    for part in parts:
        parents = (part.get("container_sha256"), part.get("parent_sha256"))
        if any(isinstance(value, str) and raw_hash == value.lower() for value in parents):
            return None, "raw_digest_is_parent_digest"
    scope = scope or policy.get("raw_scope") or "asset"
    if scope not in RAW_ASSET_SCOPES:
        return None, "outside_asset_scope"
    return raw_hash, "qualified"


def declared_format(row, field, policy):
    value = row.get(field, policy.get(field))
    return value.casefold() if isinstance(value, str) else None


def visual_identity(row, policy):
    scope = row.get("visual_scope", policy.get("visual_scope"))
    if scope not in (None, "asset", "full", "full_image", "full_frame"):
        return None, "incomplete_visual_scope"
    frames = row.get("frame_count", policy.get("frame_count"))
    alternate_frames = row.get("frames")
    incompatible_frames = ((type(alternate_frames) is int and alternate_frames != 1)
                           or (isinstance(alternate_frames, list) and len(alternate_frames) != 1))
    if row.get("animated") is True or (frames is not None and frames != 1) or incompatible_frames:
        return None, "multiframe"
    if (row.get("visual_complete", policy.get("visual_complete")) is False
            or row.get("premultiplied") is True
            or row.get("alpha_mode", "straight") != "straight"
            or row.get("pixel_origin", "top-left") != "top-left"
            or row.get("row_order", "top-down") != "top-down"):
        return None, "incompatible_pixel_representation"
    checksum = digest(row.get("visual_sha256"), "visual_sha256")
    if checksum is None:
        return None, "missing"
    if not known_count(frames, 1):
        return None, "unknown_frame_count"
    if declared_format(row, "visual_format", policy) != "rgba8":
        return None, "unqualified_pixel_format"
    width, height = row.get("width"), row.get("height")
    if not known_count(width, 1) or not known_count(height, 1):
        return None, "missing_or_invalid_size"
    if row.get("visual_bytes", width * height * 4) != width * height * 4:
        return None, "incomplete_pixel_byte_count"
    # The original RULE effects compare palette indices, even when their colors match.
    filename = str(row.get("name", "")).replace(chr(92), "/").rsplit("/", 1)[-1].casefold()
    if filename.startswith("rule"):
        bindings = row.get("bindings") or {}
        mask = row.get("mask") or {}
        palette = row.get("palette") or {}
        candidates = [bindings.get("index_sha256")] if isinstance(bindings, dict) else []
        if isinstance(mask, dict) and mask.get("sample_format") == "index8":
            candidates.append(mask.get("sha256"))
            if isinstance(palette, dict):
                candidates.append(palette.get("source_index_sha256"))
        indices = {digest(value, "index_sha256") for value in candidates if value is not None}
        if not indices:
            return None, "unqualified_mask_indices"
        if len(indices) != 1:
            return None, "conflicting_mask_indices"
        return json_text(("indexed-rule", width, height, checksum, indices.pop())), "qualified"
    return json_text(("rgba8", width, height, checksum)), "qualified"


def ordered_channels(value, count):
    if isinstance(value, str):
        names = value.casefold()
        if names == "mono":
            value = ("FC",)
        elif names == "stereo":
            value = ("FL", "FR")
        else:
            value = [part.strip() for part in value.split(",")]
    if not isinstance(value, (tuple, list)) or any(not isinstance(word, str) for word in value):
        return None
    value = tuple(word.strip().upper() for word in value)
    if len(value) != count or len(set(value)) != count or not set(value) <= CHANNELS:
        return None
    return value


def audio_identity(row, policy):
    scope = row.get("pcm_scope", policy.get("pcm_scope"))
    if scope not in (None, "asset", "full", "full_stream", "complete_stream"):
        return None, "incomplete_pcm_scope"
    if row.get("pcm_complete", policy.get("pcm_complete")) is False or row.get("pcm_interleaved") is False:
        return None, "incompatible_pcm_representation"
    checksum = digest(row.get("pcm_sha256"), "pcm_sha256")
    if checksum is None:
        return None, "missing"
    if declared_format(row, "pcm_format", policy) != "s32le":
        return None, "unqualified_pcm_format"
    rate, channels, samples = (row.get(field) for field in ("sample_rate", "channels", "samples"))
    if not known_count(rate, 1) or not known_count(channels, 1) or not known_count(samples, 0):
        return None, "missing_or_invalid_pcm_dimensions"
    if row.get("pcm_bytes", channels * samples * 4) != channels * samples * 4:
        return None, "incomplete_pcm_byte_count"
    layout = ordered_channels(row.get("channel_layout", policy.get("channel_layout")), channels)
    if "channel_order" in row:
        explicit = ordered_channels(row["channel_order"], channels)
        if layout is not None and explicit != layout:
            return None, "conflicting_channel_order", "conflicting_mask_indices"
        layout = explicit
    if layout is None:
        return None, "unknown_channel_order"
    return json_text(("s32le", rate, layout, samples, checksum)), "qualified"


def decoded_identity(kind, row, policy):
    if (kind in ("image", "audio") and row.get("decode_status") not in (None, "complete")
            and row.get("visual_sha256" if kind == "image" else "pcm_sha256") is not None):
        return None, "incomplete_decode"
    if kind == "image":
        return visual_identity(row, policy)
    if kind == "audio":
        return audio_identity(row, policy)
    return None, "not_applicable"


def rows(path):
    try:
        with gzip.open(path, "rt", encoding="utf-8-sig") as input_file:
            for line, text in enumerate(input_file, 1):
                try:
                    row = json.loads(text)
                    if not isinstance(row, dict):
                        raise DataError("expected a JSON record")
                    yield line, row
                except (DataError, json.JSONDecodeError) as error:
                    raise DataError(f"{path}:{line}: {error}") from error
    except (OSError, EOFError, UnicodeError) as error:
        raise DataError(f"{path}: {error}") from error


def manifest_for(directory):
    path = directory / "manifest.json"
    if not path.exists():
        return None, {}
    manifest = json.loads(path.read_bytes())
    if not isinstance(manifest, dict):
        raise DataError(f"{path}: manifest must be a JSON object")
    policy = manifest.get("fingerprint_contracts", {})
    if not isinstance(policy, dict):
        raise DataError(f"{path}: fingerprint_contracts must be an object")
    return manifest, policy


def verify_manifest_pins(manifest, directory, file_pins):
    claims = manifest.get("files", {}) if manifest else {}
    if isinstance(claims, list):
        claims = {Path(item["path"]).name: item.get("sha256")
                  for item in claims if isinstance(item, dict) and isinstance(item.get("path"), str)}
    if isinstance(claims, dict):
        for filename in INPUTS:
            wanted = claims.get(filename)
            if isinstance(wanted, dict):
                wanted = wanted.get("sha256")
            if wanted is not None and digest(wanted, "manifest file sha256") != file_pins[filename]["sha256"]:
                raise DataError(f"{directory / filename}: SHA-256 differs from its delivery manifest")


def insert_scene(db, source, row):
    scene = scene_id(row.get("scene"))
    db.execute("INSERT INTO scene VALUES(?, ?, ?)", (source, scene, json_text(row)))


def insert_asset(db, source, row, policy):
    key = nonempty_string(row.get("key"), "key")
    kind = enum(row.get("kind"), KINDS, "kind")
    name = nonempty_string(row.get("name"), "name")
    locator = row.get("locator")
    if not isinstance(locator, (str, dict, list)) or not locator:
        raise DataError("locator must contain the original location")
    presence = "missing" if (
        row.get("status") in MISSING_ASSET_STATES or row.get("content_status") in MISSING_ASSET_STATES
        or row.get("available") is False
    ) else "declared"
    raw_hash = digest(row.get("raw_sha256"), "raw_sha256")
    raw, raw_reason = raw_identity(row, locator, raw_hash, policy)
    decoded, decoded_reason = decoded_identity(kind, row, policy)
    if presence == "missing":
        raw, raw_reason = None, "missing_asset"
        decoded, decoded_reason = None, "missing_asset"
    db.execute("""
        INSERT INTO asset(
            source, asset_key, kind, name, name_folded, locator_json, presence, raw_sha256,
            raw_evidence, raw_reason, decoded_evidence, decoded_reason, record_json
        ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (source, key, kind, name, folded_name(name), json_text(locator), presence, raw_hash,
          raw, raw_reason, decoded, decoded_reason, json_text(row)))


def insert_use(db, source, row, line, scenes, assets):
    scene = scene_id(row.get("scene"))
    if scene not in scenes:
        raise DataError(f"unknown scene {scene!r}")
    if row.get("site") is None:
        raise DataError("missing use site")
    coordinates = [row["site"], row.get("script_owner", row.get("site_owner")), row.get("line")]
    kind = enum(row.get("kind"), KINDS, "kind")
    name = nonempty_string(row.get("name"), "name")
    status = enum(row.get("status"), USE_STATUSES, "status")
    key = row.get("key")
    resolved = False
    if key is not None:
        nonempty_string(key, "key")
        if key not in assets:
            raise DataError(f"unknown asset key {key!r}")
        asset_kind, presence = assets[key]
        if asset_kind != kind:
            raise DataError(f"asset key {key!r} has kind {asset_kind!r}, use says {kind!r}")
        resolved = status in LINKED_STATUSES and presence != "missing"
    db.execute("""
        INSERT INTO asset_use(
            source, scene, site_json, site_coordinates, kind, name, name_folded,
            asset_key, status, resolved, input_line, record_json
        ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (source, scene, json_text(row["site"]), json_text(coordinates), kind, name, folded_name(name),
          key, status, resolved, line, json_text(row)))


def read_rows(path, insert):
    for line, row in rows(path):
        try:
            insert(row, line)
        except (ValueError, TypeError, sqlite3.IntegrityError) as error:
            raise DataError(f"{path}:{line}: {error}") from error


def source_inputs(root, source):
    directory = root / source
    paths = [directory / filename for filename in INPUTS]
    manifest_path = directory / "manifest.json"
    if manifest_path.exists():
        paths.append(manifest_path)
    return {path.name: {"bytes": path.stat().st_size, "sha256": file_sha256(path)} for path in paths}


def load_source(db, root, source, file_pins):
    directory = root / source
    manifest, policy = manifest_for(directory)
    verify_manifest_pins(manifest, directory, file_pins)
    db.execute("INSERT INTO source VALUES(?, ?, ?, ?)", (source, str(directory), json_text(file_pins),
               json_text(manifest) if manifest is not None else None))
    scene_file, asset_file, use_file = (directory / filename for filename in INPUTS)
    read_rows(scene_file, lambda row, _line: insert_scene(db, source, row))
    read_rows(asset_file, lambda row, _line: insert_asset(db, source, row, policy))
    scenes = {row[0] for row in db.execute("SELECT scene FROM scene WHERE source=?", (source,))}
    assets = {key: (kind, presence) for key, kind, presence in db.execute(
        "SELECT asset_key, kind, presence FROM asset WHERE source=?", (source,)
    )}
    read_rows(use_file, lambda row, line: insert_use(db, source, row, line, scenes, assets))


def make_entities(db):
    raw_groups = defaultdict(list)
    for asset in db.execute("""
        SELECT asset_id, source, asset_key, kind, raw_evidence, decoded_evidence, decoded_reason
        FROM asset WHERE presence != 'missing' ORDER BY asset_id
    """):
        _, source, key, kind, raw, _, _ = asset
        raw_key = (kind, "raw", raw) if raw else (kind, "local", source, key)
        raw_groups[raw_key].append(asset)

    entities = defaultdict(list)
    for raw_key, assets in raw_groups.items():
        candidates = {asset[5] for asset in assets if asset[5]}
        incompatible = any(asset[6] in (
            "multiframe", "incomplete_visual_scope", "incomplete_pcm_scope",
            "incompatible_pixel_representation", "incompatible_pcm_representation", "incomplete_decode",
            "incomplete_pixel_byte_count", "incomplete_pcm_byte_count", "conflicting_channel_order", "conflicting_mask_indices"
        )
                           for asset in assets if asset[5] is None)
        conflict = len(candidates) > 1 or bool(candidates and incompatible)
        decoded = next(iter(candidates)) if candidates and not conflict else None
        identity = (raw_key[0], "decoded", decoded) if decoded else raw_key
        entities[identity].append((assets, conflict))

    for identity, buckets in entities.items():
        entity_id = sha256(json_text(identity).encode("utf-8")).hexdigest()
        assets = [a for group, _conflict in buckets for a in group]
        raw_link = any(len(group) > 1 for group, _conflict in buckets)
        decoded_link = len(buckets) > 1
        if raw_link and decoded_link:
            basis = "raw+decoded"
        elif raw_link:
            basis = "raw"
        elif decoded_link:
            basis = "decoded"
        else:
            basis = "singleton"
        decoded = identity[2] if identity[1] == "decoded" else None
        db.execute("INSERT INTO entity VALUES(?, ?, ?, ?, ?, ?, ?)", (
            entity_id, identity[0], basis, decoded, len(assets), len({asset[1] for asset in assets}),
            any(conflict for _group, conflict in buckets),
        ))
        db.executemany("UPDATE asset SET entity_id=?, active_decoded_evidence=? WHERE asset_id=?",
                       ((entity_id, decoded, asset[0]) for asset in assets))


def load_art_claims(db, path):
    with path.open("r", encoding="utf-8-sig") as file:
        for line, text in enumerate(file, 1):
            try:
                row = json.loads(text)
                if not isinstance(row, dict):
                    raise DataError("expected an art group record")
                art_id = nonempty_string(row.get("group"), "group")
                evidence = row.get("evidence")
                if not isinstance(evidence, (str, dict, list)) or not evidence:
                    raise DataError("evidence must identify a reviewed human decision")
                members = row.get("members")
                if not isinstance(members, list) or len(members) < 2:
                    raise DataError("an art group requires at least two source asset references")
                canonical = row.get("canonical")
                if not isinstance(canonical, dict):
                    raise DataError("canonical must identify one reviewed source image")
                primary = (enum(canonical.get("source"), SOURCES, "canonical source"),
                           nonempty_string(canonical.get("key"), "canonical key"))
                db.execute("INSERT INTO art_group VALUES(?, ?, ?, ?, ?)",
                           (art_id, *primary, json_text(evidence), json_text(row)))
                addresses = set()
                for member in members:
                    if not isinstance(member, dict):
                        raise DataError("each member needs a source and key")
                    source = enum(member.get("source"), SOURCES, "source")
                    key = nonempty_string(member.get("key"), "key")
                    asset = db.execute("SELECT kind, presence FROM asset WHERE source=? AND asset_key=?",
                                       (source, key)).fetchone()
                    if asset != ("image", "declared"):
                        raise DataError(f"art group member must reference an identified image: {source} {key}")
                    addresses.add((source, key))
                    db.execute("INSERT INTO art_member VALUES(?, ?, ?, ?)",
                               (art_id, source, key, json_text(member)))
                if primary not in addresses:
                    raise DataError("canonical must also appear in members")
            except (ValueError, TypeError, sqlite3.IntegrityError) as error:
                raise DataError(f"{path}:{line}: {error}") from error


def check_database(db):
    problems = db.execute("PRAGMA foreign_key_check").fetchmany(5)
    if problems:
        raise DataError(f"foreign key check failed: {problems}")
    checks = [row[0] for row in db.execute("PRAGMA integrity_check")]
    if checks != ["ok"]:
        raise DataError(f"database integrity check failed: {checks}")
    invalid = db.execute("""
        SELECT EXISTS(SELECT 1 FROM asset WHERE (entity_id IS NULL) != (presence = 'missing'))
    """).fetchone()[0]
    if invalid:
        raise DataError("asset presence and exact entity assignments disagree")


def build(root, output, art_claims=None):
    from asset_stats import create_name_groups, make_summary

    root, output = root.resolve(), output.resolve()
    if output == root or any(output.is_relative_to(root / source) for source in SOURCES):
        raise DataError("output cannot be the input root or inside a source delivery")
    if output.exists():
        raise DataError(f"output already exists: {output}; supply a new directory")
    missing = [root / source / filename for source in SOURCES for filename in INPUTS
               if not (root / source / filename).is_file()]
    if missing:
        raise DataError("missing required inputs:\n" + "\n".join(map(str, missing)))
    pins = {source: source_inputs(root, source) for source in SOURCES}
    art_pin = None
    if art_claims is not None:
        art_claims = art_claims.resolve()
        art_pin = {"path": str(art_claims), "sha256": file_sha256(art_claims)}
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".asset-index-", dir=output.parent) as temporary:
        prepared = Path(temporary) / "ready"
        prepared.mkdir()
        db = sqlite3.connect(prepared / DATABASE)
        try:
            db.executescript(SCHEMA)
            with db:
                for source in SOURCES:
                    load_source(db, root, source, pins[source])
                make_entities(db)
                if art_claims is not None:
                    load_art_claims(db, art_claims)
            db.executescript(INDEXES)
            with db:
                create_name_groups(db)
                stats = make_summary(db, pins)
                stats["logical_art"]["curated_input"] = art_pin
                db.execute("INSERT INTO build_metadata VALUES(?, ?)", ("summary", json_text(stats)))
                db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
            check_database(db)
        finally:
            db.close()
        if any(source_inputs(root, source) != pins[source] for source in SOURCES):
            raise DataError("an input changed during the build; wait for a fixed source delivery")
        if art_claims is not None and file_sha256(art_claims) != art_pin["sha256"]:
            raise DataError("the reviewed art mapping changed during the build")
        (prepared / SUMMARY).write_text(json.dumps(stats, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.rename(prepared, output)
    return stats

