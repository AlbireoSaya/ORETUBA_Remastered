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
PROJECT = HERE.parents[3]
WORKSPACE = HERE.parents[5]
COMMON = PARENT / "同原图统一高清取件-r01"
R07 = PARENT / "统一取件-r07"
NP = PROJECT / "资源组" / "剧本" / "Godot正式剧本" / "逐场演出" / "NP"

PINS = {
    "common_mapping": (COMMON / "mapping.json", "495e7ff1ad94e6c914f6af28603f51dfdece9ccc2aa6da6b2d4a7d4b2897aaf6"),
    "common_held_original": (COMMON / "held-original.json", "c69b2777985bd800b6bd9363b2a5eb44511654f1f2148e2c701557554e95e16a"),
    "common_manifest": (COMMON / "manifest.json", "55514fade5df1ddea79accfb128420c155d00f4e4bd2d4b09c4349be2cdc95da"),
    "r07_manifest": (R07 / "manifest.json", "e42a37f2909a37d6f754927986f64021a1f643ed1240884f8dfdf45076127b53"),
    "r07_catalog": (R07 / "catalog.sqlite3", "d7c9627a1814d8cd97f7711d4f74325b57911a34f8034acdd2208205f84819b9"),
    "r07_reader": (R07 / "service_library.py", "41a32388f82d43fd9ba5cda6a00eed340a1c5e146d52986b1c5f833419ae2867"),
    "r04_sites": (NP / "np-r04-动态同步脸" / "动态同步脸原位条件.jsonl", "7c0dcc05bc6eb38363d315ca82e6d854696a46b6bc6a394f6d91c948c08340ad"),
    "r04_review": (NP / "np-r04-动态同步脸" / "动态同步脸复核.json", "abe7b38161b46a3a7df9e535888fe409e6f2b7679589719e7de673141e742de5"),
    "r10": (NP / "np-r10-正式原位输入" / "正式原位输入.json", "528a2c9de65cad52d4759383f6c04df24a701bb93b9a2f6a0268e65776ff3733"),
    "r11": (NP / "np-r11-正式原位回执修订" / "正式原位输入.json", "f36dca866b068c88bc83abeae77c5056d4c1d7e03f7b7223f166c7aa93b01a60"),
    "r06_a02_scan": (NP / "np-r06-续录与勘误" / "A02_B0动态脸候选窗全量扫描.json", "5deb93f3dfb6e7bcfc7c1220b4ddd42b2183e8552e414f7a03f749e47e8094f5"),
    "r02_timing_correction": (NP / "明日香后段原录同步脸-r02" / "1654媒体时点勘误.json", "d36d056c5c40f81a1296c1befa5194ecb67b1dcffdee0d064d4bd7cd9781b076"),
    "natural_02_capture": (WORKSPACE / "临时" / "FIVE-SEM-20261128-godot-cues" / "ot-original-capture-r01" / "np-v101-original" / "natural-02" / "recordings" / "2026-11-28 16-58-51.mkv", "361afaaab7a2f6e20bcad4c6136401736b458cb5197d3581cbf2298b43c662df"),
    "natural_02_resume_join": (WORKSPACE / "临时" / "FIVE-SEM-20261128-godot-cues" / "ot-original-capture-r01" / "np-v101-original" / "natural-02" / "resume-join-r01.json", "a74db3a324f18b195b966c6a64164b1cd16677ac25652889bde6ffb57ff4f738"),
    "natural_02_resume_receipt": (WORKSPACE / "临时" / "FIVE-SEM-20261128-godot-cues" / "ot-original-capture-r01" / "np-v101-original" / "natural-02" / "resume-capture-r01.json", "a6c9bdf948cb996c175b372698b551588a21475d1698ceb95af2d2c4884d5ac9"),
    "natural_02_save_actions": (WORKSPACE / "临时" / "FIVE-SEM-20261128-godot-cues" / "ot-original-capture-r01" / "np-v101-original" / "natural-02" / "resume-save-actions.json", "4f67d45b628139be63aa454fa35dc9775d7073b92af724a3438128a684720c9d"),
}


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


def load_r07_library():
    reader = R07 / "service_library.py"
    spec = importlib.util.spec_from_file_location("np_face_crop_r07_reader", reader)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot import r07 reader: {reader}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Library(R07)


def fraction_pair(value: Fraction) -> list[int]:
    return [value.numerator, value.denominator]


