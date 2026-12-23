"""Resolve per-call OTA asset identity against a fixed, read-only five-source catalog."""

from contextlib import closing
import json
import sqlite3


class AssetCatalog:
    STATUS_NAMES = {
        "dynamic_unresolved": "待原动态条件",
        "format_or_final_undecided": "格式或定稿待核",
        "missing": "原安装缺件",
        "no_media_action_pending_review": "原位不请求媒体",
        "selected_hd": "定稿高清",
        "selected_original": "定稿原件",
        "selected_source_data": "原数据",
        "selected_user_movie": "用户定稿字幕影片",
        "source_program_reference": "原程序控制引用",
    }

    def __init__(self, root, version, pin):
        self.version = version
        self.directory = root / version
        published = self.directory / "verification.json"
        if not published.exists():
            raise FileNotFoundError(f"无固定素材回执 {published}")
        db = self.directory / "catalog.sqlite3"
        with closing(sqlite3.connect(db.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as connection:
            self.calls = self.load_calls(connection)
            self.assets = self.load_assets(connection)
        self.paths = {"asset_catalog": db, "asset_review": published}
        self.identity = {"version": version, **pin(db)}

    def load_calls(self, conn):
        result = {}
        for use, scene, site, key, cid, selection, reason, geom in conn.execute(
            "SELECT use_id,scene,site_json,asset_key,canonical_id,selection_status,reason,geometry_json "
            "FROM asset_call WHERE source='OTA' ORDER BY use_id"
        ):
            assert use is not None and use not in result
            result[use] = {
                "scene": scene, "site": json.loads(site), "asset_key": key,
                "canonical_id": cid, "status": selection, "reason": reason,
                "geometry": json.loads(geom) if geom else None,
            }
        return result

    def load_assets(self, conn):
        result = {}
        for cid, operation, recipe, part, oid, path, sha in conn.execute(
            "SELECT a.canonical_id,a.operation,a.composition_json,p.part,o.object_id,o.relative_path,o.byte_sha256 "
            "FROM (SELECT DISTINCT canonical_id FROM asset_call WHERE source='OTA') AS calls "
            "JOIN canonical_asset AS a USING(canonical_id) "
            "JOIN asset_part AS p USING(canonical_id) JOIN media_object AS o USING(object_id) "
            "ORDER BY a.canonical_id,p.part"
        ):
            asset = result.setdefault(cid, {"operation": operation, "composition": json.loads(recipe), "parts": {}})
            assert (self.directory / path).is_file()
            asset["parts"][part] = {"object_id": oid, "relative_path": path, "byte_sha256": sha}
        return result

    def bind(self, resource, scene, catalog_in_scene, counted):
        use_id = resource["use_id"]
        assert use_id not in counted and resource["source"] == "OTA" and resource["scene"] == scene
        mapped = self.calls[use_id]
        assert (mapped["scene"], mapped["site"], mapped["asset_key"]) == (
            scene, resource["site"], resource["asset_key"],
        )
        counted.add(use_id)
        binding = {k: mapped[k] for k in ("canonical_id", "status", "reason", "geometry")}
        if cid := binding["canonical_id"]:
            catalog_in_scene[cid] = self.assets[cid]
        resource["asset_binding"] = binding

    def publication(self, doc, counted):
        entities = {}
        for event in doc["events"]:
            for resource in event["resources"]:
                self.bind(resource, doc["scene"], entities, counted)
        for resource in doc["other_uses"]:
            self.bind(resource, doc["scene"], entities, counted)
        doc["canonical_assets"] = entities
        doc["canonical_catalog"] = self.identity
