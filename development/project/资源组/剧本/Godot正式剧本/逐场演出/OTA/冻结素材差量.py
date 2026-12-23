"""Freeze the OTA reuse of two shared catalogues and the exact BGM archive index."""
from argparse import ArgumentParser
from contextlib import closing
from hashlib import file_digest
import json
from pathlib import Path
import re
import sqlite3
import sys


ROOT = Path(__file__).resolve().parent
WORKSPACE = next(parent for parent in ROOT.parents if (parent / "Galgame.md").is_file())
PROJECT = next(parent for parent in ROOT.parents if (parent / "资源组").is_dir())
LIBRARY = PROJECT / "资源组/游戏资源库/五源定稿候选"
BGM = Path("D:/Gal/[Navel]我们没有翅膀 ~ AfterStory ~(GPT-4o translate)/BGM.LPK")
PINS = {
    "r03": "214bc1195d597210a25af8b17921e07f397228bbed218f7f3867eef97cc776a3",
    "r05": "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93",
}
CALL_COLUMNS = """
    use_id, scene, site_json, asset_key, selection_status, reason, canonical_id,
    geometry_json, selection_evidence_json
"""


def digest(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def catalogue(version):
    path = LIBRARY / version / "catalog.sqlite3"
    if digest(path) != PINS[version]:
        raise ValueError(f"{version} 素材目录指纹不符")
    return sqlite3.connect(path.as_uri() + "?immutable=1", uri=True)


def original_bgm():
    sys.path.insert(0, str(PROJECT / "资源组/工具"))
    sys.path.insert(0, str(WORKSPACE / "工具/lucifen/Lucifen-Tools"))
    import lpk_media

    lpk_media.KEYS = str(WORKSPACE / "工具/lucifen/Lucifen-Tools/LPK-Keys.json")
    archive = lpk_media.load(str(BGM), "Ore-tachi ni Tsubasa wa Nai AfterStory")
    with closing(archive["f"]), closing(archive["mm"]):
        members = lpk_media.names(archive)
    return {
        "path": BGM.as_posix(),
        "sha256": digest(BGM),
        "member_count": len(members),
        "matching_bgm_members": sorted(name.lower() for name in members
                                       if re.fullmatch(r"bgm\d+[ab]?\.ogg", name, re.I)),
    }


def decode(value):
    return json.loads(value) if value is not None else None


def calls(connection):
    return {row[0]: row[1:] for row in connection.execute(
        f"SELECT {CALL_COLUMNS} FROM asset_call WHERE source = 'OTA'")}


def media(connection, ids):
    objects = {}
    for canonical_id in sorted(ids):
        operation, composition = connection.execute(
            "SELECT operation, composition_json FROM canonical_asset WHERE canonical_id=?",
            (canonical_id,)).fetchone()
        parts = connection.execute("""
            SELECT part, m.object_id, relative_path, byte_sha256
            FROM asset_part AS p JOIN media_object AS m ON p.object_id=m.object_id
            WHERE canonical_id=? ORDER BY part
            """, (canonical_id,))
        objects[canonical_id] = {
            "operation": operation,
            "composition": decode(composition),
            "parts": {part: {"object_id": obj, "relative_path": path, "byte_sha256": sha}
                      for part, obj, path, sha in parts},
        }
    return objects


def build():
    with closing(catalogue("r03")) as old, closing(catalogue("r05")) as new:
        before, after = calls(old), calls(new)
        if before.keys() != after.keys() or any(before[u][:3] != after[u][:3] for u in before):
            raise ValueError("OTA 档位、原键或原位置已变")
        changes = []
        for use in sorted(after):
            if before[use] == after[use]:
                continue
            scene, site, key, status, reason, ident, geometry, evidence = after[use]
            changes.append({
                "source": "OTA", "scene": scene, "use_id": use, "site": decode(site),
                "asset_key": key,
                "binding": {"canonical_id": ident, "status": status, "reason": reason,
                            "geometry": decode(geometry), "evidence": decode(evidence)},
            })

        targets = {}
        for use, mode, selector, source, key, ident, evidence in new.execute("""
            SELECT t.use_id, mode, selector, asset_source, t.asset_key, t.canonical_id, evidence_json
            FROM asset_use_target AS t JOIN asset_call AS a ON a.use_id=t.use_id
            WHERE a.source='OTA' ORDER BY t.use_id, selector
            """):
            targets.setdefault(str(use), []).append({
                "mode": mode, "selector": selector, "asset_source": source, "asset_key": key,
                "canonical_id": ident, "evidence": decode(evidence),
            })
        selectors = {str(use): {"kind": kind, "evidence": decode(proof)}
                     for use, kind, proof in new.execute("""
            SELECT t.use_id, selector_kind, evidence_json
            FROM asset_selector AS t JOIN asset_call AS a ON a.use_id=t.use_id
            WHERE a.source='OTA' ORDER BY t.use_id
            """)}
        bgm = original_bgm()
        bgm["asset_keys"] = {}
        for name in bgm["matching_bgm_members"]:
            key = f"ota:bgm.lpk:{name}"
            ids = {ident for ident, in new.execute("""
                SELECT DISTINCT canonical_id FROM asset_call
                WHERE source='OTA' AND asset_key=? AND canonical_id IS NOT NULL
                """, (key,))}
            if len(ids) > 1:
                raise ValueError(f"{key} 素材候选不唯一")
            if ids:
                bgm["asset_keys"][key] = ids.pop()

        common_ids = {r[5] for r in before.values() if r[5]} & {r[5] for r in after.values() if r[5]}
        if media(old, common_ids) != media(new, common_ids):
            raise ValueError("同一标识所指实体变化，需逐条更新")
        ids = {r["binding"]["canonical_id"] for r in changes if r["binding"]["canonical_id"]}
        ids.update(t["canonical_id"] for rows in targets.values() for t in rows)
        ids.update(bgm["asset_keys"].values())
        return {
            "baseline_catalog_sha256": PINS["r03"],
            "asset_catalog_sha256": PINS["r05"],
            "equal_call_identity_count": len(before),
            "changed_calls": changes,
            "selectors": selectors,
            "targets": targets,
            "canonical_assets": media(new, ids),
            "original_bgm": bgm,
        }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    payload = (json.dumps(build(), ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if args.verify:
        if args.output.read_bytes() != payload:
            raise ValueError("素材差量指纹不符")
    else:
        with args.output.open("xb") as handle:
            handle.write(payload)
    print(len(payload))


if __name__ == "__main__":
    main()
