"""Query the five-source evidence index and its local game-media overlay."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile


ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
WORKSPACE = ROOT.parents[3]
UPSTREAM = WORKSPACE / "工具/五源素材索引/asset-index.sqlite3"
SCHEMA = "oretuba-game-assets/1"
VERSION = "catalog-r02"
CATALOG = ROOT / f"{VERSION}.sqlite3"
SOURCES = ("OT", "OTA", "OTV", "OTR", "NP")
INPUTS = {
    "scene_scope": ROOT / "收录范围/场景.jsonl",
    "use_scope": ROOT / "收录范围/用点.jsonl",
    "np_scope": PROJECT / "编程组/统一素材索引/np-product-scope.json",
    "original": ROOT / "原始媒体/manifest.jsonl",
    "art": ROOT / "美术/索引.jsonl",
    "video": ROOT / "影音版本/影音变体.jsonl",
    "binding": ROOT / "运行绑定.jsonl",
}
SCOPE_STATUSES = {"selected", "candidate", "excluded"}
VARIANT_STATUSES = {"available", "unavailable", "selected", "candidate", "historical"}


class CatalogError(ValueError):
    pass


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def matches_sha256(path, expected):
    if not expected:
        return False
    try:
        return sha256(path) == expected
    except OSError:
        return False


def readonly(path):
    path = path.resolve()
    if not path.is_file():
        raise CatalogError(f"索引文件不存在 {path}")
    return path.as_uri() + "?mode=ro"


def attach_upstream(db, path):
    db.execute("ATTACH DATABASE ? AS origin", (readonly(path),))
    db.row_factory = sqlite3.Row


def read_rows(path):
    with path.open(encoding="utf-8-sig") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
                if not isinstance(item, dict):
                    raise CatalogError("JSONL 行须为对象")
                yield item
            except (ValueError, KeyError, TypeError) as error:
                raise CatalogError(f"{path}:{line_number} {error}") from error


def portable_path(path):
    path = Path(os.path.abspath(path))
    return (path.relative_to(ROOT) if path.is_relative_to(ROOT) else path).as_posix()


def physical_path(value):
    return ROOT / value if value else None


def create_schema(db):
    db.executescript("""
        CREATE TABLE metadata(name TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
        CREATE TABLE scope_scene(
            source TEXT NOT NULL, scene TEXT NOT NULL, status TEXT NOT NULL,
            record_json TEXT NOT NULL, PRIMARY KEY(source, scene)
        ) WITHOUT ROWID;
        CREATE TABLE scope_use(
            use_id INTEGER NOT NULL, scope_id INTEGER NOT NULL, record_json TEXT NOT NULL,
            PRIMARY KEY(use_id, scope_id)
        ) WITHOUT ROWID;
        CREATE TABLE scope_site(
            scope_id INTEGER PRIMARY KEY, source TEXT NOT NULL, scene TEXT NOT NULL,
            status TEXT NOT NULL, record_json TEXT NOT NULL
        );
        CREATE TABLE scope_asset(
            source TEXT NOT NULL, asset_key TEXT NOT NULL, gallery_only INTEGER NOT NULL,
            record_json TEXT NOT NULL, PRIMARY KEY(source, asset_key)
        ) WITHOUT ROWID;
        CREATE TABLE variant(
            variant_id INTEGER PRIMARY KEY, source TEXT, asset_key TEXT,
            category TEXT NOT NULL, job_id TEXT, status TEXT NOT NULL,
            representation TEXT, runtime_binding TEXT, path TEXT, processing_stage TEXT,
            completion_status TEXT,is_master INTEGER NOT NULL,is_result INTEGER NOT NULL,
            record_json TEXT NOT NULL
        );
        CREATE INDEX variant_asset ON variant(source, asset_key, category);
        CREATE INDEX variant_job ON variant(job_id, status, category);
        CREATE INDEX variant_path ON variant(path);
        CREATE TABLE variant_alias(
            source TEXT NOT NULL, asset_key TEXT NOT NULL,
            variant_id INTEGER NOT NULL REFERENCES variant(variant_id), relation TEXT NOT NULL,
            PRIMARY KEY(source, asset_key, variant_id, relation)
        ) WITHOUT ROWID;
        CREATE TABLE runtime_binding(
            source TEXT NOT NULL, asset_key TEXT NOT NULL, sha256 TEXT NOT NULL,
            record_json TEXT NOT NULL, PRIMARY KEY(source, asset_key, sha256)
        ) WITHOUT ROWID;
    """)


def ingest_scope(db, name, row):
    status = row["status"]
    if status not in SCOPE_STATUSES:
        raise CatalogError(f"未知收录状态 {status}")
    key = (row["source"], row["scene"])
    registered = db.execute("SELECT 1 FROM origin.scene WHERE source=? AND scene=?", key)
    if not registered.fetchone():
        raise CatalogError(f"收录行无 SQLite 原场 {key}")
    if name == "scene_scope":
        db.execute("INSERT INTO scope_scene VALUES (?,?,?,?)", (*key, status, encoded(row)))
        return
    scope_id = db.execute(
        "INSERT INTO scope_site(source,scene,status,record_json) VALUES (?,?,?,?)",
        (*key, status, encoded(row)),
    ).lastrowid
    keys = row.get("asset_keys")
    db.executemany("INSERT INTO scope_use VALUES (?,?,?)", (
        (use["use_id"], scope_id, encoded(row))
        for use in db.execute(
            "SELECT use_id,asset_key,site_json FROM origin.asset_use WHERE source=? AND scene=?", key
        )
        if json.loads(use["site_json"]) == row["site"] and (keys is None or use["asset_key"] in keys)
    ))


def ingest_variant(db, category, row, manifest):
    source, key = row.get("source"), row.get("asset_key")
    if source and source not in SOURCES and category != "art":
        raise CatalogError(f"未知来源 {source}")
    status = row["status"]
    if status not in VARIANT_STATUSES:
        raise CatalogError(f"未知文件状态 {status}")
    known = db.execute(
        "SELECT 1 FROM origin.asset WHERE source=? AND asset_key=?", (source, key)
    ).fetchone()
    if not known and category != "art":
        raise CatalogError(f"{category} 文件无 SQLite 原键 {(source, key)}")
    row["source_key_registered"] = bool(known)
    if category == "art":
        row["art_category"] = row.get("category")
    if category == "video" and row.get("representation") == "upscale_1080p60_h264":
        row.setdefault("processing_stage", "video_upscale")
        row.setdefault("completion_status", "completed")
        row.setdefault("is_upscale_result", True)
    row["is_master"] = row.get("processing_stage") == "upscale_master"
    row["is_result"] = row.get("is_upscale_result") is True
    if row.get("path"):
        path = manifest.parent / row["path"]
        if not path.is_file():
            raise CatalogError(f"清单文件不存在 {path}")
        row["path"] = portable_path(path)
        row.setdefault("media_format", path.suffix.removeprefix(".").casefold())
    elif status != "unavailable" and category != "art":
        raise CatalogError(f"文件记录缺少路径 {(source, key, status)}")
    result = db.execute(
        """INSERT INTO variant(source,asset_key,category,job_id,status,representation,
           runtime_binding,path,processing_stage,completion_status,is_master,is_result,record_json)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (source, key, category, row.get("job_id"), status, row.get("representation"),
         row.get("runtime_binding"), row.get("path"), row.get("processing_stage"),
         row.get("completion_status"), row["is_master"], row["is_result"], encoded(row)),
    )
    for alias in row.get("source_identities", []):
        if alias.get("source") and alias.get("asset_key"):
            db.execute("INSERT OR IGNORE INTO variant_alias VALUES (?,?,?,?)", (
                alias["source"], alias["asset_key"], result.lastrowid,
                alias.get("relation", "provenance"),
            ))


