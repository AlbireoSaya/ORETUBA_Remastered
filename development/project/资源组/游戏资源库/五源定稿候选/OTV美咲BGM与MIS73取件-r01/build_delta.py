"""Rebuild and verify the OTV Misaki BGM/MIS73 thin delta against frozen inputs."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
import sys
import wave
from collections import Counter, defaultdict
from pathlib import Path

sys.dont_write_bytecode = True


PINNED = {
    "r09_catalog.sqlite3": "2d7165d956fe80ac0d401aa97705361d79aba267627645b0a0321e94fed9a0a0",
    "r09_service_catalog.sqlite3": "507b66029bb66038e369823d61b252ba57759f7934b58ce5f6884ba05b0608c0",
    "r09_service_library.py": "e0f9da6a5a01cd14abdbcb2f6666bb94ec9c780a96a4656f0cd46f3cd2b0f1cb",
    "r09_manifest.json": "2007f54413ab8a4df2e7c8c2fbe41210dfee4ec3dea21d20c9534e9165c83240",
    "route_trace.json": "4b7ed4c846265c2c735ab992125eb99003770f05ac274c91fbf2f7be8e6b03f1",
    "otv_geometry.json": "97152bf8efe2a533675683c5206de2d44a703aba5c883cc287ed16849dac5e6d",
    "bgm_source_all_div.json": "0c021bf067d723a0f917fc17d335dcffcf07f904f515bb7b6573b11ab3144677",
    "bgm_source_manifest.json": "f2590e04e5cd01ff622cd3b557aa6ad1d0b44afe52c6922dcc29cef430cbb1a9",
    "bgm_independent_review.md": "241db376963d202aac0fe0fbcb5cbeee1880c0d66d27141b7ff7b68cf374d444",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def project_root_from(script_dir: Path) -> Path:
    for candidate in (script_dir, *script_dir.parents):
        if (candidate / "AGENTS.md").is_file() and (candidate / "Galgame.md").is_file():
            return candidate
    raise FileNotFoundError("Could not locate project root from the candidate directory")


def input_paths(project_root: Path, bgm_root: Path):
    work = project_root / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
    candidate_root = work / "资源组" / "游戏资源库" / "五源定稿候选"
    route_dir = work / "资源组" / "剧本" / "Godot正式剧本" / "执行稿" / "OTV美咲原位参考轨迹-r01"
    geometry_file = work / "资源组" / "剧本" / "Godot正式剧本" / "逐场演出" / "OTV" / "普通场景图原版几何-r01" / "场景图投影与取件.json"
    record = project_root / "工程记录" / "2026-11-21_对于OTV美咲线BGM原作证据的独立审查.md"
    return {
        "r09": candidate_root / "统一取件-r09",
        "route": route_dir / "原位参考轨迹.json",
        "geometry": geometry_file,
        "bgm": bgm_root / "source-all-div.json",
        "bgm_manifest": bgm_root / "source-manifest.json",
        "bgm_review": record,
    }


def verify_input_hashes(paths):
    observed = {
        "r09_catalog.sqlite3": sha256(paths["r09"] / "catalog.sqlite3"),
        "r09_service_catalog.sqlite3": sha256(paths["r09"] / "service-catalog.sqlite3"),
        "r09_service_library.py": sha256(paths["r09"] / "service_library.py"),
        "r09_manifest.json": sha256(paths["r09"] / "manifest.json"),
        "route_trace.json": sha256(paths["route"]),
        "otv_geometry.json": sha256(paths["geometry"]),
        "bgm_source_all_div.json": sha256(paths["bgm"]),
        "bgm_source_manifest.json": sha256(paths["bgm_manifest"]),
        "bgm_independent_review.md": sha256(paths["bgm_review"]),
    }
    for name, expected in PINNED.items():
        actual = observed[name]
        if actual != expected:
            raise ValueError(f"Pinned input changed: {name}: {actual} != {expected}")
    return observed


def load_library(r09_dir: Path):
    if str(r09_dir) not in sys.path:
        sys.path.insert(0, str(r09_dir))
    module_path = r09_dir / "service_library.py"
    spec = importlib.util.spec_from_file_location("otv_delta_r09_service_library", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load accepted r09 API: {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Library(r09_dir)


def index_call_rows(library):
    rows = defaultdict(list)
    query = """
        SELECT call_id, source, scene, role, selection_status, canonical_id,
               original_ref_json, geometry_json
        FROM base.asset_call
        WHERE source='OTV' AND role IN ('bgm-play', 'current-and-fade')
    """
    for row in library.db.execute(query):
        ref = json.loads(row["original_ref_json"])
        key = (row["scene"], ref.get("task"), ref.get("line"), ref.get("operation"))
        rows[key].append(dict(row))
    return rows


def _wave_info(path: Path):
    with wave.open(str(path), "rb") as wav:
        return {
            "channels": wav.getnchannels(),
            "sample_rate": wav.getframerate(),
            "frames": wav.getnframes(),
            "sample_width_bytes": wav.getsampwidth(),
            "compression": wav.getcomptype(),
        }


def _track_entry(library, cue: int, source_media, play_rows):
    key = f"BGM.AWB::@id={cue}"
    alias = library.source_alias("OTV", key)
    if alias is None:
        raise LookupError(f"Missing r09 source alias for {key}")
    original_asset = json.loads(alias["original_asset_json"])
    original_file = json.loads(alias["original_file_json"])
    source_codec = source_media["native_codec"]
    first_call = library.resolve(play_rows[0]["call_id"])
    target = next((p for p in first_call["parts"] if p["part"] == "main"), None)
    if target is None:
        raise ValueError(f"No resolved WAV for admitted cue {cue}")
    if target["sha256"] != original_file["sha256"]:
        raise ValueError(f"The regular r09 resolver and source alias disagree for cue {cue}")
    target_path = Path(target["path"])
    if not target_path.is_file() or sha256(target_path) != target["sha256"]:
        raise ValueError(f"Resolved WAV is missing or its byte hash changed for cue {cue}")
    wav = _wave_info(target_path)

    expected_loops = [{"start": source_media["loop_to"], "end_exclusive": source_media["loop_from"]}]
    raw_loops = original_asset.get("loops")
    if original_asset.get("loop_enabled") is not bool(source_media["loop_flag"]):
        raise ValueError(f"Loop enable flag mismatch for cue {cue}")
    if raw_loops != expected_loops:
        raise ValueError(f"AWB loop point mismatch for cue {cue}: {raw_loops} != {expected_loops}")
    if source_codec["samples"] != source_media["samples"]:
        raise ValueError(f"Source sample declarations disagree for cue {cue}")
    if (wav["sample_rate"] != source_media["sample_rate"] or
            wav["channels"] != source_media["channels"] or
            wav["frames"] != source_codec["samples"]):
        raise ValueError(f"Resolved WAV PCM declaration mismatch for cue {cue}: {wav}")
    start_sample = source_media["loop_to"]
    end_inclusive = source_media["loop_from"]
    if not (0 <= start_sample <= end_inclusive < wav["frames"]):
        raise ValueError(f"Loop span is outside the resolved WAV for cue {cue}")

    return {
        "cue": cue,
        "source_asset_key": key,
        "source_raw_sha256": alias["raw_sha256"],
        "source_original_metadata": {
            "codec": original_asset.get("codec"),
            "channels": original_asset.get("channels"),
            "sample_rate": original_asset.get("sample_rate"),
            "samples": original_asset.get("samples"),
            "effective_samples": original_asset.get("effective_samples"),
            "loop_enabled": original_asset.get("loop_enabled"),
            "loops": original_asset.get("loops"),
        },
        "source_native_codec": {
            "format": source_codec.get("format"),
            "channels": source_codec.get("channels"),
            "rate": source_codec.get("rate"),
            "samples": source_codec.get("samples"),
            "start_sample": source_codec.get("start_sample"),
            "end_sample": source_codec.get("end_sample"),
            "loop_count": source_codec.get("loop_count"),
        },
        "source_loop_fields": {
            "loop_flag": source_media["loop_flag"],
            "loop_from": source_media["loop_from"],
            "loop_to": source_media["loop_to"],
            "loop_byte_start": source_media["loop_byte_start"],
            "loop_byte_end": source_media["loop_byte_end"],
        },
        "original_loop_fields": {
            "loop_enabled": original_asset["loop_enabled"],
            "loops": original_asset["loops"],
        },
        "loop_interpretation": {
            "enabled": bool(source_media["loop_flag"]),
            "start_sample": start_sample,
            "end_sample_inclusive": end_inclusive,
            "rewind_target_sample": start_sample,
            "field_mapping": {
                "start_sample": "source-all-div.media.loop_to",
                "end_sample_inclusive": "source-all-div.media.loop_from and native_codec.end_sample",
                "r09_alias_raw": "original_asset_json.loops[0] copied unchanged; its end_exclusive value is preserved as the reviewed last included sample",
            },
            "adjust_endpoint_by_one": False,
        },
        "target_canonical_id": first_call["canonical_id"],
        "target_file": {
            "sha256": target["sha256"],
            "bytes": target["bytes"],
            "relative_path": target["relative_path"],
            "wave": wav,
        },
        "target_wave": {
            "sha256": target["sha256"],
            "bytes": target["bytes"],
            "relative_path": target["relative_path"],
            "sample_rate": wav["sample_rate"],
            "channels": wav["channels"],
            "frames": wav["frames"],
            "sample_width_bytes": wav["sample_width_bytes"],
        },
        "route_call_ids": [row["call_id"] for row in play_rows],
    }


def _geometry_override(library, geometry_doc):
    projection = next((row for row in geometry_doc["calls"] if row.get("use_id") == 84831), None)
    upgrade = geometry_doc.get("mis73_upgrade_candidate")
    if projection is None or not isinstance(upgrade, dict):
        raise LookupError("Accepted Task770 geometry row index:84831 is missing")
    if upgrade.get("call_id") != "index:84831":
        raise ValueError("Accepted MIS73 upgrade candidate is not bound to index:84831")
    if upgrade.get("desired_canonical") != "image-rgba8-1934x1450-9352970ffb29584e00e8ffb7ab88b83092d5caa7ac0c17ce54cb0e26393878db":
        raise ValueError("Accepted Task770 MIS73 canonical changed")

    original = library.resolve("index:84831")
    donor_a = library.resolve("index:84789")
    donor_b = library.resolve("index:84819")
    desired = upgrade["desired_canonical"]
    for donor in (donor_a, donor_b):
        if donor.get("canonical_id") != desired or donor.get("status") != "selected_hd":
            raise ValueError("Accepted MIS73 high-resolution donor call changed")
    if donor_a["parts"] != donor_b["parts"]:
        raise ValueError("The accepted MIS73 donor calls no longer share one physical entity")
    if original.get("canonical_id") != upgrade["current_canonical"] or original.get("status") != "selected_original":
        raise ValueError("Task770's pinned original selection changed")
    if any(original["geometry"].get(k) != v for k, v in projection["r07_geometry"].items()):
        raise ValueError("Task770's original geometry no longer matches the reviewed CPU projection")
    if original["geometry"].get("native_draw") != projection["native_draw"]:
        raise ValueError("Task770's original CPU draw projection changed")

    target_geometry = dict(original["geometry"])
    target_geometry.update(upgrade["desired_geometry"])
    target_geometry["geometry_evidence_sha256"] = PINNED["otv_geometry.json"]
    if (target_geometry.get("native_size") != [967, 725] or
            target_geometry.get("raster_size") != [1934, 1450] or
            target_geometry.get("texture_scale") != [2.0, 2.0] or
            target_geometry.get("native_origin") is not None):
        raise ValueError("Task770 target geometry does not retain its own logical canvas/origin")
    if target_geometry.get("native_draw") != projection["native_draw"]:
        raise ValueError("Task770 CPU projection changed while selecting the shared high-resolution file")

    part = donor_a["parts"][0]
    image_path = Path(part["path"])
    if not image_path.is_file() or sha256(image_path) != part["sha256"]:
        raise ValueError("Shared high-resolution MIS73 object is missing or changed")
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError("Pillow is required to verify the accepted MIS73 raster size") from exc
    with Image.open(image_path) as im:
        rgba = im.convert("RGBA")
        dimensions = list(rgba.size)
        pixel_sha = hashlib.sha256(rgba.tobytes()).hexdigest()
    if dimensions != [1934, 1450] or pixel_sha != desired.rsplit("-", 1)[1]:
        raise ValueError("Shared MIS73 decoded RGBA identity does not match its canonical entity")

    return {
        "index:84831": {
            "binding_key": "index:84831",
            "source": "OTV",
            "scene": "M02_07",
            "site": "Task770:L590",
            "original_status": original["status"],
            "original_canonical_id": original["canonical_id"],
            "target_canonical_id": desired,
            "target_file_sha256": part["sha256"],
            "target_file_bytes": part["bytes"],
            "target_file_relative_path": part["relative_path"],
            "donor_call_ids": ["index:84789", "index:84819"],
            "geometry_evidence_sha256": PINNED["otv_geometry.json"],
            "original_request_and_gate": original["original_request_and_gate"],
            "original_geometry": original["geometry"],
            "target_geometry": target_geometry,
            "source_sprite_fields": projection["source_sprite_fields"],
            "original_conditions_and_gate": upgrade["original_conditions_and_gate"],
            "raster_check": {"dimensions": dimensions, "rgba8_sha256": pixel_sha},
            "selection_rule": "At the original Task770 call, select the already shared 1934x1450 MIS73 entity; preserve this call's own 967x725 logical canvas, null origin, sprite fields, and Task770 CPU projection. Donor geometry is not used.",
        }
    }


def build_delta(project_root: Path, bgm_root: Path, package_dir: Path):
    paths = input_paths(project_root, bgm_root)
    observed_hashes = verify_input_hashes(paths)
    route = read_json(paths["route"])
    geometry_doc = read_json(paths["geometry"])
    bgm = read_json(paths["bgm"])
    chain = route["normal_admitted_chain"]
    if len(chain) != 28:
        raise ValueError(f"Expected the pinned 28-scene route, got {len(chain)}")

    source_sites = bgm["sites"]
    source_counts = Counter(row["kind"] for row in source_sites)
    if source_counts != Counter({"BgmPlay": 83, "BgmStop": 93}):
        raise ValueError(f"Unexpected pinned BGM site counts: {source_counts}")
    included_sites = [
        row for row in source_sites
        if row.get("scope") == "M"
        or (row.get("scene") == "S01_14J2" and row.get("task") == "Task990"
            and row.get("kind") == "BgmStop" and row.get("scope") == "J2_donor_suffix")
    ]
    if len(included_sites) != 176:
        raise ValueError(f"Expected 176 admitted route music sites, got {len(included_sites)}")
    if any(row["scene"] not in chain for row in included_sites):
        raise ValueError("BGM source site falls outside the pinned normal route chain")

    route_order = {scene: n for n, scene in enumerate(chain)}
    included_sites.sort(key=lambda row: (route_order[row["scene"]], row["byte_start"]))
    # Keep one read-only r09 connection open for all lookup and alias checks.
    library = load_library(paths["r09"])
    try:
        indexed = index_call_rows(library)
        image_overrides = _geometry_override(library, geometry_doc)
        mapped = []
        plays_by_cue = defaultdict(list)
        j2_contexts = [
            entry for entry in route["scenes"]["S01_14J2"].get("entry_contexts", [])
            if str(entry.get("id", "")).startswith("PSV_")
        ]
        j2_stop_node = next(
            (node for node in route["scenes"]["S01_14J2"]["nodes"].values()
             if node.get("task") == "Task990" and node.get("task_type") == "BgmStop"),
            None,
        )

        for ordinal, site in enumerate(included_sites, 1):
            operation = site["kind"]
            key = (site["scene"], site["task"], site["line"], operation)
            candidates = indexed.get(key, [])
            if len(candidates) != 1:
                raise ValueError(f"Expected one r09 binding for {key}, got {len(candidates)}")
            call = candidates[0]
            result = library.resolve(call["call_id"])
            ref = result["original_request_and_gate"]
            if (ref.get("operation") != operation or ref.get("scene") != site["scene"]
                    or ref.get("task") != site["task"] or ref.get("line") != site["line"]
                    or ref.get("params") != site["params"]):
                raise ValueError(f"r09 request/gate does not match the source ledger at {key}")
            if site["kind"] == "BgmPlay":
                if site["scope"] != "M" or result["status"] != "selected_original":
                    raise ValueError(f"Only admitted M BgmPlay calls may resolve to media: {key}")
                cue = int(site["params"]["BGM"])
                plays_by_cue[cue].append(call)
                mapped.append({
                    "event_id": f"otv-misaki-bgm-{ordinal:03d}",
                    "binding_key": call["call_id"],
                    "source": "OTV",
                    "route_scene_index": route_order[site["scene"]],
                    "scene": site["scene"],
                    "task": site["task"],
                    "line": site["line"],
                    "byte_start": site["byte_start"],
                    "byte_end": site["byte_end"],
                    "node": site["node"],
                    "kind": "BgmPlay",
                    "scope": site["scope"],
                    "eligibility": site["eligibility"],
                    "source_sha256": site["source_sha256"],
                    "native_record": site["native_record"],
                    "params": site["params"],
                    "original_request_and_gate": ref,
                    "status_before_overlay": result["status"],
                    "cue": cue,
                    "track_asset_key": f"BGM.AWB::@id={cue}",
                    "resource_request": True,
                    "control": {
                        "div": int(site["params"]["Div"]),
                        "outgoing_fade_ms_if_active": (int(site["params"]["Div"]) * 1000) // 60,
                        "same_cue_restarts_from_beginning": True,
                        "outgoing_lane_already_fading": "preserve its prior fade",
                        "div_zero": "stop the outgoing lane immediately unless an existing fade is being preserved",
                        "play_request_waits_for_audio_completion": False,
                        "task_wait_field": "not present in this pinned source task; accepted route uses the default non-waiting form",
                    },
                })
            else:
                if result["status"] not in ("dynamic_unresolved", "candidate"):
                    raise ValueError(f"A BgmStop must remain a current-state control, not a media selection: {key}")
                is_j2 = site["scene"] == "S01_14J2"
                if is_j2 and (site["task"] != "Task990" or site["scope"] != "J2_donor_suffix"):
                    raise ValueError(f"Out-of-scope J2 stop entered the admitted delta: {key}")
                mapped.append({
                    "event_id": f"otv-misaki-bgm-{ordinal:03d}",
                    "binding_key": call["call_id"],
                    "source": "OTV",
                    "route_scene_index": route_order[site["scene"]],
                    "scene": site["scene"],
                    "task": site["task"],
                    "line": site["line"],
                    "byte_start": site["byte_start"],
                    "byte_end": site["byte_end"],
                    "node": site["node"],
                    "kind": "BgmStop",
                    "scope": site["scope"],
                    "eligibility": site["eligibility"],
                    "reachable_with_scene_jump": site["reachable_with_scene_jump"],
                    "source_sha256": site["source_sha256"],
                    "native_record": site["native_record"],
                    "params": site["params"],
                    "original_request_and_gate": ref,
                    "status_before_overlay": result["status"],
                    "resource_request": False,
                    "control": {
                        "operation": "control currently owned BGM player lanes",
                        "div": int(site["params"]["Div"]),
                        "fade_ms": (int(site["params"]["Div"]) * 1000) // 60,
                        "logical_current_cue_after_entry": -1,
                        "div_zero": "stop both owned lanes immediately",
                        "positive_div": "fade each currently playing owned lane; leave lane identity/state to original runtime",
                        "runtime_owner_state_required": True,
                        "no_media_load": True,
                        "task_wait_field": "not present in this pinned source task; accepted route uses the default non-waiting form",
                        "route_precondition": (
                            "Execute only if the original J2 branch reaches Task990; preserve whichever audio owner/fade arrived from the prior state. No prior cue is inferred from out-of-scope J2 prefix calls."
                            if is_j2 else
                            "Execute only when this original M-scene Task is reached; use the currently owned lanes carried from earlier events/scenes."
                        ),
                        "j2_entry_contexts": [entry.get("id") for entry in j2_contexts] if is_j2 else None,
                        "j2_task_gate": j2_stop_node if is_j2 else None,
                    },
                })

        cues = sorted(plays_by_cue)
        media_cues = sorted(int(x) for x in bgm["media"])
        if cues != media_cues or len(cues) != 28:
            raise ValueError(f"Admitted play calls and BGM track metadata disagree: {cues} vs {media_cues}")
        tracks = {
            str(cue): _track_entry(library, cue, bgm["media"][str(cue)], plays_by_cue[cue])
            for cue in cues
        }

        controls_by_kind = Counter(row["kind"] for row in mapped)
        if controls_by_kind != Counter({"BgmPlay": 83, "BgmStop": 93}):
            raise ValueError(f"Mapped route event count changed: {controls_by_kind}")
        control_keys = {row["binding_key"] for row in mapped if row["kind"] == "BgmStop"}
        if len(control_keys) != 93:
            raise ValueError("BgmStop call IDs are not unique")

        # Carry the source's logical current-cue tag across scene seams.  The
        # two actual player lanes remain live runtime state and are not
        # inferred from this single logical tag.
        route_boundaries = []
        logical_cue = None
        for scene_index, scene in enumerate(chain):
            entry_cue = logical_cue
            scene_events = [event for event in mapped if event["scene"] == scene]
            for event in scene_events:
                event["logical_current_cue_before"] = logical_cue
                event["logical_cue_before_state"] = (
                    "unresolved_prior_state" if logical_cue is None else "known_from_prior_admitted_event"
                )
                logical_cue = event["cue"] if event["kind"] == "BgmPlay" else -1
                event["logical_current_cue_after"] = logical_cue
                event["logical_cue_after_state"] = "set_by_original_event_if_its_gate_is_reached"
                event["player_lane_state_note"] = (
                    "Lane 4/5 ownership, playback, and fades remain runtime state; this logical cue tag does not replace them."
                )
            route_boundaries.append({
                "route_scene_index": scene_index,
                "scene": scene,
                "logical_current_cue_at_entry": entry_cue,
                "logical_cue_entry_state": (
                    "unresolved_prior_state" if entry_cue is None else "carried_from_prior_admitted_event"
                ),
                "logical_current_cue_at_exit": logical_cue,
                "logical_cue_exit_state": (
                    "unresolved_prior_state" if logical_cue is None else "conditional_on_listed_task_gates"
                ),
                "lane_state": "preserve actual slot owners, playback, and any in-progress fades across this scene boundary",
                "event_ids": [event["event_id"] for event in scene_events],
            })

        delta = {
            "schema": "otv-misaki-bgm-and-mis73-delta/1",
            "inputs": observed_hashes,
            "base_candidate": "统一取件-r09",
            "scope": {
                "route_file": "OTV美咲原位参考轨迹-r01/原位参考轨迹.json",
                "ordered_scene_chain": chain,
                "events": "83 admitted M BgmPlay calls + 92 M BgmStop controls + the in-scope S01_14J2 Task990 stop control",
                "excluded": [
                    "Other J2 prefix BgmPlay and BgmStop candidates",
                    "Other source or route events not in the accepted OTV Misaki route chain",
                    "Actual retail-device listening and full-route live playback claims",
                ],
            },
            "runtime_semantics": {
                "evidence_record": "工程记录/2026-11-21_对于OTV美咲线BGM原作证据的独立审查.md",
                "evidence_record_sha256": PINNED["bgm_independent_review.md"],
                "slots": [4, 5],
                "play_lane_selection": "Select incoming lane according to the original lane-4 player status; carry both lane owners across scene boundaries.",
                "crossfade": "Div is the outgoing fade in frames at 60 Hz; milliseconds=floor(Div*1000/60). A prior fade already in progress remains in force.",
                "stop": "BgmStop clears logical current cue at original entry; Div=0 stops both owned lanes, positive Div fades currently playing lanes.",
                "task_advance": "These admitted tasks do not wait for audio completion; scene/task progression remains governed by original task execution and input gates.",
                "same_cue": "Re-requesting a cue starts its incoming playback at the beginning.",
                "loop_source": "Use each cue's original AWB metadata; the resolved WAV contains no embedded loop point.",
                "source_evidence_limit": "Lane and callback semantics are independently reviewed source/controlled-port evidence; retail PSV audio output and a full-route listen were not established.",
            },
            "tracks": tracks,
            "asset_overrides": image_overrides,
            "events": mapped,
            "scene_boundaries": route_boundaries,
            "counts": {
                "route_scenes": len(chain),
                "admitted_play_calls": controls_by_kind["BgmPlay"],
                "admitted_stop_controls": controls_by_kind["BgmStop"],
                "unique_cues": len(tracks),
                "unique_target_track_entities": len({row["target_canonical_id"] for row in tracks.values()}),
                "unique_target_wave_files": len({row["target_file"]["sha256"] for row in tracks.values()}),
                "mis73_calls": len(image_overrides),
                "mis73_shared_donor_calls": 2,
                "new_media_bytes_copied": 0,
            },
        }
        return delta
    finally:
        library.db.close()


def render_music_route(delta):
    boundary_by_scene = {row["scene"]: row for row in delta["scene_boundaries"]}

    def cue_label(value, state):
        if value is None:
            return "未定（承接此范围外前态）"
        if value == -1:
            return "−1（逻辑当前 cue 已清空）"
        return f"cue {value}"

    lines = [
        "# OTV 美咲线全路线配乐稿 r01",
        "",
        "本读本与同目录 `delta.json` 由同一批源位点与 r09 查询结果生成。它覆盖 `OTV美咲原位参考轨迹-r01` 的 28 场链：83 次播放与 93 次停止控制。每行保留原场、Task、行号、偏移和 `index:` 调用键。",
        "",
        "## 证据边界",
        "",
        "BgmPlay/BgmStop 的场景与 Task 地址、参数和两槽控制来自固定 OTV 原作记录及其独立审查。28 个 WAV 的 RIFF 头均为 48 kHz 双声道 PCM，帧数与本源 ATRAC9 声明相等；循环点来自原 AWB 元数据，WAV 本身不含这些循环点。没有据此声称零售 PSV 的实际输出或整条路线已完成实机听测。",
        "",
        "音乐不因换场而重置。每次 Task 到达原位时按原地址调用；Div 的时间换算为 `floor(Div × 1000 / 60)` 毫秒。播放调用不等待音频播完。旧轨已在淡出时保留原淡出；停止操作作用于当时实际持有音频的槽，不按静态表猜测当前轨。",
        "",
        "J2 只收录本范围内的 `S01_14J2/Task990` 停止。该调用只控制当时运行中的槽，原先音轨未知时保持为运行时前态，不补造轨目。J2 其他前缀播放/停止不在本稿内。",
        "",
        "## 曲目与唯一媒体实体",
        "",
        "| AWB cue | 定稿实体 | WAV SHA-256 | 格式与帧数 | 原循环起点 → 最后包含样本 |",
        "|---:|---|---|---|---|",
    ]
    for cue, track in sorted(delta["tracks"].items(), key=lambda pair: int(pair[0])):
        wav = track["target_wave"]
        loop = track["loop_interpretation"]
        lines.append(
            f"| {cue} | `{track['target_canonical_id']}` | `{wav['sha256']}` | "
            f"{wav['sample_rate']} Hz / {wav['channels']} ch / {wav['frames']} frames | "
            f"{loop['start_sample']} → {loop['end_sample_inclusive']} |"
        )
    lines += [
        "",
        "原来源点的字段名按原样保留：AWB `loop_to` 是回跳起点，`loop_from` 与 native codec 的 `end_sample` 是循环最后包含的样本。r09 alias 中同一值的原始 `end_exclusive` 字段也按审核语义保留为最后包含样本，不加减一。例如 cue 13 是 `6395525 → 961568`，按 48 kHz 从最后样本回到 961568。cue 61 另附受控的一样本循环边界证据。",
        "",
        "## 按原路线顺序执行",
        "",
    ]
    by_scene = defaultdict(list)
    for event in delta["events"]:
        by_scene[event["scene"]].append(event)
    for scene_idx, scene in enumerate(delta["scope"]["ordered_scene_chain"], 1):
        lines.append(f"### {scene_idx:02d}. {scene}")
        boundary = boundary_by_scene[scene]
        lines.append("")
        lines.append(
            f"场入口逻辑当前 cue：{cue_label(boundary['logical_current_cue_at_entry'], boundary['logical_cue_entry_state'])}；"
            "槽 4/5 的播放与淡出状态从前场继续，不在场界重置。"
        )
        if scene == "S01_14J2":
            lines.append("")
            lines.append("J2 的准入上下文来自原 PSV UNJump / NoJump / Jump 路径。仅在原 Task 到达此位点时执行 Task990；它承接进入前的音频槽状态，不依据未收录的 J2 前缀猜测当前 cue。")
        events = by_scene.get(scene, [])
        if not events:
            lines += [
                "",
                "本场链路没有纳入的 BGM 调用，继续保留跨场音频状态。",
                f"场出口逻辑当前 cue：{cue_label(boundary['logical_current_cue_at_exit'], boundary['logical_cue_exit_state'])}；槽状态仍由运行态持有。",
                "",
            ]
            continue
        lines += ["", "| 地址 / 调用键 | 原位命令 | 运行要点 |", "|---|---|---|"]
        for event in events:
            addr = f"{event['task']}:L{event['line']} · {event['binding_key']} · byte {event['byte_start']}–{event['byte_end']}"
            if event["kind"] == "BgmPlay":
                div = event["control"]["div"]
                ms = event["control"]["outgoing_fade_ms_if_active"]
                track = delta["tracks"][str(event["cue"])]
                loop = track["loop_interpretation"]
                command = f"`BgmPlay(BGM={event['cue']}, Div={div})`"
                detail = (
                    f"取 cue {event['cue']} 的 `{track['target_canonical_id']}`；原循环 {loop['start_sample']}→"
                    f"{loop['end_sample_inclusive']}（末样本包含）。旧槽若正在播放则按 Div 淡出（{ms} ms）；"
                    "不等待播放结束，保留既有前态与本次原位门。"
                )
            else:
                div = event["control"]["div"]
                ms = event["control"]["fade_ms"]
                command = f"`BgmStop(Div={div})`"
                detail = (
                    f"不加载新媒体；逻辑当前 cue 清为 −1。Div=0 立即停止两槽；Div>0 对当前在播槽淡出（{ms} ms）。"
                    "实际槽归属和已有淡出从运行态继承。"
                )
                if scene == "S01_14J2":
                    detail += " 若前态没有证据，保持未定，不虚构轨目。"
            lines.append(f"| {addr} | {command} | {detail} |")
        lines.append(
            f"场出口逻辑当前 cue：{cue_label(boundary['logical_current_cue_at_exit'], boundary['logical_cue_exit_state'])}；"
            "若末事件是正 Div 停止，实际槽仍可能在场界继续淡出。"
        )
        lines.append("")
    lines += [
        "## 与统一取件入口的连接",
        "",
        "83 个播放用点仍走 r09 原有普通 `resolve(index:…)`，解析到同一份 WAV 实体；薄差量再从 r09 `source_alias('OTV', 'BGM.AWB::@id=<cue>')` 取回未暴露在旧 `resolve()` 返回值中的原循环字段。92 个 M 停止与 J2 Task990 只附加 `audio_control`，保持 r09 的 `dynamic_unresolved` / `candidate` 原状态、原请求门和无媒体请求事实。",
        "",
        "同目录 `overlay_library.py` 提供 `resolve`、`field` 与打包元数据的委托包装器，可直接对固定 r09 Library 作可重建自测；未替换默认入口。`index:84831` 复用 #84789/#84819 已被选中的同一 MIS73 高清实体，但保留 Task770 自己的 967×725 逻辑画布、null 原点、比例 2 与 CPU 投影。",
        "",
        "实际原机画音、整场连续运行、读档恢复与程序引擎融合仍需独立实机验证；本稿只报告目前有证据支撑的取件与演出语义。",
        "",
    ]
    return "\n".join(lines)


def load_overlay(package_dir, r09_dir):
    module_path = package_dir / "overlay_library.py"
    spec = importlib.util.spec_from_file_location("otv_delta_overlay", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load overlay: {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    base = load_library(r09_dir)
    return module.OTVMediaOverlay(base, package_dir), base


def self_test(package_dir: Path, project_root: Path, bgm_root: Path, delta=None):
    paths = input_paths(project_root, bgm_root)
    verify_input_hashes(paths)
    if delta is None:
        delta = read_json(package_dir / "delta.json")
    overlay, base = load_overlay(package_dir, paths["r09"])
    try:
        event_map = {event["binding_key"]: event for event in delta["events"]}
        if len(event_map) != 176:
            raise ValueError("Route event binding keys are not unique")
        play_count = stop_count = 0
        for key, event in event_map.items():
            result = overlay.resolve(key)
            if result.get("original_request_and_gate") != event["original_request_and_gate"]:
                raise ValueError(f"Original request/gate changed through ordinary resolve: {key}")
            if event["kind"] == "BgmPlay":
                play_count += 1
                track = delta["tracks"][str(event["cue"])]
                raw_loops = result["audio_original"]["loops"]
                if result["audio_original"]["loop_enabled"] is not True:
                    raise ValueError(f"Ordinary resolve lost loop enablement for {key}")
                if raw_loops != track["original_loop_fields"]["loops"]:
                    raise ValueError(f"Ordinary resolve lost raw source loop fields for {key}")
                if result["audio_resolved_file"]["sha256"] != track["target_file"]["sha256"]:
                    raise ValueError(f"Ordinary resolve points at a different BGM entity for {key}")
                if result["parts"][0]["relative_path"] != track["target_file"]["relative_path"]:
                    raise ValueError(f"Ordinary resolve uses a different BGM path for {key}")
            else:
                stop_count += 1
                if result.get("audio_control") != event["control"]:
                    raise ValueError(f"Ordinary resolve lost the control-only stop for {key}")
                if result.get("asset_key") is not None or result.get("canonical_id") is not None:
                    raise ValueError(f"Stop control was turned into a fake media request: {key}")
                if result.get("parts"):
                    raise ValueError(f"Stop control acquired a fake media part: {key}")
                if result.get("status") != event["status_before_overlay"]:
                    raise ValueError(f"Stop status/gate was overwritten: {key}")
        if (play_count, stop_count) != (83, 93):
            raise ValueError(f"Unexpected ordinary resolve counts: plays={play_count}, stops={stop_count}")

        image = overlay.resolve("index:84831")
        image_spec = delta["asset_overrides"]["index:84831"]
        if (image["canonical_id"] != image_spec["target_canonical_id"] or image["status"] != "selected_hd"
                or image["geometry"] != image_spec["target_geometry"]):
            raise ValueError("Ordinary Task770 query did not apply the accepted MIS73 shared entity and own geometry")
        if image["parts"] != base.resolve("index:84789")["parts"]:
            raise ValueError("Task770's ordinary query does not use the same shared file as the reviewed donor")
        if image["geometry"]["native_draw"] != delta["asset_overrides"]["index:84831"]["target_geometry"]["native_draw"]:
            raise ValueError("Task770 projection changed through ordinary query")

        # A service-field lookup delegates through the same wrapper path.
        play = next(event for event in delta["events"] if event["kind"] == "BgmPlay")
        service_rows = list(base.db.execute(
            "SELECT service, locator_json FROM service_field WHERE binding_key=? LIMIT 1",
            (play["binding_key"],),
        ))
        field_summary = {"otv_bgm_route_field_rows": len(service_rows)}
        if service_rows:
            locator_obj = json.loads(service_rows[0]["locator_json"])
            field_result = overlay.field(service_rows[0]["service"], locator_obj)
            if field_result.get("binding_key") != play["binding_key"] or "audio_original" not in field_result:
                raise ValueError("Ordinary service field lookup bypassed the OTV audio metadata overlay")
            field_summary["otv_bgm_field_metadata"] = "verified"
        else:
            # OTV BGM uses the original direct index calls; r09 has no service
            # locator alias for these calls.  Still exercise the public field
            # API on a real media field and check that it delegates unchanged.
            field_row = base.db.execute(
                "SELECT service, locator_json, binding_key FROM service_field "
                "WHERE lower(locator_json) LIKE '%bgm%' ORDER BY service LIMIT 1"
            ).fetchone()
            if field_row is None:
                field_row = base.db.execute(
                    "SELECT service, locator_json, binding_key FROM service_field ORDER BY service LIMIT 1"
                ).fetchone()
            if field_row is None:
                raise ValueError("No real r09 service field is available to exercise field() delegation")
            locator_obj = json.loads(field_row["locator_json"])
            before_field = base.field(field_row["service"], locator_obj)
            after_field = overlay.field(field_row["service"], locator_obj)
            if before_field != after_field:
                raise ValueError("Ordinary service field lookup changed a non-route binding")
            field_summary["otv_bgm_field_metadata"] = "not_applicable_no_service_field_maps_the_83_direct_index_calls"
            field_summary["delegated_existing_field"] = {
                "service": field_row["service"],
                "binding_key": field_row["binding_key"],
                "unchanged": True,
            }

        packaging = list(overlay.packaging_files())
        by_sha = Counter(row["sha256"] for row in packaging)
        required_shas = {row["target_file"]["sha256"] for row in delta["tracks"].values()}
        required_shas.add(image_spec["target_file_sha256"])
        for value in required_shas:
            if by_sha[value] != 1:
                raise ValueError(f"Shared packaging inventory must contain one copy of {value}, got {by_sha[value]}")
        if len({row["relative_path"] for row in packaging}) != len(packaging):
            raise ValueError("The r09 package inventory repeats a physical path")
        metadata = list(overlay.packaging_metadata())
        metadata_paths = [row["relative_path"] for row in metadata]
        if len(metadata_paths) != len(set(metadata_paths)):
            raise ValueError("Packaging metadata path collision")
        if "overlays/otv-misaki-r01/delta.json" not in metadata_paths:
            raise ValueError("The query overlay is missing from packaging metadata")

        # Unadmitted J2-prefix calls remain exactly as the base library provides them.
        all_j2_stops = list(base.db.execute(
            "SELECT call_id FROM base.asset_call WHERE source='OTV' AND scene='S01_14J2' "
            "AND role='current-and-fade'"
        ))
        excluded = [row for row in all_j2_stops if row["call_id"] not in event_map]
        for row in excluded:
            before = base.resolve(row["call_id"])
            after = overlay.resolve(row["call_id"])
            if before != after:
                raise ValueError(f"An out-of-scope J2 stop was changed: {row['call_id']}")

        return {
            "ordinary_resolve": {"plays_with_original_loop_fields": play_count, "control_only_stops": stop_count},
            "ordinary_field": field_summary,
            "mis73": {
                "call": "index:84831",
                "canonical_id": image["canonical_id"],
                "geometry": image["geometry"],
                "shared_parts": [
                    {k: v for k, v in part.items() if k != "path"}
                    for part in image["parts"]
                ],
            },
            "tracks": {
                "unique_cues": len(delta["tracks"]),
                "unique_entities": len({row["target_canonical_id"] for row in delta["tracks"].values()}),
                "unique_wav_hashes": len(required_shas) - 1,
                "packaging_media_paths": len(packaging),
                "metadata_rows": len(metadata),
            },
            "out_of_scope_j2_stop_calls_unchanged": len(excluded),
            "new_media_bytes_copied": 0,
        }
    finally:
        base.db.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", type=Path)
    parser.add_argument(
        "--bgm-root", type=Path,
        default=Path(r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114\otv-20261121\bgm-normal-r01"),
    )
    parser.add_argument("--verify", action="store_true", help="Verify already generated files without rewriting them")
    args = parser.parse_args()
    package_dir = Path(__file__).resolve().parent
    project_root = args.project_root or project_root_from(package_dir)
    delta = build_delta(project_root, args.bgm_root, package_dir)
    route_text = render_music_route(delta)
    delta_path = package_dir / "delta.json"
    route_path = package_dir / "music-route.md"
    if args.verify:
        if not delta_path.is_file() or not route_path.is_file():
            raise FileNotFoundError("Run without --verify once to create the package data")
        if read_json(delta_path) != delta:
            raise ValueError("Frozen delta.json is not reproducible from its pinned inputs")
        if route_path.read_text(encoding="utf-8") != route_text:
            raise ValueError("Frozen music-route.md is not reproducible from its pinned inputs")
    else:
        write_json(delta_path, delta)
        route_path.write_text(route_text, encoding="utf-8")
    summary = self_test(package_dir, project_root, args.bgm_root, delta)
    if not args.verify:
        verification = {
            "schema": "otv-misaki-bgm-and-mis73-delta-verification/1",
            "result": "self_test_passed",
            "input_sha256": PINNED,
            "delta_sha256": sha256(delta_path),
            "music_route_sha256": sha256(route_path),
            "self_test": summary,
            "limits": [
                "Offline query and packaging metadata validation only; not a real engine run.",
                "Original PSV full-route playback/listening remains unverified.",
                "r09 and its default entry remain unchanged; this is an isolated thin overlay candidate.",
            ],
        }
        write_json(package_dir / "verification.json", verification)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