def exact_region(native_rect: list[int], native_size: list[int], raster_size: list[int]) -> dict[str, Any]:
    nx, ny = native_size
    rw, rh = raster_size
    check(nx > 0 and ny > 0, "Native canvas dimensions must be positive")
    sx, sy = Fraction(rw, nx), Fraction(rh, ny)
    check(sx == sy, f"Non-uniform high-resolution scale: {sx} != {sy}")
    x, y, w, h = native_rect
    check(x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= nx and y + h <= ny,
          f"Native crop outside source canvas: {native_rect} / {native_size}")
    left, top = Fraction(x) * sx, Fraction(y) * sy
    right, bottom = Fraction(x + w) * sx, Fraction(y + h) * sy
    x0, y0 = math.floor(left), math.floor(top)
    x1, y1 = math.ceil(right), math.ceil(bottom)
    check(0 <= x0 <= x1 <= rw and 0 <= y0 <= y1 <= rh,
          f"Mapped crop outside raster: {(left, top, right, bottom)} / {raster_size}")
    return {
        "source_rect_raster_exact": [float(left), float(top), float(right - left), float(bottom - top)],
        "source_rect_raster_exact_fraction": [fraction_pair(left), fraction_pair(top),
                                               fraction_pair(right - left), fraction_pair(bottom - top)],
        "source_rect_integer_cover_xywh": [x0, y0, x1 - x0, y1 - y0],
        "raster_size": [rw, rh],
        "scale_per_native_axis": fraction_pair(sx),
        "logical_crop_size": [w, h],
        "cover_rounding": "floor(left/top), ceil(right/bottom); exact floating region remains authoritative",
        "render_scale_to_apply_again": False,
    }


def compact_part(part: dict[str, Any]) -> dict[str, Any]:
    return {key: part[key] for key in ("part", "relative_path", "sha256", "bytes")}


def group_alias(group: dict[str, Any], source: str, asset_key: str) -> dict[str, Any]:
    matches = [a for a in group.get("source_aliases", [])
               if a.get("source") == source and a.get("asset_key") == asset_key]
    check(len(matches) == 1, f"Expected exactly one source alias for {source}/{asset_key}")
    return matches[0]


def make_group(group: dict[str, Any], library, held_rows: list[dict[str, Any]]) -> dict[str, Any]:
    reference = library.resolve(group["highres_reference_call_id"])
    check(reference.get("status") == "selected_hd", f"HD reference is not selected: {group['group_id']}")
    check(reference.get("canonical_id") == group["highres_canonical_id"], f"HD canonical drift: {group['group_id']}")
    check(reference.get("operation") == group["operation"], f"HD operation drift: {group['group_id']}")
    geometry = reference.get("geometry", {})
    raster = geometry.get("raster_size") or geometry.get("base_size")
    check(raster and len(raster) == 2, f"HD raster size missing: {group['group_id']}")
    native = [group["native_canvas"]["width"], group["native_canvas"]["height"]]
    aliases = []
    for row in held_rows:
        aliases.append({
            "call_id": row["call_id"],
            "source": "NP",
            "asset_key": row["asset_key"],
            "asset_name": row["source_alias_identity"].get("asset_name"),
            "member": row["source_alias_identity"].get("member"),
            "member_index": row["source_alias_identity"].get("source_locator", {}).get("member_index"),
            "native_rgba8_sha256": row["source_alias_identity"].get("rgba8_sha256"),
            "raw_sha256": row["source_alias_identity"].get("source_raw_sha256"),
            "original_status": row["original_status"],
        })
    return {
        "group_id": group["group_id"],
        "original_canonical_id": group["original_canonical_id"],
        "native_canvas": group["native_canvas"],
        "highres_canonical_id": group["highres_canonical_id"],
        "operation": group["operation"],
        "highres_reference_call_id": group["highres_reference_call_id"],
        "highres_reference_source": group["highres_reference_source"],
        "highres_reference_asset_key": group["highres_reference_asset_key"],
        "highres_geometry_do_not_borrow_origin": geometry,
        "native_aliases": aliases,
        "payload_parts": [compact_part(p) for p in reference.get("parts", [])],
        "composition": reference.get("composition", {}),
        "read_policy": "Resolve the reference through the unmodified r07 reader; do not copy payload files.",
        "raster_size": raster,
        "native_size": native,
    }