def no_overwrite(temporary, destination):
    if os.name == "nt":
        temporary.rename(destination)
    else:
        os.link(temporary, destination)


def build(args):
    output = args.out.resolve()
    if args.preflight and output == CATALOG:
        raise CatalogError("预检需指定独立输出文件")
    if output.exists():
        raise CatalogError(f"请指定新索引路径 {output}")
    input_files = INPUTS.copy()
    if args.preflight and not input_files["original"].is_file():
        input_files["original"] = ROOT / "原始媒体/pilot-manifest.jsonl"
    missing = [name for name, path in input_files.items() if not path.is_file()]
    if missing and not args.preflight:
        raise CatalogError(f"必需清单尚未到齐 {', '.join(missing)}")
    upstream_stat = args.upstream.stat()
    finger = sha256(args.upstream)
    with tempfile.TemporaryDirectory(prefix=".catalog-build-", dir=output.parent) as scratch:
        temporary = Path(scratch) / "catalog.sqlite3"
        with closing(sqlite3.connect(temporary.as_uri(), uri=True)) as db:
            attach_upstream(db, args.upstream)
            db.execute("PRAGMA foreign_keys=ON")
            create_schema(db)
            manifests = {}
            for name, path in input_files.items():
                if not path.is_file():
                    continue
                digest = sha256(path)
                if name == "np_scope":
                    scope = json.loads(path.read_bytes())
                    rows = scope["excluded_gallery_addresses"] + scope["excluded_audio_addresses"]
                    for row in rows:
                        db.execute("INSERT INTO scope_asset VALUES (?,?,?,?)", (
                            row["source"], row["key"], bool(row.get("gallery_only")), encoded(row),
                        ))
                else:
                    for row in read_rows(path):
                        if name in {"scene_scope", "use_scope"}:
                            ingest_scope(db, name, row)
                        elif name == "binding":
                            db.execute("INSERT INTO runtime_binding VALUES (?,?,?,?)", (
                                row["source"], row["asset_key"], row["sha256"], encoded(row),
                            ))
                        else:
                            ingest_variant(db, name, row, path)
                if sha256(path) != digest:
                    raise CatalogError(f"构建期间清单改变 {path}")
                manifests[name] = {"path": portable_path(path), "sha256": digest}
            counts = db.execute(
                "SELECT (SELECT count(*) FROM scope_scene),(SELECT count(*) FROM origin.scene)"
            ).fetchone()
            if not args.preflight and counts[0] != counts[1]:
                raise CatalogError(f"产品场景清单仅登记 {counts[0]}/{counts[1]} 个原场")
            duplicate = db.execute("""
                SELECT source,asset_key FROM variant
                WHERE category='original'
                GROUP BY source,asset_key HAVING count(*)>1 LIMIT 1
            """).fetchone()
            if duplicate:
                raise CatalogError(f"同源键有多条原件记录 {tuple(duplicate)}")
            original_counts = db.execute("""
                SELECT (SELECT count(*) FROM variant WHERE category='original'),
                       (SELECT count(*) FROM origin.asset)
            """).fetchone()
            if not args.preflight and original_counts[0] != original_counts[1]:
                raise CatalogError(f"原件清单仅登记 {original_counts[0]}/{original_counts[1]} 个原键")
            for source, key, digest, binding_json in db.execute("SELECT * FROM runtime_binding"):
                matched = db.execute(
                    """SELECT path FROM variant WHERE source=? AND asset_key=? AND category='art'
                       AND status='selected' AND json_extract(record_json,'$.sha256')=?""",
                    (source, key, digest),
                ).fetchone()
                if not matched and not args.preflight:
                    raise CatalogError(f"运行绑定无匹配的已收录物理变体 {(source, key, digest)}")
                if matched and sha256(physical_path(matched["path"])) != digest:
                    raise CatalogError(f"运行绑定文件指纹不符 {(source, key, digest)}")
                mapping = json.loads(binding_json)["geometry"]["texture_mapping"]
                for use_id in mapping["use_ids"]:
                    if not db.execute("""
                        SELECT 1 FROM origin.asset_use
                        WHERE source=? AND asset_key=? AND use_id=? AND resolved=1
                    """, (source, key, use_id)).fetchone():
                        raise CatalogError(f"运行绑定指向未经解析的原用点 {(source, key, use_id)}")
            final_stat = args.upstream.stat()
            if (final_stat.st_size, final_stat.st_mtime_ns) != (
                upstream_stat.st_size, upstream_stat.st_mtime_ns
            ):
                raise CatalogError("构建期间五源索引改变")
            metadata = {
                "schema": SCHEMA, "version": VERSION, "preflight": args.preflight,
                "manifests": manifests,
                "upstream": {"sha256": finger, "bytes": upstream_stat.st_size,
                             "mtime_ns": upstream_stat.st_mtime_ns},
            }
            db.executemany("INSERT INTO metadata VALUES (?,?)",
                           ((k, encoded(v)) for k, v in metadata.items()))
            if db.execute("PRAGMA main.quick_check").fetchone()[0] != "ok":
                raise CatalogError("产品索引结构检查失败")
            if db.execute("PRAGMA main.foreign_key_check").fetchone():
                raise CatalogError("产品索引外键检查失败")
            db.commit()
        no_overwrite(temporary, output)
    return {"path": str(output), "sha256": sha256(output), "metadata": metadata}


