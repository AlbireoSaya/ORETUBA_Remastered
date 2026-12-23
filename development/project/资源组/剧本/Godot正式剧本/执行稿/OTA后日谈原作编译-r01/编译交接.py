"""Build the OTA source-coordinate handoff and compare with the installed build16 data."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from compression import zstd
import hashlib
import json
from pathlib import Path
import struct


HERE = Path(__file__).resolve().parent
WORKSPACE = next(p for p in HERE.parents if (p / "AGENTS.md").is_file())
FORMAL = HERE.parents[1]
SOURCE = FORMAL / "逐场演出/OTA/ota-reading-r07"
INSTALL = WORKSPACE / "成品/我们没有翅膀_Godot试玩"
DATA = INSTALL / "formal_data"
EXECUTION = DATA / "执行稿/r07"
BUILD = WORKSPACE / "临时/Godot-r07-program-release-hotfix-r06"
RUNTIME = BUILD / "source-input/formal"
HOST = WORKSPACE / "临时/Godot-build16-r04-素材接入-r01/host/ota11-r02-b"
HOST_ASSETS = HOST.parents[1] / "runtime/formal_data-r02"
PINS = {
    "source": "5df0f0abaacf4b8ad12593f9f3cd4ddfb071c93fd62ab4e1aa5d811cb7b68ab9",
    "pck": "a2f672477a0937ead298b40185714135eb43a4a17c6c39566b41f2690aea0845",
    "tree": "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355",
    "host": "c71abea3cea27c5338ccfbde9b1b0fe9a13ac1817b95611d70b255a77fa4d3c1",
    "r05": "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93",
}
FAMILIES = {
    "scene_and_state": (0, 3, 4, 7, 8, 9, 18),
    "choice": (13, 14, 17),
    "dialogue_wait": (12, 16),
    "voice_candidate": (24,),
    "message_window": (27, 113, 114),
    "clock_wait": (20,),
    "background_page": (34, 35, 37, 38, 39, 40, 41, 42, 43, 45, 47, 48),
    "background_task": (49, 50, 56, 57, 58, 59, 60, 61, 63, 64),
    "foreground_row": (71, 73, 74, 75, 76, 78, 79, 80, 81, 82, 85, 86, 90),
    "display_task": (91, 92, 93, 94, 95, 96, 97, 99, 100, 101, 102, 104, 105, 106, 107, 108, 109, 110, 111),
    "bgm_manager": (115, 116),
    "se_slot": (118, 119, 120, 121, 124),
    "independent_voice": (125,),
}
OP = {number: family for family, numbers in FAMILIES.items() for number in numbers}
DISPATCH = {
    34: ("background.prepare", "supported_partial_page_geometry", "prepare"),
    93: ("transition.cross", "supported_basic_cross", "register"),
    91: ("transition.wait", "supported_wait_on_stage_needs_original_input_contract", "await_display"),
}
SCRIPT_TOKENS = {
    "data_paths": ("执行稿/r07/manifest.json",),
    "session": ("ota.open_entry", "ota.control_at", "before_step", "line", "parallel"),
    "session_cues": ("steps", "presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json"),
    "side_ota": ("ota.open_entry", "ota.control_at", "ota.return_at", "ota-story-credits", "原位菜单-r02.jsonl"),
    "side_ota_positions": ("11_1a", "g08:ota_11_1a:bg[0]"),
    "side_host": ("ota.control_at", "ota.open_entry"),
    "controls": ("native_controls",),
    "presentation": ("background.prepare", "transition.cross", "transition.wait", "audio.ot_source_bgm", "ota-story-credits"),
    "presentation_catalog": ("presentation-media-index-visual-v2.json",),
    "presentation_stage": ("background.prepare", "transition.cross"),
    "vendor/execution_store": ("steps", "native_lines"),
    "player": (),
    "chapter_av_restore": (),
}
PAIR = ("11_1a", "11_1b")
SIDE_SERVICES = ("main", "title", "extra", "gallery", "gameinit", "func_lib", "saveload", "eyecatch", "sr")
SERVICE_OPS = {"ota.system.H42", "ota.system.H43", "ota.system.H44", "ota.system.H51",
               "ota.system.H58", "ota.system.H725", "ota.system.H793"}
BACKED_SITE_PCS = (166, 1493, 1854)
SUBSTITUTION = {
    "11_1a": {
        "g08:ota_11_1a:bg[0]": 166,
        "g08:ota_11_1a:bgm[0]": 141,
        "g08:ota_11_1a:stage[0]": 166,
        "g08:ota_11_1a:stage[1]": 1493,
        "g08:ota_11_1a:stage[2]": 1854,
        "g08:ota_11_1a:stage[3]": 3249,
    },
}


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def relpath(path):
    return path.relative_to(WORKSPACE).as_posix()


def pin(path):
    with path.open("rb") as file:
        return {"path": relpath(path), "sha256": hashlib.file_digest(file, "sha256").hexdigest()}


def read(path, expected=None):
    raw = path.read_bytes()
    if expected and hash_bytes(raw) != expected:
        raise ValueError(f"指纹不符 {path}")
    return json.loads(raw)


def jsonl(path, expected=None):
    raw = path.read_bytes()
    if expected and hash_bytes(raw) != expected:
        raise ValueError(f"指纹不符 {path}")
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


def pck_scripts(path):
    payload = path.read_bytes()
    assert hash_bytes(payload) == PINS["pck"]
    magic, format_no, major, minor, patch, flags, base, directory = struct.unpack_from("<6I2Q", payload)
    assert (magic, format_no, major, minor, patch, flags) == (0x43504447, 4, 4, 7, 2, 2)
    count, = struct.unpack_from("<I", payload, directory)
    cursor = directory + 4
    output = {}
    for _ in range(count):
        name_size, = struct.unpack_from("<I", payload, cursor)
        cursor += 4
        name = payload[cursor:cursor + name_size].strip(b"\0").decode("utf-8")
        cursor += name_size
        offset, size, md5, file_flags = struct.unpack_from("<QQ16sI", payload, cursor)
        cursor += 36
        if not name.startswith("formal/") or not name.endswith(".gdc"):
            continue
        stem = name.removeprefix("formal/").removesuffix(".gdc")
        if stem not in SCRIPT_TOKENS:
            continue
        data = payload[base + offset:base + offset + size]
        assert file_flags == 0 and data[:4] == b"GDSC"
        assert hashlib.md5(data).digest() == md5
        clear_size, = struct.unpack_from("<I", data, 8)
        clear = zstd.decompress(data[12:])
        assert len(clear) == clear_size
        hits = {token: clear.find(token.encode()) for token in SCRIPT_TOKENS[stem]}
        assert all(index >= 0 for index in hits.values()), (stem, hits)
        output[stem] = {"member": name, "sha256": hash_bytes(data), "token_buffer_sha256": hash_bytes(clear),
                        "string_constant_offsets": hits, "release_source": pin(RUNTIME / (stem + ".gd"))}
    assert set(output) == set(SCRIPT_TOKENS)
    return output


def source_identity(event):
    original = event.get("original") or {}
    facts = event.get("linear_fact") or {}
    digest = original.get("record_sha256") or original.get("raw_sha256") or facts.get("record_sha256")
    return {"source": event["source"], "scene": event["scene"],
            "coordinate": event["site"]["coordinate"], "offset": event["site"]["offset"],
            "record_sha256": digest, "operation": event["operation"]}


def event_opcode(event):
    name = event["operation"]
    return int(name.rsplit(".", 1)[-1]) if name.startswith("ota.op.") else None


def family(event, scene):
    opcode = event_opcode(event)
    if opcode is not None:
        return OP[opcode]
    name = event["operation"]
    if name == "ota.standalone":
        return "original_named_service"
    if scene in SIDE_SERVICES and (name in SERVICE_OPS or event.get("context_cue") or
                                   event.get("original_context") or
                                   any(r.get("original_context") for r in event["resources"])):
        return "system_service"
    return None


def origin_position(step, scene):
    origin = step.get("origin", {})
    site = origin.get("site")
    if origin.get("system") not in ("OTA", "original_evidence"):
        return None
    if isinstance(site, dict):
        if site.get("coordinate") in ("TOB_FILE", "SOB_CODE", "PE_VA"):
            return site["coordinate"], site["offset"]
    if type(site) is int and origin.get("locator") == scene:
        return "TOB_FILE", site
    return None


def compact_step(step):
    result = {key: step[key] for key in ("id", "kind", "command", "priority", "wait", "resolver", "target")
              if key in step}
    if fallback := step.get("media", {}).get("product_asset"):
        result["legacy_product_asset"] = fallback
    return result


def index_steps(installed, scene):
    directly = defaultdict(list)
    appendix = defaultdict(list)
    lines = {}
    by_id = {}
    for step in installed["steps"]:
        by_id[step["id"]] = step
        if coordinate := origin_position(step, scene):
            directly[coordinate].append(compact_step(step))
        if step["kind"] == "line":
            index = step["line_ref"]["index"]
            assert index not in lines
            lines[index] = step
    for field in ("native_controls", "native_lines", "native_menus", "native_prompts"):
        for native in installed.get(field, ()):
            step = native.get("step", native)
            if coordinate := origin_position(step, scene):
                appendix[coordinate].append({"table": field, "anchor": native.get("anchor"),
                                             "step": compact_step(step), "args": step.get("args")})
    return directly, appendix, lines, by_id


def asset_refs(event, actual, candidate):
    resources = []
    for res in event["resources"]:
        use = res["use_id"]
        binding = res["asset_binding"]
        record = {key: res[key] for key in ("use_id", "site", "asset_key", "kind", "role")}
        record["r05"] = {key: binding[key] for key in ("status", "canonical_id", "geometry")}
        if original_context := res.get("original_context"):
            record["source_selection"] = original_context
        for field, index in (("installed_rows", actual), ("host_candidate_rows", candidate)):
            if use in index:
                hits = index[use]
                assert all(ref["asset_key"] == res["asset_key"] for ref in hits)
                record[field] = hits
        resources.append(record)
    return resources


def media_index(root):
    path = root / "presentation-media-index-visual-v2.json"
    data = read(path)
    selected = {row["scene"]: root / row["file"] for row in data["scenes"]
                if row["source"] == "OTA" and row["scene"] in PAIR}
    by_scene = {}
    for scene, shard in selected.items():
        raw = read(shard)
        by_use = defaultdict(list)
        for rank, row in enumerate(raw if isinstance(raw, list) else raw["assets"]):
            ref = row["reference"]
            if ref.get("use_id") is None:
                continue
            assert (ref["source"], ref["scene"]) == ("OTA", scene)
            by_use[ref["use_id"]].append({
                "row": rank, "asset_key": ref["asset_key"], "step_id": ref.get("step_id"),
                "status": row["status"], "files": row.get("files", {}),
                "native_dependency": row.get("native_dependency"),
            })
        by_scene[scene] = by_use
    return by_scene, [pin(path), *(pin(target) for target in selected.values())]


def fields(event, prefix, runtime, assets):
    row = {"site": source_identity(event), "family": prefix, "guard": event["condition"],
           "next": event["next"], "role": event["label"], "direct_default_steps": runtime[0],
           "appendix_steps": runtime[1]}
    for key in ("parameters", "rule", "performance", "original_context", "verification_limits", "context_cue"):
        if event.get(key):
            row[key] = event[key]
    if event.get("body_refs"):
        row["manuscript_refs"] = event["body_refs"]
    if assets:
        row["resources"] = assets
    return row


def pair_scene(doc, installed, actual, candidate):
    name = doc["scene"]
    direct, appendices, lines, steps = index_steps(installed, name)
    compiled = []
    current_line = None
    for event in doc["events"]:
        site = event["site"]
        coordinate = site["coordinate"], site["offset"]
        resources = asset_refs(event, actual, candidate)
        row = fields(event, family(event, name) or "text_or_physical_boundary",
                     (direct[coordinate], appendices[coordinate]), resources)
        if event["operation"] == "ota.literal":
            refs = event["body_refs"]
            assert len(refs) == 1 and refs[0]["original_literal_prefix_matches"]
            ref = refs[0]
            installed_line = lines[ref["index"]]
            assert all(installed_line["line_ref"][key] == ref[key] for key in ("seq", "lineno", "index"))
            current_line = {"step_id": installed_line["id"], "line_ref": installed_line["line_ref"]}
        if current_line is not None and event["operation"] in ("ota.literal", "ota.op.12", "ota.op.16"):
            row["installed_text_anchor"] = current_line
            if event["operation"] == "ota.op.16":
                current_line = None
        if event_opcode(event) in DISPATCH:
            command, fit, phase = DISPATCH[event_opcode(event)]
            row["current_presentation_adapter"] = {"command": command, "fit": fit, "dispatch_phase": phase}
        compiled.append(row)
    assert current_line is None

    followers = installed["steps"][-1]
    stop_id = followers["id"]
    next_line = None
    after_line = None
    for row in reversed(compiled):
        if anchor := row.get("installed_text_anchor"):
            next_line = anchor["step_id"]
        else:
            row["existing_cursor_anchor"] = {"before_step": next_line or stop_id}
    for row in compiled:
        if row["site"]["operation"] == "ota.op.16":
            after_line = row["installed_text_anchor"]["step_id"]
        elif cursor := row.get("existing_cursor_anchor"):
            if after_line is not None:
                cursor["after-previous-wait"] = after_line
    replacing = SUBSTITUTION.get(name, {})
    fallbacks = [compact_step(step) | {"replacement_source_offset": replacing.get(step["id"])}
                 for step in steps.values() if step.get("priority") == "production_fallback"]
    if replacing:
        assert set(replacing) <= {step["id"] for step in fallbacks}
    return {
        "scene": name, "original_entry": compiled[0]["site"],
        "original_exit": doc["control"]["exit"], "choice": doc["control"]["choice"],
        "installed_entry": installed["entry"], "installed_exit": compact_step(followers),
        "installed_text_source": installed["text_source"], "installed_fallbacks": fallbacks,
        "sequence": compiled,
    }


def service_metadata(data=DATA):
    service_path = data / "presentation-services.json"
    services = read(service_path)["services"]
    return {"service_index": pin(service_path), "available": sorted(services),
            "ota_story_credits": services["ota-story-credits"],
            "observed_movie_routes": [pin(data / "oped-resources.json"), pin(data / "影片合同-r01.json")],
            "ota_menu_dispatch": pin(data / "流程图/原位菜单-r02.jsonl")}


def write_bytes(name, data, verify):
    path = HERE / name
    if verify:
        if path.read_bytes() != data:
            raise ValueError(f"固定输出不一致 {name}")
    else:
        with path.open("xb") as handle:
            handle.write(data)
    return {"sha256": hash_bytes(data), "bytes": len(data)}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def build(verify):
    pack = INSTALL / "Wingless.pck"
    assert read(BUILD / "deployment-receipt.json")["pck_sha256"] == PINS["pck"]
    scripts = pck_scripts(pack)
    proof = read(SOURCE / "复核.json", PINS["source"])
    original = jsonl(SOURCE / "逐场索引.jsonl", proof["indexes"]["逐场索引.jsonl"])
    manifest = read(EXECUTION / "manifest.json")
    assert manifest["scene_tree_sha256"] == PINS["tree"]
    installed = {r["scene"]: r for r in manifest["scenes"] if r["source"] == "OTA"}
    assert {r["scene"] for r in original} == set(installed)
    overrides = []
    for filename in (
        "presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json",
    ):
        path = DATA / filename
        entries = [{"source": r["source"], "scene": r["scene"]} for r in read(path)["scenes"]]
        assert all(row["source"] == "OT" for row in entries)
        overrides.append({"file": pin(path), "scenes": entries})
    actual, actual_pins = media_index(DATA)
    candidate, candidate_pins = media_index(HOST_ASSETS)
    runtime_receipt = read(HOST / "receipt.json", PINS["host"])
    assert runtime_receipt["audio_driver"] == "Dummy" and runtime_receipt["display"] == "headless"
    witnessed = runtime_receipt["manual_native_stage_replay"]["displayed"]
    assert [r["image_use_id"] for r in witnessed] == [60848, 60858, 60861]
    assert all(r["actual_raster"] == [800.0, 600.0] and r["native_size"] == [800.0, 600.0] for r in witnessed)
    assert witnessed[0]["path"] == witnessed[2]["path"]
    common = []
    grouped = defaultdict(list)
    counts = Counter()
    selected = {}
    per_scene = {}
    for export in original:
        name = export["scene"]
        doc = read(SOURCE / export["machine"], export["machine_sha256"])
        assert doc["original_scene"]["source_sha256"] == export["original_sha256"]
        assert doc["canonical_catalog"]["sha256"] == PINS["r05"]
        entry = installed[name]
        scene_path = EXECUTION / entry["file"]
        live = read(scene_path, entry["sha256"])
        assert (doc["source"], doc["scene"]) == (live["source"], live["scene"]) == ("OTA", name)
        direct, appendices, _lines, _steps = index_steps(live, name)
        if name in PAIR:
            selected[name] = pair_scene(doc, live, actual[name], candidate[name])
        for event in doc["events"]:
            if not (prefix := family(event, name)):
                continue
            coordinate = event["site"]["coordinate"], event["site"]["offset"]
            # Dialogue keeps the audited page and text anchors in the two-scene queue.
            if prefix in ("dialogue_wait", "voice_candidate") and name not in PAIR:
                continue
            row = fields(event, prefix, (direct[coordinate], appendices[coordinate]), asset_refs(event, {}, {}))
            grouped[prefix].append(row)
            counts[prefix] += 1
        per_scene[name] = {
            "source_machine_sha256": export["machine_sha256"],
            "install_scene": relpath(scene_path), "install_scene_sha256": entry["sha256"],
            "default_action_ids": [s["id"] for s in live["steps"] if s["kind"] in ("action", "parallel")],
            "production_fallback_count": sum(s.get("priority") == "production_fallback" for s in live["steps"]),
        }
    for prefix, rows in grouped.items():
        unique = {(r["site"]["scene"], r["site"]["coordinate"], r["site"]["offset"]) for r in rows}
        assert len(rows) == len(unique), prefix
        common.extend(rows)
    assert [p["original_entry"]["offset"] for p in selected.values()] == [96, 1104]

    bundle = {
        "source": "OTA", "coverage": list(PAIR),
        "scene_order": [selected[n] for n in PAIR],
        "existing_host_stage_subsequence": {
            "receipt": PINS["host"], "mode": "isolated headless manual Presentation, not Session",
            "background_locations": list(BACKED_SITE_PCS),
            "known_texture_layout": witnessed,
        },
    }
    evidence = {
        "pack": pin(pack), "runtime": scripts, "installed_manifest": pin(EXECUTION / "manifest.json"),
        "installed_overrides": overrides, "services": service_metadata(),
        "installed_media": actual_pins, "candidate_media": candidate_pins,
        "candidate_host_inputs": pin(HOST / "inputs.json"),
        "candidate_host_receipt": pin(HOST / "receipt.json"),
        "candidate_boundary": "11_1a strict r04 shard tested under Session; three backgrounds manually dispatched; 11_1b natural first text only",
        "scene_sources": per_scene, "ota_reading_release": pin(SOURCE / "复核.json"),
    }
    products = {
        "11_1a-11_1b.原位调度.json": (json.dumps(bundle, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        "共用原位接口.jsonl": b"".join(map(encoded, common)),
        "build16消费.json": (json.dumps(evidence, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    }
    return {
        "version": "ota-native-input-r01",
        "inputs": PINS,
        "source_scenes": len(original),
        "paired_scene_positions": {name: len(doc["sequence"]) for name, doc in selected.items()},
        "other_source_position_families": dict(counts),
        "outputs": {name: write_bytes(name, blob, verify) for name, blob in products.items()},
        "compiler": pin(Path(__file__).resolve()),
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    receipt = build(args.verify)
    write_bytes("固定回执.json", (json.dumps(receipt, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
                args.verify)
    print(encoded(receipt).decode("utf-8"), end="")


if __name__ == "__main__":
    main()
