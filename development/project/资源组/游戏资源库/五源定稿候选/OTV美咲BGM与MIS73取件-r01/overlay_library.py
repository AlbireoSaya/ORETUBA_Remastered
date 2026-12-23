"""Small, read-only overlay for the accepted r09 single-library API.

The overlay delegates all ordinary lookups and packaging to r09.  It enriches
only the admitted OTV Misaki BGM event IDs and the one accepted MIS73 call.
It never copies or mutates r09 media, catalogues, source archives, or defaults.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def _canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


class OTVMediaOverlay:
    """Expose the r09 Library API with the frozen OTV-Misaki delta applied."""

    def __init__(self, base_library, package_dir):
        self.base = base_library
        self.package_dir = Path(package_dir)
        self.delta = json.loads((self.package_dir / "delta.json").read_text(encoding="utf-8"))
        self.events = {row["binding_key"]: row for row in self.delta["events"]}
        self.image_overrides = self.delta["asset_overrides"]

    def resolve(self, key, **kwargs):
        return self._decorate(self.base.resolve(key, **kwargs))

    def field(self, service, locator, **kwargs):
        return self._decorate(self.base.field(service, locator, **kwargs))

    def _decorate(self, result):
        key = result.get("binding_key")
        image = self.image_overrides.get(key)
        if image is not None:
            return self._resolve_image_override(result, image)
        event = self.events.get(key)
        if event is None:
            return result
        if event["kind"] == "BgmPlay":
            return self._attach_bgm(result, event)
        if event["kind"] == "BgmStop":
            # A stop is an action on currently owned player lanes.  The base
            # unresolved/candidate status and empty media parts are retained.
            return {**result, "audio_control": event["control"]}
        raise ValueError(f"Unsupported OTV BGM event kind: {event['kind']}")

    def _resolve_image_override(self, original, entry):
        if original.get("canonical_id") != entry["original_canonical_id"]:
            raise ValueError(f"Pinned original image binding changed: {original.get('binding_key')}")
        if original.get("status") != entry["original_status"]:
            raise ValueError(f"Pinned original image status changed: {original.get('binding_key')}")
        if _canonical_json(original.get("original_request_and_gate")) != _canonical_json(
            entry["original_request_and_gate"]
        ):
            raise ValueError(f"Pinned original image request/gate changed: {original.get('binding_key')}")

        donor = self.base.resolve(entry["donor_call_ids"][0])
        if donor.get("canonical_id") != entry["target_canonical_id"] or donor.get("status") != "selected_hd":
            raise ValueError(f"Accepted MIS73 donor changed: {entry['donor_call_ids'][0]}")
        if any(part["sha256"] != entry["target_file_sha256"] for part in donor["parts"]):
            raise ValueError("MIS73 donor part does not match the accepted high-resolution file")

        return {
            **original,
            "original_canonical_id": original["canonical_id"],
            "original_r09_status": original["status"],
            "status": "selected_hd",
            "canonical_id": entry["target_canonical_id"],
            "dispatch_mode": "accepted_small_delta_override",
            "operation": donor["operation"],
            "composition": donor["composition"],
            "parts": donor["parts"],
            "geometry": entry["target_geometry"],
            "asset_override_evidence": {
                "reviewed_geometry_sha256": entry["geometry_evidence_sha256"],
                "donor_call_ids": entry["donor_call_ids"],
                "logical_size_preserved": True,
                "origin_preserved_from_original_call": True,
            },
        }

    def _attach_bgm(self, result, event):
        track = self.delta["tracks"][str(event["cue"])]
        alias = self.base.source_alias("OTV", track["source_asset_key"])
        if alias is None:
            raise LookupError(f"Missing original OTV BGM alias: {track['source_asset_key']}")
        original_asset = json.loads(alias["original_asset_json"])
        original_file = json.loads(alias["original_file_json"])
        raw_loop = {"loop_enabled": original_asset.get("loop_enabled"), "loops": original_asset.get("loops")}
        if _canonical_json(raw_loop) != _canonical_json(track["original_loop_fields"]):
            raise ValueError(f"Pinned original loop metadata changed for cue {event['cue']}")
        if result.get("canonical_id") != track["target_canonical_id"]:
            raise ValueError(f"Resolved BGM entity changed for cue {event['cue']}")
        if result.get("status") != "selected_original":
            raise ValueError(f"Admitted BGM call is no longer selected: {result.get('binding_key')}")
        target_part = next((p for p in result.get("parts", []) if p.get("part") == "main"), None)
        if target_part is None or target_part["sha256"] != original_file["sha256"]:
            raise ValueError(f"Resolved BGM WAV does not match its r09 alias for cue {event['cue']}")

        return {
            **result,
            "audio_original": {
                "source_asset_key": track["source_asset_key"],
                "source_raw_sha256": alias["raw_sha256"],
                "source_codec": original_asset.get("codec"),
                "sample_rate": original_asset.get("sample_rate"),
                "channels": original_asset.get("channels"),
                "effective_samples": original_asset.get("effective_samples"),
                "loop_enabled": original_asset.get("loop_enabled"),
                # Keep the alias's source field and value exactly as recorded.
                "loops": original_asset.get("loops"),
                "loop_interpretation": track["loop_interpretation"],
            },
            "audio_resolved_file": {
                "canonical_id": result["canonical_id"],
                "sha256": target_part["sha256"],
                "bytes": target_part["bytes"],
                "relative_path": target_part["relative_path"],
                "sample_rate": track["target_wave"]["sample_rate"],
                "channels": track["target_wave"]["channels"],
                "frames": track["target_wave"]["frames"],
            },
        }

    def packaging_files(self):
        yield from self.base.packaging_files()

    def packaging_metadata(self):
        yield from self.base.packaging_metadata()
        # These are small routing/lookup files; actual WAV and image entities
        # continue to come from the r09 unique packaging inventory.
        for name in ("delta.json", "music-route.md", "overlay_library.py", "README.md"):
            path = self.package_dir / name
            yield {
                "relative_path": f"overlays/otv-misaki-r01/{name}",
                "sha256": _sha256(path),
                "bytes": path.stat().st_size,
                "source_path": path,
            }

    def __getattr__(self, name):
        return getattr(self.base, name)