def open_catalog(args):
    db = sqlite3.connect(readonly(args.catalog), uri=True)
    try:
        attach_upstream(db, args.upstream)
        metadata = {k: json.loads(v) for k, v in db.execute("SELECT name,value FROM metadata")}
        if metadata["schema"] != SCHEMA:
            raise CatalogError("索引架构版本与工具不符")
        fingerprint = metadata["upstream"]
        stat = args.upstream.stat()
        if (fingerprint["bytes"], fingerprint["mtime_ns"]) != (stat.st_size, stat.st_mtime_ns):
            if sha256(args.upstream) != fingerprint["sha256"]:
                raise CatalogError("五源证据库有变化，需从当前原库重建目录")
        db.execute("PRAGMA query_only=ON")
        return db
    except Exception:
        db.close()
        raise


def scene_record(db, source, requested):
    exact = db.execute(
        "SELECT scene,record_json FROM origin.scene WHERE source=? AND scene=?", (source, requested)
    ).fetchone()
    if exact:
        return exact
    folded = requested.casefold()
    matches = [
        row for row in db.execute("SELECT scene,record_json FROM origin.scene WHERE source=?", (source,))
        if row["scene"].casefold() == folded
        or row["scene"].casefold().removesuffix(".sob").removesuffix(".tob") == folded
        or (source == "NP" and row["scene"].casefold().rsplit(":", 1)[-1] == folded)
    ]
    if len(matches) != 1:
        raise CatalogError(f"原场名无唯一匹配 {(source, requested)}")
    return matches[0]


