"""Read-only lookup API for the five-source original-capture index.

This is a small module for an existing reader/server to import. It does not
start a website, copy media, or infer a sentence timestamp from a scene sample.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from urllib.parse import quote


def find_project_root(start: Path | None = None) -> Path:
    here = (start or Path(__file__)).resolve()
    for parent in (here, *here.parents):
        if (parent / "AGENTS.md").is_file() and (parent / "Galgame.md").is_file():
            return parent
    raise RuntimeError("Could not locate the Galgame project root")


def _norm(value) -> str:
    return str(value or "").strip().casefold()


def _scene_norm(value) -> str:
    text = _norm(value)
    if text.startswith("ot:"):
        text = text[3:]
    if text.endswith(".sob"):
        text = text[:-4]
    return text


class OriginalEvidenceIndex:
    """Query scene/line/operation anchors and resolve them to recording PTS."""

    def __init__(self, package_dir: Path | str | None = None, *, verify_hashes: bool = True):
        self.package_dir = Path(package_dir).resolve() if package_dir else Path(__file__).resolve().parent
        self.project_root = find_project_root(self.package_dir)
        self.manifest_path = self.package_dir / "manifest-r01.json"
        self.manifest = json.loads(self.manifest_path.read_text(encoding="utf-8-sig"))
        index_path = self.package_dir / self.manifest["index_path"]
        if verify_hashes:
            observed = hashlib.sha256(index_path.read_bytes()).hexdigest()
            expected = self.manifest["index_sha256"]
            if observed != expected:
                raise ValueError(f"Original evidence index hash mismatch: {observed} != {expected}")
        self.rows = [
            json.loads(line)
            for line in index_path.read_text(encoding="utf-8-sig").splitlines()
            if line.strip()
        ]
        self.recordings = {item["recording_id"]: item for item in self.manifest.get("recordings", [])}
        self.coverage = json.loads((self.package_dir / self.manifest["coverage_path"]).read_text(encoding="utf-8-sig"))

    def query(
        self,
        *,
        source: str | None = None,
        route: str | None = None,
        scene: str | None = None,
        anchor: str | int | None = None,
        point_kind: str | None = None,
        jumpable_only: bool = False,
        exact_anchor_only: bool = False,
    ) -> list[dict]:
        """Return matching evidence rows, including explicit unrecorded rows.

        ``anchor`` is an exact searchable alias such as ``line-13``,
        ``s01_01a.sob@912``, ``VOICE/HAY1001.OGG``, ``a06_b4:5`` or ``UseID:718280``.
        Set ``exact_anchor_only`` to exclude NP scene-group samples whose anchor
        list is not paired one-to-one with each timestamp.
        """
        source_q = _norm(source)
        route_q = _norm(route)
        scene_q = _scene_norm(scene) if scene is not None else ""
        anchor_q = _norm(anchor)
        kind_q = _norm(point_kind)
        results = []
        for row in self.rows:
            if source_q and _norm(row.get("source")) != source_q:
                continue
            if route_q and route_q not in _norm(row.get("route_id")):
                continue
            if scene_q:
                scene_values = [_scene_norm(row.get("scene_id")), *(_scene_norm(x) for x in row.get("scene_candidates", []))]
                if scene_q not in scene_values:
                    continue
            if kind_q and kind_q not in _norm(row.get("point_kind")):
                continue
            if jumpable_only and not row.get("jumpable"):
                continue
            if anchor_q:
                keys = {_norm(value) for value in row.get("search_keys", [])}
                anchor_data = row.get("source_anchor") or {}
                direct = anchor_q in keys
                if not direct:
                    direct = any(_norm(value) == anchor_q for value in anchor_data.values() if isinstance(value, (str, int, float)))
                if not direct:
                    continue
                if exact_anchor_only and row.get("evidence_relation", "").startswith("a route/scene sample"):
                    continue
                if exact_anchor_only and row.get("point_kind") == "unpaired-source-anchor":
                    continue
            results.append(row)
        return sorted(results, key=lambda row: (
            _norm(row.get("source")), _norm(row.get("route_id")),
            _scene_norm(row.get("scene_id")),
            row.get("video_time_s") if row.get("video_time_s") is not None else float("inf"),
            row.get("record_id", ""),
        ))

    def scene_inventory(self, source: str | None = None, route: str | None = None) -> list[dict]:
        """Summarize sampled and explicitly unrecorded scene IDs."""
        groups = {}
        for row in self.query(source=source, route=route):
            scenes = [row.get("scene_id"), *row.get("scene_candidates", [])]
            for scene in filter(None, scenes):
                key = (row.get("source"), row.get("route_id"), scene)
                entry = groups.setdefault(key, {"source": key[0], "route_id": key[1], "scene_id": scene,
                                                "jumpable_points": 0, "unmapped_rows": 0,
                                                "evidence_statuses": set()})
                entry["jumpable_points"] += int(bool(row.get("jumpable")))
                entry["unmapped_rows"] += int(not row.get("jumpable"))
                if row.get("evidence_status"):
                    entry["evidence_statuses"].add(row["evidence_status"])
        result = []
        for item in groups.values():
            item["evidence_statuses"] = sorted(item["evidence_statuses"])
            result.append(item)
        return sorted(result, key=lambda x: (_norm(x["source"]), _norm(x["route_id"]), _scene_norm(x["scene_id"])))

    def jump_spec(self, row: dict) -> dict:
        """Resolve a point to its original file path and per-file media PTS."""
        if not row.get("jumpable") or not row.get("recording_id"):
            raise ValueError("This evidence row has no recorded video point")
        recording = self.recordings[row["recording_id"]]
        media_path = (self.project_root / Path(*recording["path"].replace("\\", "/").split("/"))).resolve()
        if not media_path.is_file():
            raise FileNotFoundError(media_path)
        second = row.get("video_time_s")
        interval = row.get("video_interval_s")
        if second is None and interval:
            second = float(interval[0])
        return {
            "record_id": row["record_id"],
            "source": row["source"],
            "route_id": row["route_id"],
            "scene_id": row.get("scene_id"),
            "recording_id": recording["recording_id"],
            "recording_path": str(media_path),
            "recording_sha256": recording.get("sha256"),
            "video_time_s": float(second),
            "video_interval_s": interval,
            "time_basis": row.get("time_basis"),
            "evidence_status": row.get("evidence_status"),
            "evidence_relation": row.get("evidence_relation"),
            "provenance": row.get("provenance", []),
        }

    def ffplay_argv(self, row: dict, ffplay: str | Path | None = None) -> list[str]:
        """Build a per-file seek command for the existing FFplay reader control."""
        target = self.jump_spec(row)
        executable = str(ffplay or shutil.which("ffplay") or "ffplay")
        return [executable, "-ss", f"{target['video_time_s']:.6f}", "-i", target["recording_path"]]

    def ffmpeg_frame_argv(self, row: dict, ffmpeg: str | Path | None = None) -> list[str]:
        """Build a one-frame decode command; callers choose their own pipe/output."""
        target = self.jump_spec(row)
        executable = str(ffmpeg or shutil.which("ffmpeg") or "ffmpeg")
        return [executable, "-hide_banner", "-loglevel", "error", "-ss",
                f"{target['video_time_s']:.6f}", "-i", target["recording_path"],
                "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "pipe:1"]

    def file_url(self, row: dict) -> str:
        """Return a Windows file URL at the recording, with PTS retained as data.

        A file URL cannot encode a media seek. Use ``jump_spec`` or
        ``ffplay_argv`` for the actual seek target.
        """
        if not row.get("jumpable"):
            raise ValueError("This evidence row has no recorded video point")
        target = self.jump_spec(row)
        path = Path(target["recording_path"])
        return "file:///" + quote(str(path).replace("\\", "/"), safe=":/")


def load_default_index() -> OriginalEvidenceIndex:
    return OriginalEvidenceIndex()


__all__ = ["OriginalEvidenceIndex", "load_default_index", "find_project_root"]