def verify_np_credits_black_candidate(row: dict[str, Any], group: dict[str, Any], library) -> dict[str, Any]:
    """Keep NP's exact black source; prove why the OTV high-resolution alias is not interchangeable."""
    from PIL import Image

    check(row["asset_key"] == "np-v101-bgi1539:data02400.arc:111", "NP credits background identity changed")
    check(row["source_alias_identity"].get("asset_name") == "wipe_18", "NP credits alias changed")
    check(group["highres_reference_source"] == "OTV" and
          group["highres_reference_asset_key"] == "CG.cpk::BG_BLACK.png",
          "Expected cross-source OTV black-background candidate")
    source = library.resolve(row["call_id"])
    candidate = library.resolve(group["highres_reference_call_id"])
    check(source.get("status") == "selected_original" and candidate.get("status") == "selected_hd",
          "NP original or OTV candidate status changed")
    check(source["parts"] and candidate["parts"], "NP source or OTV candidate payload is absent")
    with Image.open(source["parts"][0]["path"]) as image:
        original = image.convert("RGBA")
    original_bytes = original.tobytes()
    pure_black = bytes((0, 0, 0, 255))
    check(original.size == (1280, 720) and original_bytes == pure_black * (1280 * 720),
          "NP credits source is no longer a uniformly opaque black 1280x720 canvas")
    with Image.open(candidate["parts"][0]["path"]) as image:
        candidate_image = image.convert("RGBA")
    check(candidate_image.size == (1920, 1080), "OTV black candidate dimensions changed")
    candidate_bytes = candidate_image.tobytes()
    deviations = []
    for offset in range(0, len(candidate_bytes), 4):
        pixel_bytes = candidate_bytes[offset:offset + 4]
        if pixel_bytes != pure_black:
            index = offset // 4
            deviations.append((index % candidate_image.width, index // candidate_image.width,
                               list(pixel_bytes)))
    expected = [
        [0, 0, [2, 2, 2, 255]],
        [1919, 0, [2, 2, 3, 255]],
        [0, 1078, [0, 0, 1, 255]],
        [1, 1078, [0, 0, 1, 255]],
        [0, 1079, [3, 2, 2, 255]],
        [1919, 1079, [1, 0, 0, 255]],
    ]
    check(len(deviations) == len(expected), f"OTV background pixel difference count changed: {len(deviations)}")
    check([[x, y, pixel] for x, y, pixel in deviations] == expected,
          "OTV background difference coordinates/RGBA changed")
    return {
        "contract": "retain_np_uniform_black_background",
        "np_original": {
            "source": "NP",
            "asset_key": row["asset_key"],
            "asset_name": row["source_alias_identity"].get("asset_name"),
            "canonical_id": row["current_original_canonical_id"],
            "size": list(original.size),
            "rgba8_sha256": row["source_alias_identity"].get("rgba8_sha256"),
            "unique_rgba_color_count": 1,
            "uniform_rgba": [0, 0, 0, 255],
            "origin_state": "unresolved_keep_np_call_geometry",
        },
        "cross_source_candidate_not_consumed": {
            "source": candidate.get("source"),
            "asset_key": group["highres_reference_asset_key"],
            "canonical_id": candidate.get("canonical_id"),
            "size": list(candidate_image.size),
            "rgba8_sha256": group["highres_canonical_id"].split("-")[-1],
            "deviation_pixel_count": len(deviations),
            "deviation_pixels": [[x, y, pixel] for x, y, pixel in deviations],
            "decision": "Do not rebind NP credits use to the OTV candidate; keep the exact NP source pixels and the NP call's own geometry.",
        },
        "no_crop_or_otv_geometry_borrowed": True,
    }


