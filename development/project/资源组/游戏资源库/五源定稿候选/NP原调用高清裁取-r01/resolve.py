from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
from fractions import Fraction
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
DEFAULT_R07 = PARENT / "统一取件-r07"
MAP_PATH = HERE / "mapping.json"
HELD_PATH = HERE / "held-original.json"


def check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def json_sha256(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_call_id(value: str | int) -> str:
    text = str(value)
    if text.startswith("index:"):
        return text
    if text.isdecimal():
        return f"index:{text}"
    return text


def load_library(root: Path):
    reader = root / "service_library.py"
    if not reader.is_file():
        raise FileNotFoundError(f"r07 reader is missing: {reader}")
    spec = importlib.util.spec_from_file_location("np_face_crop_r07_reader", reader)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import r07 reader: {reader}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Library(root)


def fraction_pair(value: Fraction) -> list[int]:
    return [value.numerator, value.denominator]


def fraction_from_pair(pair: list[int]) -> Fraction:
    return Fraction(int(pair[0]), int(pair[1]))


def exact_region(native_rect: list[int], native_size: list[int], raster_size: list[int]) -> dict[str, Any]:
    nx, ny = native_size
    rw, rh = raster_size
    check(nx > 0 and ny > 0, "Native source dimensions must be positive")
    sx, sy = Fraction(rw, nx), Fraction(rh, ny)
    check(sx == sy, f"Non-uniform source-to-HD scale: {sx} != {sy}")
    x, y, w, h = native_rect
    check(x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= nx and y + h <= ny,
          f"Native rectangle outside canvas: {native_rect} / {native_size}")
    left, top = Fraction(x) * sx, Fraction(y) * sy
    right, bottom = Fraction(x + w) * sx, Fraction(y + h) * sy
    x0, y0 = math.floor(left), math.floor(top)
    x1, y1 = math.ceil(right), math.ceil(bottom)
    check(0 <= x0 <= x1 <= rw and 0 <= y0 <= y1 <= rh,
          f"Mapped rectangle outside raster: {(left, top, right, bottom)} / {raster_size}")
    return {
        "source_rect_raster_exact": [float(left), float(top), float(right - left), float(bottom - top)],
        "source_rect_raster_exact_fraction": [fraction_pair(left), fraction_pair(top),
                                               fraction_pair(right - left), fraction_pair(bottom - top)],
        "source_rect_integer_cover_xywh": [x0, y0, x1 - x0, y1 - y0],
        "sample_rect_in_integer_cover_exact": [float(left - x0), float(top - y0),
                                                float(right - left), float(bottom - top)],
        "raster_size": [rw, rh],
        "scale_per_native_axis": fraction_pair(sx),
        "logical_crop_size": [w, h],
        "cover_rounding": "floor(left/top), ceil(right/bottom); use exact source rectangle inside the cover for rendering",
        "render_scale_to_apply_again": False,
    }


def patch_overlap(crop_native: list[int], scale: Fraction, patch_rect: list[int]) -> dict[str, Any]:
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
        "patch_intersection_crop_local_exact": [float(ix0 - cx0), float(iy0 - cy0), float(ix1 - ix0), float(iy1 - iy0)],
        "patch_intersection_raster_exact_fraction": [fraction_pair(ix0), fraction_pair(iy0),
                                                       fraction_pair(ix1 - ix0), fraction_pair(iy1 - iy0)],
    }


