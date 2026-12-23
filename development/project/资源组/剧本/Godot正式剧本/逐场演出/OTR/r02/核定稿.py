"""把 OTR 精确准入用点联到五源定稿候选的实体和几何。"""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path

from 构建 import HERE, LIB, connect, file_sha, lines, rows, sha, stable


def json_value(raw):
    return json.loads(raw) if raw is not None else None


def run(version, verify):
    candidate = LIB / "五源定稿候选" / version
    database = candidate / "catalog.sqlite3"
    receipt = candidate / "verification.json"
    if not database.is_file() or not receipt.is_file():
        raise SystemExit(f"候选尚未完成数据库和文件复读：{candidate}")
    approved = {r["use_id"]: r for r in rows(HERE / "素材用点.jsonl")}
    withheld = {r["use_id"]: r for r in rows(HERE / "准入差额.jsonl")}
    assets = {r["asset_key"]: r for r in rows(HERE / "原素材实体.jsonl")}
    output = []
    with closing(connect(database)) as db:
        calls = {
            r[0]: r[1:] for r in db.execute("""
                SELECT use_id,scene,site_json,asset_key,kind,role,original_status,scope_status,
                       selection_status,reason,canonical_id,geometry_json,selection_evidence_json
                FROM asset_call WHERE source='OTR' ORDER BY use_id
            """)
        }
        parts = defaultdict(dict)
        for row in db.execute("""
            SELECT a.canonical_id,a.operation,a.composition_json,p.part,o.object_id,o.relative_path,o.byte_sha256
            FROM canonical_asset a
            JOIN asset_part p USING(canonical_id) JOIN media_object o USING(object_id)
            WHERE EXISTS (SELECT 1 FROM asset_call c WHERE c.source='OTR'
                          AND c.canonical_id=a.canonical_id AND c.scope_status='selected')
            ORDER BY a.canonical_id,p.part
        """):
            identifier, operation, composition, part, object_id, path, digest = row
            assert (candidate / path).resolve().is_relative_to(candidate.resolve()), path
            assert (candidate / path).is_file(), path
            recipe = parts[identifier]
            recipe["operation"] = operation
            recipe["composition"] = json_value(composition)
            recipe.setdefault("parts", {})[part] = {
                "object_id": object_id, "relative_path": path, "sha256": digest,
            }
        original_ids = dict(db.execute("SELECT asset_key,raw_sha256 FROM asset_alias WHERE source='OTR'"))
        selected = {i for i, row in calls.items() if row[6] == "selected"}
        assert selected == set(approved), (sorted(selected - approved.keys()), sorted(approved.keys() - selected))
        for i, source in withheld.items():
            row = calls.get(i)
            if row is not None:
                assert (row[0], json_value(row[1]), row[2]) == (
                    source["scene"], source["site"], source["asset_key"])
                assert row[6] != "selected" and row[9] is None, i
        by_original_position = defaultdict(set)
        for reference in approved.values():
            by_original_position[(reference["scene"], reference["coordinate"]["start"], reference["role"])].add(
                reference["asset_key"])
        for use_id, source in approved.items():
            (scene, site, asset, kind, role, raw_status, scope,
             status, reason, identifier, geometry, evidence) = calls[use_id]
            assert (scene, json_value(site), asset, role, raw_status, scope) == (
                source["scene"], source["site"], source["asset_key"], source["role"],
                source["original_status"], "selected"), use_id
            original = assets[asset]
            assert kind == original["kind"] and original_ids[asset] == original["source_sha256"], use_id
            actual_geometry = json_value(geometry)
            if kind == "image":
                anchor = original["origin"]
                assert actual_geometry["native_origin"] == [anchor["x"], anchor["y"]], use_id
                assert actual_geometry["native_size"] == original["dedup_material"]["dimensions"], use_id
            if asset == "OTR:sys.lpk:ss_bg.gmp":
                layout = actual_geometry["native_bindings"]
                assert layout["registration_count"] == 9
                images = {"OTR:sys.lpk:" + r["member_name"].lower() for r in layout["sprite_registrations"]}
                key = (scene, source["coordinate"]["start"], "gmp-control-atlas")
                assert images == by_original_position[key], use_id
            output.append({
                "source": "OTR", "scene": scene, "site": source["site"], "use_id": use_id,
                "asset_key": asset, "coordinate": source["coordinate"], "original_scope": scope,
                "candidate_version": version, "selection_status": status, "reason": reason,
                "canonical_id": identifier, "recipe": parts[identifier] if identifier else None,
                "original_origin": original.get("origin"), "geometry": actual_geometry,
                "selection_evidence": json_value(evidence),
            })

    output_data = lines(output)
    result = {
        "candidate": version,
        "candidate_catalog_sha256": file_sha(database),
        "candidate_receipt_sha256": file_sha(receipt),
        "source_uses_sha256": file_sha(HERE / "素材用点.jsonl"),
        "withheld_uses": len(withheld),
        "checked_uses": len(approved),
        "bound_uses": sum(1 for r in output if r["canonical_id"] is not None),
        "canonical_recipes": len(parts),
        "states": Counter(r["selection_status"] for r in output),
        "pending_reasons": Counter(r["reason"] for r in output if r["canonical_id"] is None),
        "mapping_sha256": sha(output_data.encode("utf-8")),
    }
    for path, content in [
        (HERE / f"候选绑定-{version}.jsonl", output_data),
        (HERE / f"候选复验-{version}.json", stable(result) + "\n"),
    ]:
        encoded = content.encode("utf-8")
        if verify:
            assert path.read_bytes() == encoded, path
        else:
            with path.open("xb") as stream:
                stream.write(encoded)
    print(stable(result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="五源定稿候选目录名")
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    assert Path(args.version).name == args.version and args.version not in (".", "..")
    run(args.version, args.verify)