def build() -> tuple[dict[str, Any], dict[str, Any]]:
    for name, (path, expected) in PINS.items():
        check(path.is_file(), f"Pinned input is missing ({name}): {path}")
        actual = sha256(path)
        check(actual == expected, f"Pinned input changed ({name}): {actual} != {expected}")

    common_map = read_json(COMMON / "mapping.json")
    held_all = read_json(COMMON / "held-original.json")
    r06_scan = read_json(PINS["r06_a02_scan"][0])
    observed_face_roi = r06_scan.get("video_face_crop_xywh")
    check(observed_face_roi == [0, 416, 320, 304],
          f"Pinned N02 visible face crop changed: {observed_face_roi}")
    check(r06_scan.get("start_s") <= 451.2 <= r06_scan.get("end_s"),
          "N02 +451.2s is outside the pinned r06 comparison interval")
    held_np = [row for row in held_all["entries"] if row.get("source") == "NP"]
    face_rows = [row for row in held_np if row.get("role") == "synchronized_face_crop"]
    retained_rows = [row for row in held_np if row.get("role") != "synchronized_face_crop"]
    check(len(held_np) == 270, f"NP held denominator changed: {len(held_np)}")
    check(len(face_rows) == 267 and len(retained_rows) == 3, "NP crop/retain denominators changed")

    groups_by_native_alias: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for group in common_map["groups"]:
        for alias in group.get("source_aliases", []):
            if alias.get("source") == "NP":
                groups_by_native_alias.setdefault(
                    (group["original_canonical_id"], alias["asset_key"]), []
                ).append(group)

    index_by_id = {f"index:{row['use_id']}": row for row in held_np}
    check(len(index_by_id) == len(held_np), "Duplicate NP call IDs in held-original input")
    group_members: dict[str, list[dict[str, Any]]] = {}
    row_group: dict[str, dict[str, Any]] = {}
    with load_r07_library() as library:
        for row in held_np:
            matches = groups_by_native_alias.get((row["current_original_canonical_id"], row["asset_key"]), [])
            check(len(matches) == 1, f"Full-canvas exact NP group match is not unique: {row['call_id']}")
            group = matches[0]
            call = library.resolve(row["call_id"])
            check(call.get("source") == "NP" and call.get("asset_key") == row["asset_key"],
                  f"Original call identity changed: {row['call_id']}")
            check(call.get("canonical_id") == row["current_original_canonical_id"],
                  f"Original RGBA identity changed: {row['call_id']}")
            check(call.get("status") == row["selection_status"] == "selected_original",
                  f"Original reader status changed: {row['call_id']}")
            check(json_sha256(call.get("original_request_and_gate")) ==
                  json_sha256(row["original_request_and_gate"]), f"Original gate changed: {row['call_id']}")
            check(call.get("geometry", {}).get("native_size") == row["source_geometry"].get("native_size"),
                  f"Original native size changed: {row['call_id']}")
            row_group[row["call_id"]] = group
            group_members.setdefault(group["group_id"], []).append(row)

        highres_groups = []
        for group_id, members in sorted(group_members.items()):
            group = row_group[members[0]["call_id"]]
            highres_groups.append(make_group(group, library, members))
        highres_by_id = {g["group_id"]: g for g in highres_groups}

        entries = []
        for row in held_np:
            group = row_group[row["call_id"]]
            hg = highres_by_id[group["group_id"]]
            recipe = row["original_request_and_gate"].get("recipe", {})
            is_face = row["role"] == "synchronized_face_crop"
            item: dict[str, Any] = {
                "call_id": row["call_id"],
                "use_id": row["use_id"],
                "source": "NP",
                "scene": row["scene"],
                "site": row["site"],
                "role": row["role"],
                "original_asset_key": row["asset_key"],
                "original_asset_name": row["source_alias_identity"].get("asset_name"),
                "original_rgba8_sha256": row["source_alias_identity"].get("rgba8_sha256"),
                "original_raw_sha256": row["source_alias_identity"].get("source_raw_sha256"),
                "original_status": row["original_status"],
                "r07_selection_status": row["selection_status"],
                "original_canonical_id": row["current_original_canonical_id"],
                "original_request_and_gate": row["original_request_and_gate"],
                "source_geometry": row["source_geometry"],
                "native_origin_evidence": row["native_origin_evidence"],
                "highres_group_id": group["group_id"],
                "highres_reference_call_id": group["highres_reference_call_id"],
                "highres_canonical_id": group["highres_canonical_id"],
                "highres_operation": group["operation"],
            }
            if is_face:
                crop = recipe.get("crop_xywh")
                check(crop is not None, f"Face crop rectangle missing: {row['call_id']}")
                check(row["source_geometry"].get("native_size") == [1280, 720],
                      f"Unexpected NP face native canvas: {row['call_id']}")
                check(crop == [480, 0, 400, 380], f"Unexpected NP face crop at {row['call_id']}: {crop}")
                region = exact_region(crop, hg["native_size"], hg["raster_size"])
                item.update({
                    "applicability": "conditional_highres_region_candidate",
                    "can_use_highres_region_if_original_gate_and_owner_match": True,
                    "original_selection_is_still_runtime_owned": True,
                    "original_gate_basis": recipe.get("basis"),
                    "original_gate_conditions": {
                        "condition_text": row["original_request_and_gate"].get("condition"),
                        "basis": recipe.get("basis"),
                        "registration_CODE": recipe.get("registration_CODE"),
                        "draw_CODE": recipe.get("draw_CODE"),
                        "slot": recipe.get("slot"),
                        "binding_CODE": recipe.get("binding_CODE"),
                        "speaker_sha256": recipe.get("speaker_sha256"),
                        "deferred_draw": recipe.get("deferred_draw"),
                    },
                    "native_crop_xywh": crop,
                    "original_display_target": {
                        "native_source_crop_size": [crop[2], crop[3]],
                        "per_call_state": "observed_in_pinned_N02_frame" if row["call_id"] == "index:717184" else "not_resolved_for_this_call",
                        "observed_video_face_rect_xywh": observed_face_roi if row["call_id"] == "index:717184" else None,
                        "observed_video_face_size": [observed_face_roi[2], observed_face_roi[3]] if row["call_id"] == "index:717184" else None,
                        "observed_scale_from_native_crop": [[4, 5], [4, 5]] if row["call_id"] == "index:717184" else None,
                        "evidence_is_sample_only_not_a_blanket_target_contract": True,
                    },
                    "highres_region": region,
                    "native_crop_origin": {
                        "state": row["native_origin_evidence"].get("state"),
                        "value": row["source_geometry"].get("native_origin"),
                        "handling": "Keep original caller/slot placement and native origin state; do not derive or add a new origin from the high-resolution source.",
                    },
                    "composition_before_crop": {
                        "operation": group["operation"],
                        "must_compose_before_crop": group["operation"] == "replace_rgba",
                        "composition": hg["composition"],
                    },
                    "active_actor_this_run": {
                        "status": "visible_actor_observed_nameplate_only",
                        "visible_character_name": "Asuka",
                        "exact_active_registry_alias_observed": False,
                        "source_capture": "NP/np-v101-original/natural-02/recordings/2026-11-28 16-58-51.mkv",
                        "capture_sha256": PINS["natural_02_capture"][1],
                        "scene": "A02_B0",
                        "offset_seconds": 451.2,
                        "evidence": "Existing recording frame visibly shows the Asuka nameplate and dynamic-face portrait. The r06 window scan's asu_d12s similarity is candidate evidence only; it does not establish the exact active registry entry.",
                    } if row["call_id"] == "index:717184" else {
                        "status": "not_observed_for_this_call_in_pinned_capture",
                        "visible_character_name": None,
                        "exact_active_registry_alias_observed": False,
                    },
                })
            else:
                retained_contract = None
                if row["role"] == "credits_sprite":
                    retained_contract = verify_np_credits_black_candidate(row, group, library)
                item.update({
                    "applicability": "retain_original_no_consumable_crop",
                    "can_use_highres_region_if_original_gate_and_owner_match": False,
                    "retain_reason": row["reason"],
                    "retained_source_contract": retained_contract,
                    "native_crop_origin": {
                        "state": row["native_origin_evidence"].get("state"),
                        "value": row["source_geometry"].get("native_origin"),
                    },
                    "highres_reference_is_metadata_only": {
                        "source": group["highres_reference_source"],
                        "asset_key": group["highres_reference_asset_key"],
                        "operation": group["operation"],
                        "payload_parts": hg["payload_parts"],
                    },
                    "active_actor_this_run": {
                        "status": "not_applicable_no_admitted_region_contract",
                        "visible_character_name": None,
                    },
                })
            entries.append(item)

    status_counts: dict[str, int] = {}
    basis_counts: dict[str, int] = {}
    scale_counts: dict[str, int] = {}
    for row in face_rows:
        status_counts[row["original_status"]] = status_counts.get(row["original_status"], 0) + 1
        basis = row["original_request_and_gate"].get("recipe", {}).get("basis", "unknown")
        basis_counts[basis] = basis_counts.get(basis, 0) + 1
        group = row_group[row["call_id"]]
        raster = group["highres_reference_geometry_do_not_borrow_origin"].get("raster_size") or group["highres_reference_geometry_do_not_borrow_origin"].get("base_size")
        ratio = Fraction(raster[0], 1280)
        key = f"{ratio.numerator}/{ratio.denominator}"
        scale_counts[key] = scale_counts.get(key, 0) + 1

    np_held = {
        "schema": "wingless-np-held-original-slice/1",
        "source_package": "同原图统一高清取件-r01/held-original.json",
        "source_sha256": PINS["common_held_original"][1],
        "held_original_calls": len(held_np),
        "entries": held_np,
    }
    output = {
        "schema": "wingless-np-native-face-hd-region/1",
        "version": "NP原调用高清裁取-r01",
        "status": "candidate_ready_for_independent_review",
        "intent": "Query exact same-native-RGBA high-resolution region candidates without copying shared media or taking over original actor selection.",
        "inputs": {name: {"path": str(path), "sha256": expected} for name, (path, expected) in PINS.items()},
        "highres_library": {
            "shared_mapping_path": str(COMMON / "mapping.json"),
            "mapping_sha256": PINS["common_mapping"][1],
            "r07_path": str(R07),
            "r07_manifest_sha256": PINS["r07_manifest"][1],
            "no_payload_copies": True,
        },
        "policies": {
            "identity": "Exact source alias key plus the common package's full-canvas RGBA8 identity; no face-similarity merging.",
            "runtime_actor_selection": "The original explicit-binding / active-slot selector remains authoritative. This package returns a conditional region candidate only; no speaker, actor, slot or saved state is cached or selected here.",
            "placement": "Retain the original call's crop logical size, call gate, draw/registration coordinates and unresolved native origin. Never borrow the HD source origin or apply the texture density as another draw scale.",
            "display_target": "The pinned N02 frame measures a 320x304 face viewport for index:717184 only; this screen rectangle is evidence for that sample and is not generalized to the other 266 calls.",
            "replace_rgba": "Compose the accepted master base and its exact RGBA replacement patch at accepted-master-local coordinates, without alpha blending, before reading/cropping the face region.",
            "region_math": "Use rational source-to-master scale, preserve the exact floating source rectangle and report a conservative integer pixel cover. The exact rectangle is authoritative at fractional boundaries.",
            "materialization": "A consuming caller may load a gated crop into memory; this package never writes derived crop images or copies media payloads.",
        },
        "counts": {
            "np_held_calls": len(held_np),
            "face_crop_calls": len(face_rows),
            "face_native_rgba_canvases": len({row["current_original_canonical_id"] for row in face_rows}),
            "unique_face_highres_groups": len([g for g in highres_groups if any(row["role"] == "synchronized_face_crop" for row in group_members[g["group_id"]])]),
            "np_nonface_calls_retained": len(retained_rows),
            "unique_np_highres_groups_all_roles": len(highres_groups),
            "face_calls_by_original_status": dict(sorted(status_counts.items())),
            "face_calls_by_gate_basis": dict(sorted(basis_counts.items())),
            "face_calls_by_exact_scale": dict(sorted(scale_counts.items())),
            "face_groups_by_operation": {
                op: sum(1 for g in highres_groups if g["operation"] == op and any(row["role"] == "synchronized_face_crop" for row in group_members[g["group_id"]]))
                for op in sorted({g["operation"] for g in highres_groups})
            },
        },
        "highres_groups": highres_groups,
        "by_original_call_id": {entry["call_id"]: entry for entry in entries},
        "active_run_observation_policy": "Only index:717184 has an observed visible actor in the pinned N02 recording; all other entries explicitly remain unobserved. Visible nameplate is not exact active registry proof.",
    }
    return output, np_held


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the NP high-resolution face-region candidate map from fixed shared inputs.")
    parser.add_argument("--replace", action="store_true", help="Replace this package's generated JSON files after rechecking all pinned inputs.")
    args = parser.parse_args()
    outputs = [HERE / "mapping.json", HERE / "held-original.json"]
    existing = [str(path) for path in outputs if path.exists()]
    check(args.replace or not existing, "Generated output exists; use --replace only for an intentional new candidate revision: " + ", ".join(existing))
    mapping, held = build()
    (HERE / "mapping.json").write_text(json.dumps(mapping, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (HERE / "held-original.json").write_text(json.dumps(held, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"mapping_calls": len(mapping["by_original_call_id"]), "groups": len(mapping["highres_groups"]), "counts": mapping["counts"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