def parse_variant(row, alias=False):
    data = json.loads(row["record_json"])
    data["category"] = row["category"]
    data["applies_to_exact_key"] = not alias and bool(data["source_key_registered"])
    path = physical_path(data.get("path"))
    data["catalog_path"] = data.get("path")
    data["path"] = str(path) if path else None
    data["file_exists"] = path.is_file() if path else False
    return data


def variant_binding(db, item):
    if item["category"] != "art" or not item["applies_to_exact_key"]:
        return
    row = db.execute("""
        SELECT record_json FROM runtime_binding WHERE source=? AND asset_key=? AND sha256=?
    """, (item.get("source"), item.get("asset_key"), item.get("sha256"))).fetchone()
    if row:
        item["catalog_binding"] = json.loads(row["record_json"])
        item["effective_runtime_binding"] = "verified_at_bound_use_sites"


def asset_variants(db, source, key):
    data = [
        parse_variant(row, (row["source"], row["asset_key"]) != (source, key))
        for row in db.execute("""
            SELECT * FROM variant WHERE source=? AND asset_key=?
            UNION SELECT v.* FROM variant v JOIN variant_alias a USING (variant_id)
            WHERE a.source=? AND a.asset_key=? ORDER BY variant_id
        """, (source, key, source, key))
    ]
    for item in data:
        variant_binding(db, item)
    return data


def gallery_use(native):
    role = str(native.get("role", "")).casefold()
    return "gallery" in role or "鑑賞" in role


