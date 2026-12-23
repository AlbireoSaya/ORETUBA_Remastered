"""One reader for the r05 media catalog and its admitted service descendants."""

import argparse
from hashlib import file_digest
import json
import math
from fractions import Fraction
from pathlib import Path
import sqlite3


def key_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


def readonly(path):
    return path.resolve().as_uri() + "?mode=ro&immutable=1"


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def normalize_call_id(value):
    text = str(value)
    if text.startswith("index:"):
        return text
    return f"index:{text}" if text.isdecimal() else text


def _fraction_pair(value):
    return [value.numerator, value.denominator]


def _exact_region(native_rect, native_size, raster_size):
    nx, ny = native_size
    rw, rh = raster_size
    if nx <= 0 or ny <= 0:
        raise ValueError("NP source canvas dimensions must be positive")
    sx, sy = Fraction(rw, nx), Fraction(rh, ny)
    if sx != sy:
        raise ValueError(f"NP high-resolution scale is not uniform: {sx} != {sy}")
    x, y, w, h = native_rect
    if x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > nx or y + h > ny:
        raise ValueError(f"NP crop is outside its original canvas: {native_rect} / {native_size}")
    left, top = Fraction(x) * sx, Fraction(y) * sy
    right, bottom = Fraction(x + w) * sx, Fraction(y + h) * sy
    x0, y0 = math.floor(left), math.floor(top)
    x1, y1 = math.ceil(right), math.ceil(bottom)
    return {
        "source_rect_raster_exact": [float(left), float(top), float(right - left), float(bottom - top)],
        "source_rect_raster_exact_fraction": [_fraction_pair(left), _fraction_pair(top),
                                               _fraction_pair(right - left), _fraction_pair(bottom - top)],
        "source_rect_integer_cover_xywh": [x0, y0, x1 - x0, y1 - y0],
        "sample_rect_in_integer_cover_exact": [float(left - x0), float(top - y0),
                                                float(right - left), float(bottom - top)],
        "raster_size": [rw, rh],
        "scale_per_native_axis": _fraction_pair(sx),
        "logical_crop_size": [w, h],
        "render_scale_to_apply_again": False,
    }


def _patch_overlap(crop_native, scale, patch_rect):
    x, y, w, h = crop_native
    cx0, cy0 = Fraction(x) * scale, Fraction(y) * scale
    cx1, cy1 = Fraction(x + w) * scale, Fraction(y + h) * scale
    px0, py0, px1, py1 = map(Fraction, patch_rect)
    ix0, iy0 = max(cx0, px0), max(cy0, py0)
    ix1, iy1 = min(cx1, px1), min(cy1, py1)
    if ix0 >= ix1 or iy0 >= iy1:
        return {"intersects": False}
    return {
        "intersects": True,
        "patch_intersection_raster_exact": [float(ix0), float(iy0), float(ix1 - ix0), float(iy1 - iy0)],
        "patch_intersection_crop_local_exact": [float(ix0 - cx0), float(iy0 - cy0),
                                                  float(ix1 - ix0), float(iy1 - iy0)],
        "patch_intersection_raster_exact_fraction": [_fraction_pair(ix0), _fraction_pair(iy0),
                                                       _fraction_pair(ix1 - ix0), _fraction_pair(iy1 - iy0)],
    }


