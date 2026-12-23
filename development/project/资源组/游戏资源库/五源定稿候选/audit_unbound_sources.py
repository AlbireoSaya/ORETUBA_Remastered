"""Read the original containers and exact source control for the 12 r04 requests."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import ctypes
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import struct
import subprocess
import sys

from capstone import Cs, CS_ARCH_X86, CS_MODE_32

from materialize import HERE, LIBRARY, MEDIA, OT_ASSETS, SCRIPT, check, file_sha, input_path, read_json, source_catalog


SHARED = OT_ASSETS.parent
SEMANTICS = SHARED.parent / "unified-semantics-20261114"
ORIGINAL_MEDIA = LIBRARY / "原始媒体"
USE_IDS = (2646, 2668, 53462, 83703, 83704, 83751, 83755, 83757, 83777, 83794, 83795, 83804)
BASE_SHA = "8b78923712f650aa6df56aaed03f6ce6dfb355d6b9e049b415c1e96b539e8c94"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(path):
    return {"path": input_path(path), "bytes": path.stat().st_size, "sha256": file_sha(path)}


def selected_payload(row, raw):
    evidence = row["file"]
    path = ORIGINAL_MEDIA / evidence["path"]
    actual = pinned(path)
    check((actual["sha256"], actual["bytes"]) == (sha(raw), len(raw)) ==
          (evidence["sha256"], evidence["bytes"]), f"Original archive or payload mismatch {row['use_id']}")
    return {"exact_original_payload_id": "file-sha256-" + actual["sha256"],
            "format": evidence["media_format"], "shared_original": actual}


def use_rows(base):
    with closing(sqlite3.connect(source_catalog.readonly(base), uri=True)) as db:
        rows = {}
        for use in USE_IDS:
            q = db.execute("""
                SELECT c.source,c.scene,c.site_json,c.pc,c.asset_key,c.role,c.original_status,
                       c.selection_status,c.canonical_id,c.original_ref_json,a.original_file_json
                FROM asset_call c LEFT JOIN asset_alias a USING(source,asset_key) WHERE c.use_id=?
            """, (use,)).fetchone()
            check(q is not None and q[8] is None and q[7] in {"missing", "format_or_final_undecided"}, use)
            rows[use] = {
                "use_id": use, "source": q[0], "scene": q[1], "site": json.loads(q[2]), "pc": q[3],
                "asset_key": q[4], "role": q[5], "original_status": q[6], "r04_selection_status": q[7],
                "original_call": json.loads(q[9]), "file": json.loads(q[10]) if q[10] else None,
            }
    return rows


def elg_animation(raw, decode_elg):
    magic, width, height, first, groups, fifth, sixth, gap = struct.unpack_from("<I6HI", raw)
    check(magic == 0x47414C and (width, height, groups, gap) == (502, 336, 1, 0), "Unproved LAG layout")
    begin = 20 + gap
    steps, = struct.unpack_from("<I", raw, begin)
    offset = begin + 4
    end = offset + steps * 16
    table = list(struct.iter_unpack("<iIhhI", raw[offset:end]))
    tail = table.pop()
    check(tail[:2] == (-1, 0xFFFFFFFF), "LAG terminal sentinel changed")
    count, = struct.unpack_from("<I", raw, end)
    pos = end + 4
    table_end = pos + count * 12
    cursor = table_end + 4
    check(raw[table_end:cursor] == bytes(4), "Unexpected LAG table gap")
    pictures = []
    for image in range(count):
        length, at, x, y = struct.unpack_from("<IIhh", raw, pos + 12 * image)
        check(at == cursor and at + length <= len(raw), "Unexpected LAG image extent")
        payload = raw[at:at + length]
        picture = decode_elg(payload)
        pictures.append({
            "image_index": image, "offset": at, "bytes": length, "storage_origin": [x, y],
            "raw_sha256": sha(payload), "rgba8_sha256": picture["visual_sha256"],
            "size": [picture["width"], picture["height"]], "elg_origin": picture["origin"],
        })
        cursor = at + length
    check(cursor == len(raw) and {r[0] for r in table} == set(range(count)), "Unaccounted LAG records")
    frames = []
    elapsed = 0
    for ordinal, (which, ms, x, y, flag) in enumerate(table):
        check(ms > 0, "Unexpected drawable frame duration")
        frames.append({"ordinal": ordinal, "image_index": which, "start_ms": elapsed,
                       "duration_ms": ms, "position": [x, y], "flags": flag})
        elapsed += ms
    return {"canvas": [width, height], "header_words": [first, fifth, sixth], "groups": groups,
            "image_count": count, "images": pictures, "frame_count": len(frames), "frames": frames,
            "original_terminal_record": tail, "duration_ms": elapsed}


def ota_native_anchors():
    sys.path.insert(0, str(SEMANTICS / "ota-3221-routes"))
    import native_system_routes as runtime
    decoder = Cs(CS_ARCH_X86, CS_MODE_32)
    image = runtime.IMAGE

    def table(start, size):
        data = image[start-0x400000:start-0x400000 + size]
        return [[f"{i.address:x}", i.mnemonic, i.op_str] for i in decoder.disasm(data, start)]

    def literal(address, text):
        at = address - 0x400000
        check(image[at:at + len(text) + 1] == text.encode("ascii") + b"\0", text)

    for address, text in ((0x522098, "PATCH.LPK"), (0x52208C, "PATCH%d.LPK"), (0x522080, "SCRIPT.LPK"),
                          (0x522180, "%sDS_PRIM.DLL"), (0x5222D8, "SCRIPT\\SOB_INIT.DAT"),
                          (0x5222EC, "SCRIPT\\USER_VAR.SOB"), (0x522300, "SCRIPT\\FUNC_LIB.SOB"),
                          (0x522728, "SYS/MS_BAR.ELG"), (0x522714, "SYS/MS_FRAME.GMP")):
        literal(address, text)
    regions = {
        "optional_archive": table(0x411416, 0x64), "optional_primitives": table(0x412900, 0xA3),
        "script_init_arguments": table(0x4133E0, 0x5E), "script_init_first_open": table(0x4ACB95, 0x35),
        "user_var_on_first_open_error": table(0x4ACD12, 0x52),
        "optional_func_lib_loader": table(0x4AD00A, 0x79),
        "message_bar_call_and_next_layout": table(0x433BB2, 0x50),
        "message_bar_loader_result": table(0x423540, 0x3E),
        "installation_file_presence_port": table(0x48A320, 0x43),
        "installation_monitor_enum_and_search": table(0x49FB24, 0x63),
    }
    check(["4acbc3", "jne", "0x4acd12"] in regions["script_init_first_open"]
          and ["4acd25", "jne", "0x4ad00a"] in regions["user_var_on_first_open_error"]
          and ["423574", "mov", "eax, 2"] in regions["message_bar_loader_result"]
          and ["433bfc", "call", "0x4b07d0"] in regions["message_bar_call_and_next_layout"]
          and ["412992", "push", "edi"] in regions["optional_primitives"]
          and ["411470", "push", "0x522080"] in regions["optional_archive"], "OTA PE control proof drift")
    return {"pe": pinned(runtime.ORIGINAL), "control": regions}


def ota_installation(archives, stock):
    root = archives.handles["SYS.LPK"]["path"]
    check(Path(root).parent == stock, "OTA archives opened a different install root")
    pe = ota_native_anchors()
    secondary = Path(pe["pe"]["path"]).parent
    installs = []
    for install in (stock, secondary):
        entries = sorted(p.name.casefold() for p in install.iterdir() if p.is_file())
        optional = [n for n in entries if re.fullmatch(r"patch(?:[0-9]+)?\.lpk", n)]
        exact = {name: (install / name).is_file() for name in (
            "DS_PRIM.DLL", "OT_AFTER.ID", "SCRIPT/SOB_INIT.DAT", "SYS/MS_BAR.ELG")}
        check(not optional and not any(exact.values()), f"New native optional payloads: {install}")
        installs.append({"path": input_path(install), "exact_loose_presence": exact, "patch_archives": optional,
                         "script_archive": pinned(install / "SCRIPT.LPK"),
                         "system_archive": pinned(install / "SYS.LPK")})
    absent = (("SCRIPT.LPK", "sob_init.dat"), ("SCRIPT.LPK", "script/sob_init.dat"),
              ("SYS.LPK", "ms_bar.elg"), ("SYS.LPK", "sys/ms_bar.elg"))
    for archive, name in absent:
        check(archives.exact(archive, name) is None, f"Source member now present: {archive}/{name}")
    present = []
    for archive, member, magic in (("SCRIPT.LPK", "user_var.sob", b"SOB1"),
                                    ("SCRIPT.LPK", "func_lib.sob", b"SOB2"),
                                    ("SYS.LPK", "ms_frame.gmp", b"LGM\0")):
        row = archives.exact(archive, member)
        raw = archives.read(row)
        check(raw.startswith(magic), f"Missing original fallback or layout {member}")
        present.append({"original_key": row["key"], "raw_sha256": sha(raw), "bytes": len(raw),
                        "magic_hex": magic.hex()})
    drive_mask = ctypes.windll.kernel32.GetLogicalDrives()
    optical = []
    for drive in range(26):
        root = str(Path(f"{chr(65 + drive)}:/"))
        if drive_mask & (1 << drive) and ctypes.windll.kernel32.GetDriveTypeW(root) == 5:
            optical.append({"drive": root, "marker_at_root": (Path(root) / "OT_AFTER.ID").is_file()})
    return {"installation_roots": installs, "exact_archive_members_absent": absent,
            "separate_fallback_and_layout_payloads": present, "optical_roots_seen": optical, **pe}


def verify_mpeg(path):
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=index,codec_name,codec_type,width,height,sample_rate,channels,"
         "display_aspect_ratio,avg_frame_rate,duration,start_time", "-of", "json", str(path)],
        check=True, capture_output=True, encoding="utf-8", creationflags=NO_WINDOW,
    )
    streams = json.loads(probe.stdout)["streams"]
    check(len(streams) == 2 and {s["codec_name"] for s in streams} == {"mpeg1video", "mp2"},
          f"Unexpected OTA original program stream {path}")
    visual = next(s for s in streams if s["codec_type"] == "video")
    check((visual["width"], visual["height"]) == (800, 600), f"Original PV canvas changed {path}")
    playback = subprocess.run(
        ["ffmpeg", "-hide_banner", "-v", "error", "-xerror", "-nostdin", "-threads", "2", "-i", str(path),
         "-map", "0:v:0", "-map", "0:a:0", "-progress", "pipe:1", "-nostats", "-f", "null", "NUL"],
        check=True, capture_output=True, encoding="utf-8", creationflags=NO_WINDOW,
    )
    progress = dict(line.split("=", 1) for line in playback.stdout.splitlines() if "=" in line)
    check(progress["progress"] == "end" and not playback.stderr and int(progress["frame"]) > 0,
          f"OTA PV stream did not decode to EOF {path}")
    return {"streams": streams, "decode_exit_code": playback.returncode, "decoded_video_frames": int(progress["frame"]),
            "output_time_us": int(progress["out_time_us"]), "duplicate_frames": int(progress["dup_frames"]),
            "dropped_frames": int(progress["drop_frames"])}


def compare_movies(rows):
    final = MEDIA / "最终字幕映射.json"
    approved = MEDIA / "最终字幕片源.json"
    mappings = read_json(final)
    selection = read_json(approved)
    approved_files = selection["files"]
    check(len(approved_files) == 12 and mappings["approved_source_manifest_sha256"] == file_sha(approved),
          "User final subtitle video approval list changed")
    for row in rows:
        raw = row["file"]["sha256"]
        check(not any(entry["asset_key"] == row["asset_key"] or entry["original_raw_sha256"] == raw
                      for entry in mappings["movies"]), "Original PV now has an approved film")
    historic = {r["asset_key"]: r for r in source_catalog.read_rows(LIBRARY / "影音版本/影音变体.jsonl")
                if r["asset_key"] in {row["asset_key"] for row in rows}}
    check(set(historic) == {row["asset_key"] for row in rows}, "Missing PV processing provenance")
    return {"approved_final_movie_count": len(approved_files), "pinned_approval": pinned(approved),
            "pinned_mapping": pinned(final), "historic_candidates": [
                {"source_key": row["asset_key"], "raw_sha256": row["original_raw_sha256"],
                 "sha256": row["sha256"], "processing": row["purpose_input"]["delivery_crop"],
                 "approved_final_movie": False} for row in historic.values()]}


def report():
    base = HERE / "r04/catalog.sqlite3"
    check(file_sha(base) == BASE_SHA, "Frozen r04 catalogue changed")
    rows = use_rows(base)
    sys.path.insert(0, str(OT_ASSETS))
    from ot_asset_catalog import Catalog
    visual = SHARED / "OTA/work/visual"
    sys.path.insert(0, str(visual))
    from archive import Archives, ORIGINAL
    from recipes import visual_elg, logo_lag

    ot_dir = SEMANTICS / "sol-3139-ot-music-se-semantics"
    call_manifest = ot_dir / "script-inventory-r01.json"
    image_rows = [rows[n] for n in (2646, 2668, 83804)]
    ota_logo_evidence = SEMANTICS / "ota-3236-original-startup/logo-evidence.json"
    logo_reference = read_json(ota_logo_evidence)["asset"]
    results = {}
    with Catalog() as ot, Archives() as ota:
        shot = ot.read("OT:SCRIPT.LPK/s04_13b.sob")
        candidates = ["OT:SE.LPK/se23.ogg", "OT:loose/se/se23.ogg"]
        check(not any(name in ot.members for name in candidates) and b"SE\\SE23.OGG\0" in shot
              and sha(shot) == "91749ccc2325febdae9bef1af8b4e2be43eb4f69830a4c31354e513a38217061",
              "OT original sound name or source changed")
        check("OT:SE.LPK/se023.ogg" in ot.members, "Expected close spelling no longer present")
        results[53462] = {"proposed_state": "missing_original_exact_request",
                          "original_member_candidates": candidates,
                          "near_spelling_has_no_proved_rewrite": "OT:SE.LPK/se023.ogg",
                          "script_sha256": sha(shot), "direct_request": "SE\\SE23.OGG",
                          "original_effect_slot": 8, "archive": pinned(ot.source / "SE.LPK"),
                          "proof": pinned(call_manifest), "once_se_behavior": pinned(ot_dir / "SOURCE.md")}
        variants = [ot.read(image_rows[0]["asset_key"]),
                    ota.read(ota.exact("SYS.LPK", "logo.lag"))]
        durations = [4980, 3780]
        animations = [elg_animation(raw, visual_elg) for raw in variants]
        check([a["duration_ms"] for a in animations] == durations
              and all(a["frame_count"] == 61 and a["image_count"] == 49 for a in animations),
              "Original LAG geometry or clock changed")
        corroboration = logo_lag(variants[1])
        check(corroboration["duration_ms"] == animations[1]["duration_ms"] == logo_reference["sum_ms"]
              and corroboration["frame_count"] == logo_reference["drawable_steps"],
              "Read-only animation parsers or original scheduler evidence disagree")
        for row, variant in zip(image_rows, (0, 0, 1), strict=True):
            results[row["use_id"]] = {
                "proposed_state": "verified_original_animation_payload_requires_consumer",
                **selected_payload(row, variants[variant]), "animation_record": variant,
                "offline_scope": "all_embedded_ELG_and_original_time_rows",
                "source_specific_timing": True,
            }
        video_rows = [rows[n] for n in (83703, 83704)]
        choices = compare_movies(video_rows)
        for row, member in zip(video_rows, ("pv1.mpg", "pv2.mpg"), strict=True):
            raw = ota.read(ota.exact("DATA.LPK", member))
            results[row["use_id"]] = {
                "proposed_state": "verified_original_video_payload_final_selection_pending",
                **selected_payload(row, raw),
            }
        installation = ota_installation(ota, ORIGINAL)
    with ThreadPoolExecutor(max_workers=2) as pool:
        steps = pool.map(verify_mpeg, [ORIGINAL_MEDIA / v["file"]["path"] for v in video_rows])
        for row, evidence in zip(video_rows, steps, strict=True):
            results[row["use_id"]]["offline_mpeg_decode"] = evidence

    controls = {
        83751: ("original_optional_archive_absent", "Native checks the optional overlay and number variants before SCRIPT.LPK"),
        83755: ("original_optional_component_absent", "Failed primitive-object initialization clears the component pointer; movie component setup still follows"),
        83757: ("original_optional_initializer_absent_with_proved_fallback", "If SOB_INIT.DAT open fails, original loads USER_VAR.SOB and later FUNC_LIB.SOB; both are present. TGS_INIT.DAT is a separate call"),
        83777: ("original_image_lookup_absent_nonfatal", "Original loader returns 2 if file open fails; caller proceeds to independent MS_FRAME.GMP layout"),
        83794: ("original_installation_marker_path_construction", "SOB@764 is lstrcatA; prefix and marker are checked at SOB@828"),
        83795: ("original_installation_optical_marker_probe", "SOB@1164 invokes original type-5 optical-volume lookup and uses the returned validation outcome"),
    }
    for use, (state, rule) in controls.items():
        results[use] = {"proposed_state": state, "original_effect_or_guard": rule, "new_media_payload": False}
    check(set(results) == set(rows), "An input use site was not examined")
    return {
        "schema": "five-source-r04-unbound-original-evidence/1", "base_catalog_sha256": BASE_SHA,
        "site_count": len(rows), "original_uses": [{**rows[k], **results[k]} for k in USE_IDS],
        "animations": animations, "ota_logo_scheduler_proof": pinned(ota_logo_evidence),
        "ota_installation": installation, "ota_gameinit_source": pinned(SCRIPT /
            "逐场演出/OTA/ota-source-r05/各场/gameinit.json"), "approved_and_historic_movie_choices": choices,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    output = parser.add_mutually_exclusive_group(required=True)
    output.add_argument("--write", type=Path)
    output.add_argument("--verify", type=Path)
    args = parser.parse_args()
    result = report()
    data = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if args.write:
        path = args.write.resolve()
        check(path.is_relative_to(HERE) and not path.exists(), f"Invalid evidence write target {path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    else:
        check(args.verify.read_bytes() == data, "Original source evidence drift")
    print(json.dumps({"sites": result["site_count"], "evidence_sha256": sha(data)}))


if __name__ == "__main__":
    main()