class FaceCropLibrary:
    """Stateless, exact-call adapter. It never chooses or caches the NP active actor."""

    def __init__(self, r07_root: Path = DEFAULT_R07, map_path: Path = MAP_PATH):
        self.r07_root = Path(r07_root).resolve()
        self.mapping_path = Path(map_path).resolve()
        self.mapping = read_json(self.mapping_path)
        self.groups = {g["group_id"]: g for g in self.mapping["highres_groups"]}
        self.library = load_library(self.r07_root)

    def close(self) -> None:
        self.library.__exit__(None, None, None)

    def __enter__(self):
        self.library.__enter__()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return self.library.__exit__(exc_type, exc_value, traceback)

    def _validate_source(self, call_id: str, entry: dict[str, Any]) -> dict[str, Any]:
        current = self.library.resolve(call_id)
        if (current.get("source") != "NP" or current.get("asset_key") != entry["original_asset_key"] or
                current.get("canonical_id") != entry["original_canonical_id"] or
                current.get("status") != "selected_original"):
            raise ValueError(f"Pinned original NP call changed: {call_id}")
        if json_sha256(current.get("original_request_and_gate")) != json_sha256(entry["original_request_and_gate"]):
            raise ValueError(f"Original request/gate changed: {call_id}")
        if current.get("geometry", {}).get("native_size") != entry["source_geometry"].get("native_size"):
            raise ValueError(f"Original native geometry changed: {call_id}")
        return current

    def lookup(self, call_id: str | int) -> dict[str, Any]:
        key = normalize_call_id(call_id)
        entry = self.mapping["by_original_call_id"].get(key)
        if entry is None:
            raise KeyError(key)
        current = self._validate_source(key, entry)
        if entry["applicability"] != "conditional_highres_region_candidate":
            return {
                "call_id": key,
                "applicability": entry["applicability"],
                "original_status": entry["original_status"],
                "r07_selection_status": current.get("status"),
                "original_asset_key": entry["original_asset_key"],
                "original_request_and_gate": current.get("original_request_and_gate"),
                "source_geometry": current.get("geometry"),
                "native_origin_evidence": entry.get("native_origin_evidence"),
                "retain_reason": entry.get("retain_reason"),
                "retained_source_contract": entry.get("retained_source_contract"),
                "highres_reference_is_metadata_only": entry.get("highres_reference_is_metadata_only"),
                "active_actor_this_run": entry.get("active_actor_this_run"),
                "consumable_crop": False,
            }

        group = self.groups[entry["highres_group_id"]]
        hd = self.library.resolve(entry["highres_reference_call_id"])
        if (hd.get("status") != "selected_hd" or hd.get("canonical_id") != entry["highres_canonical_id"] or
                hd.get("operation") != entry["highres_operation"]):
            raise ValueError(f"Pinned high-resolution asset changed: {key}")
        native_rect = entry["native_crop_xywh"]
        raster = group["raster_size"]
        region = exact_region(native_rect, group["native_size"], raster)
        comp = group.get("composition", {})
        patch_rect = comp.get("patch_rect") or hd.get("geometry", {}).get("patch_rect")
        overlap = None
        if hd.get("operation") == "replace_rgba":
            if comp.get("composition") != "replace_rgba_without_alpha_blend" or not patch_rect:
                raise ValueError(f"Replace-RGBA composition contract missing: {key}")
            overlap = patch_overlap(native_rect, fraction_from_pair(region["scale_per_native_axis"]), patch_rect)
        alias = next((a for a in group["native_aliases"] if a["asset_key"] == entry["original_asset_key"]), None)
        if alias is None:
            raise ValueError(f"Exact native source alias is missing: {key}")
        return {
            "call_id": key,
            "applicability": "conditional_highres_region_candidate",
            "can_use_highres_region_if_original_gate_and_owner_match": True,
            "original_selection_is_still_runtime_owned": True,
            "original_status": entry["original_status"],
            "r07_selection_status_metadata_only": current.get("status"),
            "original_asset_key": entry["original_asset_key"],
            "original_asset_name": entry["original_asset_name"],
            "original_rgba8_sha256": entry["original_rgba8_sha256"],
            "original_request_and_gate": current.get("original_request_and_gate"),
            "source_geometry": current.get("geometry"),
            "native_origin_evidence": entry["native_origin_evidence"],
            "runtime_owner_match_requires": {
                "original_gate_satisfied_by_existing_NP_lookup": True,
                "active_asset_key_exact": entry["original_asset_key"],
                "active_rgba8_sha256_exact": entry["original_rgba8_sha256"],
                "active_name_for_display_only": alias.get("asset_name"),
            },
            "native_crop_xywh": native_rect,
            "original_display_target": entry.get("original_display_target"),
            "highres_region": region,
            "highres_asset": {
                "canonical_id": hd["canonical_id"],
                "reference_call_id": entry["highres_reference_call_id"],
                "operation": hd.get("operation"),
                "composition": hd.get("composition", {}),
                "geometry_do_not_borrow_origin": hd.get("geometry", {}),
                "payload_parts": [
                    {"part": p["part"], "relative_path": p["relative_path"], "sha256": p["sha256"],
                     "bytes": p["bytes"], "path": str(p["path"])} for p in hd.get("parts", [])
                ],
                "composition_before_crop": hd.get("operation") == "replace_rgba",
                "patch_intersection": overlap,
            },
            "native_crop_origin": entry["native_crop_origin"],
            "active_actor_this_run": entry["active_actor_this_run"],
            "consumable_crop": True,
        }

    def load_region_image(self, call_id: str | int, *, original_gate_satisfied: bool,
                          active_asset_key: str, active_rgba8_sha256: str):
        """Return a cropped RGBA image in memory; never writes an image or chooses an actor.

        The caller must invoke this only after its normal NP active-binding/slot lookup
        succeeded. `original_gate_satisfied` is an explicit assertion from that caller.
        """
        if original_gate_satisfied is not True:
            raise PermissionError("Keep original branch behavior: the original NP gate has not accepted this crop.")
        lookup = self.lookup(call_id)
        if not lookup.get("consumable_crop"):
            raise PermissionError(f"This NP call has no admitted crop contract: {lookup['call_id']}")
        expected = lookup["runtime_owner_match_requires"]
        if active_asset_key != expected["active_asset_key_exact"]:
            raise PermissionError("Active actor/source alias differs from this call; do not use its crop.")
        if active_rgba8_sha256 != expected["active_rgba8_sha256_exact"]:
            raise PermissionError("Active full-canvas RGBA identity differs from this call; do not use its crop.")

        from PIL import Image

        hd = self.library.resolve(lookup["highres_asset"]["reference_call_id"])
        parts = {part["part"]: part for part in hd.get("parts", [])}
        region = lookup["highres_region"]
        cover_x, cover_y, cover_w, cover_h = region["source_rect_integer_cover_xywh"]
        if hd.get("operation") == "file":
            base_part = parts.get("main") or parts.get("base")
            if base_part is None:
                raise ValueError(f"Single-file high-resolution part missing: {lookup['call_id']}")
            with Image.open(base_part["path"]) as source:
                canvas = source.convert("RGBA")
        elif hd.get("operation") == "replace_rgba":
            base_part, patch_part = parts.get("base"), parts.get("patch")
            if base_part is None or patch_part is None:
                raise ValueError(f"Replacement base/patch pair missing: {lookup['call_id']}")
            with Image.open(base_part["path"]) as source:
                canvas = source.convert("RGBA")
            with Image.open(patch_part["path"]) as source:
                patch = source.convert("RGBA")
            rect = hd.get("composition", {}).get("patch_rect")
            if not rect or len(rect) != 4:
                raise ValueError(f"Replacement patch rectangle missing: {lookup['call_id']}")
            x0, y0, x1, y1 = rect
            if patch.size != (x1 - x0, y1 - y0):
                raise ValueError(f"Replacement patch dimensions do not match its rectangle: {lookup['call_id']}")
            # No mask: the accepted recipe replaces RGBA pixels without alpha blending.
            canvas.paste(patch, (x0, y0))
        else:
            raise ValueError(f"Unsupported high-resolution operation: {hd.get('operation')}")
        if canvas.size != tuple(region["raster_size"]):
            raise ValueError(f"High-resolution canvas size drift: {lookup['call_id']}")
        crop = canvas.crop((cover_x, cover_y, cover_x + cover_w, cover_y + cover_h))
        crop.info["np_face_crop_contract"] = {
            "call_id": lookup["call_id"],
            "logical_size": region["logical_crop_size"],
            "exact_sample_rect_inside_cover": region["sample_rect_in_integer_cover_exact"],
            "scale_per_native_axis": region["scale_per_native_axis"],
            "source_rect_raster_exact": region["source_rect_raster_exact"],
            "render_scale_to_apply_again": False,
            "origin_state": lookup["native_crop_origin"]["state"],
        }
        return crop


