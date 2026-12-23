#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify the selected OT demand assets, catalog trace and real loader path."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

H = Path(__file__).resolve().parent
D = Path(r"D:\E盘存\codex借用") if False else Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261101-node6-ot-demand-assets")
FROZEN_MAPS = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node6-ot-bulk\maps\ot-bulk-20261101-01")
EXISTING = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node5-ot-scene2-continuity\candidate\game")
RUNTIME = EXISTING.parent / "runtime"
PRIVATE_RUNNER = Path(r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02\dispatch-20261031-node5-ot-scene2-presentation\native-work\private_runner.py")
FIX = D / "fixture" / "asset-load-01"
VERIFY = D / "verify-run" / "asset-verify-01"


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def png_dims(path: Path) -> Optional[Tuple[int, int]]:
    try:
        data = path.read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        return struct.unpack(">II", data[16:24])
    except OSError:
        return None


def check(checks: List[Dict[str, Any]], name: str, passed: bool, detail: Any = None) -> None:
    checks.append({"name": name, "passed": bool(passed), "detail": detail})


def frozen_status(selection: Dict[str, Any], refs: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    for item in selection["items"]:
        if item["kind"] == "voice":
            for row in refs.get("voice_refs", []):
                if str(row.get("token")).upper() == str(item.get("key")).upper():
                    return row
        else:
            for row in refs.get("static_refs", []):
                if row.get("path") == item.get("request"):
                    return row
    return None


def build_fixture(catalog: Dict[str, Any]) -> List[Dict[str, Any]]:
    if FIX.exists():
        shutil.rmtree(FIX)
    (FIX / "game").mkdir(parents=True)
    if not (FIX / "runtime" / "tvpwin32.exe").is_file():
        shutil.copytree(RUNTIME, FIX / "runtime")
    for name in ("ot_demand_asset_catalog.tjs", "ot_demand_asset_resolver.tjs"):
        shutil.copy2(H / name, FIX / "game" / name)
    ready = [e for e in catalog["entries"].values() if e.get("resolver_usable") == 1]
    for entry in ready:
        rel = entry["path"]
        dst = FIX / "game" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        src = (D / rel) if entry["status"] == "ready_prepared" else (EXISTING / rel)
        if not src.is_file():
            raise FileNotFoundError(str(src))
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)
    nonce = "assetverify01"
    rows = ",".join('%%[kind:"%s",key:"%s"]' % (e["kind"], e["key"]) for e in ready)
    startup = '''Debug.startLogToFile();
try {
  Scripts.execStorage("ot_demand_asset_catalog.tjs");
  Scripts.execStorage("ot_demand_asset_resolver.tjs");
  var checks = [%(rows)s];
  var ready = 0;
  var gaps = 0;
  for (var i = 0; i < checks.count; i++) {
    var e = OTK10DemandAssetLookup(checks[i].kind, checks[i].key);
    if (e.resolver_usable == 1) {
      if (!Storages.isExistentStorage(e.path)) throw new Exception("storage missing " + e.path);
      if (e.kind == "image" || e.kind == "chr") {
        var bmp = new Bitmap();
        bmp.load(e.path);
        if (bmp.width <= 0 || bmp.height <= 0) throw new Exception("bitmap empty " + e.path);
        Debug.message("[DEMAND] IMAGE_OK " + e.kind + ":" + e.key + " w=" + bmp.width + " h=" + bmp.height);
        bmp = void;
      } else {
        Debug.message("[DEMAND] STORAGE_OK " + e.kind + ":" + e.key + " bytes=" + e.output_bytes);
      }
      ready = ready + 1;
    } else {
      gaps = gaps + 1;
    }
  }
  var u = OTK10DemandAssetLookup("image", "3735928559");
  if (u.status != "unknown" || u.resolver_usable != 0) throw new Exception("unknown probe failed");
  Debug.message("[OTK10] DEMAND_ASSET_OK nonce=%(nonce)s ready=" + ready + " gaps=" + gaps + " unknown=" + u.status);
} catch (e) {
  Debug.message("[OTK10] DEMAND_ASSET_FAIL nonce=%(nonce)s " + e.message);
}
System.exit();
'''
    startup = startup.replace("%(rows)s", rows).replace("%(nonce)s", nonce)
    (FIX / "game" / "startup.tjs").write_text(startup, encoding="utf-8", newline="\n")
    return ready


def run_engine(ready_count: int) -> Dict[str, Any]:
    report_path = VERIFY / "private_run.json"
    cmd = [sys.executable, "-B", "-X", "utf8", str(PRIVATE_RUNNER),
           "--candidate", str(FIX), "--timeout", "30", "--out", str(report_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    log_path = FIX / "runtime" / "savedata" / "krkr.console.log"
    if log_path.is_file():
        raw = log_path.read_bytes()
        text = raw.decode("utf-16", errors="replace") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") \
            else raw.decode("utf-8", errors="replace")
    else:
        text = ""
    ok_line = next((line for line in text.splitlines()
                    if "DEMAND_ASSET_OK" in line and "nonce=assetverify01" in line), None)
    fail_lines = [line for line in text.splitlines() if "DEMAND_ASSET_FAIL" in line]
    image_lines = [line for line in text.splitlines() if "[DEMAND] IMAGE_OK" in line]
    storage_lines = [line for line in text.splitlines() if "[DEMAND] STORAGE_OK" in line]
    evidence = {
        "schema": "ot-demand-engine-load/1",
        "returncode": proc.returncode,
        "stdout_tail": proc.stdout[-500:],
        "stderr_tail": proc.stderr[-500:],
        "report": str(report_path),
        "console_log": str(log_path),
        "console_sha256": sha_file(log_path) if log_path.is_file() else None,
        "ok_line": ok_line,
        "fail_lines": fail_lines[-5:],
        "image_ok": len(image_lines),
        "storage_ok": len(storage_lines),
        "expected_ready": ready_count,
        "passed": bool(ok_line and not fail_lines and proc.returncode == 0
                       and ("ready=%d" % ready_count) in ok_line),
        "audio_played": False,
        "desktop": "private/no-focus; no WaveSoundBuffer play; no system volume change",
    }
    write_json(VERIFY / "engine-load.json", evidence)
    return evidence


def main() -> int:
    VERIFY.mkdir(parents=True, exist_ok=True)
    selection = read_json(H / "asset_selection.json")
    manifest = read_json(H / "asset_manifest.json")
    catalog = read_json(D / "catalog" / "ot_demand_asset_catalog.json")
    refs = read_json(FROZEN_MAPS / "resource_refs.json")
    checks: List[Dict[str, Any]] = []
    items = manifest["items"]
    entries = catalog["entries"]
    check(checks, "selection_items_16", len(selection["items"]) == 16, len(selection["items"]))
    check(checks, "manifest_items_16", len(items) == 16, len(items))
    check(checks, "catalog_entries_16", len(entries) == 16, len(entries))
    check(checks, "counts_sum",
          sum(manifest["counts"][k] for k in ("ready_existing", "ready_prepared", "ambiguous",
                                              "missing", "dynamic", "fragment", "non_archive", "other")) == 16,
          manifest["counts"])
    check(checks, "ready_existing_4", manifest["counts"]["ready_existing"] == 4, manifest["counts"])
    check(checks, "ready_prepared_7", manifest["counts"]["ready_prepared"] == 7, manifest["counts"])
    check(checks, "gap_states_5",
          manifest["counts"]["ambiguous"] == 1 and manifest["counts"]["missing"] == 1
          and manifest["counts"]["dynamic"] == 1 and manifest["counts"]["fragment"] == 1
          and manifest["counts"]["non_archive"] == 1, manifest["counts"])

    # Trace each selection item to frozen source, archive entry and output.
    bad_trace = []
    expected_status = {
        "ambiguous-pic-asu01a": "ambiguous_identity",
        "missing-se23": "archive_missing",
        "dynamic-bgm-template": "dynamic_pattern",
        "fragment-02d": "format_fragment",
        "nonarchive-textlog": "non_archive",
    }
    for item in selection["items"]:
        entry = next((e for e in items if e["selection_id"] == item["id"]), None)
        if entry is None:
            bad_trace.append({"id": item["id"], "reason": "missing_manifest_item"})
            continue
        if str(item.get("request_hash") or item.get("key")) != str(entry["key"]):
            bad_trace.append({"id": item["id"], "reason": "key_mismatch"})
        if item.get("source") != entry.get("source"):
            bad_trace.append({"id": item["id"], "reason": "source_mismatch"})
        if item["id"] in expected_status:
            if entry["status"] != expected_status[item["id"]]:
                bad_trace.append({"id": item["id"], "reason": "gap_status"})
            if entry.get("path") or entry.get("resolver_usable"):
                bad_trace.append({"id": item["id"], "reason": "gap_has_path"})
        else:
            if entry["status"] not in ("ready_existing", "ready_prepared"):
                bad_trace.append({"id": item["id"], "reason": "not_ready"})
            if not entry.get("path") or entry.get("resolver_usable") != 1:
                bad_trace.append({"id": item["id"], "reason": "ready_without_path"})
            path = (EXISTING / entry["path"]) if entry["status"] == "ready_existing" else (D / entry["path"])
            if not path.is_file():
                bad_trace.append({"id": item["id"], "reason": "output_missing"})
            elif sha_file(path) != entry.get("output_sha256"):
                bad_trace.append({"id": item["id"], "reason": "output_sha"})
            if entry["kind"] in ("image", "chr") and path.is_file():
                dims = png_dims(path)
                if dims != (entry.get("width"), entry.get("height")):
                    bad_trace.append({"id": item["id"], "reason": "dims"})
            if entry["kind"] in ("se", "voice", "bgm") and path.is_file():
                if path.read_bytes()[:4] != b"OggS":
                    bad_trace.append({"id": item["id"], "reason": "ogg_magic"})
        frozen = frozen_status({"items": [item]}, refs)
        if frozen is not None:
            for field in ("archive", "entry", "entry_offset", "entry_stored_bytes"):
                if frozen.get(field) is not None and entry.get(field) != frozen.get(field):
                    bad_trace.append({"id": item["id"], "reason": "frozen_" + field})
    check(checks, "selection_to_frozen_to_output_trace", not bad_trace, bad_trace[:10])

    # TJS data/catalog shape.
    catalog_tjs = (H / "ot_demand_asset_catalog.tjs").read_text(encoding="utf-8")
    resolver_tjs = (H / "ot_demand_asset_resolver.tjs").read_text(encoding="utf-8")
    check(checks, "catalog_tjs_16_entries", catalog_tjs.count("OTK10DemandAssetCatalog[") == 16,
          catalog_tjs.count("OTK10DemandAssetCatalog["))
    check(checks, "catalog_tjs_meta", "OTK10DemandAssetMeta" in catalog_tjs, None)
    check(checks, "resolver_lookup_and_require",
          "function OTK10DemandAssetLookup" in resolver_tjs
          and "function OTK10DemandAssetRequire" in resolver_tjs, None)
    check(checks, "catalog_no_alias_for_gaps",
          all((not e.get("path") and e.get("resolver_usable") == 0)
              for e in entries.values() if e["status"] in
              ("ambiguous_identity", "archive_missing", "dynamic_pattern", "format_fragment", "non_archive")),
          None)

    # No full-library copy.
    asset_files = [p for p in (D / "assets").rglob("*") if p.is_file()]
    prepared = [p for p in asset_files]
    check(checks, "prepared_files_7", len(prepared) == 7, len(prepared))
    check(checks, "prepared_bytes_small",
          sum(p.stat().st_size for p in prepared) <= 16 * 1024 * 1024,
          sum(p.stat().st_size for p in prepared))
    check(checks, "no_full_voice_or_pic_export",
          not any(p.name.lower().endswith(".lpk") for p in asset_files), None)

    # Repeat run proof: normal prepare must reuse all 7 prepared outputs and write 0 new bytes.
    repeat_out = VERIFY / "repeat_prepare.json"
    cmd = [sys.executable, "-B", "-X", "utf8", str(H / "prepare_ot_assets.py"),
           "--summary-out", str(repeat_out)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    repeat = read_json(repeat_out) if repeat_out.is_file() else {}
    check(checks, "repeat_run_reuses_7",
          proc.returncode == 0 and repeat.get("bytes", {}).get("prepared_new") == 0
          and repeat.get("counts", {}).get("reused_prepared") == 7,
          {"returncode": proc.returncode, "summary": repeat})

    # Real private engine load: catalog + resolver + all ready paths.
    ready = [e for e in entries.values() if e.get("resolver_usable") == 1]
    build_fixture({"entries": entries})
    engine = run_engine(len(ready))
    check(checks, "engine_resolver_load", engine["passed"], engine)

    passed = all(c["passed"] for c in checks)
    verification = {
        "schema": "ot-demand-asset-verification/1",
        "selection_id": selection["selection_id"],
        "run_id": selection["run_id"],
        "generated_at_unix": int(time.time()),
        "passed": passed,
        "summary": {"checks": len(checks), "passed": sum(1 for c in checks if c["passed"]),
                    "failed": sum(1 for c in checks if not c["passed"])},
        "checks": checks,
        "counts": manifest["counts"],
        "bytes": manifest["bytes"],
        "engine": engine,
        "reuse": {"existing_exports": manifest["counts"]["ready_existing"],
                  "prepared_reused": repeat.get("counts", {}).get("reused_prepared"),
                  "new_bytes": repeat.get("bytes", {}).get("prepared_new")},
        "limitations": [
            "selected 16-reference representative set, not all 21,552 references",
            "no full scene, route, human AV or audible playback",
            "images decoded by Bitmap.load; audio files checked by engine storage existence + OggS magic, not played",
            "private/no-focus engine run; no system/user volume change",
            "ambiguous/missing/dynamic/fragment/non-archive remain gaps, no alias",
        ],
    }
    write_json(H / "verification.json", verification)
    write_json(VERIFY / "verification.json", verification)
    write_json(D / "evidence" / "asset-verify-01.json", verification)
    summary_path = H / "evidence" / "asset-run-01_summary.json"
    write_json(summary_path, {
        "schema": "ot-demand-asset-run-summary/1",
        "selection_id": selection["selection_id"],
        "run_id": selection["run_id"],
        "counts": manifest["counts"],
        "bytes": manifest["bytes"],
        "verification": verification["summary"],
        "engine_passed": engine["passed"],
        "catalog": str(D / "catalog" / "ot_demand_asset_catalog.json"),
        "verification_path": str(H / "verification.json"),
        "sha256_source": "delivery_manifest.json (per-file SHA-256)",
        "policy": "selected representative assets; parsed/mapped != all assets prepared or played",
    })
    delivery = {
        "schema": "ot-demand-asset-delivery/1",
        "selection_id": selection["selection_id"],
        "run_id": selection["run_id"],
        "counts": {},
        "files": [],
        "fixture_excluded": {},
    }
    h_names = ["ot_demand_asset_resolver.tjs", "ot_demand_asset_catalog.tjs",
               "prepare_ot_assets.py", "verify_ot_asset_resolver.py",
               "run_assets.cmd", "asset_selection.json", "asset_manifest.json",
               "README.md", "verification.json", "delivery_manifest.json",
               "integration.patch"]
    for name in h_names:
        path = H / name
        if name == "delivery_manifest.json":
            delivery["files"].append({"path": str(path), "kind": "h", "self": True,
                                      "sha256": None, "bytes": 0})
            continue
        if not path.is_file():
            delivery["files"].append({"path": str(path), "kind": "h", "missing": True})
            continue
        delivery["files"].append({"path": str(path), "kind": "h",
                                  "sha256": sha_file(path), "bytes": path.stat().st_size})
    delivery["files"].append({"path": str(summary_path), "kind": "h-evidence",
                              "sha256": sha_file(summary_path), "bytes": summary_path.stat().st_size})
    for key in ("assets", "catalog", "verify-run", "evidence"):
        root = D / key
        if not root.is_dir():
            continue
        for path in sorted(root.rglob("*")):
            if path.is_file():
                delivery["files"].append({
                    "path": str(path), "kind": key,
                    "relative": str(path.relative_to(D)).replace("\\", "/"),
                    "sha256": sha_file(path), "bytes": path.stat().st_size,
                })
    fixture = D / "fixture"
    fixture_files = [p for p in fixture.rglob("*") if p.is_file()] if fixture.is_dir() else []
    fixture_bytes = sum(p.stat().st_size for p in fixture_files)
    delivery["fixture_excluded"] = {
        "path": str(fixture), "files": len(fixture_files), "bytes": fixture_bytes,
        "included_in_delivery": False,
        "reason": "private engine load fixture; runtime copy and hardlinked selected assets, not a product",
    }
    counts: Dict[str, int] = {}
    for row in delivery["files"]:
        counts[row["kind"]] = counts.get(row["kind"], 0) + 1
    delivery["counts"] = {"files": len(delivery["files"]), **counts,
                          "total_bytes": sum(int(r.get("bytes") or 0) for r in delivery["files"])}
    write_json(H / "delivery_manifest.json", delivery)
    actual_self = (H / "delivery_manifest.json").stat().st_size
    for row in delivery["files"]:
        if row.get("self"):
            row["bytes"] = actual_self
    write_json(H / "delivery_manifest.json", delivery)
    print(json.dumps({"passed": passed, "summary": verification["summary"],
                      "engine": engine["passed"], "delivery": delivery["counts"]},
                     ensure_ascii=False))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