def use_data(row, scene_scope):
    native = json.loads(row["record_json"])
    notes = json.loads(row["use_scope_json"])
    excluded = row["asset_scope_json"] and (not row["gallery_only"] or gallery_use(native))
    if excluded:
        product_status, reason = "excluded", "explicit_asset_exclusion"
    elif any(item["status"] == "excluded" for item in notes):
        product_status, reason = "excluded", "explicit_use_exclusion"
    elif row["status"] == "missing":
        product_status, reason = "missing", "original_reference_missing"
    elif row["resolved"] and any(item.get("admit_assets") and item["status"] == "selected" for item in notes):
        product_status, reason = "selected", "explicit_use_scope"
    elif scene_scope["status"] == "excluded":
        product_status, reason = "excluded", "scene_scope"
    elif not row["resolved"] or scene_scope["status"] != "selected":
        product_status, reason = "candidate", "unresolved_use_or_candidate_scene"
    elif scene_scope.get("use_policy", "scene_uses") != "scene_uses":
        product_status, reason = "candidate", "only_explicit_sites_selected_for_scene"
    else:
        product_status, reason = "selected", "resolved_reference_in_selected_scene"
    return {
        "use_id": row["use_id"], "site": json.loads(row["site_json"]),
        "site_coordinates": json.loads(row["site_coordinates"]),
        "kind": row["kind"], "name": row["name"], "asset_key": row["asset_key"],
        "status": row["status"], "is_resolved": bool(row["resolved"]),
        "product_status": product_status, "product_reason": reason,
        "role": native.get("role"), "candidate_asset_key": native.get("candidate_key"),
        "product_asset_exclusion": json.loads(row["asset_scope_json"]) if excluded else None,
        "product_scope_notes": notes, "native": native,
    }


USE_QUERY = """
    SELECT u.*,sc.record_json AS scene_scope_json,
           (SELECT json_group_array(json(su.record_json)) FROM scope_use su
            WHERE su.use_id=u.use_id) AS use_scope_json,
           sa.record_json AS asset_scope_json,sa.gallery_only
    FROM origin.asset_use u
    LEFT JOIN scope_scene sc ON sc.source=u.source AND sc.scene=u.scene
    LEFT JOIN scope_asset sa ON sa.source=u.source AND sa.asset_key=u.asset_key
"""


def scoped(row):
    return json.loads(row["scene_scope_json"]) if row["scene_scope_json"] else {
        "source": row["source"], "scene": row["scene"], "status": "candidate",
        "reason": "scope_manifest_not_available",
    }


def select_media(properties, variants, native, uses):
    original = next((item for item in variants if item["category"] == "original"
                     and item["applies_to_exact_key"] and item["status"] == "available"
                     and item["file_exists"]), None)
    preferred = original
    eligible = {}
    for item in variants:
        if item["category"] == "original":
            continue
        if not item["applies_to_exact_key"] or item["status"] != "selected" or not item["file_exists"]:
            continue
        if properties["kind"] == "video" and item["representation"] == "godot_theora":
            if item.get("runtime_binding") == "verified" and Path(item["path"]).suffix.lower() == ".ogv":
                if matches_sha256(item["path"], item.get("sha256")):
                    eligible[item["path"]] = item, None
            continue
        if properties["kind"] != "image":
            continue
        if item["representation"] not in {"proportional_master", "verified_full_texture"}:
            continue
        binding = item.get("catalog_binding") or item
        if binding.get("runtime_binding") != "verified":
            continue
        mapping = (binding.get("geometry") or {}).get("texture_mapping", {})
        roles = set(mapping.get("compatible_roles", []))
        if mapping.get("mode") != "same_full_texture" or not uses or any(u["role"] not in roles for u in uses):
            continue
        verified_use_ids = set(mapping.get("use_ids", []))
        if verified_use_ids and any(u["use_id"] not in verified_use_ids for u in uses):
            continue
        old_size = [native.get("width"), native.get("height")]
        if mapping.get("native_size") != old_size:
            continue
        new_size = [item.get("width"), item.get("height")]
        if not all(type(size) is int and size > 0 for size in old_size + new_size):
            continue
        ow, oh = old_size
        nw, nh = new_size
        if nw * oh == nh * ow and nw > ow and matches_sha256(item["path"], item.get("sha256")):
            eligible[item["path"]] = dict(item, binding_evidence=binding.get("evidence")), nw / ow
    if len(eligible) == 1:
        item, scale = next(iter(eligible.values()))
        preferred = dict(item, texture_scale=[scale, scale] if scale else None,
                         effective_runtime_binding="verified")
    return original, preferred


