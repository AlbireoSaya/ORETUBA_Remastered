"""复用已审 OTR r01 绑定，逐条对回五源定稿 r03。"""

from collections import Counter, defaultdict
from contextlib import closing
import json

from 构建 import LIB, connect, file_sha, lines, rows, sha, stable

VERSION = "r03"
CATALOG_SHA = "214bc1195d597210a25af8b17921e07f397228bbed218f7f3867eef97cc776a3"


def verify_library(r02):
    target = LIB / "五源定稿候选" / VERSION
    catalog = target / "catalog.sqlite3"
    receipt = target / "verification.json"
    assert file_sha(catalog) == json.loads(receipt.read_bytes())["catalog_sha256"] == CATALOG_SHA
    before = {u["use_id"]: u for u in rows(r02 / "候选绑定-r01.jsonl")}
    scope = {u["use_id"]: u for u in rows(r02 / "素材用点.jsonl")}
    original = {a["asset_key"]: a for a in rows(r02 / "原素材实体.jsonl")}
    held = {u["use_id"]: u for u in rows(r02 / "准入差额.jsonl")}
    assert set(before) == set(scope) and not set(held) & set(scope)
    lookup = {}
    with closing(connect(catalog)) as db:
        grouped = defaultdict(dict)
        for canonical, operation, composition, part, object_id, path, digest in db.execute("""
            SELECT a.canonical_id,a.operation,a.composition_json,p.part,o.object_id,o.relative_path,o.byte_sha256
            FROM canonical_asset a JOIN asset_part p USING(canonical_id) JOIN media_object o USING(object_id)
            WHERE EXISTS (SELECT 1 FROM asset_call c WHERE source='OTR' AND scope_status='selected'
                          AND c.canonical_id=a.canonical_id)
        """):
            file = (target / path).resolve()
            assert file.is_relative_to(target.resolve()) and file.is_file(), path
            group = grouped[canonical]
            group.update(operation=operation, composition=json.loads(composition))
            assert part not in group.setdefault("parts", {})
            group["parts"][part] = {"object_id": object_id, "relative_path": path, "sha256": digest}
        aliases = dict(db.execute("SELECT asset_key,raw_sha256 FROM asset_alias WHERE source='OTR'"))
        selected = []
        for (ident, scene, site_json, key, kind, role, raw_status, scope_status,
             state, reason, canonical, geometry, evidence) in db.execute("""
                SELECT use_id,scene,site_json,asset_key,kind,role,original_status,scope_status,
                       selection_status,reason,canonical_id,geometry_json,selection_evidence_json
                FROM asset_call WHERE source='OTR' ORDER BY use_id
            """):
            site = json.loads(site_json)
            if ident in held:
                entry = held[ident]
                assert (scene, site, key, scope_status, state, canonical) == (
                    entry["scene"], entry["site"], entry["asset_key"], "candidate", "candidate", None
                ), ident
                lookup[ident] = {"version": VERSION, "scope_status": scope_status,
                                 "selection_status": state, "canonical_id": canonical}
            if scope_status != "selected":
                continue
            entry = scope[ident]
            assert (scene, site, key, kind, role, raw_status) == (
                entry["scene"], entry["site"], entry["asset_key"], original[key]["kind"],
                entry["role"], entry["original_status"]
            ), ident
            assert aliases[key] == original[key]["source_sha256"], ident
            fields = {
                "selection_status": state, "reason": reason, "canonical_id": canonical,
                "geometry": json.loads(geometry), "recipe": grouped[canonical],
                "selection_evidence": json.loads(evidence),
            }
            assert all(before[ident][k] == v for k, v in fields.items()), ident
            selected.append({**before[ident], **fields, "candidate_version": VERSION})
    assert {u["use_id"] for u in selected} == set(scope) and set(lookup) == set(held)
    data = lines(selected)
    report = {
        "source": "OTR", "final_library": VERSION, "catalog_sha256": CATALOG_SHA,
        "library_receipt_sha256": file_sha(receipt),
        "use_count": len(selected), "selected_by_state": Counter(u["selection_status"] for u in selected),
        "canonical_recipes": len(grouped),
        "material_entities": len({p["object_id"] for r in grouped.values() for p in r["parts"].values()}),
        "withheld_control_dependencies": len(held), "mapping_sha256": sha(data.encode("utf-8")),
        "original_library_r01_same_selected_id_geometry_and_payload": True,
    }
    return data, report, lookup
