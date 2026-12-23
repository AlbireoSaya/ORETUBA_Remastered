"""r02 lookup overlay for the fixed r01 five-source capture index.

The JSONL, source manifest, recordings, and prior coverage remain in r01.
This version adds explicit exact/candidate scene matching and separates the
recording inventory from files actually referenced by index rows.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import sys


def _load_r01_api():
    path = Path(__file__).resolve().parent.parent / "五源原录证据接入-r01" / "original_evidence_api.py"
    spec = importlib.util.spec_from_file_location("_five_source_original_evidence_api_r01", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load fixed r01 API: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_R01 = _load_r01_api()
find_project_root = _R01.find_project_root
_norm = _R01._norm
_scene_norm = _R01._scene_norm


class OriginalEvidenceIndex(_R01.OriginalEvidenceIndex):
    """Query fixed r01 evidence with scene relation and recording counts explicit."""

    def __init__(self, package_dir: Path | str | None = None, *, verify_hashes: bool = True,
                 load_version_metadata: bool = True):
        self.version_dir = Path(package_dir).resolve() if package_dir else Path(__file__).resolve().parent
        self.r01_package_dir = self.version_dir.parent / "五源原录证据接入-r01"
        if not self.r01_package_dir.is_dir():
            raise FileNotFoundError(f"Fixed r01 evidence package is missing: {self.r01_package_dir}")
        super().__init__(self.r01_package_dir, verify_hashes=verify_hashes)
        self.source_manifest = self.manifest
        self.source_index_path = self.r01_package_dir / self.source_manifest["index_path"]
        self.source_manifest_path = self.r01_package_dir / "manifest-r01.json"
        self.index_sha256 = hashlib.sha256(self.source_index_path.read_bytes()).hexdigest()
        self.source_manifest_sha256 = hashlib.sha256(self.source_manifest_path.read_bytes()).hexdigest()
        self.package_dir = self.version_dir
        self.version_manifest_path = self.version_dir / "manifest-r02.json"
        if load_version_metadata and self.version_manifest_path.is_file():
            self.version_manifest = json.loads(self.version_manifest_path.read_text(encoding="utf-8-sig"))
            self._verify_version_manifest()
            self.coverage_path = self.version_dir / self.version_manifest["coverage_path"]
            actual_coverage_sha = hashlib.sha256(self.coverage_path.read_bytes()).hexdigest()
            if actual_coverage_sha != self.version_manifest["coverage_sha256"]:
                raise ValueError("r02 coverage hash mismatch")
            self.coverage = json.loads(self.coverage_path.read_text(encoding="utf-8-sig"))
        else:
            self.version_manifest = None
            self.coverage = self.coverage_summary()

    def _verify_version_manifest(self) -> None:
        checks = {
            "source_index_sha256": self.index_sha256,
            "source_manifest_sha256": self.source_manifest_sha256,
            "api_sha256": hashlib.sha256((self.version_dir / self.version_manifest["api_path"]).read_bytes()).hexdigest(),
            "builder_sha256": hashlib.sha256((self.version_dir / self.version_manifest["builder_path"]).read_bytes()).hexdigest(),
        }
        for field, actual in checks.items():
            expected = self.version_manifest.get(field)
            if expected != actual:
                raise ValueError(f"r02 {field} mismatch: {expected} != {actual}")

    def query(
        self,
        *,
        source: str | None = None,
        route: str | None = None,
        scene: str | None = None,
        scene_match: str = "any",
        anchor: str | int | None = None,
        point_kind: str | None = None,
        jumpable_only: bool = False,
        exact_anchor_only: bool = False,
    ) -> list[dict]:
        """Filter rows; scene_match is any, exact, or candidate.

        ``scene_match='exact'`` only matches a non-empty ``scene_id`` and works
        without an anchor. ``exact_anchor_only`` remains an independent filter
        for one-to-one source anchors; it does not make a scene exact.
        """
        if scene_match not in {"any", "exact", "candidate"}:
            raise ValueError("scene_match must be 'any', 'exact', or 'candidate'")
        if scene_match != "any" and not scene:
            raise ValueError("scene_match='exact' or 'candidate' requires a scene value")
        source_q, route_q = _norm(source), _norm(route)
        scene_q = _scene_norm(scene) if scene is not None else ""
        anchor_q, kind_q = _norm(anchor), _norm(point_kind)
        results = []
        for row in self.rows:
            if source_q and _norm(row.get("source")) != source_q:
                continue
            if route_q and route_q not in _norm(row.get("route_id")):
                continue
            matched_relations = []
            if scene_q:
                exact = bool(row.get("scene_id")) and _scene_norm(row.get("scene_id")) == scene_q
                candidate_values = row.get("scene_candidates") or []
                if isinstance(candidate_values, str):
                    candidate_values = [candidate_values]
                candidate = any(_scene_norm(value) == scene_q for value in candidate_values)
                if scene_match == "exact" and not exact:
                    continue
                if scene_match == "candidate" and not candidate:
                    continue
                if scene_match == "any" and not (exact or candidate):
                    continue
                if exact:
                    matched_relations.append("exact")
                if candidate:
                    matched_relations.append("candidate")
            if kind_q and kind_q not in _norm(row.get("point_kind")):
                continue
            if jumpable_only and not row.get("jumpable"):
                continue
            if anchor_q:
                keys = {_norm(value) for value in row.get("search_keys", [])}
                anchor_data = row.get("source_anchor") or {}
                direct = anchor_q in keys
                if not direct:
                    direct = any(_norm(value) == anchor_q for value in anchor_data.values()
                                 if isinstance(value, (str, int, float)))
                if not direct:
                    continue
                if exact_anchor_only and row.get("evidence_relation", "").startswith("a route/scene sample"):
                    continue
                if exact_anchor_only and row.get("point_kind") == "unpaired-source-anchor":
                    continue
            if scene_q:
                result_row = dict(row)
                result_row["matched_scene_relations"] = matched_relations
                results.append(result_row)
            else:
                results.append(row)
        return sorted(results, key=lambda row: (
            _norm(row.get("source")), _norm(row.get("route_id")),
            _scene_norm(row.get("scene_id")),
            row.get("video_time_s") if row.get("video_time_s") is not None else float("inf"),
            row.get("record_id", ""),
        ))

    def scene_inventory(
        self,
        source: str | None = None,
        route: str | None = None,
        *,
        relation: str = "all",
    ) -> list[dict]:
        """Return separate exact and candidate scene entries.

        The relation field is always present. Pass relation='exact' for scene
        denominators; candidate samples can never enter that result.
        """
        if relation not in {"all", "exact", "candidate"}:
            raise ValueError("relation must be 'all', 'exact', or 'candidate'")
        source_q, route_q = _norm(source), _norm(route)
        groups = {}

        def add(row: dict, scene: str, scene_relation: str) -> None:
            if relation != "all" and relation != scene_relation:
                return
            key = (_norm(row.get("source")), _norm(row.get("route_id")), _scene_norm(scene), scene_relation)
            entry = groups.setdefault(key, {
                "source": row.get("source"), "route_id": row.get("route_id"),
                "scene_id": scene, "scene_relation": scene_relation,
                "rows": 0, "jumpable_points": 0, "unmapped_rows": 0,
                "evidence_statuses": set(),
            })
            entry["rows"] += 1
            entry["jumpable_points"] += int(bool(row.get("jumpable")))
            entry["unmapped_rows"] += int(not row.get("jumpable"))
            if row.get("evidence_status"):
                entry["evidence_statuses"].add(row["evidence_status"])

        for row in self.rows:
            if source_q and _norm(row.get("source")) != source_q:
                continue
            if route_q and route_q not in _norm(row.get("route_id")):
                continue
            scene_id = row.get("scene_id")
            if scene_id:
                add(row, scene_id, "exact")
            candidates = row.get("scene_candidates") or []
            if isinstance(candidates, str):
                candidates = [candidates]
            for candidate in set(candidates):
                if candidate:
                    add(row, candidate, "candidate")
        result = list(groups.values())
        for item in result:
            item["evidence_statuses"] = sorted(item["evidence_statuses"])
        return sorted(result, key=lambda x: (
            _norm(x["source"]), _norm(x["route_id"]), _scene_norm(x["scene_id"]), x["scene_relation"]
        ))

    def recording_summary(self) -> dict:
        """Separate the registered inventory from physical files used by rows."""
        inventory = self.source_manifest.get("recordings", [])
        by_id = {item["recording_id"]: item for item in inventory}

        def physical_key(item: dict) -> str:
            path = self.project_root / Path(*item["path"].replace("\\", "/").split("/"))
            return str(path.resolve()).replace("\\", "/").casefold()

        referenced_ids = {row["recording_id"] for row in self.rows if row.get("recording_id")}
        referenced_paths = {physical_key(by_id[recording_id]) for recording_id in referenced_ids
                            if recording_id in by_id}
        inventory_paths = {physical_key(item) for item in inventory}
        return {
            "unique_recording_ids_in_inventory": len(by_id),
            "unique_physical_recordings_in_inventory": len(inventory_paths),
            "unique_recording_ids_referenced_by_rows": len(referenced_ids),
            "unique_physical_recordings_referenced": len(referenced_paths),
            "rows_with_recording_reference": sum(bool(row.get("recording_id")) for row in self.rows),
            "unreferenced_recording_ids": sorted(set(by_id) - referenced_ids),
            "missing_referenced_recording_ids": sorted(referenced_ids - set(by_id)),
        }

    def coverage_summary(self) -> dict:
        """Copy fixed r01 coverage and add corrected relation/reference counts."""
        base = json.loads((self.r01_package_dir / self.source_manifest["coverage_path"])
                          .read_text(encoding="utf-8-sig"))
        base["version"] = "r02"
        all_rows = base.setdefault("all", {})
        recording_counts = self.recording_summary()
        all_rows.update(recording_counts)
        all_rows["unique_physical_recordings_referenced"] = recording_counts["unique_physical_recordings_referenced"]
        base["scene_relation_coverage"] = self.scene_relation_coverage()
        base["scene_inventory_contract"] = {
            "exact": "non-empty scene_id only",
            "candidate": "scene_candidates only, kept in a separate relation",
            "unanchored": "no scene_id and no scene_candidates",
        }
        return base

    def scene_relation_coverage(self) -> dict:
        by_source = {}
        source_names = sorted({_norm(row.get("source")) for row in self.rows if row.get("source")})
        for source in source_names:
            rows = [row for row in self.rows if _norm(row.get("source")) == source]
            exact_rows = [row for row in rows if row.get("scene_id")]
            candidate_rows = [row for row in rows if row.get("scene_candidates")]
            unanchored_rows = [row for row in rows if not row.get("scene_id") and not row.get("scene_candidates")]
            inv = self.scene_inventory(source=source)
            exact_ids = {_scene_norm(item["scene_id"]) for item in inv if item["scene_relation"] == "exact"}
            candidate_ids = {_scene_norm(item["scene_id"]) for item in inv if item["scene_relation"] == "candidate"}
            by_source[source.upper()] = {
                "rows": len(rows),
                "exact_rows": len(exact_rows),
                "exact_jumpable_rows": sum(bool(row.get("jumpable")) for row in exact_rows),
                "candidate_rows": len(candidate_rows),
                "candidate_jumpable_rows": sum(bool(row.get("jumpable")) for row in candidate_rows),
                "unanchored_rows": len(unanchored_rows),
                "exact_scene_count": len(exact_ids),
                "candidate_scene_count": len(candidate_ids),
                "exact_route_scene_entry_count": sum(item["scene_relation"] == "exact" for item in inv),
                "candidate_route_scene_entry_count": sum(item["scene_relation"] == "candidate" for item in inv),
            }
        return by_source


def load_default_index() -> OriginalEvidenceIndex:
    return OriginalEvidenceIndex()


__all__ = ["OriginalEvidenceIndex", "load_default_index", "find_project_root"]