def asset_data(db, row, uses, profile):
    native = json.loads(row["record_json"])
    properties = {k: row[k] for k in ("source", "asset_key", "kind", "name", "entity_id", "presence")}
    variants = asset_variants(db, row["source"], row["asset_key"])
    original, preferred = select_media(properties, variants, native, uses)
    active = original if profile == "original" else preferred
    return {
        **properties, "locator": json.loads(row["locator_json"]),
        "original": original, "preferred": preferred, "resolved": active, "variants": variants,
        "upscale_masters": [v for v in variants if v["is_master"]],
        "upscale_results": [v for v in variants if v["is_result"]],
        "product_statuses": dict(Counter(u["product_status"] for u in uses)),
        "roles": sorted({u["role"] for u in uses if u["role"]}),
        "native": native,
    }


def scene_query(db, args):
    scene = scene_record(db, args.source, args.scene)
    params = (args.source, scene["scene"])
    scope = db.execute(
        "SELECT record_json FROM scope_scene WHERE source=? AND scene=?", params
    ).fetchone()
    scene_scope = json.loads(scope[0]) if scope else {
        "source": args.source, "scene": scene["scene"], "status": "candidate",
        "reason": "scope_manifest_not_available",
    }
    uses = []
    uses_by_key = defaultdict(list)
    for row in db.execute(USE_QUERY + " WHERE u.source=? AND u.scene=? ORDER BY u.input_line", params):
        use = use_data(row, scene_scope)
        uses.append(use)
        if use["asset_key"]:
            uses_by_key[use["asset_key"]].append(use)
    assets = []
    for key, references in uses_by_key.items():
        row = db.execute("SELECT * FROM origin.asset WHERE source=? AND asset_key=?",
                         (args.source, key)).fetchone()
        assets.append(asset_data(db, row, references, args.profile))
    return {
        "schema": SCHEMA, "profile": args.profile, "source": args.source, "scene": scene["scene"],
        "scene_scope": scene_scope, "scene_native": json.loads(scene["record_json"]),
        "scope_sites": [json.loads(row[0]) for row in db.execute(
            "SELECT record_json FROM scope_site WHERE source=? AND scene=? ORDER BY scope_id", params)],
        "counts": {"uses": len(uses), "sites": len({encoded(u["site_coordinates"]) for u in uses}),
                   "assets": len(assets), "resolved_files": sum(a["resolved"] is not None for a in assets),
                   "product_uses": dict(Counter(u["product_status"] for u in uses))},
        "uses": uses, "assets": assets,
    }


def asset_query(db, args):
    if args.limit < 0:
        raise CatalogError("用点上限应为非负整数")
    key = (args.source, args.asset_key)
    row = db.execute("SELECT * FROM origin.asset WHERE source=? AND asset_key=?", key).fetchone()
    if not row:
        raise CatalogError(f"未知来源素材键 {key}")
    uses = []
    for use in db.execute(USE_QUERY + " WHERE u.source=? AND u.asset_key=? ORDER BY u.scene,u.input_line", key):
        uses.append(dict(use_data(use, scoped(use)), scene=use["scene"]))
    data = asset_data(db, row, uses, args.profile)
    data["uses_total"] = len(uses)
    data["uses"] = uses if args.limit == 0 else uses[:args.limit]
    data["roles_in_use"] = dict(Counter(u["role"] or "(无原角色标签)" for u in uses))
    data["versions"] = versions(db, row)
    excluded = db.execute("SELECT record_json FROM scope_asset WHERE source=? AND asset_key=?", key).fetchone()
    data["product_exclusion"] = json.loads(excluded[0]) if excluded else None
    return data


