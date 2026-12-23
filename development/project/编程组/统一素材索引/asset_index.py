"""按场景、原名或精确内容组查五源素材。"""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import sys

from asset_data import (
    DATABASE, KINDS, SCHEMA_VERSION, SOURCES, USE_STATUSES, DataError, build, folded_name, json_text,
)

HERE = Path(__file__).resolve().parent
DEFAULT_DB = HERE.parents[3] / "工具" / "五源素材索引" / DATABASE


def read_db(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version != SCHEMA_VERSION:
        db.close()
        raise DataError(f"不支持的素材数据库版本 {version}，当前支持 {SCHEMA_VERSION}")
    db.execute("PRAGMA query_only=ON")
    return db


def selector(db, source, scene):
    row = db.execute("SELECT record_json FROM scene WHERE source=? AND scene=?", (source, scene)).fetchone()
    if row is not None:
        return scene, json.loads(row[0])
    requested = scene.casefold().removesuffix(".sob")
    alternatives = [(row[0], json.loads(row[1])) for row in db.execute(
        "SELECT scene, record_json FROM scene WHERE source=?", (source,)
    ) if row[0].casefold().removesuffix(".sob") == requested]
    if len(alternatives) == 1:
        return alternatives[0]
    if alternatives:
        raise DataError(f"{source} 场景 {scene} 有多个匹配，请用完整场景名")
    raise DataError(f"数据库没有场景 {source} {scene}，可用 scenes 检索")


def decoded(value):
    return json.loads(value) if value is not None else None


def view_asset(row):
    return {
        "source": row["source"], "key": row["asset_key"], "kind": row["kind"], "name": row["name"],
        "entity": row["entity_id"], "locator": decoded(row["locator_json"]),
        "asset_presence": row["presence"],
        "raw_identity": row["raw_reason"], "decoded_identity": row["decoded_reason"],
        "decoded_identity_used": row["active_decoded_evidence"] is not None,
        "original": decoded(row["record_json"]),
    }


def view_use(row):
    return {
        "source": row["source"], "scene": row["scene"], "site": decoded(row["site_json"]),
        "kind": row["kind"], "name": row["name"],
        "status": row["status"], "resolved": bool(row["resolved"]), "key": row["asset_key"],
        "entity": row["entity_id"], "locator": decoded(row["locator_json"]),
        "asset_name": row["asset_name"], "asset_presence": row["asset_presence"],
        "input_line": row["input_line"], "original": decoded(row["record_json"]),
    }


def limited_dataset(db, query, args, limit):
    count = db.execute(f"SELECT COUNT(*) FROM ({query})", args).fetchone()[0]
    return count, db.execute(query + " LIMIT ?", (*args, limit or -1))


def use_rows(db, where, args, limit):
    total, rows = limited_dataset(db, f"""
        SELECT u.*, a.entity_id, a.locator_json, a.name AS asset_name, a.presence AS asset_presence
        FROM asset_use u LEFT JOIN asset a USING(source, asset_key)
        WHERE {where} ORDER BY u.use_id
    """, args, limit)
    return total, [view_use(row) for row in rows]


def query_scene(db, args):
    scene_key, scene = selector(db, args.source, args.scene)
    conditions = {"u.source": args.source, "u.scene": scene_key, "u.kind": args.kind, "u.status": args.status}
    filter_values = {key: value for key, value in conditions.items() if value is not None}
    where = " AND ".join(f"{key}=?" for key in filter_values)
    total, refs = use_rows(db, where, tuple(filter_values.values()), args.limit)
    return {"source": args.source, "scene": scene, "matched": total, "uses": refs}


def query_scenes(db, args):
    rows = db.execute("SELECT scene, record_json FROM scene WHERE source=? ORDER BY scene", (args.source,))
    matching = [decoded(row["record_json"]) for row in rows if args.contains.casefold() in row["scene"].casefold()]
    return {"source": args.source, "matched": len(matching), "scenes": matching[:args.limit or None]}


def query_asset(db, args):
    row = db.execute("SELECT * FROM asset WHERE source=? AND asset_key=?", (args.source, args.key)).fetchone()
    if row is None:
        raise DataError(f"数据库没有素材键 {args.source} {args.key}")
    total, refs = use_rows(db, "u.source=? AND u.asset_key=?", (args.source, args.key), args.limit)
    art = [value[0] for value in db.execute(
        "SELECT art_id FROM art_member WHERE source=? AND asset_key=? ORDER BY art_id", (args.source, args.key)
    )]
    return {"asset": view_asset(row), "matched": total, "uses": refs, "logical_art_groups": art}


def query_name(db, args):
    where, values = "name_folded=?", (folded_name(args.name),)
    for field, value in (("kind", args.kind), ("source", args.source)):
        if value is not None:
            where += f" AND {field}=?"
            values += (value,)
    total, assets = limited_dataset(db, f"SELECT * FROM asset WHERE {where} ORDER BY source, asset_key",
                                    values, args.limit)
    group_where, group_values = "n.name_folded=?", (folded_name(args.name),)
    if args.kind is not None:
        group_where += " AND n.kind=?"
        group_values += (args.kind,)
    if args.source is not None:
        group_where += """ AND EXISTS(
            SELECT 1 FROM asset a WHERE a.source=? AND a.name_folded=n.name_folded
                  AND a.kind=n.kind AND a.entity_id IS NOT NULL
        )"""
        group_values += (args.source,)
    groups = db.execute(f"SELECT n.* FROM name_group n WHERE {group_where} ORDER BY n.kind", group_values)
    use_filters = {"u.name_folded": folded_name(args.name), "u.kind": args.kind,
                   "u.source": args.source, "u.status": args.status}
    use_filters = {key: value for key, value in use_filters.items() if value is not None}
    use_count, refs = use_rows(db, " AND ".join(f"{key}=?" for key in use_filters),
                               tuple(use_filters.values()), args.limit)
    return {"name": args.name, "matched": total, "assets": [view_asset(asset) for asset in assets],
            "groups": [dict(row) for row in groups], "matched_use_rows": use_count, "uses": refs}


def query_art(db, args):
    if args.group is None:
        total, rows = limited_dataset(db, "SELECT art_id, evidence_json FROM art_group ORDER BY art_id",
                                      (), args.limit)
        return {"matched": total, "groups": [{"group": row[0], "evidence": decoded(row[1])} for row in rows]}
    claim = db.execute("SELECT * FROM art_group WHERE art_id=?", (args.group,)).fetchone()
    if claim is None:
        raise DataError(f"数据库没有逻辑原画组 {args.group}")
    canonical = db.execute("SELECT * FROM asset WHERE source=? AND asset_key=?",
                           (claim["canonical_source"], claim["canonical_key"])).fetchone()
    total, rows = limited_dataset(db, """
        SELECT a.*, m.mapping_json FROM art_member m JOIN asset a USING(source, asset_key)
        WHERE m.art_id=? ORDER BY m.source, m.asset_key
    """, (args.group,), args.limit)
    assets = [{**view_asset(row), "version_mapping": decoded(row["mapping_json"])} for row in rows]
    return {"art_claim": decoded(claim["record_json"]), "canonical": view_asset(canonical),
            "matched": total, "assets": assets}


def query_entity(db, args):
    if re.fullmatch(r"[0-9a-fA-F]{6,64}", args.entity_id) is None:
        raise DataError("内容组 ID 必须是至少六位的十六进制前缀")
    entity_id = args.entity_id.lower()
    groups = db.execute("SELECT * FROM entity WHERE entity_id GLOB ? ORDER BY entity_id LIMIT 2",
                        (entity_id + "*",)).fetchall()
    if len(groups) != 1:
        raise DataError("找不到内容组" if not groups else "内容组前缀有歧义，请输入更多字符")
    entity = dict(groups[0])
    entity["canonical"] = decoded(entity["canonical"])
    total, rows = limited_dataset(db, """
        SELECT a.* FROM asset a WHERE entity_id=? ORDER BY
          EXISTS(SELECT 1 FROM asset_use u WHERE u.source=a.source AND u.asset_key=a.asset_key AND u.resolved=1) DESC,
          CASE a.source WHEN 'OT' THEN 0 WHEN 'OTA' THEN 1 WHEN 'OTV' THEN 2 WHEN 'OTR' THEN 3 ELSE 4 END,
          a.asset_key
        """, (entity["entity_id"],), args.limit)
    assets = [view_asset(row) for row in rows]
    return {"entity": entity, "representative": assets[0], "matched": total, "assets": assets}



def query_stats(db, args):
    stats = decoded(db.execute("SELECT document_json FROM build_metadata WHERE name='summary'").fetchone()[0])
    if args.source is not None:
        stats = stats["by_source"][args.source]
    if args.kind is not None:
        stats = stats["by_kind"][args.kind]
    return {"source": args.source, "kind": args.kind, "statistics": stats}


def describe_use(row):
    values = [json_text(row["site"]), row["kind"], row["name"], row["status"]]
    if row["key"] is not None:
        key_label = "已关联" if row["resolved"] else ("素材标为缺件" if row["asset_presence"] == "missing" else "候选")
        values.append(f"{key_label} {row['key']}")
    if row["entity"] is not None:
        values.append("组 " + row["entity"][:12])
    if row["locator"] is not None:
        values.append(json_text(row["locator"]))
    for field in ("via", "role", "condition"):
        value = row["original"].get(field)
        if value is not None:
            values.append(f"{field}={json_text(value)}")
    print("\t".join((row["source"], row["scene"], *values)))


def display(data, command, use_json):
    if use_json or command == "stats":
        print(json.dumps(data["statistics"] if command == "stats" and not use_json else data,
                         indent=2, ensure_ascii=False))
        return
    if command == "scenes":
        print(f"{data['source']} 匹配 {data['matched']} 场")
        for row in data["scenes"]:
            print(row["scene"])
        shown = data["scenes"]
    elif command == "art" and "art_claim" not in data:
        print(f"{data['matched']} 组人工判定原画")
        shown = data["groups"]
        for group in shown:
            print(group["group"] + "\t" + json_text(group["evidence"]))
    elif command in ("scene", "asset"):
        if command == "scene":
            print(f"{data['source']} 场景 {data['scene']['scene']}，{data['matched']} 条素材使用记录")
        else:
            asset = data["asset"]
            print(f"{asset['source']} {asset['key']}，{data['matched']} 条引用")
            print("原定位 " + json_text(asset["locator"]))
            print("内容组 " + (asset["entity"] or "无，素材标为缺件"))
            if data["logical_art_groups"]:
                print("人工原画组 " + "、".join(data["logical_art_groups"]))
        shown = data["uses"]
        for row in shown:
            describe_use(row)
    else:
        if command == "entity":
            print(f"内容组 {data['entity']['entity_id']}，依据 {data['entity']['basis']}")
            representative = data["representative"]
            print(f"共用来源 {representative['source']} {representative['key']}")
        elif command == "art":
            print("人工判定原画 " + data["art_claim"]["group"])
            print("判定依据 " + json_text(data["art_claim"]["evidence"]))
            canonical = data["canonical"]
            print(f"主图 {canonical['source']} {canonical['key']}  " + json_text(canonical["locator"]))
        else:
            print(f"{data['name']}，{data['matched']} 条原素材登记")
            for group in data["groups"]:
                print(f"{group['kind']}  同名组 " + json_text(group))
        shown = data["assets"]
        for row in shown:
            identity = row["entity"][:12] if row["entity"] else "素材标为缺件"
            print("\t".join((row["source"], row["kind"], row["name"], row["key"], identity,
                             json_text(row["locator"]))))
            if command == "art":
                print("版本映射 " + json_text(row["version_mapping"]))
    if command == "name":
        print(f"{data['matched_use_rows']} 条同原请求名的用点")
        for row in data["uses"]:
            describe_use(row)
        if data["matched_use_rows"] > len(data["uses"]):
            print(f"还有 {data['matched_use_rows'] - len(data['uses'])} 条用点，使用 --limit 0 显示全部")
    extra = data["matched"] - len(shown)
    if extra:
        print(f"还有 {extra} 条，使用 --limit 0 显示全部")


def nonnegative(value):
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("需要非负整数")
    return number


def query_options(parser, *, limit=True):
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="SQLite 路径，默认使用工程工具目录中的索引")
    parser.add_argument("--json", action="store_true", help="输出 JSON，包含原元数据")
    if limit:
        parser.add_argument("--limit", type=nonnegative, default=50, help="返回条数，0 表示全部")


