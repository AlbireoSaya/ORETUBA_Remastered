#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify the C09 s01_02a full-segment continuation evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

try:
    from PIL import Image
except Exception:
    Image = None


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def count(text: str, needle: str) -> int:
    return text.count(needle)


def check(name: str, ok: bool, detail: str) -> dict:
    return {"name": name, "ok": 1 if ok else 0, "detail": detail}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--log", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    candidate = Path(args.candidate)
    game = candidate / "game"
    text = Path(args.log).read_text(encoding="utf-8", errors="replace")
    checks = []

    required = [game / "ot_scene_bridge.tjs",
                game / "ot_resource_presentation.tjs",
                game / "ot_character_native.tjs",
                game / "ot_scene_effects_native.tjs",
                game / "ot_bgm_catalog.tjs",
                game / "ot_voice_catalog.tjs",
                game / "ot_scene2_bundle.tjs"]
    checks.append(check("required_source_files",
                        all(p.is_file() and p.stat().st_size > 0 for p in required),
                        "missing=" + ",".join(str(p) for p in required if not p.is_file())))
    bgm = sorted((game / "assets" / "bgm").glob("*.ogg"))
    checks.append(check("bgm_files", len(bgm) >= 5,
                        "count=%d total_bytes=%d" %
                        (len(bgm), sum(p.stat().st_size for p in bgm))))
    assets = sorted((game / "assets").glob("asset_*.png"))
    checks.append(check("asset_files", len(assets) >= 280,
                        "count=%d" % len(assets)))
    voices = list((game / "assets" / "voice").glob("*.ogg"))
    checks.append(check("voice_files", len(voices) == 196, "count=%d" % len(voices)))

    char_info = {}
    for name in ("kaz01.png", "asu01.png"):
        path = game / "assets" / "chr" / name
        if Image is not None and path.is_file():
            im = Image.open(path).convert("RGBA")
            char_info[name] = [im.width, im.height,
                               sum(im.getchannel("A").histogram()[1:])]
    checks.append(check("character_base_images",
                        char_info.get("kaz01.png", [0, 0])[:2] == [398, 585]
                        and char_info.get("asu01.png", [0, 0])[:2] == [413, 558],
                        json.dumps(char_info, sort_keys=True)))

    checks.append(check("full_segment_line_count",
                        count(text, "H462_DISPLAY") >= 416,
                        "h462=%d" % count(text, "H462_DISPLAY")))
    checks.append(check("s2_final_line",
                        "index=364" in text and "text_lines=364" in text
                        and "ptr=1375784070" in text and "step=429925" in text,
                        "line364 wait present"))
    checks.append(check("s2_natural_scene_request",
                        "SCENE_REQUEST state=1 seq=2" in text
                        and "hash=1757736023" in text,
                        "next scene request present"))
    checks.append(check("s2_vm_return",
                        "DONE status=vm_return" in text
                        and "NEXT_SCENE_UNHANDLED hash=1757736023" in text,
                        "vm_return + next scene boundary"))
    checks.append(check("real_normal_input",
                        count(text, "INPUT_EVENT") >= 378,
                        "input=%d" % count(text, "INPUT_EVENT")))
    checks.append(check("character_show_hide",
                        count(text, "CHAR_SHOW") >= 74
                        and count(text, "CHAR_HIDE") >= 71
                        and "w=413 h=558" in text,
                        "show=%d hide=%d asu_layer=1" %
                        (count(text, "CHAR_SHOW"), count(text, "CHAR_HIDE"))))
    checks.append(check("bgm_real_switch",
                        count(text, "BGM_SWITCH_START") >= 2
                        and count(text, "BGM_SWITCH_DONE") >= 2
                        and "BGM_SWITCH_OPEN_FAILED" not in text
                        and "BGM_PLAY_FAILED" not in text,
                        "start=%d done=%d failures=%d" %
                        (count(text, "BGM_SWITCH_START"),
                         count(text, "BGM_SWITCH_DONE"),
                         count(text, "BGM_SWITCH_OPEN_FAILED") +
                         count(text, "BGM_PLAY_FAILED"))))
    checks.append(check("bgm_hashes",
                        "hash=3316731486" in text and "target=0" in text,
                        "h655 hash/volume present"))
    checks.append(check("ui_native_paths",
                        all(x in text for x in ("H68_RELEASE", "H245_UI_UPDATE",
                                                "H246_UI_UPDATE", "H397_UI_TEXT",
                                                "H434_UI_BIND", "H404_UI_POSITION",
                                                "H428_UI_VISIBLE", "H450_UI_FRAME",
                                                "H657_UI_CREATE", "H233_SOUND",
                                                "H389_UI_EFFECT", "H430_UI_START")),
                        "required native markers"))
    checks.append(check("muted_verification",
                        "audio_muted=1" in text and "target=0" in text
                        and "volume=0" in text,
                        "verification-only mute"))
    checks.append(check("no_soft_asset_fallback",
                        "ASSET_UNMAPPED_SOFT" not in text,
                        "soft=%d" % count(text, "ASSET_UNMAPPED_SOFT")))
    checks.append(check("no_vm_error", "VM_ERROR" not in text,
                        "vm_error=%d" % count(text, "VM_ERROR")))

    src = "\n".join((game / n).read_text(encoding="utf-8", errors="replace")
                    for n in ("ot_scene_bridge.tjs",
                              "ot_resource_presentation.tjs",
                              "ot_character_native.tjs",
                              "ot_scene_effects_native.tjs"))
    checks.append(check("no_clearall_pc_jump",
                        all(x not in src for x in ("clearAll", "lastPc + 1808", "26052")),
                        "forbidden source markers"))

    files = {}
    for path in (game / "ot_scene_bridge.tjs",
                 game / "ot_resource_presentation.tjs",
                 game / "ot_character_native.tjs",
                 game / "ot_scene_effects_native.tjs",
                 game / "ot_bgm_catalog.tjs",
                 game / "ot_scene2_bundle.tjs",
                 game / "ot_scene2_text_map.tjs",
                 game / "ot_voice_catalog.tjs",
                 game / "assets" / "chr" / "kaz01.png",
                 game / "assets" / "chr" / "asu01.png",
                 Path(args.log)):
        files[str(path)] = {"sha256": sha(path), "bytes": path.stat().st_size}
    report = {
        "schema": "ot-k10c-full-segment-verification/1",
        "status": "pass" if all(c["ok"] == 1 for c in checks) else "fail",
        "candidate": str(candidate),
        "checks": checks,
        "counts": {
            "h462": count(text, "H462_DISPLAY"),
            "input": count(text, "INPUT_EVENT"),
            "char_show": count(text, "CHAR_SHOW"),
            "char_hide": count(text, "CHAR_HIDE"),
            "bgm_start": count(text, "BGM_SWITCH_START"),
            "bgm_done": count(text, "BGM_SWITCH_DONE"),
            "vm_error": count(text, "VM_ERROR"),
        },
        "character": char_info,
        "assets": {"count": len(assets),
                   "bgm_count": len(bgm),
                   "bgm_bytes": sum(p.stat().st_size for p in bgm),
                   "voice_count": len(voices)},
        "files": files,
    }
    out = Path(args.out)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2,
                              sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "checks": len(checks),
                      "failed": [c["name"] for c in checks if c["ok"] != 1],
                      "out": str(out)}, ensure_ascii=False, sort_keys=True))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