def check_input_pins(mapping: dict[str, Any]) -> dict[str, str]:
    actual = {}
    for name, item in mapping["inputs"].items():
        path = Path(item["path"])
        if not path.is_file():
            raise FileNotFoundError(f"Pinned input missing: {name}: {path}")
        digest = sha256(path)
        if digest != item["sha256"]:
            raise ValueError(f"Pinned input hash changed: {name}: {digest} != {item['sha256']}")
        actual[name] = digest
    return actual


def verify_payloads(face: FaceCropLibrary) -> dict[str, Any]:
    from PIL import Image

    checked_paths: dict[str, dict[str, Any]] = {}
    checked_groups = 0
    for group in face.mapping["highres_groups"]:
        hd = face.library.resolve(group["highres_reference_call_id"])
        check(hd.get("canonical_id") == group["highres_canonical_id"], f"HD entity drift: {group['group_id']}")
        check(hd.get("operation") == group["operation"], f"HD operation drift: {group['group_id']}")
        for part in hd.get("parts", []):
            path = Path(part["path"])
            key = part["relative_path"]
            check(path.is_file() and path.stat().st_size == part["bytes"], f"HD payload missing/size drift: {key}")
            digest = sha256(path)
            check(digest == part["sha256"], f"HD payload SHA drift: {key}")
            if key not in checked_paths:
                with Image.open(path) as image:
                    image.verify()
                with Image.open(path) as image:
                    width, height = image.size
                    mode, fmt = image.mode, image.format
                checked_paths[key] = {"sha256": digest, "bytes": path.stat().st_size,
                                      "size": [width, height], "mode": mode, "format": fmt}
        checked_groups += 1
    return {"highres_groups": checked_groups, "unique_payload_files_sha_checked_and_decoded": len(checked_paths),
            "payload_files": checked_paths}