def source_argument(parser, name="source"):
    parser.add_argument(name, choices=SOURCES, type=str.upper)


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    create = sub.add_parser("build", help="从五个固定输入重建 SQLite")
    create.add_argument("--input", type=Path, required=True, metavar="ROOT")
    create.add_argument("--output", type=Path, required=True, metavar="NEW_DIRECTORY")
    create.add_argument("--art-claims", type=Path, help="已审人工判定原画 JSONL")

    scenes = sub.add_parser("scenes", help="列出一个来源的原场景")
    query_options(scenes)
    source_argument(scenes)
    scenes.add_argument("--contains", default="", help="场景名的一部分")

    scene = sub.add_parser("scene", help="查一个原场景的素材使用及原位置")
    query_options(scene)
    source_argument(scene)
    scene.add_argument("scene")
    scene.add_argument("--kind", choices=KINDS)
    scene.add_argument("--status", choices=USE_STATUSES)

    asset = sub.add_parser("asset", help="查一个来源素材键及引用")
    query_options(asset)
    source_argument(asset)
    asset.add_argument("key")

    name = sub.add_parser("name", help="按素材原登记名称查同名素材")
    query_options(name)
    name.add_argument("name")
    name.add_argument("--kind", choices=KINDS)
    source_argument(name, "--source")
    name.add_argument("--status", choices=USE_STATUSES, help="按原请求的使用状态筛选用点")

    art = sub.add_parser("art", help="查人工判定的逻辑原画组")
    query_options(art)
    art.add_argument("group", nargs="?")

    entity = sub.add_parser("entity", help="查精确共用组及各来源定位")
    query_options(entity)
    entity.add_argument("entity_id")

    stats = sub.add_parser("stats", help="显示索引统计")
    query_options(stats, limit=False)
    source_argument(stats, "--source")
    stats.add_argument("--kind", choices=KINDS)
    return cli


QUERIES = {"scenes": query_scenes, "scene": query_scene, "asset": query_asset,
           "name": query_name, "art": query_art, "entity": query_entity, "stats": query_stats}


def main():
    cli = parser()
    args = cli.parse_args()
    try:
        if args.command == "build":
            stats = build(args.input, args.output, args.art_claims)
            print(f"{args.output.resolve()} | "
                  f"{stats['totals']['assets']['asset_rows']} 个素材登记 | "
                  f"{stats['totals']['uses']['use_rows']} 条使用记录")
        else:
            with closing(read_db(args.db)) as db:
                display(QUERIES[args.command](db, args), args.command, args.json)
    except (OSError, ValueError, sqlite3.Error) as error:
        print(f"素材索引错误 {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

