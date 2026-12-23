#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Focused G/D59 verification for the frozen OT 412-map integration.

This does not re-decode the 57,865 source text entries; the frozen 50/50
offline verification remains the text authority.  Here we verify the copied
production data, the G loader's persistent root and the explicit site-token
contract that prevents the 116 text-only lines from becoming voice tokens.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

WS = Path(r"E:\ZCode Workspace\Galgame")
TOOL = WS / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具"
G = TOOL.parent / "原作忠实层" / "OT"
D59 = Path(r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59")
DEFAULT_MAP_ROOT = D59 / "data" / "ot_maps"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--map-root", default=str(DEFAULT_MAP_ROOT))
    ap.add_argument("--report", default="")
    args = ap.parse_args()
    map_root = Path(args.map_root).resolve()
    checks = []
    p = subprocess.run([sys.executable, "-B", "-X", "utf8",
                        str(TOOL / "build_ot_text_voice_maps.py"),
                        "--check", "--dest", str(map_root)],
                       capture_output=True, text=True, encoding="utf-8")
    if p.returncode != 0:
        raise SystemExit("E_MAP_DATA:" + (p.stderr or p.stdout))
    data = json.loads(p.stdout.strip().splitlines()[-1])
    checks.append({"id": "map_data", "ok": True, "detail":
                   "412 sidecars / %d bytes / catalog %s" %
                   (data["sidecar_bytes"], data["catalog_sha256"][:12])})
    loader = (G / "ot_text_voice_map_loader.tjs").read_text(encoding="utf-8")
    checks.append({"id": "persistent_root", "ok": str(map_root).replace("\\", "/") in loader,
                   "detail": "OTK10SourceMapRoot points at D59/data/ot_maps"})
    checks.append({"id": "explicit_site_token", "ok":
                   'var site = OTK10SourceSceneTextSites["" + ptr];' in loader and
                   'token = "" + site.voice_token;' in loader,
                   "detail": "mapped handler reads the sidecar voice_token"})
    checks.append({"id": "no_body_token_primary", "ok":
                   loader.find("site.voice_token") < loader.find("OTK10SourceVoiceTokenOf(text)"),
                   "detail": "text-tag parser is fallback only"})
    checks.append({"id": "no_text_in_git_tree", "ok":
                   not (G / "ot_maps").exists() and
                   not (G / "ot_text_voice_catalog.tjs").exists(),
                   "detail": "source-text maps are not under G"})
    checks.append({"id": "counts", "ok":
                   data["scenes"] == 388 and data["text_entries"] == 57865 and
                   data["voice_entries"] == 21706 and data["voice_exported"] == 197 and
                   data["voice_archive"] == 21509 and data["voice_unresolved"] == 0 and
                   data["no_text_modules"] == 25,
                   "detail": "388/57865/21706/197/21509/0/25"})
    result = {
        "schema": "ot-text-voice-integration-verification/59",
        "status": "pass_static_data" if all(c["ok"] for c in checks) else "fail",
        "map_root": str(map_root),
        "map_data": data,
        "checks": checks,
        "not_rerun": "57,865-entry source decode / frozen 50/50 offline run",
        "runtime": False,
        "gui": False,
        "audio": False,
    }
    if args.report:
        rp = Path(args.report)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8", newline="\n")
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0 if result["status"].startswith("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