def versions(db, asset):
    compact = "source,asset_key,name,kind,entity_id,raw_evidence,active_decoded_evidence,locator_json"
    entity = db.execute("SELECT * FROM origin.entity WHERE entity_id=?", (asset["entity_id"],)).fetchone()
    exact = [dict(row) for row in db.execute(
        f"SELECT {compact} FROM origin.asset WHERE entity_id=? ORDER BY source,asset_key", (asset["entity_id"],)
    )]
    same_name = [dict(row) for row in db.execute(
        f"SELECT {compact} FROM origin.asset WHERE kind=? AND name_folded=? ORDER BY source,asset_key",
        (asset["kind"], asset["name_folded"]),
    )]
    group = db.execute("SELECT * FROM origin.name_group WHERE kind=? AND name_folded=?",
                       (asset["kind"], asset["name_folded"])).fetchone()
    art = []
    for row in db.execute("""
        SELECT g.art_id,g.canonical_source,g.canonical_key,g.evidence_json,m.mapping_json
        FROM origin.art_member m JOIN origin.art_group g USING (art_id)
        WHERE m.source=? AND m.asset_key=? ORDER BY g.art_id
    """, (asset["source"], asset["asset_key"])):
        art.append({k.removesuffix("_json"): json.loads(row[k]) if k.endswith("_json") else row[k]
                    for k in row.keys()})
    for group_data in art:
        group_data["members"] = [
            {"source": row["source"], "asset_key": row["asset_key"],
             "native_mapping": json.loads(row["mapping_json"])}
            for row in db.execute(
                "SELECT * FROM origin.art_member WHERE art_id=? ORDER BY source,asset_key",
                (group_data["art_id"],),
            )
        ]
    for row in exact + same_name:
        row["locator"] = json.loads(row.pop("locator_json"))
    return {"exact_entity": dict(entity) if entity else None, "exact_members": exact,
            "same_name_members": same_name, "same_name_difference": dict(group) if group else None,
            "same_art": art}


def name_query(db, args):
    folded = args.name.replace("\\", "/").casefold()
    params = (folded, args.kind, args.kind)
    assets = []
    for row in db.execute("""
        SELECT source,asset_key,name,kind,entity_id,locator_json FROM origin.asset
        WHERE name_folded=? AND (? IS NULL OR kind=?) ORDER BY source,asset_key
    """, params):
        data = dict(row)
        data["locator"] = json.loads(data.pop("locator_json"))
        assets.append(data)
    uses = [dict(row) for row in db.execute("""
        SELECT source,scene,kind,asset_key,status,count(*) AS uses
        FROM origin.asset_use WHERE name_folded=? AND (? IS NULL OR kind=?)
        GROUP BY source,scene,kind,asset_key,status ORDER BY source,scene,kind,asset_key
    """, params)]
    return {"name": args.name, "assets": assets, "scene_uses": uses}


def variant_trace(db, source, key):
    if not key:
        return None
    original = db.execute("""
        SELECT source,asset_key,kind,name,locator_json FROM origin.asset WHERE source=? AND asset_key=?
    """, (source, key)).fetchone()
    if not original:
        return None
    data = dict(original)
    data["locator"] = json.loads(data.pop("locator_json"))
    data["uses"] = [
        dict(scene=row["scene"], use_count=row["uses"]) for row in db.execute("""
            SELECT scene,count(*) AS uses FROM origin.asset_use
            WHERE source=? AND asset_key=? GROUP BY scene ORDER BY scene
        """, (source, key))
    ]
    return data


def variants_query(db, args):
    if args.job:
        variants = [parse_variant(row) for row in db.execute(
            "SELECT * FROM variant WHERE job_id=? ORDER BY variant_id", (args.job,))]
    elif args.path:
        path = args.path
        if path.is_absolute() or path.is_file():
            path = portable_path(path)
        variants = [parse_variant(row) for row in db.execute(
            "SELECT * FROM variant WHERE path=? ORDER BY variant_id", (Path(path).as_posix(),)
        )]
        if not variants and not args.path.is_absolute() and len(args.path.parts) == 1:
            variants = [parse_variant(row) for row in db.execute("""
                SELECT * FROM variant
                WHERE substr(replace(path, char(92), '/'), -length(?) - 1)='/' || ?
                ORDER BY variant_id
            """, (args.path.name, args.path.name))]
    else:
        variants = asset_variants(db, args.asset[0].upper(), args.asset[1])
    data = []
    for item in variants:
        if args.layers == "masters" and not item["is_master"]:
            continue
        if args.layers == "results" and not item["is_result"]:
            continue
        variant_binding(db, item)
        item["trace"] = variant_trace(db, item.get("source"), item.get("asset_key"))
        data.append(item)
    return data