class Library:
    """Open the same catalog layout in the workspace or an exported package."""

    def __init__(self, candidate):
        self.root = Path(candidate).resolve()
        self.base = self.root if (self.root / "catalog.sqlite3").is_file() else self.root.parent / "r05"
        self.db = sqlite3.connect(readonly(self.root / "service-catalog.sqlite3"), uri=True)
        self.db.row_factory = sqlite3.Row
        self.db.execute("ATTACH DATABASE ? AS base", (readonly(self.base / "catalog.sqlite3"),))
        self.has_np_face_candidates = self.db.execute(
            "SELECT 1 FROM base.sqlite_master WHERE type='table' AND name='r09_np_face_use'"
        ).fetchone() is not None
        delta_path = self.root / "otv-misaki-r01-delta.json"
        if not delta_path.is_file():
            raise FileNotFoundError(delta_path)
        self.otv_delta = json.loads(delta_path.read_text(encoding="utf-8"))
        self.otv_events = {row["binding_key"]: row for row in self.otv_delta["events"]}
        self.otv_image_overrides = self.otv_delta["asset_overrides"]
        self.otv_tracks = self.otv_delta["tracks"]
        self.db.executescript("""
            CREATE TEMP VIEW available_objects AS
                SELECT 'base' AS location, * FROM base.media_object
                UNION ALL SELECT 'delta', * FROM main.media_object;
            CREATE TEMP VIEW available_part_paths AS
                SELECT 'base' AS location, p.canonical_id, p.part, o.relative_path, o.byte_sha256, o.bytes
                FROM base.asset_part p JOIN base.media_object o USING(object_id)
                UNION ALL
                SELECT 'delta', p.canonical_id, p.part, o.relative_path, o.byte_sha256, o.bytes
                FROM main.asset_part p JOIN main.media_object o USING(object_id);
            CREATE TEMP VIEW available_assets AS
                SELECT * FROM base.canonical_asset UNION ALL SELECT * FROM main.canonical_asset;
            CREATE TEMP VIEW available_aliases AS
                SELECT * FROM base.asset_alias UNION ALL SELECT * FROM main.asset_alias;
            CREATE TEMP VIEW packaging_paths AS
                SELECT relative_path, byte_sha256, bytes, location FROM available_objects;
        """)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.db.close()

    def _physical(self, location, relative):
        return (self.base if location == "base" else self.root) / relative

    def _parts(self, canonical):
        if canonical is None:
            return []
        parts = []
        for row in self.db.execute("""
            SELECT part, relative_path, location, byte_sha256, bytes
            FROM available_part_paths WHERE canonical_id=? ORDER BY part
        """, (canonical,)):
            rel = row["relative_path"]
            actual = self._physical(row["location"], rel)
            if not actual.is_file():
                raise FileNotFoundError(actual)
            parts.append({"part": row["part"], "path": actual, "relative_path": rel,
                          "sha256": row["byte_sha256"], "bytes": row["bytes"]})
        if not parts:
            raise LookupError(f"Canonical entity has no parts: {canonical}")
        return parts

    def resolve(self, key, *, np_selection=None):
        """Return native identity, gate, and actual parts for a call ID or a service leaf key."""
        row = self.db.execute("SELECT payload_json FROM service_binding WHERE binding_key=?", (key,)).fetchone()
        if row is not None:
            binding = json.loads(row[0])
        else:
            call_id = normalize_call_id(key)
            call = self.db.execute("SELECT * FROM base.asset_call WHERE call_id=?", (call_id,)).fetchone()
            if call is None:
                raise KeyError(call_id)
            binding = {
                "binding_key": call_id, "source": call["source"], "scene": call["scene"],
                "site": json.loads(call["site_json"]), "original_use_id": call["use_id"],
                "asset_key": call["asset_key"], "status": call["selection_status"],
                "canonical_id": call["canonical_id"], "geometry": json.loads(call["geometry_json"] or "{}"),
                "original_request_and_gate": json.loads(call["original_ref_json"]),
                "dispatch_mode": "existing_original_call",
            }
        canonical = binding["canonical_id"]
        if canonical:
            asset = self.db.execute("SELECT operation,composition_json FROM available_assets WHERE canonical_id=?",
                                    (canonical,)).fetchone()
            if asset is None:
                raise LookupError(f"Unknown canonical asset: {canonical}")
            binding.update(operation=asset["operation"], composition=json.loads(asset["composition_json"]))
        result = {**binding, "parts": self._parts(canonical)}
        if np_selection is not None:
            conditional = self._resolve_np_face_selection(result["binding_key"], result, np_selection)
            if conditional is not None:
                result = conditional
        return self._decorate_otv(result)

    def _decorate_otv(self, result):
        key = result.get("binding_key")
        image = self.otv_image_overrides.get(key)
        if image is not None:
            return self._resolve_otv_mis73(result, image)
        event = self.otv_events.get(key)
        if event is None:
            return result
        if key_json(result.get("original_request_and_gate")) != key_json(event["original_request_and_gate"]):
            raise ValueError(f"Pinned OTV original request/gate changed: {key}")
        if event["kind"] == "BgmPlay":
            return self._attach_otv_bgm(result, event)
        if event["kind"] == "BgmStop":
            if result.get("status") != event["status_before_overlay"] or event.get("resource_request") is not False:
                raise ValueError(f"Pinned OTV stop behavior changed: {key}")
            return {**result, "audio_control": event["control"]}
        raise ValueError(f"Unsupported OTV BGM event kind: {event['kind']}")

    def _resolve_otv_mis73(self, original, entry):
        key = original.get("binding_key")
        if (original.get("canonical_id") != entry["original_canonical_id"] or
                original.get("status") != entry["original_status"] or
                key_json(original.get("original_request_and_gate")) != key_json(entry["original_request_and_gate"])):
            raise ValueError(f"Pinned original MIS73 binding changed: {key}")
        donor = self.resolve(entry["donor_call_ids"][0])
        if (donor.get("canonical_id") != entry["target_canonical_id"] or
                donor.get("status") != "selected_hd" or
                any(part["sha256"] != entry["target_file_sha256"] for part in donor["parts"])):
            raise ValueError("Accepted MIS73 shared high-resolution entity changed")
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

    def _attach_otv_bgm(self, result, event):
        track = self.otv_tracks[str(event["cue"])]
        alias = self.source_alias("OTV", track["source_asset_key"])
        if alias is None:
            raise LookupError(f"Missing original OTV BGM alias: {track['source_asset_key']}")
        original_asset = json.loads(alias["original_asset_json"])
        original_file = json.loads(alias["original_file_json"])
        raw_loop = {"loop_enabled": original_asset.get("loop_enabled"), "loops": original_asset.get("loops")}
        if key_json(raw_loop) != key_json(track["original_loop_fields"]):
            raise ValueError(f"Pinned original loop metadata changed for cue {event['cue']}")
        if result.get("canonical_id") != track["target_canonical_id"] or result.get("status") != "selected_original":
            raise ValueError(f"Resolved OTV BGM entity changed for cue {event['cue']}")
        target = next((part for part in result.get("parts", []) if part.get("part") == "main"), None)
        if target is None or target["sha256"] != original_file["sha256"]:
            raise ValueError(f"Resolved OTV BGM file changed for cue {event['cue']}")
        if target["relative_path"] != track["target_wave"]["relative_path"]:
            raise ValueError(f"Resolved OTV BGM path changed for cue {event['cue']}")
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
                "loops": original_asset.get("loops"),
                "loop_interpretation": track["loop_interpretation"],
            },
            "audio_resolved_file": {
                "canonical_id": result["canonical_id"],
                "sha256": target["sha256"],
                "bytes": target["bytes"],
                "relative_path": target["relative_path"],
                "sample_rate": track["target_wave"]["sample_rate"],
                "channels": track["target_wave"]["channels"],
                "frames": track["target_wave"]["frames"],
            },
        }


    def _resolve_np_face_selection(self, call_id, original, selection):
        """Apply an NP face crop only after the original dynamic selection proves the exact owner."""
        if not self.has_np_face_candidates or not isinstance(selection, dict):
            return None
        row = self.db.execute("SELECT payload_json FROM base.r09_np_face_use WHERE call_id=?", (call_id,)).fetchone()
        if row is None:
            return None
        entry = json.loads(row[0])
        if entry.get("applicability") != "conditional_highres_region_candidate":
            return None
        if selection.get("original_gate_satisfied") is not True:
            return None
        expected = {
            "active_asset_key": entry["original_asset_key"],
            "active_rgba8_sha256": entry["original_rgba8_sha256"],
        }
        if any(selection.get(k) != v for k, v in expected.items()):
            return None
        if (original.get("source") != "NP" or original.get("asset_key") != entry["original_asset_key"] or
                original.get("canonical_id") != entry["original_canonical_id"] or
                original.get("status") != "selected_original"):
            raise ValueError(f"Pinned original NP call changed: {call_id}")
        if key_json(original.get("original_request_and_gate")) != key_json(entry["original_request_and_gate"]):
            raise ValueError(f"Pinned NP request/gate changed: {call_id}")
        if original.get("geometry", {}).get("native_size") != entry["source_geometry"].get("native_size"):
            raise ValueError(f"Pinned NP source geometry changed: {call_id}")

        group_row = self.db.execute(
            "SELECT payload_json FROM base.r09_np_face_group WHERE group_id=?", (entry["highres_group_id"],)
        ).fetchone()
        if group_row is None:
            raise LookupError(f"Missing NP high-resolution group: {entry['highres_group_id']}")
        group = json.loads(group_row[0])
        highres = self.resolve(entry["highres_reference_call_id"])
        if (highres.get("status") != "selected_hd" or highres.get("canonical_id") != entry["highres_canonical_id"] or
                highres.get("operation") != entry["highres_operation"]):
            raise ValueError(f"Pinned NP high-resolution source changed: {call_id}")
        native_rect = entry["native_crop_xywh"]
        region = _exact_region(native_rect, group["native_size"], group["raster_size"])
        composition = group.get("composition", {})
        patch_rect = composition.get("patch_rect") or highres.get("geometry", {}).get("patch_rect")
        overlap = None
        if highres.get("operation") == "replace_rgba":
            if composition.get("composition") != "replace_rgba_without_alpha_blend" or not patch_rect:
                raise ValueError(f"NP replacement recipe is incomplete: {call_id}")
            overlap = _patch_overlap(native_rect, Fraction(*region["scale_per_native_axis"]), patch_rect)
        if not any(a.get("asset_key") == entry["original_asset_key"] for a in group.get("native_aliases", [])):
            raise ValueError(f"Exact NP native source alias is missing: {call_id}")
        return {
            **original,
            "status": "conditional_highres_region_candidate",
            "original_canonical_id": original.get("canonical_id"),
            "canonical_id": entry["highres_canonical_id"],
            "operation": "np_highres_region",
            "composition": highres.get("composition", {}),
            "parts": highres["parts"],
            "np_region": {
                "selected_by_original_gate": True,
                "original_asset_key": entry["original_asset_key"],
                "original_rgba8_sha256": entry["original_rgba8_sha256"],
                "original_request_and_gate": entry["original_request_and_gate"],
                "original_source_geometry": original.get("geometry"),
                "native_crop_xywh": native_rect,
                "original_display_target": entry.get("original_display_target"),
                "highres_region": region,
                "highres_reference_call_id": entry["highres_reference_call_id"],
                "highres_canonical_id": entry["highres_canonical_id"],
                "highres_source_operation": highres.get("operation"),
                "highres_composition": highres.get("composition", {}),
                "patch_intersection": overlap,
                "native_crop_origin": entry.get("native_crop_origin"),
                "highres_origin_used": False,
            },
        }

    def load_np_face_region(self, call_id, *, original_gate_satisfied: bool,
                            active_asset_key: str, active_rgba8_sha256: str):
        """Compose and crop an admitted NP region in memory; no actor is chosen or cached."""
        result = self.resolve(call_id, np_selection={
            "original_gate_satisfied": original_gate_satisfied,
            "active_asset_key": active_asset_key,
            "active_rgba8_sha256": active_rgba8_sha256,
        })
        region_info = result.get("np_region")
        if region_info is None:
            raise PermissionError("The original NP gate or exact active source identity did not match.")
        from PIL import Image

        parts = {part["part"]: part for part in result["parts"]}
        if region_info["highres_source_operation"] == "file":
            base = parts.get("main") or parts.get("base")
            if base is None:
                raise ValueError(f"NP high-resolution image part is missing: {result['binding_key']}")
            with Image.open(base["path"]) as source:
                canvas = source.convert("RGBA")
        elif region_info["highres_source_operation"] == "replace_rgba":
            base, patch = parts.get("base"), parts.get("patch")
            if base is None or patch is None:
                raise ValueError(f"NP base/patch pair is missing: {result['binding_key']}")
            with Image.open(base["path"]) as source:
                canvas = source.convert("RGBA")
            with Image.open(patch["path"]) as source:
                patch_image = source.convert("RGBA")
            rect = region_info["highres_composition"].get("patch_rect")
            if not rect or len(rect) != 4 or patch_image.size != (rect[2] - rect[0], rect[3] - rect[1]):
                raise ValueError(f"NP replacement patch dimensions are inconsistent: {result['binding_key']}")
            canvas.paste(patch_image, (rect[0], rect[1]))
        else:
            raise ValueError(f"Unsupported NP high-resolution operation: {region_info['highres_source_operation']}")
        region = region_info["highres_region"]
        if canvas.size != tuple(region["raster_size"]):
            raise ValueError(f"NP high-resolution canvas dimensions changed: {result['binding_key']}")
        x, y, w, h = region["source_rect_integer_cover_xywh"]
        cropped = canvas.crop((x, y, x + w, y + h))
        cropped.info["np_face_crop_contract"] = {
            "call_id": result["binding_key"],
            "logical_size": region["logical_crop_size"],
            "exact_sample_rect_inside_cover": region["sample_rect_in_integer_cover_exact"],
            "source_rect_raster_exact_fraction": region["source_rect_raster_exact_fraction"],
            "scale_per_native_axis": region["scale_per_native_axis"],
            "render_scale_to_apply_again": False,
            "native_origin_state": region_info["native_crop_origin"].get("state"),
        }
        return cropped

    def source_alias(self, source, asset_key):
        row = self.db.execute(
            "SELECT * FROM available_aliases WHERE source=? AND asset_key=?", (source, asset_key)).fetchone()
        return dict(row) if row else None

    def field(self, service, locator, *, np_selection=None):
        row = self.db.execute("SELECT binding_key FROM service_field WHERE service=? AND locator_json=?",
                              (service, key_json(locator))).fetchone()
        if row is None:
            raise KeyError((service, locator))
        return self.resolve(row[0], np_selection=np_selection)

    def packaging_files(self):
        """Yield each media object once, with portable relative target and current physical source."""
        for row in self.db.execute("SELECT * FROM packaging_paths ORDER BY relative_path"):
            yield {"relative_path": row["relative_path"], "sha256": row["byte_sha256"], "bytes": row["bytes"],
                   "source_path": self._physical(row["location"], row["relative_path"])}

    def packaging_metadata(self):
        baseline = ((self.base, name) for name in (
            "catalog.sqlite3", "unbound-source-evidence.json", "ota-history-evidence.json"))
        for base, name in (*baseline, (self.root, "service-catalog.sqlite3")):
            path = base / name
            yield {"relative_path": name, "sha256": sha(path), "bytes": path.stat().st_size, "source_path": path}
        for name in ("otv-misaki-r01-delta.json", "otv-misaki-r01-music-route.md"):
            path = self.root / name
            yield {"relative_path": name, "sha256": sha(path), "bytes": path.stat().st_size, "source_path": path}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--binding")
    mode.add_argument("--field", nargs=2, metavar=("SERVICE", "LOCATOR_JSON"))
    mode.add_argument("--packaging-paths", action="store_true")
    parser.add_argument("--np-selection-json", help="Original NP gate result and exact active source identity")
    args = parser.parse_args()
    with Library(args.candidate) as library:
        if args.packaging_paths:
            for listings in (library.packaging_metadata(), library.packaging_files()):
                for row in listings:
                    print(json.dumps(row, ensure_ascii=False, default=str))
        else:
            selection = json.loads(args.np_selection_json) if args.np_selection_json else None
            row = library.resolve(args.binding, np_selection=selection) if args.binding else library.field(
                args.field[0], json.loads(args.field[1]), np_selection=selection)
            print(json.dumps(row, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()