def verify_credits_black_contract(face: FaceCropLibrary) -> dict[str, Any]:
    from PIL import Image

    entry = next(e for e in face.mapping["by_original_call_id"].values() if e["role"] == "credits_sprite")
    proof = entry.get("retained_source_contract")
    check(entry["applicability"] == "retain_original_no_consumable_crop" and proof is not None,
          "NP credits sprite must remain on its native-only contract")
    check(entry["original_asset_key"] == "np-v101-bgi1539:data02400.arc:111" and
          proof["np_original"]["uniform_rgba"] == [0, 0, 0, 255] and
          proof["np_original"]["unique_rgba_color_count"] == 1,
          "NP wipe_18 black source contract changed")
    group = face.groups[entry["highres_group_id"]]
    original = face.library.resolve(entry["call_id"])
    candidate = face.library.resolve(group["highres_reference_call_id"])
    check(candidate.get("source") == "OTV" and candidate.get("asset_key") == "CG.cpk::BG_BLACK.png",
          "NP credits candidate is no longer the expected OTV alias")
    with Image.open(original["parts"][0]["path"]) as image:
        source_bytes = image.convert("RGBA").tobytes()
    check(source_bytes == bytes((0, 0, 0, 255)) * (1280 * 720), "NP source pixels are no longer all opaque black")
    with Image.open(candidate["parts"][0]["path"]) as image:
        candidate_image = image.convert("RGBA")
    pixels = candidate_image.tobytes()
    deviations = []
    for offset in range(0, len(pixels), 4):
        pixel = pixels[offset:offset + 4]
        if pixel != bytes((0, 0, 0, 255)):
            index = offset // 4
            deviations.append([index % candidate_image.width, index // candidate_image.width, list(pixel)])
    check(candidate_image.size == (1920, 1080) and deviations == proof["cross_source_candidate_not_consumed"]["deviation_pixels"],
          "OTV black candidate six-pixel difference changed")
    check(len(deviations) == 6 and proof["cross_source_candidate_not_consumed"]["decision"].startswith("Do not rebind NP"),
          "OTV black candidate must not replace NP's pure black source")
    return {"call_id": entry["call_id"], "np_native_pixels": 1280 * 720,
            "np_unique_rgba": 1, "np_uniform_rgba": [0, 0, 0, 255],
            "otv_candidate_size": list(candidate_image.size), "otv_nonblack_pixel_count": len(deviations),
            "otv_nonblack_pixels": deviations, "consumed_for_np": False,
            "np_call_geometry_retained": entry["source_geometry"]}


def verify_region_math() -> dict[str, Any]:
    # Real source scales: integer crop at 3/2 and fractional bottom edge at 121/80.
    normal = exact_region([480, 0, 400, 380], [1280, 720], [1920, 1080])
    fractional = exact_region([480, 0, 400, 380], [1280, 720], [1936, 1089])
    check(normal["source_rect_raster_exact"] == [720.0, 0.0, 600.0, 570.0], "3/2 face rectangle changed")
    check(fractional["source_rect_raster_exact"] == [726.0, 0.0, 605.0, 574.75], "121/80 face rectangle changed")
    check(fractional["source_rect_integer_cover_xywh"] == [726, 0, 605, 575], "Fractional cover rounding changed")
    half = exact_region([1, 1, 1, 1], [1280, 720], [1920, 1080])
    check(half["source_rect_raster_exact"] == [1.5, 1.5, 1.5, 1.5], "Half-pixel boundary test failed")
    edge = exact_region([1279, 719, 1, 1], [1280, 720], [1936, 1089])
    check(edge["source_rect_raster_exact"] == [1934.4875, 1087.4875, 1.5125, 1.5125], "Canvas-edge test failed")
    full = exact_region([0, 0, 1280, 720], [1280, 720], [1936, 1089])
    check(full["source_rect_integer_cover_xywh"] == [0, 0, 1936, 1089], "Full-canvas cover test failed")
    return {"actual_face_scales": {"3/2": normal, "121/80": fractional},
            "synthetic_boundary_tests": {"half_pixel": half, "bottom_right_canvas_edge": edge,
                                         "full_canvas": full}}


def verify_all(face: FaceCropLibrary) -> dict[str, Any]:
    mapping = face.mapping
    source_hashes = check_input_pins(mapping)
    entries = mapping["by_original_call_id"]
    check(len(entries) == 270, f"Expected 270 NP calls, found {len(entries)}")
    faces = [e for e in entries.values() if e["applicability"] == "conditional_highres_region_candidate"]
    retained = [e for e in entries.values() if e["applicability"] == "retain_original_no_consumable_crop"]
    check(len(faces) == 267 and len(retained) == 3, "NP face/retain denominator drift")
    for call_id, entry in entries.items():
        result = face.lookup(call_id)
        check(result["call_id"] == call_id, f"Ordinary lookup returned wrong key: {call_id}")
        check(result["original_request_and_gate"] is not None, f"Original gate omitted: {call_id}")
        if entry["applicability"] == "conditional_highres_region_candidate":
            check(result["consumable_crop"] is True, f"No conditional crop candidate: {call_id}")
            check(result["original_selection_is_still_runtime_owned"] is True, f"Original selector not retained: {call_id}")
            check(result["runtime_owner_match_requires"]["active_asset_key_exact"] == entry["original_asset_key"],
                  f"Wrong runtime owner: {call_id}")
            region = result["highres_region"]
            check(region["logical_crop_size"] == [400, 380], f"Logical face crop changed: {call_id}")
            check(region["render_scale_to_apply_again"] is False, f"Second scaling introduced: {call_id}")
        else:
            check(result["consumable_crop"] is False, f"Unsupported non-face became a crop: {call_id}")

    payloads = verify_payloads(face)
    math_report = verify_region_math()
    credits_black = verify_credits_black_contract(face)

    # Materialize exact call-local crops transiently in RAM. The two supported source
    # classes are replace-RGBA at 3/2 and single-file at 121/80; neither is saved.
    samples = []
    sample_face = face.lookup("index:717184")
    check(sample_face["original_display_target"]["observed_video_face_rect_xywh"] == [0, 416, 320, 304] and
          sample_face["original_display_target"]["observed_video_face_size"] == [320, 304] and
          sample_face["original_display_target"]["observed_scale_from_native_crop"] == [[4, 5], [4, 5]],
          "Pinned visible face target size no longer maps 400x380 to 320x304 at 4/5")
    owner = sample_face["runtime_owner_match_requires"]
    image = face.load_region_image("index:717184", original_gate_satisfied=True,
                                   active_asset_key=owner["active_asset_key_exact"],
                                   active_rgba8_sha256=owner["active_rgba8_sha256_exact"])
    check(image.size == (600, 570), "Patch-bearing 3/2 sample crop size changed")
    check(sample_face["highres_asset"]["operation"] == "replace_rgba" and
          sample_face["highres_asset"]["patch_intersection"]["intersects"], "Patch overlap sample not exercised")
    asuka_crop_sha = hashlib.sha256(image.tobytes()).hexdigest()
    asuka_crop_size = list(image.size)
    hd_parts = {p["part"]: p for p in face.library.resolve("index:717183")["parts"]}
    from PIL import Image
    with Image.open(hd_parts["base"]["path"]) as source:
        base = source.convert("RGBA")
    with Image.open(hd_parts["patch"]["path"]) as source:
        patch = source.convert("RGBA")
    patch_size = list(patch.size)
    changed_patch_pixels = 0
    for py in range(patch.height):
        for px in range(patch.width):
            base_px = base.getpixel((856 + px, 282 + py))
            patch_px = patch.getpixel((px, py))
            changed_patch_pixels += base_px != patch_px
            if image.getpixel((136 + px, 282 + py)) != patch_px:
                raise AssertionError("Patch pixels were not applied before the face crop")
    check(changed_patch_pixels > 0, "Patch sample did not contain a source pixel replacement")
    base.close()
    patch.close()
    image.close()

    # The crop must stay unavailable when the original branch or exact selected source does not match.
    for kwargs in [
        {"original_gate_satisfied": False, "active_asset_key": owner["active_asset_key_exact"],
         "active_rgba8_sha256": owner["active_rgba8_sha256_exact"]},
        {"original_gate_satisfied": True, "active_asset_key": "wrong-actor",
         "active_rgba8_sha256": owner["active_rgba8_sha256_exact"]},
        {"original_gate_satisfied": True, "active_asset_key": owner["active_asset_key_exact"],
         "active_rgba8_sha256": "0" * 64},
    ]:
        try:
            face.load_region_image("index:717184", **kwargs)
        except PermissionError:
            pass
        else:
            raise AssertionError("A failed original gate/owner check produced a face crop")

    fractional_id = next(call_id for call_id, e in entries.items()
                         if e["applicability"] == "conditional_highres_region_candidate" and
                         face.groups[e["highres_group_id"]]["raster_size"] == [1936, 1089])
    fractional_lookup = face.lookup(fractional_id)
    fractional_owner = fractional_lookup["runtime_owner_match_requires"]
    fractional_image = face.load_region_image(fractional_id, original_gate_satisfied=True,
                                              active_asset_key=fractional_owner["active_asset_key_exact"],
                                              active_rgba8_sha256=fractional_owner["active_rgba8_sha256_exact"])
    check(fractional_image.size == (605, 575), "Fractional 121/80 cover size changed")
    samples.append({"call_id": fractional_id, "operation": fractional_lookup["highres_asset"]["operation"],
                    "image_size": list(fractional_image.size),
                    "exact_rect_inside_cover": fractional_lookup["highres_region"]["sample_rect_in_integer_cover_exact"],
                    "rgba_sha256": hashlib.sha256(fractional_image.tobytes()).hexdigest(), "written": False})
    fractional_image.close()

    # A -> B -> A simulates replacing the owner and then restoring the saved A caller
    # context. It tests stateless lookup/crop identity only, not the original EXE's Save/Load.
    a1 = face.lookup("index:717184")
    b = face.lookup("index:717298")
    a2 = face.lookup("index:717184")
    check(a1["original_asset_key"] == a2["original_asset_key"] != b["original_asset_key"],
          "Per-call actor replacement/requery sequence leaked a prior actor")
    check(a1["highres_region"] == a2["highres_region"] and a1["highres_asset"]["canonical_id"] ==
          a2["highres_asset"]["canonical_id"], "Restored Asuka query differs after Hiyoko interleave")
    b_owner = b["runtime_owner_match_requires"]
    b_image = face.load_region_image("index:717298", original_gate_satisfied=True,
                                     active_asset_key=b_owner["active_asset_key_exact"],
                                     active_rgba8_sha256=b_owner["active_rgba8_sha256_exact"])
    a2_owner = a2["runtime_owner_match_requires"]
    a2_image = face.load_region_image("index:717184", original_gate_satisfied=True,
                                      active_asset_key=a2_owner["active_asset_key_exact"],
                                      active_rgba8_sha256=a2_owner["active_rgba8_sha256_exact"])
    b_sha = hashlib.sha256(b_image.tobytes()).hexdigest()
    a2_sha = hashlib.sha256(a2_image.tobytes()).hexdigest()
    check(a2_sha == asuka_crop_sha and b_sha != asuka_crop_sha,
          "Actor B crop did not replace A or restored A crop changed")
    samples.extend([
        {"call_id": "index:717184", "operation": "replace_rgba", "image_size": asuka_crop_size,
         "rgba_sha256": asuka_crop_sha, "patch_pixels_compared": patch_size[0] * patch_size[1],
         "pixels_replaced_vs_base": changed_patch_pixels, "written": False},
        {"call_id": "index:717298", "operation": b["highres_asset"]["operation"],
         "image_size": list(b_image.size), "rgba_sha256": b_sha, "written": False},
    ])
    b_image.close()
    a2_image.close()
    check(a1["active_actor_this_run"]["visible_character_name"] == "Asuka" and
          a2["active_actor_this_run"]["exact_active_registry_alias_observed"] is False,
          "Visible actor observation was conflated with exact active registry selection")

    credits_lookup = face.lookup("index:718291")
    check(not credits_lookup["consumable_crop"] and credits_lookup["retained_source_contract"][
          "cross_source_candidate_not_consumed"]["deviation_pixel_count"] == 6,
          "NP pure-black credits source was incorrectly admitted as a crop")

    no_media_files = [p.name for p in HERE.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}]
    check(not no_media_files, f"Derived image files were written to candidate: {no_media_files}")
    return {
        "schema": "wingless-np-face-crop-verification/1",
        "status": "self_test_passed_pending_independent_review",
        "mapping_sha256": sha256(MAP_PATH),
        "held_np_sha256": sha256(HELD_PATH),
        "resolve_sha256": sha256(HERE / "resolve.py"),
        "builder_sha256": sha256(HERE / "build_overlay.py"),
        "inputs_verified": source_hashes,
        "denominators": {"np_held_calls": len(entries), "face_crop_calls": len(faces),
                         "unique_face_native_rgba_canvases": mapping["counts"]["face_native_rgba_canvases"],
                         "unique_face_highres_groups": mapping["counts"]["unique_face_highres_groups"],
                         "retained_nonface_calls": len(retained),
                         "unique_np_groups_all_roles": len(mapping["highres_groups"])},
        "payloads": payloads,
        "region_math": math_report,
        "credits_uniform_black_contract": credits_black,
        "in_memory_crop_samples": samples,
        "owner_interleave": {
            "call_sequence": ["index:717184 Asuka candidate", "index:717298 Hiyoko candidate", "index:717184 Asuka candidate again"],
            "result": "exact per-call lookup restored after another actor query; no actor cache",
            "scope_limit": "This is a stateless resolver test, not a live original-engine Save/Load validation.",
        },
        "existing_original_save_load_evidence": {
            "resume_join_sha256": source_hashes["natural_02_resume_join"],
            "resume_receipt_sha256": source_hashes["natural_02_resume_receipt"],
            "save_actions_sha256": source_hashes["natural_02_save_actions"],
            "same_process_suspend_resume": True,
            "game_restart_or_save_read_at_resume": False,
            "test_checkpoint_reload_verified": False,
            "live_actor_after_original_Save_Load": "not established by the pinned recordings; no such claim is made",
        },
        "actual_run_actor_evidence": {
            "observed_visible_actor": "Asuka",
            "observed_face_rect_xywh": [0, 416, 320, 304],
            "source_crop_logical_size": [400, 380],
            "observed_scale_from_source_crop": [[4, 5], [4, 5]],
            "call_id": "index:717184",
            "scene": "A02_B0",
            "offset_seconds": 451.2,
            "exact_active_registry_alias_observed": False,
            "other_266_face_calls": "not observed in the pinned run; no actor is inferred from source asset names",
            "r02_later_timestamp_correction_applies_to_a_different_N03_segment": True,
        },
        "media_copy_count": 0,
        "generated_crop_image_count": 0,
    }


def write_manifest(verification: dict[str, Any]) -> dict[str, Any]:
    files = ["README.md", "build_overlay.py", "held-original.json", "mapping.json", "resolve.py", "verification.json"]
    manifest = {
        "schema": "wingless-np-face-crop-manifest/1",
        "version": "NP原调用高清裁取-r01",
        "status": "candidate_self_tested_pending_independent_review",
        "shared_input_mapping_sha256": verification["inputs_verified"]["common_mapping"],
        "r07_manifest_sha256": verification["inputs_verified"]["r07_manifest"],
        "verification_sha256": sha256(HERE / "verification.json"),
        "counts": verification["denominators"],
        "media_copies": 0,
        "generated_crop_images": 0,
        "files": {name: {"sha256": sha256(HERE / name), "bytes": (HERE / name).stat().st_size}
                  for name in files},
    }
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Resolve NP dynamic-face HD crop candidates without changing original selection.")
    parser.add_argument("--r07", type=Path, default=DEFAULT_R07)
    parser.add_argument("--map", type=Path, default=MAP_PATH)
    parser.add_argument("--call", help="UseID or index:UseID for an ordinary conditional candidate query")
    parser.add_argument("--verify-all", action="store_true", help="Recheck all 270 NP rows, 75 exact groups, payloads, and crop math")
    parser.add_argument("--read-region", action="store_true", help="Materialize the exact call's integer-cover crop in RAM only")
    parser.add_argument("--original-gate-satisfied", action="store_true", help="Assert the existing NP binding/slot lookup already accepted this source")
    parser.add_argument("--active-asset-key", help="Exact active NP asset key returned by the original selector")
    parser.add_argument("--active-rgba8-sha256", help="Full native-canvas RGBA8 SHA from the original selected source")
    args = parser.parse_args()

    if args.verify_all:
        with FaceCropLibrary(args.r07, args.map) as face:
            report = verify_all(face)
        (HERE / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        manifest = write_manifest(report)
        print(json.dumps({"verification": report, "manifest": manifest}, ensure_ascii=False, indent=2))
        return

    if not args.call:
        parser.error("choose --call or --verify-all")
    with FaceCropLibrary(args.r07, args.map) as face:
        result = face.lookup(args.call)
        if args.read_region:
            if not args.active_asset_key or not args.active_rgba8_sha256:
                parser.error("--read-region requires --active-asset-key and --active-rgba8-sha256")
            image = face.load_region_image(args.call, original_gate_satisfied=args.original_gate_satisfied,
                                           active_asset_key=args.active_asset_key,
                                           active_rgba8_sha256=args.active_rgba8_sha256)
            result["in_memory_region_image"] = {
                "size": list(image.size), "mode": image.mode,
                "rgba_sha256": hashlib.sha256(image.tobytes()).hexdigest(),
                "written_to_disk": False,
                "crop_contract": image.info.get("np_face_crop_contract"),
            }
            image.close()
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