def stats(db):
    return {
        "metadata": {k: json.loads(v) for k, v in db.execute("SELECT name,value FROM metadata")},
        "scene_scope": [dict(row) for row in db.execute(
            "SELECT source,status,count(*) AS scenes FROM scope_scene GROUP BY source,status")],
        "media": [dict(row) for row in db.execute(
            "SELECT category,status,count(*) AS rows FROM variant GROUP BY category,status")],
        "verified_image_bindings": db.execute("SELECT count(*) FROM runtime_binding").fetchone()[0],
        "art_visual_reviews": [dict(row) for row in db.execute("""
            SELECT source,status,runtime_binding,
                   json_extract(record_json,'$.visual_review.selection_method') AS selection_method,
                   count(*) AS rows
            FROM variant
            WHERE category='art'
              AND json_extract(record_json,'$.visual_review.status')='passed'
              AND json_extract(record_json,'$.media_acceptance')='user_visual_review_passed'
            GROUP BY source,status,runtime_binding,selection_method
            ORDER BY source,status,runtime_binding,selection_method
        """)],
        "art_layers": [dict(row) for row in db.execute("""
            SELECT processing_stage,completion_status,is_master,is_result,count(*) AS rows
            FROM variant WHERE category='art'
            GROUP BY processing_stage,completion_status,is_master,is_result
        """)],
    }


def human(result):
    if isinstance(result, dict) and "scene_scope" in result and "uses" in result:
        print(result["source"], result["scene"], result["scene_scope"]["status"], encoded(result["counts"]))
        by_key = {a["asset_key"]: a for a in result["assets"]}
        for use in result["uses"]:
            asset = by_key.get(use["asset_key"])
            media = asset["resolved"] if asset else None
            print(encoded(use["site"]), use["status"], use["product_status"],
                  use["role"] or "-", use["name"], media["path"] if media else "—")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=CATALOG)
    parser.add_argument("--upstream", type=Path, default=UPSTREAM)
    sub = parser.add_subparsers(dest="command", required=True)
    rebuild = sub.add_parser("build", help="用当前清单生成一份新的产品覆盖库")
    rebuild.add_argument("--out", type=Path, default=CATALOG)
    rebuild.add_argument("--preflight", action="store_true", help="允许预检时部分清单尚未到齐")
    for command in ("scene", "export", "asset"):
        query = sub.add_parser(command)
        query.add_argument("source", choices=SOURCES, type=str.upper)
        query.add_argument("asset_key" if command == "asset" else "scene")
        query.add_argument("--profile", choices=("preferred", "original"), default="preferred")
        if command == "scene":
            query.add_argument("--format", choices=("text", "json"), default="text")
        elif command == "export":
            query.add_argument("--out", type=Path, required=True)
        else:
            query.add_argument("--limit", type=int, default=50, help="原用点明细上限，0 为全部")
    query = sub.add_parser("name", help="按完整原登记名或调用名查找")
    query.add_argument("name")
    query.add_argument("--kind", choices=("image", "audio", "video", "other"))
    query = sub.add_parser("variants", help="查询已收件、候选和历史文件")
    search = query.add_mutually_exclusive_group(required=True)
    search.add_argument("--job")
    search.add_argument("--asset", nargs=2, metavar=("SOURCE", "KEY"))
    search.add_argument("--path", type=Path, help="实体绝对路径、库内路径或完整文件名")
    query.add_argument("--layers", choices=("all", "masters", "results"), default="all")
    sub.add_parser("stats")
    args = parser.parse_args()
    if args.command == "build":
        human(build(args))
        return
    with closing(open_catalog(args)) as db:
        if args.command in {"export", "scene"}:
            data = scene_query(db, args)
        elif args.command == "asset":
            data = asset_query(db, args)
        elif args.command == "name":
            data = name_query(db, args)
        elif args.command == "variants":
            data = variants_query(db, args)
        else:
            data = stats(db)
    if args.command == "export":
        payload = encoded(data) + "\n"
        output = args.out.resolve()
        with tempfile.TemporaryDirectory(prefix=".scene-export-", dir=output.parent) as scratch:
            temporary = Path(scratch) / "scene.json"
            temporary.write_text(payload, encoding="utf-8", newline="\n")
            no_overwrite(temporary, output)
        human(data["counts"])
    elif getattr(args, "format", None) == "json":
        print(encoded(data))
    else:
        human(data)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError, sqlite3.Error) as error:
        print(f"素材库错误 {error}", file=sys.stderr)
        raise SystemExit(1) from None
