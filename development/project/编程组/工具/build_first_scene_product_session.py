#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build a small K09 first-scene product-session candidate.

The builder is deliberately an adapter: it copies only explicitly listed files,
reuses assemble_game.patch_startup(), can call the existing K02 exporter, and
generates a small TJS launch adapter around the already delivered
r_scene_product_session.tjs.  It never starts the game and never claims AV or a
completed scene.  A missing init/service/bundle is a blocked result.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path, PurePosixPath


DEFAULT_ASSEMBLE_REL = Path("工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/assemble_game.py")
ALLOWED_MODES = ("diagnostic", "real_source")
ALLOWED_ORIGINS = ("actual_source_state", "real_source_state", "observed_partial", "synthetic_fixture")
ALLOWED_ROLES = ("player", "scheduler", "host", "clock", "visual", "media", "choice", "resource")
ALLOWED_SKIP = ("noop", "complete_current", "cancel_current")
K09_REQUIRED_PRECOMPOSITION_MODULES = (
    "r_scene_lane_stop_product.tjs",
    "r_scene_se_audio_product.tjs",
    "r_scene_lane_config_product.tjs",
    "r_scene_system_manager_native.tjs",
    "r_scene_system_app_container_native.tjs",
    "r_scene_system_manager_globals_native.tjs",
    "r_scene_system_lifecycle_actions.tjs",
    "r_scene_system_timer_bootstrap.tjs",
)


class InputBlocked(Exception):
    def __init__(self, code: str, message: str, details=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details


class UsageProblem(Exception):
    pass


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def _write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def _load_json(path: Path, code: str) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError as exc:
        raise InputBlocked(code, "cannot read JSON: %s" % exc, {"path": str(path)})
    except json.JSONDecodeError as exc:
        raise InputBlocked(code, "invalid JSON: %s" % exc, {"path": str(path)})
    if not isinstance(value, dict):
        raise InputBlocked(code, "JSON root must be an object", {"path": str(path)})
    return value


def _within(root: Path, candidate: Path) -> bool:
    try:
        candidate.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _resolve_cli(workspace: Path, raw: str) -> Path:
    p = Path(raw).expanduser()
    if not p.is_absolute():
        p = workspace / p
    return p.resolve()


def _display_path(path: Path, workspace: Path) -> str:
    try:
        return path.resolve().relative_to(workspace.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def _safe_target(raw, code: str) -> Path:
    if not isinstance(raw, str) or raw.strip() == "":
        raise InputBlocked(code, "manifest target is empty")
    text = raw.replace("\\", "/")
    p = PurePosixPath(text)
    if text.startswith("/") or p.is_absolute():
        raise InputBlocked(code, "absolute manifest target is forbidden", {"target": raw})
    if p.parts and ":" in p.parts[0]:
        raise InputBlocked(code, "drive-qualified manifest target is forbidden", {"target": raw})
    for part in p.parts:
        if part in ("", ".", ".."):
            raise InputBlocked(code, "manifest target escapes or is not normalized", {"target": raw})
    return Path(*p.parts)


def _truthy(value) -> bool:
    return value is True or value == 1


def _resolve_entry_source(manifest_path: Path, raw: str) -> Path:
    p = Path(raw).expanduser()
    if not p.is_absolute():
        p = manifest_path.parent / p
    return p.resolve()


def _load_manifest(workspace: Path, raw: str, prefix: str, source_map: dict):
    if not raw:
        raise InputBlocked(prefix + "_MISSING", prefix.lower() + " manifest path is required")
    path = _resolve_cli(workspace, raw)
    if not path.is_file():
        raise InputBlocked(prefix + "_MISSING", "manifest not found", {"path": str(path)})
    value = _load_json(path, prefix + "_INVALID")
    source_map["manifests"].append({
        "label": prefix.lower(),
        "path": _display_path(path, workspace),
        "sha256": _sha256_file(path),
        "size": path.stat().st_size,
    })
    return value, path


def _copy_file(src: Path, dest_root: Path, target: Path, key: str, kind: str, code: str,
               source_map: dict, registry: dict, workspace: Path) -> Path:
    if not src.is_file():
        raise InputBlocked(code + "_SOURCE_MISSING", "listed source file does not exist", {"source": str(src)})
    dst = (dest_root / target).resolve()
    if not _within(dest_root, dst):
        raise InputBlocked(code + "_TARGET_ESCAPE", "destination escapes output root", {"target": target.as_posix()})
    if key in registry:
        raise InputBlocked("TARGET_CONFLICT", "duplicate output target", {"target": key})
    if dst.exists():
        raise InputBlocked("TARGET_CONFLICT", "output target already exists", {"target": key})
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    registry[key] = dst
    source_map["files"].append({
        "kind": kind,
        "source": _display_path(src, workspace),
        "source_sha256": _sha256_file(src),
        "size": src.stat().st_size,
        "target": key,
    })
    return dst


def _copy_manifest(manifest: dict, manifest_path: Path, code: str, dest_root: Path,
                   source_map: dict, registry: dict, workspace: Path, record_prefix: str = ""):
    entries = manifest.get("entries")
    if not isinstance(entries, list) or not entries:
        raise InputBlocked(code + "_ENTRIES_MISSING", "manifest.entries must be a non-empty array")
    targets = {}
    for i, item in enumerate(entries):
        if not isinstance(item, dict):
            raise InputBlocked(code + "_ENTRY_INVALID", "manifest entry is not an object", {"index": i})
        raw_source = item.get("source")
        if not isinstance(raw_source, str) or raw_source.strip() == "":
            raise InputBlocked(code + "_ENTRY_INVALID", "manifest entry.source is omitted", {"index": i})
        raw_target = item.get("target")
        if raw_target is None:
            raw_target = Path(raw_source).name
        target = _safe_target(raw_target, code + "_ENTRY_INVALID")
        src = _resolve_entry_source(manifest_path, raw_source)
        declared_source_sha = item.get("source_sha256")
        if declared_source_sha is not None:
            if not isinstance(declared_source_sha, str) or re.fullmatch(r"[0-9a-fA-F]{64}", declared_source_sha) is None:
                raise InputBlocked(code + "_SOURCE_SHA256_INVALID", "manifest entry.source_sha256 must be a SHA-256 hex string",
                                   {"index": i, "target": target.as_posix()})
            if not src.is_file():
                raise InputBlocked(code + "_SOURCE_MISSING", "listed source file does not exist", {"source": str(src)})
            actual_source_sha = _sha256_file(src)
            if actual_source_sha.casefold() != declared_source_sha.casefold():
                raise InputBlocked(code + "_SOURCE_SHA256_MISMATCH", "manifest source hash does not match the current source",
                                   {"index": i, "target": target.as_posix(),
                                    "expected_sha256": declared_source_sha.lower(),
                                    "actual_sha256": actual_source_sha})
        prefix = record_prefix.strip("/")
        key = (prefix + "/" + target.as_posix()) if prefix else target.as_posix()
        dst = _copy_file(src, dest_root, target, key, code.lower(), code + "_ENTRY", source_map, registry, workspace)
        targets[target.as_posix()] = dst
    return targets


def _copy_single_file(manifest_dir: Path, raw_source: str, target_raw: str, kind: str, code: str,
                      dest_root: Path, source_map: dict, registry: dict, workspace: Path,
                      record_prefix: str = "") -> Path:
    src = _resolve_entry_source(manifest_dir, raw_source)
    target = _safe_target(target_raw, code)
    prefix = record_prefix.strip("/")
    key = (prefix + "/" + target.as_posix()) if prefix else target.as_posix()
    return _copy_file(src, dest_root, target, key, kind, code, source_map, registry, workspace)


def _extract_bundle_source_sha(value: dict) -> str:
    for key in ("source_sha256", "source_sha"):
        v = value.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()
    src = value.get("source")
    if isinstance(src, dict):
        v = src.get("sha256")
        if isinstance(v, str) and v.strip():
            return v.strip()
    bundle = value.get("bundle")
    if isinstance(bundle, dict):
        return _extract_bundle_source_sha(bundle)
    return ""


def _bundle_manifest_candidates(directory: Path):
    for name in ("bundle.json", "bundle_manifest.json", "r_scene_bundle_manifest.json", "manifest.json"):
        p = directory / name
        if p.is_file():
            return p
    return None


def _record_bundle_manifest(path: Path, source_map: dict, workspace: Path) -> dict:
    if not path.is_file():
        raise InputBlocked("BUNDLE_MANIFEST_MISSING", "bundle manifest not found", {"path": str(path)})
    value = _load_json(path, "BUNDLE_MANIFEST_INVALID")
    source_map["manifests"].append({
        "label": "bundle",
        "path": _display_path(path, workspace),
        "sha256": _sha256_file(path),
        "size": path.stat().st_size,
    })
    return value


def _run_exporter(args, workspace: Path, out_dir: Path, stage: Path, source_map: dict, status: dict):
    exporter = _resolve_cli(workspace, args.exporter)
    if not exporter.is_file():
        raise InputBlocked("EXPORTER_MISSING", "K02 exporter not found", {"path": str(exporter)})
    source_tob = _resolve_cli(workspace, args.source_tob)
    if not source_tob.is_file():
        raise InputBlocked("SOURCE_TOB_MISSING", "source TOB not found", {"path": str(source_tob)})
    source_map["tools"].append({
        "role": "k02_exporter",
        "path": _display_path(exporter, workspace),
        "sha256": _sha256_file(exporter),
    })
    source_map["external_inputs"].append({
        "role": "source_tob",
        "path": _display_path(source_tob, workspace),
        "sha256": _sha256_file(source_tob),
        "size": source_tob.stat().st_size,
    })
    stage.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-X", "utf8", str(exporter),
           "--source", str(source_tob),
           "--out", str(stage),
           "--workspace", str(workspace),
           "--require-canonical",
           "--json"]
    if args.canonical_root:
        canonical = _resolve_cli(workspace, args.canonical_root)
        if not canonical.is_dir():
            raise InputBlocked("CANONICAL_ROOT_MISSING", "canonical root not found", {"path": str(canonical)})
        cmd.extend(["--canonical-root", str(canonical)])
    if args.inline_reference:
        ref = _resolve_cli(workspace, args.inline_reference)
        if not ref.is_file():
            raise InputBlocked("INLINE_REFERENCE_MISSING", "inline reference not found", {"path": str(ref)})
        cmd.extend(["--inline-reference", str(ref)])
    if args.exporter_runtime_script:
        cmd.extend(["--runtime-script", str(_resolve_cli(workspace, args.exporter_runtime_script))])
    if args.exporter_host_script:
        cmd.extend(["--host-script", str(_resolve_cli(workspace, args.exporter_host_script))])
    for item in args.exporter_ui_module or []:
        cmd.extend(["--ui-module", str(_resolve_cli(workspace, item))])
    env = os.environ.copy()
    temp_dir = out_dir / "_temp"
    temp_dir.mkdir(parents=True, exist_ok=True)
    env["TEMP"] = str(temp_dir)
    env["TMP"] = str(temp_dir)
    env["TMPDIR"] = str(temp_dir)
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        proc = subprocess.run(cmd, cwd=str(workspace), env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=args.exporter_timeout)
    except subprocess.TimeoutExpired:
        raise InputBlocked("EXPORTER_TIMEOUT", "K02 exporter timed out", {"timeout": args.exporter_timeout})
    except OSError as exc:
        raise InputBlocked("EXPORTER_EXEC_FAILED", "cannot execute K02 exporter: %s" % exc)
    log_path = out_dir / "_stage" / "exporter.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text((proc.stdout or "") + "\n---- STDERR ----\n" + (proc.stderr or ""),
                        encoding="utf-8", newline="\n")
    status["exporter_returncode"] = proc.returncode
    status["exporter_log"] = _display_path(log_path, workspace)
    if proc.returncode != 0:
        raise InputBlocked("EXPORTER_FAILED", "K02 exporter returned non-zero",
                           {"returncode": proc.returncode, "log": str(log_path)})
    tjs = sorted(stage.rglob("r_scene_bundle_data.tjs"), key=lambda p: (len(p.parts), str(p)))
    if not tjs:
        raise InputBlocked("BUNDLE_TJS_MISSING", "exporter did not produce r_scene_bundle_data.tjs", {"stage": str(stage)})
    return tjs[0]


def _prepare_bundle(args, workspace: Path, out_dir: Path, game_dir: Path, source_map: dict,
                    registry: dict, status: dict):
    if args.bundle_dir and args.source_tob:
        raise InputBlocked("BUNDLE_INPUT_AMBIGUOUS", "use either --bundle-dir or --source-tob, not both")
    if not args.bundle_dir and not args.source_tob:
        raise InputBlocked("BUNDLE_INPUT_REQUIRED", "--bundle-dir or --source-tob plus --exporter is required")
    bundle_manifest_path = None
    if args.bundle_dir:
        bundle_dir = _resolve_cli(workspace, args.bundle_dir)
        if not bundle_dir.is_dir():
            raise InputBlocked("BUNDLE_DIR_MISSING", "bundle directory not found", {"path": str(bundle_dir)})
        tjs = bundle_dir / "r_scene_bundle_data.tjs"
        if not tjs.is_file():
            raise InputBlocked("BUNDLE_TJS_MISSING", "r_scene_bundle_data.tjs not found in bundle directory", {"path": str(tjs)})
        if args.bundle_json:
            bundle_manifest_path = _resolve_cli(workspace, args.bundle_json)
        else:
            bundle_manifest_path = _bundle_manifest_candidates(bundle_dir)
    else:
        if not args.exporter:
            raise InputBlocked("EXPORTER_MISSING", "--exporter is required with --source-tob")
        stage = out_dir / "_stage" / "bundle"
        tjs = _run_exporter(args, workspace, out_dir, stage, source_map, status)
        if args.bundle_json:
            bundle_manifest_path = _resolve_cli(workspace, args.bundle_json)
        else:
            bundle_manifest_path = _bundle_manifest_candidates(stage)
    target = Path("r_scene_bundle_data.tjs")
    dst = _copy_file(tjs, game_dir, target, target.as_posix(), "bundle_data", "BUNDLE_TJS",
                     source_map, registry, workspace)
    bundle_source_sha = ""
    if bundle_manifest_path:
        bm = _record_bundle_manifest(bundle_manifest_path, source_map, workspace)
        bundle_source_sha = _extract_bundle_source_sha(bm)
    return {
        "target": target.as_posix(),
        "sha256": _sha256_file(dst),
        "tjs_source": _display_path(tjs, workspace),
        "source_sha256": bundle_source_sha,
        "manifest": _display_path(bundle_manifest_path, workspace) if bundle_manifest_path else "",
    }


def _int_field(manifest: dict, key: str, default: int, minimum: int, code: str) -> int:
    value = manifest.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise InputBlocked(code, "%s must be an integer >= %d" % (key, minimum), {"key": key, "value": value})
    return value


def _validate_state_services(args, init_manifest: dict, service_manifest: dict):
    origin = str(init_manifest.get("origin", "")).strip()
    if origin not in ALLOWED_ORIGINS:
        raise InputBlocked("INIT_ORIGIN_UNKNOWN", "init origin is not an explicit supported origin", {"origin": origin})
    if origin in ("fresh_newgame", "fullscene") or _truthy(init_manifest.get("fresh_newgame")) or _truthy(init_manifest.get("fullscene")):
        raise InputBlocked("FRESH_STATE_NOT_GUESSED", "fresh newgame/fullscene state is never guessed")
    label = str(init_manifest.get("label", "")).strip()
    if origin == "observed_partial":
        if not label:
            raise InputBlocked("INIT_LABEL_REQUIRED", "observed_partial requires an explicit label")
        if args.mode != "diagnostic":
            raise InputBlocked("DIAGNOSTIC_MODE_REQUIRED", "observed_partial is diagnostic-only")
    if args.mode == "real_source" and origin not in ("actual_source_state", "real_source_state"):
        raise InputBlocked("REAL_SOURCE_STATE_REQUIRED", "real_source requires actual_source_state or real_source_state", {"origin": origin})
    source_sha = str(init_manifest.get("source_sha256", "")).strip()
    if args.mode == "real_source" and not source_sha:
        raise InputBlocked("INIT_SOURCE_SHA_REQUIRED", "real_source init must carry source_sha256")
    init_target_raw = init_manifest.get("entry_target")
    init_target = _safe_target(init_target_raw, "INIT_ENTRY_TARGET_INVALID")
    service_target_raw = service_manifest.get("entry_target")
    service_target = _safe_target(service_target_raw, "SERVICE_ENTRY_TARGET_INVALID")
    roles = service_manifest.get("required_roles", [])
    if not isinstance(roles, list):
        raise InputBlocked("SERVICE_ROLES_INVALID", "service required_roles must be an array")
    normalized_roles = []
    for role in roles:
        if not isinstance(role, str) or role not in ALLOWED_ROLES:
            raise InputBlocked("UNKNOWN_SERVICE_ROLE", "unknown required service role", {"role": role})
        if role not in normalized_roles:
            normalized_roles.append(role)
    generation = _int_field(service_manifest, "generation", 1, 1, "SERVICE_GENERATION_INVALID")
    step_budget = _int_field(service_manifest, "step_budget", 64, 1, "SERVICE_STEP_BUDGET_INVALID")
    skip_policy = str(service_manifest.get("skip_policy", "complete_current"))
    if skip_policy not in ALLOWED_SKIP:
        raise InputBlocked("SERVICE_SKIP_POLICY_INVALID", "unknown skip policy", {"skip_policy": skip_policy})
    source_profile = str(service_manifest.get("source_profile", "k09-product-session")).strip()
    if not source_profile:
        raise InputBlocked("SERVICE_PROFILE_INVALID", "source_profile must not be empty")
    autostart = 1 if _truthy(service_manifest.get("autostart")) else 0
    task_id = str(service_manifest.get("task_id", "")).strip()
    session_mode = args.session_mode.strip() if args.session_mode else ""
    if not session_mode:
        if args.mode == "real_source":
            session_mode = "real_source"
        elif origin == "synthetic_fixture":
            session_mode = "diagnostic_synthetic"
        elif origin == "observed_partial":
            session_mode = "diagnostic_observed_partial"
        else:
            session_mode = "diagnostic"
    if session_mode not in ("diagnostic", "diagnostic_observed_partial", "diagnostic_synthetic", "real_source"):
        raise InputBlocked("SESSION_MODE_UNKNOWN", "unknown session mode", {"session_mode": session_mode})
    if session_mode == "real_source" and args.mode != "real_source":
        raise InputBlocked("MODE_MISMATCH", "real_source session mode requires --mode real_source")
    if args.mode == "real_source" and session_mode != "real_source":
        raise InputBlocked("MODE_MISMATCH", "--mode real_source requires session_mode real_source")
    if session_mode == "diagnostic_synthetic" and origin != "synthetic_fixture":
        raise InputBlocked("SYNTHETIC_ORIGIN_REQUIRED", "diagnostic_synthetic requires synthetic_fixture origin", {"origin": origin})
    if session_mode == "diagnostic_observed_partial" and origin != "observed_partial":
        raise InputBlocked("OBSERVED_ORIGIN_REQUIRED", "diagnostic_observed_partial requires observed_partial origin", {"origin": origin})
    synthetic_only = 1 if session_mode == "diagnostic_synthetic" else 0
    return {
        "mode": args.mode,
        "session_mode": session_mode,
        "origin": origin,
        "label": label,
        "source_sha256": source_sha,
        "init_entry_target": init_target.as_posix(),
        "service_entry_target": service_target.as_posix(),
        "required_roles": normalized_roles,
        "autostart": autostart,
        "generation": generation,
        "step_budget": step_budget,
        "skip_policy": skip_policy,
        "source_profile": source_profile,
        "synthetic_only": synthetic_only,
        "task_id": task_id,
    }


def _tjs_quote(value: str) -> str:
    text = str(value).replace("\\", "\\\\").replace("'", "\\'").replace("\r", "").replace("\n", "")
    return "'" + text + "'"


def _write_generated(path: Path, text: str, kind: str, source_map: dict, status: dict,
                     workspace: Path, registry: dict, key: str) -> None:
    if key in registry or path.exists():
        raise InputBlocked("TARGET_CONFLICT", "generated target conflicts", {"target": key})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    registry[key] = path
    rec = {
        "kind": kind,
        "target": key,
        "sha256": _sha256_file(path),
        "size": path.stat().st_size,
    }
    source_map["generated"].append(rec)
    status["generated"].append(rec)


def _generate_ui_boot(game_dir: Path, product_boot_target: str, source_map: dict, status: dict,
                      workspace: Path, registry: dict) -> None:
    template = r'''// generated by build_first_scene_product_session.py
// Existing product boot is loaded, then uiStoryWindowInit is wrapped at the
// assemble_game extension point. No modal scene or fake frontend is created.
var K09ProductBootTarget = @@BOOT_TARGET@@;
var K09ProductBootLoaded = 0;
var K09ProductBootError = '';
var K09ProductOriginalWindowInit = void;
global['K09FirstSceneBootLoaded'] = 0;
try {
    if(K09ProductBootTarget != '' && Storages.isExistentStorage(K09ProductBootTarget)) {
        Scripts.execStorage(K09ProductBootTarget);
        K09ProductBootLoaded = 1;
        Debug.message('[K09][BOOT] product boot loaded: ' + K09ProductBootTarget);
    } else {
        Debug.message('[K09][BOOT][WARN] product boot absent: ' + K09ProductBootTarget);
    }
    var cur = global['uiStoryWindowInit'];
    if(typeof cur == 'Object') K09ProductOriginalWindowInit = cur;
} catch(e) {
    K09ProductBootError = '' + e.message;
    Debug.message('[K09][BOOT][ERR] product boot: ' + K09ProductBootError);
}
function K09ProductWindowInit(win) {
    if(typeof K09ProductOriginalWindowInit == 'Object') {
        try { var orig = K09ProductOriginalWindowInit; orig(win); }
        catch(e1) { Debug.message('[K09][BOOT][ERR] product uiStoryWindowInit: ' + e1.message); }
    } else {
        Debug.message('[K09][BOOT][WARN] product uiStoryWindowInit absent; K09 window handoff only');
    }
    try {
        var existingWin = global['UIStoryWin'];
        if(typeof existingWin == 'void' || existingWin === null) global['UIStoryWin'] = win;
    } catch(eW) {
        Debug.message('[K09][BOOT][ERR] UIStoryWin: ' + eW.message);
    }
    try {
        if(global['K09FirstSceneBootLoaded'] != 1) {
            Scripts.execStorage('k09_boot.tjs');
            global['K09FirstSceneBootLoaded'] = 1;
        }
    } catch(e2) {
        Debug.message('[K09][BOOT][ERR] k09_boot.tjs: ' + e2.message);
    }
}
global['uiStoryWindowInit'] = K09ProductWindowInit;
Debug.message('[K09][BOOT] uiStoryWindowInit wrapped; product_boot_loaded=' + K09ProductBootLoaded);
'''
    text = template.replace("@@BOOT_TARGET@@", _tjs_quote(product_boot_target))
    _write_generated(game_dir / "ui_boot.tjs", text, "generated_ui_boot", source_map, status, workspace, registry, "ui_boot.tjs")


def _generate_k09_boot(game_dir: Path, session_info: dict, bundle_info: dict, load_order, product_boot_target: str,
                       source_map: dict, status: dict, workspace: Path, registry: dict,
                       replace_existing: bool = False) -> None:
    modules = ", ".join(_tjs_quote(str(x)) for x in load_order)
    candidate_root = game_dir.resolve().as_posix().rstrip("/") + "/"
    template = r'''// generated by build_first_scene_product_session.py
// Loads explicit source-side modules, bundle, init state and service providers,
// then creates/starts the already delivered r_scene_product_session.tjs owner.
// It never constructs a VM, renderer, decoder, popup, or fresh newgame state.
//
// Display/input wiring:
//   * the old demo frontend is stopped before the real host submits its first
//     line, so its UIDemoText/UIDemoSpeaker/UIDlg* clear cannot erase it;
//   * dialog text is the real host's UIDemoText/UIDemoSpeaker/UIDlg* state,
//     drawn by ui_dialog.tjs; K09ApplyStoryFrame is not used;
//   * the K09 timer advances the existing dialog typewriter when its own timer
//     is absent, and the snapshot waits until typing has actually been drawn;
//   * first click completes the typewriter; the next click submits real input.
var K09BuildVersion = 'k09-first-scene-launch/2';
var K09BuildMode = @@MODE@@;
var K09BuildGeneration = @@GENERATION@@;
var K09BuildSyntheticOnly = @@SYNTHETIC_ONLY@@;
var K09BuildBundleTarget = 'r_scene_bundle_data.tjs';
var K09BuildBundleId = @@BUNDLE_ID@@;
var K09BuildInitTarget = @@INIT_TARGET@@;
var K09BuildServiceTarget = @@SERVICE_TARGET@@;
var K09BuildAutostart = @@AUTOSTART@@;
var K09BuildSourceProfile = @@SOURCE_PROFILE@@;
var K09BuildStepBudget = @@STEP_BUDGET@@;
var K09BuildSkipPolicy = @@SKIP_POLICY@@;
var K09BuildDiagnosticLabel = @@DIAGNOSTIC_LABEL@@;
var K09BuildTaskId = @@TASK_ID@@;
var K09BuildExpectedSourceSha = @@EXPECTED_SOURCE_SHA@@;
var K09BuildCandidateRoot = @@CANDIDATE_ROOT@@;
var K09BuildModules = [@@MODULES@@];

// Resolve every module against the generated candidate explicitly. getPlacedPath
// searches auto-path entries and does not identify the project-folder copy.
var K09BuildModuleRoot = '';
try {
    K09BuildModuleRoot = Storages.getFullPath(K09BuildCandidateRoot);
    if (K09BuildModuleRoot.length > 0
        && K09BuildModuleRoot.substr(K09BuildModuleRoot.length - 1, 1) != '/')
        K09BuildModuleRoot = K09BuildModuleRoot + '/';
    Storages.addAutoPath(K09BuildModuleRoot);
    var k09CurrentPath = '';
    try { k09CurrentPath = '' + Storages.currentPath; } catch (eK09CurrentPath) { }
    Debug.message('[K09][MODULE_ROOT] candidate=' + K09BuildCandidateRoot
        + ' current=' + k09CurrentPath + ' explicit=' + K09BuildModuleRoot);
} catch (eK09Root) {
    Debug.message('[K09][MODULE_ROOT][ERR] ' + K09ExceptionText(eK09Root));
}

function K09CandidateStorage(name) {
    if (K09BuildModuleRoot == '') return '';
    try { return Storages.getFullPath(K09BuildModuleRoot + ('' + name)); }
    catch (eK09Path) { return ''; }
}

var K09ProductSession = void;
var K09ProductStatus = void;
var K09ProductTimer = void;
var K09ProductInputKindOverride = '';
var K09ModulesLoaded = 0;
var K09ModuleLoadError = '';
var K09BundleLoaded = 0;
var K09InitLoaded = 0;
var K09ServiceLoaded = 0;
var K09LastLogTerminal = '';
var K09LastLogCode = '';
var K09LastConsumptionLogKey = '';
var K09SnapshotArmed = 0;
var K09SnapshotPending = 0;
var K09SnapshotDone = 0;
var K09SnapshotWaitTicks = 0;
var K09SnapshotTypeTicks = 0;
var K09LastDrawnScreen = '';

function K09IsMissing(v){var t=typeof v;return (t=='void'||t=='undefined'||t=='Undefined'||v===null);}
function K09IsObject(v){return (!K09IsMissing(v)&&typeof v=='Object');}
function K09ReadGlobal(name){try{return global[name];}catch(e){return void;}}
function K09ExceptionText(e){if(K09IsMissing(e))return 'void';try{if(!K09IsMissing(e.message))return ''+e.message;}catch(e2){}return ''+e;}
function K09Now(){try{return 0+System.getTickCount();}catch(e){return 0;}}
function K09Screen(){try{return ''+uiScreenCurrent();}catch(e){return '';}}
function K09TransInFlight(){try{return (uiTransInFlight()==true)?1:0;}catch(e){return 0;}}
function K09BoolTrue(v){
    if(v==true)return 1;
    if(typeof v=='Integer'&&(0+v)!=0)return 1;
    if(typeof v=='Real'&&(0+v)!=0)return 1;
    return 0;
}
function K09Redraw(force){
    try{
        var w=K09ReadGlobal('UIStoryWin');
        if(K09IsMissing(w))return;
        var cur=K09Screen();
        var need=0;
        if(force==1)need=1;
        if(cur!=''&&cur!=K09LastDrawnScreen)need=1;
        if(need!=1){
            try{w.redraw();}catch(e0){}
            if(K09TransInFlight()==0)K09LastDrawnScreen=cur;
            return;
        }
        var old=1;
        try{old=K09ReadGlobal('UI_TRANS_ENABLE');}catch(e1){old=1;}
        try{global['UI_TRANS_ENABLE']=false;}catch(e2){}
        if(K09TransInFlight()==1){
            try{w.stageLayer.stopTransition();}catch(e3){}
        }
        try{w.redraw();}catch(e4){Debug.message('[K09][UI][ERR] redraw(force): '+K09ExceptionText(e4));}
        try{global['UI_TRANS_ENABLE']=old;}catch(e5){}
        K09LastDrawnScreen=cur;
    }catch(e){}
}
function K09DialogTextState(){
    var len=0;
    var typed=0;
    var typing=0;
    try{
        var fn=K09ReadGlobal('uiDialogCurrentText');
        if(!K09IsMissing(fn)){
            var t=fn();
            if(!K09IsMissing(t))len=(''+t).length;
        }
    }catch(e0){len=0;}
    try{
        var tv=K09ReadGlobal('UIDlgTyped');
        if(!K09IsMissing(tv))typed=0+tv;
    }catch(e1){typed=0;}
    try{
        var gv=K09ReadGlobal('UIDlgTyping');
        if(K09BoolTrue(gv)==1)typing=1;
    }catch(e2){typing=0;}
    return %[len:len,typed:typed,typing:typing];
}
function K09TypeTimerActive(){
    var w=K09ReadGlobal('UIStoryWin');
    if(K09IsMissing(w))return 0;
    var t=void;
    try{t=w.typeTimer;}catch(e0){return 0;}
    if(K09IsMissing(t))return 0;
    try{return K09BoolTrue(t.enabled);}catch(e1){return 0;}
}
function K09TickDialogTyping(){
    if(K09Screen()!='dialog')return 0;
    if(K09DialogTextState().typing!=1)return 0;
    if(K09TypeTimerActive()==1)return 0;
    var fn=K09ReadGlobal('uiDialogTickType');
    if(K09IsMissing(fn))return 0;
    try{fn();}catch(e){Debug.message('[K09][TYPE][ERR] '+K09ExceptionText(e));return 0;}
    K09Redraw(1);
    return 1;
}
function K09StopOldFrontendOnce(){
    var fn=K09ReadGlobal('K09ProductStopFrontend');
    if(K09IsMissing(fn))return 0;
    try{
        fn();
        Debug.message('[K09][BOOT] old frontend stopped before session start');
        return 1;
    }catch(e){
        Debug.message('[K09][BOOT][ERR] stop_frontend: '+K09ExceptionText(e));
        return 0;
    }
}
function K09SetBlocked(code,message){
    K09ProductStatus=%[ok:0,blocked:1,started:0,stopped:0,terminal:'blocked',code:''+code,source_offset:-1,harness_pass:0,scene_complete:0,av_human_verified:0,claims:%[fresh_newgame:0,fullscene:0,av_human_verified:0]];
    K09LastLogCode=''+code;
    Debug.message('[K09][BLOCK] '+(''+code)+' '+(''+message)+' offset=-1');
    K09Redraw(1);
    return K09ProductStatus;
}
function K09LoadModulesOnce(){
    if(K09ModulesLoaded==1)return K09ModuleLoadError;
    for(var i=0;i<K09BuildModules.count;i++){
        var name=''+K09BuildModules[i];
        var target=K09CandidateStorage(name);
        if(target==''){
            K09ModuleLoadError='MODULE_PATH_UNAVAILABLE:'+name;
            K09ModulesLoaded=1;
            Debug.message('[K09][BLOCK] '+K09ModuleLoadError);
            return K09ModuleLoadError;
        }
        try{
            if(!Storages.isExistentStorage(target)){
                K09ModuleLoadError='MODULE_TARGET_MISSING:'+name+':'+target;
                K09ModulesLoaded=1;
                Debug.message('[K09][BLOCK] '+K09ModuleLoadError);
                return K09ModuleLoadError;
            }
            if(name=='r_scene_bgm_number_resolver.tjs'
                ||name=='r_scene_lane_stop_product.tjs'
                ||name=='r_scene_se_audio_product.tjs'
                ||name=='r_scene_lane_config_product.tjs'
                ||name=='r_scene_business_family_adapter.tjs'
                ||name=='r_scene_business_family_product.tjs'
                ||name=='r_first_scene_product_composition.tjs'
                ||name=='r_scene_first_scene_remaining_adapter.tjs'
                ||name=='k09_audio_resource_install.tjs')
                Debug.message('[K09][MODULE_LOAD] name='+name+' path='+target);
            Scripts.execStorage(target);
        }
        catch(e){K09ModuleLoadError='MODULE_LOAD_FAILED:'+name+':'+K09ExceptionText(e);K09ModulesLoaded=1;Debug.message('[K09][BLOCK] '+K09ModuleLoadError+' path='+target);return K09ModuleLoadError;}
    }
    K09ModulesLoaded=1;
    return '';
}
function K09LoadBundleOnce(){
    if(K09BundleLoaded==1)return '';
    var target=K09CandidateStorage(K09BuildBundleTarget);
    try{if(target==''||!Storages.isExistentStorage(target))throw new global.Exception('BUNDLE_TARGET_MISSING:'+target);Scripts.execStorage(target);K09BundleLoaded=1;return '';}
    catch(e){var m='BUNDLE_LOAD_FAILED:'+K09ExceptionText(e);Debug.message('[K09][BLOCK] '+m+' target='+target);return m;}
}
function K09ExecProvider(target,label,loaded){
    if(loaded==1)return '';
    if(K09IsMissing(target)||(''+target)=='')return 'PROVIDER_TARGET_EMPTY:'+label;
    var fullTarget=K09CandidateStorage(''+target);
    try{if(fullTarget==''||!Storages.isExistentStorage(fullTarget))throw new global.Exception('PROVIDER_TARGET_MISSING:'+fullTarget);Scripts.execStorage(fullTarget);return '';}
    catch(e){var m='PROVIDER_EXEC_FAILED:'+label+':'+K09ExceptionText(e);Debug.message('[K09][BLOCK] '+m+' target='+fullTarget);return m;}
}
function K09FindBundle(){
    var data=K09ReadGlobal('RSceneBundleData');
    if(K09IsMissing(data)||K09IsMissing(data.count)||data.count<1)return void;
    if(K09BuildBundleId=='')return data[0];
    for(var i=0;i<data.count;i++){if(!K09IsMissing(data[i])&&(''+data[i].id)==(''+K09BuildBundleId))return data[i];}
    return void;
}
function K09MergeOptions(options,extra){
    if(!K09IsObject(extra))return options;
    if(!K09IsMissing(extra.task_id))options.task_id=extra.task_id;
    if(!K09IsMissing(extra.wait_rules))options.wait_rules=extra.wait_rules;
    if(!K09IsMissing(extra.host_attach_options))options.host_attach_options=extra.host_attach_options;
    if(!K09IsMissing(extra.step_budget))options.step_budget=extra.step_budget;
    if(!K09IsMissing(extra.skip_policy))options.skip_policy=extra.skip_policy;
    return options;
}
function K09SessionStatus(){
    if(K09IsMissing(K09ProductSession))return void;
    try{return RSceneProductSessionStatus(K09ProductSession);}catch(e){return void;}
}
function K09ReportStatus(st){
    if(K09IsMissing(st)||!K09IsObject(st))return;
    var terminal='';if(!K09IsMissing(st.terminal))terminal=''+st.terminal;
    var code='';if(!K09IsMissing(st.first_block)&&!K09IsMissing(st.first_block.code))code=''+st.first_block.code;else if(!K09IsMissing(st.code))code=''+st.code;
    var off=-1;if(!K09IsMissing(st.source_offset))off=0+st.source_offset;
    var terminalEnd=(terminal=='blocked'||terminal=='exception'||terminal=='natural_eof'||terminal=='choice'||terminal=='stopped');
    var capture=st.capture_receipt;
    if(terminalEnd&&!K09IsMissing(capture)&&K09IsObject(capture)){
        var finalizeCapture=K09ReadGlobal('K09CFinalizeNewgameConsumer');
        if(!K09IsMissing(finalizeCapture)){try{finalizeCapture(capture,terminal,off);}catch(eCaptureFinalize){Debug.message('[K09][INITIAL_STATE_CONSUMPTION][ERR] '+K09ExceptionText(eCaptureFinalize));}}
        var consumeKey=terminal+':'+off+':'+capture.source_read_count+':'+capture.source_unique_read_bytes+':'+capture.source_known_read_count+':'+capture.source_known_unique_read_bytes+':'+capture.unknown_initial_memory_read_count;
        if(K09LastConsumptionLogKey!=consumeKey){
            K09LastConsumptionLogKey=consumeKey;
            Debug.message('[K09][INITIAL_STATE_CONSUMPTION] source_payload_consumed='+((K09IsMissing(capture.source_payload_consumed))?0:capture.source_payload_consumed)+' consumer_initial_state_complete='+((K09IsMissing(capture.consumer_initial_state_complete))?0:capture.consumer_initial_state_complete)+' scope='+((K09IsMissing(capture.consumer_initial_state_scope))?'not_started':(''+capture.consumer_initial_state_scope))+' mapping_readback_verified='+((K09IsMissing(capture.mapping_readback_verified))?0:capture.mapping_readback_verified)+' mapping_readback_bytes='+((K09IsMissing(capture.mapping_readback_bytes))?-1:capture.mapping_readback_bytes)+' source_reads='+((K09IsMissing(capture.source_read_count))?0:capture.source_read_count)+' source_unique_bytes='+((K09IsMissing(capture.source_unique_read_bytes))?0:capture.source_unique_read_bytes)+' source_known_reads='+((K09IsMissing(capture.source_known_read_count))?0:capture.source_known_read_count)+' source_known_unique_bytes='+((K09IsMissing(capture.source_known_unique_read_bytes))?0:capture.source_known_unique_read_bytes)+' unknown_reads='+((K09IsMissing(capture.unknown_initial_memory_read_count))?0:capture.unknown_initial_memory_read_count)+' legal='+((K09IsMissing(capture.legal_initial_state))?0:capture.legal_initial_state)+' legal_reason='+((K09IsMissing(capture.legal_gate_reason))?'unspecified':(''+capture.legal_gate_reason))+' consumption_allowed='+((K09IsMissing(capture.consumption_allowed))?0:capture.consumption_allowed)+' consumption_reason='+((K09IsMissing(capture.consumption_gate_reason))?'unspecified':(''+capture.consumption_gate_reason))+' terminal='+terminal+' source_offset='+off);
        }
    }
    if(K09LastLogTerminal!=terminal||K09LastLogCode!=code){
        K09LastLogTerminal=terminal;K09LastLogCode=code;
        Debug.message('[K09][STATUS] terminal='+terminal+' code='+code+' offset='+off+' harness='+((K09IsMissing(st.harness_pass))?0:st.harness_pass)+' scene_complete='+((K09IsMissing(st.scene_complete))?0:st.scene_complete)+' av_human='+((K09IsMissing(st.av_human_verified))?0:st.av_human_verified));
    }
    if(st.blocked==1&&!K09IsMissing(st.first_block)){
        var off2=-1;if(!K09IsMissing(st.first_block.source_offset))off2=0+st.first_block.source_offset;
        Debug.message('[K09][BLOCK] code='+code+' offset='+off2+' message='+((K09IsMissing(st.first_block.message))?'':(''+st.first_block.message)));
    }
}
function K09EnsureTimer(){
    if(!K09IsMissing(K09ProductTimer))return;
    try{K09ProductTimer=new Timer(K09ProductTimerTick,'');K09ProductTimer.interval=50;K09ProductTimer.enabled=true;Debug.message('[K09][TICK] timer enabled 50ms');}
    catch(e){K09ProductTimer=void;Debug.message('[K09][TICK][ERR] '+K09ExceptionText(e));}
}
function K09StopTimer(){if(!K09IsMissing(K09ProductTimer)){try{K09ProductTimer.enabled=false;}catch(e){}}}
function K09SnapshotTextWait(st){
    if(K09IsMissing(st))return 0;
    try{
        if(st.waiting==1&&st.pending_wait_tag=='text')return 1;
    }catch(e){return 0;}
    return 0;
}
function K09SnapshotTake(st){
    if(K09TransInFlight()==1){
        K09SnapshotWaitTicks++;
        if(K09SnapshotWaitTicks<40){
            K09SnapshotPending=1;
            if(K09SnapshotWaitTicks==1)Debug.message('[K09][SNAP] wait ui transition');
            return;
        }
        try{
            var w0=K09ReadGlobal('UIStoryWin');
            if(!K09IsMissing(w0)){try{w0.stageLayer.stopTransition();}catch(eS){}}
        }catch(eW){}
    }
    var ds=K09DialogTextState();
    if(ds.typing==1||(ds.len>0&&ds.typed<ds.len)){
        K09SnapshotTypeTicks++;
        if(K09SnapshotTypeTicks<240){
            K09SnapshotPending=1;
            if(K09SnapshotTypeTicks==1)Debug.message('[K09][SNAP] wait typing text_len='+ds.len+' typed='+ds.typed+' typing='+ds.typing);
            return;
        }
        try{var cf=K09ReadGlobal('uiDialogCompleteTyping');if(!K09IsMissing(cf))cf();}catch(eC){}
    }
    K09SnapshotPending=0;
    K09SnapshotDone=1;
    K09Redraw(1);
    ds=K09DialogTextState();
    var screen='';
    try{screen=''+uiScreenCurrent();}catch(e0){screen='';}
    var off=-1;
    if(!K09IsMissing(st)&&!K09IsMissing(st.source_offset))off=0+st.source_offset;
    var ok=0;
    try{
        var win=K09ReadGlobal('UIStoryWin');
        if(!K09IsMissing(win)&&win.exportPng('k09_first_scene',1)==true)ok=1;
    }catch(e1){ok=0;}
    Debug.message('[K09][SNAP] screen='+screen+' source_offset='+off+' text_len='+ds.len+' typed='+ds.typed+' typing='+ds.typing+' trans='+K09TransInFlight()+' success='+ok);
}
function K09ProductTimerTick(){
    if(K09IsMissing(K09ProductSession))return;
    K09TickDialogTyping();
    if(K09SnapshotPending==1){
        K09SnapshotTake(K09ProductStatus);
        if(K09SnapshotPending==1)return;
        if(!K09IsMissing(K09ProductStatus)&&(K09ProductStatus.stopped==1||K09ProductStatus.blocked==1||K09ProductStatus.natural_eof==1||K09ProductStatus.choice_pending==1)){K09StopTimer();return;}
    }
    var st=void;
    try{st=RSceneProductSessionTick(K09ProductSession,K09Now());}
    catch(e){
        K09SetBlocked('TICK_EXCEPTION',K09ExceptionText(e));
        if(K09SnapshotArmed==1&&K09SnapshotDone==0&&K09SnapshotPending==0){K09SnapshotPending=1;K09SnapshotWaitTicks=0;K09SnapshotTypeTicks=0;return;}
        K09StopTimer();return;
    }
    K09ProductStatus=st;K09ReportStatus(st);K09Redraw();
    if(K09SnapshotArmed==1&&K09SnapshotDone==0&&K09SnapshotPending==0){
        if(K09SnapshotTextWait(st)==1){K09SnapshotPending=1;K09SnapshotWaitTicks=0;K09SnapshotTypeTicks=0;}
        else if(!K09IsMissing(st)&&st.blocked==1){K09SnapshotPending=1;K09SnapshotWaitTicks=0;K09SnapshotTypeTicks=0;}
    }
    if(!K09IsMissing(st)&&(st.stopped==1||st.blocked==1||st.natural_eof==1||st.choice_pending==1)){
        if(K09SnapshotPending==1)return;
        K09StopTimer();
    }
}
function K09ProductStart(){
    if(!K09IsMissing(K09ProductSession)){
        var cur=K09SessionStatus();
        if(!K09IsMissing(cur)&&cur.started==1)return cur;
    }
    var err='';
    err=K09LoadModulesOnce();if(err!='')return K09SetBlocked('MODULE_LOAD_FAILED',err);
    err=K09LoadBundleOnce();if(err!='')return K09SetBlocked('BUNDLE_LOAD_FAILED',err);
    err=K09ExecProvider(K09BuildInitTarget,'init',K09InitLoaded);if(err!='')return K09SetBlocked('INIT_PROVIDER_FAILED',err);
    K09InitLoaded=1;
    err=K09ExecProvider(K09BuildServiceTarget,'service',K09ServiceLoaded);if(err!='')return K09SetBlocked('SERVICE_PROVIDER_FAILED',err);
    K09ServiceLoaded=1;
    var initial=K09ReadGlobal('K09InitialState');
    if(K09IsMissing(initial))return K09SetBlocked('INITIAL_STATE_REQUIRED','explicit K09InitialState is required; no fresh newgame is guessed');
    var services=K09ReadGlobal('K09Services');
    if(K09IsMissing(services))return K09SetBlocked('SERVICE_PROVIDER_REQUIRED','explicit K09Services is required');
    K09StopOldFrontendOnce();
    var bundle=K09FindBundle();
    if(K09IsMissing(bundle))return K09SetBlocked('BUNDLE_NOT_FOUND','RSceneBundleData has no matching bundle');
    var cf=K09ReadGlobal('RSceneProductSessionCreate');
    var sf=K09ReadGlobal('RSceneProductSessionStart');
    if(K09IsMissing(cf)||K09IsMissing(sf))return K09SetBlocked('SESSION_API_MISSING','r_scene_product_session.tjs is not loaded');
    var options=%[mode:K09BuildMode,generation:K09BuildGeneration,source_profile:K09BuildSourceProfile,step_budget:K09BuildStepBudget,skip_policy:K09BuildSkipPolicy,diagnostic_label:K09BuildDiagnosticLabel];
    if(K09BuildTaskId!='')options.task_id=K09BuildTaskId;
    if(K09BuildSyntheticOnly==1)options.synthetic_only=1;
    options=K09MergeOptions(options,K09ReadGlobal('K09SessionOptions'));
    try{K09ProductSession=cf(bundle,initial,services,options);}
    catch(e){return K09SetBlocked('SESSION_CREATE_EXCEPTION',K09ExceptionText(e));}
    if(K09IsMissing(K09ProductSession))return K09SetBlocked('SESSION_CREATE_INVALID','RSceneProductSessionCreate returned void');
    try{K09ProductStatus=sf(K09ProductSession,K09Now());}
    catch(e2){return K09SetBlocked('SESSION_START_EXCEPTION',K09ExceptionText(e2));}
    K09ReportStatus(K09ProductStatus);
    if(!K09IsMissing(K09ProductStatus)&&K09ProductStatus.started==1)K09EnsureTimer();
    K09Redraw(1);
    return K09ProductStatus;
}
function K09IsFunction(v){
    if(K09IsMissing(v))return 0;
    try{if(v instanceof 'Function')return 1;}catch(eF0){}
    try{return (typeof v=='Function')?1:0;}catch(eF1){}
    return 0;
}
// Optional central near-point hook: a candidate/module may define
// global.K09NearPointAfterStart(status) to arm capture/restore after the real
// product session start. Default is a strict no-op; no module is loaded here.
var K09NearPointOriginalProductStart=K09ProductStart;
K09ProductStart=function(){
    var st=K09NearPointOriginalProductStart();
    var hook=void;
    try{hook=global.K09NearPointAfterStart;}catch(eHook){hook=void;}
    if(K09IsFunction(hook)!=1)return st;
    var r=void;
    try{r=hook(st);}
    catch(eNearPoint){
        try{K09SetBlocked('K09_NEARPOINT_HOOK_EXCEPTION',K09ExceptionText(eNearPoint));}catch(eBlock){}
        return st;
    }
    return K09IsMissing(r)?st:r;
};
function K09ProductInput(kind,payload){
    if(K09IsMissing(K09ProductSession))return %[ok:0,ignored:1,code:'SESSION_NOT_STARTED'];
    var st=K09SessionStatus();
    if(K09IsMissing(st)||st.started!=1||st.stopped==1)return %[ok:0,ignored:1,code:'SESSION_NOT_ACTIVE'];
    var now=K09Now();
    var r=void;
    try{r=RSceneProductSessionInput(K09ProductSession,kind,payload,now);}
    catch(e){K09SetBlocked('INPUT_EXCEPTION',K09ExceptionText(e));return %[ok:0,ignored:0,code:'INPUT_EXCEPTION'];
    }
    if(!K09IsMissing(r)&&!K09IsMissing(r.session))K09ProductStatus=r.session;
    try{K09ProductStatus=RSceneProductSessionTick(K09ProductSession,now);}
    catch(e2){K09SetBlocked('TICK_EXCEPTION',K09ExceptionText(e2));return %[ok:0,ignored:0,code:'TICK_EXCEPTION'];
    }
    K09ReportStatus(K09ProductStatus);K09Redraw();
    return r;
}
function K09InputKind(){
    if(K09ProductInputKindOverride!='')return K09ProductInputKindOverride;
    var skip=K09ReadGlobal('UIStorySkipOn');
    if(!K09IsMissing(skip)&&skip==true)return 'skip';
    var auto=K09ReadGlobal('UIDlgAutoMode');
    if(!K09IsMissing(auto)&&(auto==true||auto==1))return 'auto';
    return 'click';
}
function K09ProductDialogAdvance(){
    var st=K09SessionStatus();
    if(K09IsMissing(st)||st.started!=1||st.stopped==1)return %[action:'move',msg:'K09 session not active',k09:1];
    if(st.blocked==1)return %[action:'move',msg:'K09 session blocked',k09:1];
    var ds=K09DialogTextState();
    if(ds.typing==1||(ds.len>0&&ds.typed<ds.len)){
        var cf=K09ReadGlobal('uiDialogCompleteTyping');
        if(K09IsMissing(cf)){
            try{global['UIDlgTyped']=ds.len;global['UIDlgTyping']=false;}catch(e0){}
        }else{
            try{cf();}catch(e1){Debug.message('[K09][INPUT][ERR] uiDialogCompleteTyping: '+K09ExceptionText(e1));}
        }
        K09Redraw(1);
        return %[action:'typed',msg:'K09 typing completed',k09:1];
    }
    var kind=K09InputKind();
    K09ProductInput(kind,%[generation:st.generation,channel:'dialog']);
    var st2=K09SessionStatus();
    K09Redraw(1);
    if(!K09IsMissing(st2)&&st2.choice_pending==1)return %[action:'choices',msg:'K09 choice pending',k09:1];
    if(!K09IsMissing(st2)&&st2.natural_eof==1)return %[action:'end',msg:'K09 natural end',k09:1];
    if(!K09IsMissing(st2)&&st2.blocked==1)return %[action:'move',msg:'K09 session blocked',k09:1];
    return %[action:'next',msg:'K09 session',k09:1];
}
function K09InstallInput(){
    var cur=K09ReadGlobal('uiDialogAdvance');
    if(typeof cur=='Object'){
        global['uiDialogAdvance']=K09ProductDialogAdvance;
        Debug.message('[K09][INPUT] uiDialogAdvance wrapped (typing-aware; no old-demo fallback)');
    }else{
        Debug.message('[K09][INPUT][ERR] uiDialogAdvance missing; product click cannot route');
    }
}
function K09OnMediaDeviceEvent(event){
    if(K09IsMissing(K09ProductSession))return %[ok:0,ignored:1,code:'SESSION_NOT_STARTED'];
    var now=K09Now();var r=void;
    try{r=RSceneProductSessionOnMediaDeviceEvent(K09ProductSession,event,now);}
    catch(e){return %[ok:0,ignored:0,code:'MEDIA_DEVICE_EXCEPTION'];
    }
    try{K09ProductStatus=RSceneProductSessionTick(K09ProductSession,now);}
    catch(e2){return %[ok:0,ignored:0,code:'TICK_EXCEPTION'];
    }
    K09ReportStatus(K09ProductStatus);K09Redraw();return r;
}
function K09OnMediaEvent(event){
    if(K09IsMissing(K09ProductSession))return %[ok:0,ignored:1,code:'SESSION_NOT_STARTED'];
    var r=void;try{r=RSceneProductSessionMediaEvent(K09ProductSession,event);}
    catch(e){return %[ok:0,ignored:0,code:'MEDIA_EVENT_EXCEPTION'];
    }
    K09ReportStatus(K09SessionStatus());K09Redraw();return r;
}
function K09OnVisualEvent(event){
    if(K09IsMissing(K09ProductSession))return %[ok:0,ignored:1,code:'SESSION_NOT_STARTED'];
    var r=void;try{r=RSceneProductSessionVisualEvent(K09ProductSession,event);}
    catch(e){return %[ok:0,ignored:0,code:'VISUAL_EVENT_EXCEPTION'];
    }
    K09ReportStatus(K09SessionStatus());K09Redraw();return r;
}
function K09ProductStop(reason){
    K09StopTimer();
    if(K09IsMissing(K09ProductSession))return %[ok:0,ignored:1,code:'SESSION_NOT_STARTED'];
    var st=void;try{st=RSceneProductSessionStop(K09ProductSession,reason,K09Now());}
    catch(e){return %[ok:0,ignored:0,code:'STOP_EXCEPTION'];
    }
    K09ProductStatus=st;K09ReportStatus(st);K09Redraw();return st;
}
function K09ProductSummary(){var st=K09SessionStatus();if(K09IsMissing(st))return 'K09 session: not started';return RSceneProductSessionSummary(K09ProductSession);}

try{K09SnapshotArmed=(Storages.isExistentStorage('k09_snapshot_once.txt'))?1:0;}catch(eS0){K09SnapshotArmed=0;}
// Drop any old demo scene/timer so it cannot present itself as the K09 scene.
// The real host writes UIDemoText/UIDemoSpeaker/UIDlg* directly.
try{UIStoryScene=void;}catch(eSC){}
try{var stt=K09ReadGlobal('UIStoryTestTimer');if(!K09IsMissing(stt))stt.enabled=false;}catch(eST){}
try{UIStoryAutoOn=false;}catch(eSA){}
K09InstallInput();
if(K09BuildAutostart==1){
    Debug.message('[K09][LAUNCH] autostart '+K09BuildMode+' expected_source_sha='+K09BuildExpectedSourceSha);
    K09ProductStart();
}else{
    Debug.message('[K09][LAUNCH] loaded; call K09ProductStart() from the real newgame/route action');
}
'''
    replacements = {
        "@@MODE@@": _tjs_quote(session_info["session_mode"]),
        "@@GENERATION@@": str(session_info["generation"]),
        "@@SYNTHETIC_ONLY@@": str(session_info["synthetic_only"]),
        "@@BUNDLE_ID@@": _tjs_quote(session_info.get("bundle_id", "")),
        "@@INIT_TARGET@@": _tjs_quote(session_info["init_entry_target"]),
        "@@SERVICE_TARGET@@": _tjs_quote(session_info["service_entry_target"]),
        "@@AUTOSTART@@": str(session_info["autostart"]),
        "@@SOURCE_PROFILE@@": _tjs_quote(session_info["source_profile"]),
        "@@STEP_BUDGET@@": str(session_info["step_budget"]),
        "@@SKIP_POLICY@@": _tjs_quote(session_info["skip_policy"]),
        "@@DIAGNOSTIC_LABEL@@": _tjs_quote(session_info["label"]),
        "@@TASK_ID@@": _tjs_quote(session_info.get("task_id", "")),
        "@@EXPECTED_SOURCE_SHA@@": _tjs_quote(session_info.get("source_sha256", "")),
        "@@CANDIDATE_ROOT@@": _tjs_quote(candidate_root),
        "@@MODULES@@": modules,
    }
    for key, value in replacements.items():
        template = template.replace(key, value)
    boot_path = game_dir / "k09_boot.tjs"
    if replace_existing:
        if not boot_path.is_file():
            raise InputBlocked("BOOT_REPLACE_TARGET_MISSING", "existing k09_boot.tjs not found", {"path": str(boot_path)})
        boot_path.write_text(template, encoding="utf-8", newline="\n")
        rec = {"kind": "generated_k09_boot", "target": "k09_boot.tjs",
               "sha256": _sha256_file(boot_path), "size": boot_path.stat().st_size}
        source_map["generated"].append(rec)
        status["generated"].append(rec)
        registry["k09_boot.tjs"] = boot_path
    else:
        _write_generated(boot_path, template, "generated_k09_boot", source_map, status, workspace, registry, "k09_boot.tjs")


def _existing_boot_assignment(text: str, name: str, value_type: str):
    if value_type == "string":
        match = re.search(r"(?m)^var\s+%s\s*=\s*('(?:\\.|[^'\\])*');\s*$" % re.escape(name), text)
        if match is None:
            raise InputBlocked("BOOT_SETTING_MISSING", "generated boot setting not found", {"name": name})
        try:
            return ast.literal_eval(match.group(1))
        except (SyntaxError, ValueError) as exc:
            raise InputBlocked("BOOT_SETTING_INVALID", "generated boot string is invalid", {"name": name, "error": str(exc)})
    match = re.search(r"(?m)^var\s+%s\s*=\s*(-?\d+);\s*$" % re.escape(name), text)
    if match is None:
        raise InputBlocked("BOOT_SETTING_MISSING", "generated boot setting not found", {"name": name})
    return int(match.group(1))


def _add_required_precomposition_modules(game_dir: Path, load_order: list[str]) -> list[str]:
    result = list(load_order)
    composition = "r_first_scene_product_composition.tjs"
    for target in K09_REQUIRED_PRECOMPOSITION_MODULES:
        safe_target = _safe_target(target, "K09_REQUIRED_MODULE_INVALID").as_posix()
        if safe_target in result:
            continue
        if not (game_dir / safe_target).is_file():
            raise InputBlocked("K09_REQUIRED_MODULE_MISSING", "required pre-composition module is absent",
                               {"target": safe_target, "game": str(game_dir)})
        anchor = ("r_scene_product_native_table.tjs"
                  if safe_target in {"r_scene_lane_stop_product.tjs", "r_scene_se_audio_product.tjs",
                                     "r_scene_lane_config_product.tjs"}
                  else composition)
        insert_at = result.index(anchor) if anchor in result else len(result)
        result.insert(insert_at, safe_target)
    action_module = "r_scene_thread208_op105_action.tjs"
    if action_module not in result and (game_dir / action_module).is_file():
        anchor = "r_scene_product_native_table.tjs"
        insert_at = result.index(anchor) if anchor in result else len(result)
        result.insert(insert_at, action_module)
    return result


def refresh_candidate_k09_boot(candidate_game: Path, module_manifest: Path, workspace: Path) -> dict:
    """Regenerate only the already deployed candidate's k09_boot.tjs."""
    game_dir = Path(candidate_game).resolve()
    manifest_path = Path(module_manifest).resolve()
    workspace_root = Path(workspace).resolve()
    if not _within(workspace_root, game_dir) or not _within(workspace_root, manifest_path):
        raise InputBlocked("BOOT_REFRESH_OUTSIDE_WORKSPACE",
                           "candidate game and module manifest must be under the workspace",
                           {"game": str(game_dir), "manifest": str(manifest_path),
                            "workspace": str(workspace_root)})
    boot_path = game_dir / "k09_boot.tjs"
    if not game_dir.is_dir() or not boot_path.is_file():
        raise InputBlocked("BOOT_REFRESH_INPUT_MISSING", "candidate game or k09_boot.tjs is missing",
                           {"game": str(game_dir), "boot": str(boot_path)})
    old_text = boot_path.read_text(encoding="utf-8-sig")
    if not old_text.startswith("// generated by build_first_scene_product_session.py"):
        raise InputBlocked("BOOT_REFRESH_UNRECOGNIZED", "k09_boot.tjs was not generated by this builder")
    manifest = _load_json(manifest_path, "MODULE_MANIFEST_INVALID")
    raw_order = manifest.get("load_order")
    if not isinstance(raw_order, list) or not raw_order:
        raise InputBlocked("MODULE_LOAD_ORDER_REQUIRED", "module manifest.load_order must be a non-empty array")
    load_order = []
    for item in raw_order:
        target = _safe_target(item, "MODULE_LOAD_ORDER_INVALID").as_posix()
        if target in load_order:
            raise InputBlocked("MODULE_LOAD_ORDER_DUPLICATE", "duplicate load_order target", {"target": target})
        if not (game_dir / target).is_file():
            raise InputBlocked("MODULE_LOAD_TARGET_MISSING", "load_order target is not present in candidate game",
                               {"target": target})
        load_order.append(target)
    load_order = _add_required_precomposition_modules(game_dir, load_order)
    session_info = {
        "session_mode": _existing_boot_assignment(old_text, "K09BuildMode", "string"),
        "generation": _existing_boot_assignment(old_text, "K09BuildGeneration", "integer"),
        "synthetic_only": _existing_boot_assignment(old_text, "K09BuildSyntheticOnly", "integer"),
        "bundle_id": _existing_boot_assignment(old_text, "K09BuildBundleId", "string"),
        "init_entry_target": _existing_boot_assignment(old_text, "K09BuildInitTarget", "string"),
        "service_entry_target": _existing_boot_assignment(old_text, "K09BuildServiceTarget", "string"),
        "autostart": _existing_boot_assignment(old_text, "K09BuildAutostart", "integer"),
        "source_profile": _existing_boot_assignment(old_text, "K09BuildSourceProfile", "string"),
        "step_budget": _existing_boot_assignment(old_text, "K09BuildStepBudget", "integer"),
        "skip_policy": _existing_boot_assignment(old_text, "K09BuildSkipPolicy", "string"),
        "label": _existing_boot_assignment(old_text, "K09BuildDiagnosticLabel", "string"),
        "task_id": _existing_boot_assignment(old_text, "K09BuildTaskId", "string"),
        "source_sha256": _existing_boot_assignment(old_text, "K09BuildExpectedSourceSha", "string"),
    }
    source_map = {"generated": []}
    status = {"generated": []}
    previous_module_root = _existing_boot_assignment(old_text, "K09BuildCandidateRoot", "string")
    _generate_k09_boot(game_dir, session_info, {}, load_order, "", source_map, status,
                       workspace_root, {}, replace_existing=True)
    generated = source_map["generated"][0]
    expected_module_root = game_dir.resolve().as_posix().rstrip("/") + "/"
    refreshed_text = boot_path.read_text(encoding="utf-8-sig")
    actual_module_root = _existing_boot_assignment(refreshed_text, "K09BuildCandidateRoot", "string")
    if actual_module_root != expected_module_root:
        raise InputBlocked("BOOT_REFRESH_MODULE_ROOT_MISMATCH",
                           "refreshed K09 boot does not resolve modules from this candidate",
                           {"actual": actual_module_root, "expected": expected_module_root})
    return {"candidate_game": str(game_dir), "module_manifest": str(manifest_path),
            "load_order_count": len(load_order), "previous_module_root": previous_module_root,
            "module_root": actual_module_root, "generated_boot": generated}


def _generate_launcher(out_dir: Path, exe_target: Path, source_map: dict, status: dict,
                       workspace: Path, registry: dict) -> Path:
    exe_rel = exe_target.as_posix().replace("/", "\\")
    text = "\r\n".join([
        "@echo off",
        "setlocal",
        "pushd \"%~dp0game\"",
        "\"%~dp0runtime\\" + exe_rel + "\" \"%~dp0game\" -datapath=\"%~dp0savedata\" -assetdir=\"%~dp0game\" -logdir=\"%~dp0savedata\" %*",
        "set K09_RC=%ERRORLEVEL%",
        "popd",
        "endlocal & exit /b %K09_RC%",
        "",
    ])
    path = out_dir / "launch_first_scene.bat"
    _write_generated(path, text, "generated_launcher", source_map, status, workspace, registry, "launch_first_scene.bat")
    return path


def _generate_playable_entry_files(candidate_root: Path, launcher_name: str | None,
                                   workspace: Path, source_map: dict, status: dict,
                                   registry: dict, runtime_receipt: Path | None = None) -> dict:
    root = Path(candidate_root).expanduser().resolve()
    game_dir = root / "game"
    boot_path = game_dir / "k09_boot.tjs"
    startup_path = game_dir / "startup.tjs"
    catalog_path = game_dir / "r_scene_bundle_catalog.tjs"
    if not game_dir.is_dir() or not startup_path.is_file() or not boot_path.is_file():
        raise InputBlocked("PLAYABLE_CANDIDATE_INCOMPLETE", "candidate game, startup, and K09 boot are required",
                           {"candidate_root": str(root)})

    expected_module_root = game_dir.resolve().as_posix().rstrip("/") + "/"
    boot_text = boot_path.read_text(encoding="utf-8-sig")
    actual_module_root = _existing_boot_assignment(boot_text, "K09BuildCandidateRoot", "string")
    if actual_module_root != expected_module_root:
        raise InputBlocked("PLAYABLE_MODULE_ROOT_STALE",
                           "K09 boot resolves modules from another candidate; run refresh-k09-boot first",
                           {"candidate_game": str(game_dir), "boot_module_root": actual_module_root,
                            "expected_module_root": expected_module_root})

    if launcher_name:
        launcher_target = _safe_target(launcher_name, "PLAYABLE_LAUNCHER_INVALID").as_posix()
    else:
        launcher_target = next((name for name in ("launch_normal.bat", "launch_first_scene.bat")
                                if (root / name).is_file()), "")
    if not launcher_target or not (root / launcher_target).is_file():
        raise InputBlocked("PLAYABLE_LAUNCHER_MISSING", "candidate normal launcher is required",
                           {"candidate_root": str(root), "launcher": launcher_target})

    boot_text = boot_path.read_text(encoding="utf-8-sig")
    bundle_id = _existing_boot_assignment(boot_text, "K09BuildBundleId", "string")
    build_mode = _existing_boot_assignment(boot_text, "K09BuildMode", "string")
    autostart = _existing_boot_assignment(boot_text, "K09BuildAutostart", "integer")
    bundle_row = None
    row_pattern = re.compile(
        r'id:"([^"\r\n]+)",source_id:"([^"\r\n]+)",source:"([^"\r\n]+)",'
        r'storage:"([^"\r\n]+)",source_sha256:"([0-9a-fA-F]{64})"')
    if catalog_path.is_file():
        catalog_text = catalog_path.read_text(encoding="utf-8-sig")
        for line in catalog_text.splitlines():
            match = row_pattern.search(line)
            if match and match.group(1) == bundle_id:
                bundle_row = {"bundle_id": match.group(1), "source_id": match.group(2),
                              "source": match.group(3), "storage": match.group(4),
                              "source_sha256": match.group(5).lower()}
                break
    if bundle_row is None:
        bundle_row = {"bundle_id": bundle_id, "source_id": "", "source": "",
                      "storage": "", "source_sha256": ""}

    evidence = None
    if runtime_receipt is not None:
        evidence_path = Path(runtime_receipt).expanduser().resolve()
        evidence = _load_json(evidence_path, "PLAYABLE_RUNTIME_RECEIPT_INVALID")
        target = evidence.get("target") or {}
        successor = evidence.get("next_text") or {}
        if int(target.get("offset", -1)) != 9203 or int(target.get("opcode", -1)) != 116:
            raise InputBlocked("PLAYABLE_RUNTIME_TARGET_MISMATCH", "runtime evidence is not the observed 9203/op116 checkpoint",
                               {"path": str(evidence_path)})
        if not successor.get("tag") or not successor.get("line_sha256"):
            raise InputBlocked("PLAYABLE_SUCCESSOR_EVIDENCE_MISSING", "runtime evidence has no hashed successor text marker",
                               {"path": str(evidence_path)})
        evidence = {
            "run_id": evidence.get("run"),
            "path": str(evidence_path),
            "sha256": _sha256_file(evidence_path),
            "target_scene": target.get("se"),
            "target_offset": int(target.get("offset")),
            "target_opcode": int(target.get("opcode")),
            "target_consumed": int((evidence.get("claims") or {}).get("op116_9203_consumed", 0)),
            "next_text_tag": successor.get("tag"),
            "next_text_line_index_zero_based": successor.get("line_index"),
            "next_text_line_sha256": successor.get("line_sha256"),
            "stop_reason": evidence.get("stop_reason"),
            "technical_result": evidence.get("technical_result"),
            "human_av": int((evidence.get("claims") or {}).get("human_av", 0)),
        }

    cmd_lines = [
        "@echo off", "setlocal",
        "set \"PLAY_ENTRY_LAUNCHER=%~dp0" + launcher_target.replace("/", "\\") + "\"",
        "if not exist \"%PLAY_ENTRY_LAUNCHER%\" (",
        "  echo Missing candidate launcher: %PLAY_ENTRY_LAUNCHER%",
        "  endlocal & exit /b 2",
        ")",
        "call \"%PLAY_ENTRY_LAUNCHER%\" %*",
        "set \"PLAY_ENTRY_RC=%ERRORLEVEL%\"",
        "endlocal & exit /b %PLAY_ENTRY_RC%",
        "",
    ]
    cmd_text = "\r\n".join(cmd_lines)

    evidence_text = "本次生成未提供运行回执。"
    if evidence:
        evidence_text = (
            "run%s 的回执记录 source `%s:%s:%s` consumed=%s，随后在 console zero-based line index `%s` "
            "记录到带哈希的 `%s` 标记（行 SHA-256 `%s`）。回执停止状态为 `%s` / `%s`；这是运行观察点，"
            "不表示自然场景结束或人工音画验收。"
            % (evidence["run_id"], evidence["target_scene"], evidence["target_offset"],
               evidence["target_opcode"], evidence["target_consumed"],
               evidence["next_text_line_index_zero_based"], evidence["next_text_tag"],
               evidence["next_text_line_sha256"],
               evidence["stop_reason"], evidence["technical_result"])
        )
    if bundle_row["source"]:
        source_line = (
            "- `game/r_scene_bundle_catalog.tjs` 将该 bundle 映射到原始 source `%s` "
            "（source id `%s`，SHA-256 `%s`），候选存储为 `%s`。"
            % (bundle_row["source"], bundle_row["source_id"], bundle_row["source_sha256"], bundle_row["storage"])
        )
    else:
        source_line = "- 当前候选的 bundle source 未能由本地 `r_scene_bundle_catalog.tjs` 解析；本说明不猜测原始 source 文件。"

    readme = "\n".join([
        "# R 首场可玩候选入口",
        "",
        "本说明由 `build_first_scene_product_session.py` 生成。该入口使用候选现有前端和正常启动器，不设置 source offset、不裁切 source 脚本，也不附加自动巡演参数。",
        "",
        "## 启动与输入",
        "",
        "双击 `play_r_first_scene.cmd` 启动。它调用候选根目录下的 `%s`，使用候选自己的 runtime 与 game 目录。关闭游戏窗口可结束本次游玩；命令行额外参数会原样转交。默认不启用自动巡演。" % launcher_target.replace("\\", "/"),
        "",
        "候选的前端输入链静态连接为 `startup.tjs` 的左键 `onClick` → `handleClick` → `uiScreenClick` → `uiDialogClick` → `uiDialogAdvance`。进入对话画面后使用鼠标左键点击对话区推进；这条输入链仍需在新的实际窗口中确认可见画面和推进结果。",
        "",
        "## 原始 source 与边界",
        "",
        "- `game/k09_boot.tjs` 配置自然入口 bundle `%s`，autostart=%s，build mode `%s`。" % (bundle_id, autostart, build_mode),
        source_line,
        "- 启动器不注入 source 游标或结束点；实际脚本按候选 boot 与完整 load order 自然执行。自然场景的最终结束边界尚未由本次入口记录证实。",
        "- " + evidence_text,
        "",
        "## 画面与音频验收边界",
        "",
        "候选沿用已装配的原背景、立绘、文本与音频资源链。既有 run24 证明 BGM1 primary-B 后端日志和首条后继正文标记，但不证明实际窗口中正文/背景/立绘均可见，也不证明人耳可闻。需要新的实际窗口证据；人工人眼/人耳验收仍未完成，不能据生成器或日志 metadata 宣称 M1/完整场景通过。",
        "",
    ])

    source_map = source_map if source_map is not None else {"generated": []}
    status = status if status is not None else {"generated": []}
    registry = registry if registry is not None else {}
    cmd_path = root / "play_r_first_scene.cmd"
    readme_path = root / "README-playable-r-first-scene.md"
    _write_generated(cmd_path, cmd_text, "generated_playable_entry", source_map, status,
                     workspace, registry, "play_r_first_scene.cmd")
    _write_generated(readme_path, readme, "generated_playable_readme", source_map, status,
                     workspace, registry, "README-playable-r-first-scene.md")
    return {
        "launcher": str(cmd_path), "launcher_sha256": _sha256_file(cmd_path),
        "readme": str(readme_path), "readme_sha256": _sha256_file(readme_path),
        "delegated_launcher": launcher_target, "bundle_source": bundle_row,
        "runtime_evidence": evidence,
        "claim_boundary": {"playable_entry_generated": True, "scene_executed_by_generator": False,
                           "scene_complete": False, "human_av_verified": False},
    }


def _patch_startup(assemble_tool: Path, startup: Path, source_map: dict, status: dict, workspace: Path) -> str:
    if not assemble_tool.is_file():
        raise InputBlocked("ASSEMBLE_TOOL_MISSING", "assemble_game.py not found", {"path": str(assemble_tool)})
    source_map["tools"].append({
        "role": "assemble_game",
        "path": _display_path(assemble_tool, workspace),
        "sha256": _sha256_file(assemble_tool),
    })
    tool_dir = str(assemble_tool.parent)
    if tool_dir not in sys.path:
        sys.path.insert(0, tool_dir)
    try:
        spec = importlib.util.spec_from_file_location("k09_assemble_game_tool", str(assemble_tool))
        if spec is None or spec.loader is None:
            raise RuntimeError("spec unavailable")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.patch_startup(str(startup))
    except SystemExit as exc:
        raise InputBlocked("STARTUP_PATCH_FAILED", "assemble_game.patch_startup exited", {"exit": exc.code})
    except Exception as exc:
        raise InputBlocked("STARTUP_PATCH_FAILED", "assemble_game.patch_startup failed: %s" % exc)
    result = str(result)
    if result != "already" and not result.startswith("patched"):
        raise InputBlocked("STARTUP_PATCH_FAILED", "unexpected patch result", {"result": result})
    status["startup_patch"] = result
    source_map["generated"].append({
        "kind": "patched_startup",
        "target": "startup.tjs",
        "sha256": _sha256_file(startup),
        "size": startup.stat().st_size,
    })
    return result


def _initial_status(args, workspace: Path, out_dir: Path) -> dict:
    return {
        "module": "build_first_scene_product_session.py",
        "build_id": args.build_id,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "workspace": str(workspace),
        "out": str(out_dir),
        "mode": args.mode,
        "status": "started",
        "candidate_created": False,
        "playable_claim": False,
        "scene_executed": False,
        "scene_complete": False,
        "av_human_verified": False,
        "first_blocker": None,
        "blockers": [],
        "generated": [],
        "does_not_prove": [
            "full scene", "newgame", "plot route continuity", "visual/audio acceptance",
            "formal product replacement", "human-observable UI correctness",
        ],
        "unknowns": [
            "actual bundle/init/service/provider files are external runtime inputs",
            "actual product frontend behavior and first-block offset are unexecuted here",
            "AV requires a human observation, not backend.real_audio_visual or redraw",
        ],
    }


def _build_candidate(args, workspace: Path, out_dir: Path, status: dict) -> None:
    game_dir = out_dir / "game"
    runtime_dir = out_dir / "runtime"
    plugin_dir = runtime_dir / "plugin"
    manifest_dir = out_dir / "manifest"
    stage_dir = out_dir / "_stage"
    temp_dir = out_dir / "_temp"
    for d in (game_dir, runtime_dir, plugin_dir, manifest_dir, stage_dir, temp_dir, out_dir / "savedata"):
        d.mkdir(parents=True, exist_ok=True)
    source_map = {"workspace": str(workspace), "files": [], "manifests": [], "tools": [],
                  "external_inputs": [], "generated": []}

    ui_mf, ui_path = _load_manifest(workspace, args.ui_manifest, "UI_MANIFEST", source_map)
    rt_mf, rt_path = _load_manifest(workspace, args.runtime_manifest, "RUNTIME_MANIFEST", source_map)
    pl_mf, pl_path = _load_manifest(workspace, args.plugin_manifest, "PLUGIN_MANIFEST", source_map)
    as_mf, as_path = _load_manifest(workspace, args.assets_manifest, "ASSETS_MANIFEST", source_map)
    md_mf, md_path = _load_manifest(workspace, args.module_manifest, "MODULE_MANIFEST", source_map)
    init_mf, init_path = _load_manifest(workspace, args.init_manifest, "INIT_MANIFEST", source_map)
    svc_mf, svc_path = _load_manifest(workspace, args.service_manifest, "SERVICE_MANIFEST", source_map)

    state_info = _validate_state_services(args, init_mf, svc_mf)
    if args.bundle_id:
        state_info["bundle_id"] = str(args.bundle_id)
    else:
        state_info["bundle_id"] = ""

    game_registry = {}
    runtime_registry = {}
    ui_targets = _copy_manifest(ui_mf, ui_path, "UI", game_dir, source_map, game_registry, workspace)
    rt_targets = _copy_manifest(rt_mf, rt_path, "RUNTIME", runtime_dir, source_map, runtime_registry, workspace)
    _copy_manifest(pl_mf, pl_path, "PLUGIN", plugin_dir, source_map, runtime_registry, workspace, "runtime/plugin")
    _copy_manifest(as_mf, as_path, "ASSETS", game_dir, source_map, game_registry, workspace)
    module_targets = _copy_manifest(md_mf, md_path, "MODULE", game_dir, source_map, game_registry, workspace)
    init_targets = _copy_manifest(init_mf, init_path, "INIT", game_dir, source_map, game_registry, workspace)
    service_targets = _copy_manifest(svc_mf, svc_path, "SERVICE", game_dir, source_map, game_registry, workspace)

    if "startup.tjs" not in ui_targets:
        raise InputBlocked("STARTUP_MISSING", "UI manifest must provide startup.tjs")
    if "ui_boot.tjs" in game_registry:
        raise InputBlocked("UI_BOOT_CONFLICT", "UI manifest must not contain ui_boot.tjs; use manifest.boot for the product boot")

    product_boot_target = ""
    boot_spec = ui_mf.get("boot")
    if boot_spec is None:
        boot_spec = ui_mf.get("boot_source")
    if boot_spec:
        if isinstance(boot_spec, str):
            boot_source = boot_spec
            boot_target = "k09_product_boot.tjs"
        elif isinstance(boot_spec, dict):
            boot_source = boot_spec.get("source")
            boot_target = boot_spec.get("target", "k09_product_boot.tjs")
        else:
            raise InputBlocked("UI_BOOT_INVALID", "UI manifest.boot must be a path or object")
        if not isinstance(boot_source, str) or not boot_source:
            raise InputBlocked("UI_BOOT_INVALID", "UI manifest.boot.source is required")
        product_boot_target = _safe_target(boot_target, "UI_BOOT_INVALID").as_posix()
        if product_boot_target == "ui_boot.tjs":
            raise InputBlocked("UI_BOOT_CONFLICT", "product boot cannot target ui_boot.tjs")
        _copy_single_file(ui_path, boot_source, product_boot_target, "frontend_boot", "UI_BOOT",
                          game_dir, source_map, game_registry, workspace)

    if state_info["init_entry_target"] not in init_targets:
        raise InputBlocked("INIT_ENTRY_TARGET_MISSING", "init entry_target is not in init manifest entries",
                           {"entry_target": state_info["init_entry_target"]})
    if state_info["service_entry_target"] not in service_targets:
        raise InputBlocked("SERVICE_ENTRY_TARGET_MISSING", "service entry_target is not in service manifest entries",
                           {"entry_target": state_info["service_entry_target"]})

    session_raw = md_mf.get("session")
    session_target = _safe_target(session_raw, "SESSION_MODULE_REQUIRED")
    if session_target.as_posix() not in module_targets:
        raise InputBlocked("SESSION_MODULE_REQUIRED", "module manifest must copy the session module",
                           {"session": session_target.as_posix()})
    load_order_raw = md_mf.get("load_order")
    if not isinstance(load_order_raw, list) or not load_order_raw:
        raise InputBlocked("MODULE_LOAD_ORDER_REQUIRED", "module manifest.load_order must be a non-empty array")
    load_order = []
    for item in load_order_raw:
        t = _safe_target(item, "MODULE_LOAD_ORDER_INVALID").as_posix()
        if t in load_order:
            raise InputBlocked("MODULE_LOAD_ORDER_DUPLICATE", "duplicate load_order target", {"target": t})
        if not (game_dir / t).is_file():
            raise InputBlocked("MODULE_LOAD_TARGET_MISSING", "load_order target is not present in game/", {"target": t})
        load_order.append(t)
    if session_target.as_posix() not in load_order:
        raise InputBlocked("SESSION_MODULE_NOT_IN_LOAD_ORDER", "session module must appear in load_order",
                           {"session": session_target.as_posix()})

    bundle_info = _prepare_bundle(args, workspace, out_dir, game_dir, source_map, game_registry, status)
    state_info["bundle_source_sha256"] = bundle_info.get("source_sha256", "")
    expected = state_info.get("source_sha256", "")
    actual = bundle_info.get("source_sha256", "")
    if expected and actual and expected.lower() != actual.lower():
        raise InputBlocked("INITIAL_STATE_SOURCE_MISMATCH", "init source_sha256 differs from bundle source",
                           {"init_sha256": expected, "bundle_sha256": actual})
    if args.mode == "real_source" and not actual:
        raise InputBlocked("BUNDLE_SOURCE_SHA_UNKNOWN", "real_source build requires a bundle manifest/source sha256")

    _generate_ui_boot(game_dir, product_boot_target, source_map, status, workspace, game_registry)
    _generate_k09_boot(game_dir, state_info, bundle_info, load_order, product_boot_target,
                       source_map, status, workspace, game_registry)

    exe_key = None
    exe_decl = rt_mf.get("exe")
    if exe_decl:
        exe_key = _safe_target(exe_decl, "RUNTIME_EXE_INVALID").as_posix()
        if exe_key not in rt_targets:
            raise InputBlocked("RUNTIME_EXE_MISSING", "runtime manifest.exe is not listed in entries", {"exe": exe_key})
    else:
        candidates = [k for k in rt_targets if k.lower().endswith(".exe")]
        if len(candidates) != 1:
            raise InputBlocked("RUNTIME_EXE_AMBIGUOUS", "runtime manifest must declare exe or list exactly one .exe",
                               {"candidates": candidates})
        exe_key = candidates[0]
    launcher = _generate_launcher(out_dir, Path(exe_key), source_map, status, workspace, game_registry)

    assemble_tool = _resolve_cli(workspace, args.assemble_tool) if args.assemble_tool else (workspace / DEFAULT_ASSEMBLE_REL).resolve()
    startup = game_dir / "startup.tjs"
    _patch_startup(assemble_tool, startup, source_map, status, workspace)
    playable_entry = _generate_playable_entry_files(
        out_dir, launcher.name, workspace, source_map, status, game_registry)

    source_map_path = manifest_dir / "source_map.json"
    _write_json(source_map_path, source_map)
    source_map_sha = _sha256_file(source_map_path)
    provenance = {
        "module": "build_first_scene_product_session.py",
        "build_id": args.build_id,
        "mode": args.mode,
        "session_mode": state_info["session_mode"],
        "workspace": str(workspace),
        "out": str(out_dir),
        "bundle": bundle_info,
        "initial_state": {
            "origin": state_info["origin"], "label": state_info["label"],
            "source_sha256": state_info["source_sha256"],
            "entry_target": state_info["init_entry_target"],
            "source_manifest": _display_path(init_path, workspace),
        },
        "services": {
            "entry_target": state_info["service_entry_target"],
            "required_roles": state_info["required_roles"],
            "autostart": state_info["autostart"],
            "generation": state_info["generation"],
            "step_budget": state_info["step_budget"],
            "skip_policy": state_info["skip_policy"],
            "source_profile": state_info["source_profile"],
            "source_manifest": _display_path(svc_path, workspace),
        },
        "module_load_order": load_order,
        "product_boot_target": product_boot_target,
        "playable_entry": playable_entry,
        "source_map_sha256": source_map_sha,
        "generated_launcher": str(launcher),
        "truth": {
            "candidate_created": True,
            "scene_executed": False,
            "scene_complete": False,
            "av_human_verified": False,
            "playable_claim": False,
        },
    }
    provenance_path = manifest_dir / "provenance.json"
    _write_json(provenance_path, provenance)
    build_manifest = {
        "build_id": args.build_id,
        "candidate_root": str(out_dir),
        "game": str(game_dir),
        "runtime": str(runtime_dir),
        "launch": str(launcher),
        "runtime_exe": exe_key,
        "session_mode": state_info["session_mode"],
        "session_module": session_target.as_posix(),
        "module_load_order": load_order,
        "init_target": state_info["init_entry_target"],
        "service_target": state_info["service_entry_target"],
        "bundle_target": bundle_info["target"],
        "bundle_id": state_info.get("bundle_id", ""),
        "autostart": state_info["autostart"],
        "playable_entry": playable_entry,
        "provenance": str(provenance_path),
        "source_map": str(source_map_path),
        "truth": provenance["truth"],
    }
    _write_json(manifest_dir / "build_manifest.json", build_manifest)

    status.update({
        "status": "built_candidate",
        "candidate_created": True,
        "bundle": bundle_info,
        "initial_state": provenance["initial_state"],
        "services": provenance["services"],
        "module_load_order": load_order,
        "launch_command": str(launcher),
        "provenance": str(provenance_path),
        "source_map": str(source_map_path),
        "build_manifest": str(manifest_dir / "build_manifest.json"),
        "playable_entry": playable_entry,
        "startup_patch": status.get("startup_patch", ""),
    })


def _parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Build a K09 first-scene product-session candidate", allow_abbrev=False)
    ap.add_argument("--workspace", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", required=True, choices=ALLOWED_MODES)
    ap.add_argument("--ui-manifest", required=True)
    ap.add_argument("--runtime-manifest", required=True)
    ap.add_argument("--plugin-manifest", required=True)
    ap.add_argument("--assets-manifest", required=True)
    ap.add_argument("--module-manifest", required=True)
    ap.add_argument("--init-manifest", required=True)
    ap.add_argument("--service-manifest", required=True)
    ap.add_argument("--assemble-tool", default="")
    ap.add_argument("--bundle-dir", default="")
    ap.add_argument("--bundle-json", default="")
    ap.add_argument("--bundle-id", default="")
    ap.add_argument("--source-tob", default="")
    ap.add_argument("--exporter", default="")
    ap.add_argument("--canonical-root", default="")
    ap.add_argument("--inline-reference", default="")
    ap.add_argument("--exporter-runtime-script", default="")
    ap.add_argument("--exporter-host-script", default="")
    ap.add_argument("--exporter-ui-module", action="append", default=[])
    ap.add_argument("--exporter-timeout", type=int, default=900)
    ap.add_argument("--session-mode", default="", choices=("", "diagnostic", "diagnostic_observed_partial", "diagnostic_synthetic", "real_source"))
    ap.add_argument("--build-id", default=time.strftime("k09-%Y%m%d-%H%M%S"))
    return ap.parse_args(argv)


def main(argv=None) -> int:
    values = list(sys.argv[1:] if argv is None else argv)
    if values and values[0] == "emit-playable-entry":
        emit = argparse.ArgumentParser(description="Generate the normal playable entry and README for an existing K09 candidate",
                                       allow_abbrev=False)
        emit.add_argument("--workspace", required=True)
        emit.add_argument("--candidate-root", required=True)
        emit.add_argument("--runtime-receipt", default="")
        emit.add_argument("--launcher", default="")
        options = emit.parse_args(values[1:])
        try:
            workspace = Path(options.workspace).expanduser().resolve()
            if not workspace.is_dir():
                raise InputBlocked("WORKSPACE_MISSING", "workspace does not exist", {"path": str(workspace)})
            source_map = {"generated": []}
            status = {"generated": []}
            result = _generate_playable_entry_files(
                Path(options.candidate_root), options.launcher or None, workspace,
                source_map, status, {}, Path(options.runtime_receipt) if options.runtime_receipt else None)
        except InputBlocked as exc:
            print(json.dumps({"status": "blocked", "code": exc.code, "message": exc.message,
                              "details": exc.details}, ensure_ascii=False), file=sys.stderr)
            return 3
        except Exception as exc:
            print("[FATAL] playable entry generation failed: %s" % exc, file=sys.stderr)
            return 1
        print(json.dumps({"status": "generated", **result, "generated": source_map["generated"]},
                         ensure_ascii=False))
        return 0

    if values and values[0] == "refresh-k09-boot":
        refresh = argparse.ArgumentParser(description="Regenerate only an existing generated K09 boot", allow_abbrev=False)
        refresh.add_argument("--workspace", required=True)
        refresh.add_argument("--candidate-game", required=True)
        refresh.add_argument("--module-manifest", required=True)
        options = refresh.parse_args(values[1:])
        try:
            workspace = Path(options.workspace).expanduser().resolve()
            if not workspace.is_dir():
                raise InputBlocked("WORKSPACE_MISSING", "workspace does not exist", {"path": str(workspace)})
            result = refresh_candidate_k09_boot(Path(options.candidate_game), Path(options.module_manifest), workspace)
        except InputBlocked as exc:
            print(json.dumps({"status": "blocked", "code": exc.code, "message": exc.message,
                              "details": exc.details}, ensure_ascii=False), file=sys.stderr)
            return 3
        except Exception as exc:
            print("[FATAL] refresh failed: %s" % exc, file=sys.stderr)
            return 1
        print(json.dumps({"status": "generated", **result}, ensure_ascii=False))
        return 0

    args = _parse_args(values)
    try:
        workspace = Path(args.workspace).expanduser().resolve()
        if not workspace.is_dir():
            print("[FATAL] workspace does not exist: %s" % workspace, file=sys.stderr)
            return 2
        out_dir = Path(args.out).expanduser().resolve()
        if not _within(workspace, out_dir):
            print("[FATAL] out must be under the explicit workspace root: %s" % out_dir, file=sys.stderr)
            return 2
        if out_dir.exists():
            if not out_dir.is_dir() or any(out_dir.iterdir()):
                print("[FATAL] out must be a fresh empty directory: %s" % out_dir, file=sys.stderr)
                return 2
        out_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        print("[FATAL] cannot prepare output: %s" % exc, file=sys.stderr)
        return 2

    status = _initial_status(args, workspace, out_dir)
    try:
        _build_candidate(args, workspace, out_dir, status)
    except InputBlocked as exc:
        status["status"] = "blocked"
        status["first_blocker"] = {"code": exc.code, "message": exc.message, "details": exc.details}
        status["blockers"].append(status["first_blocker"])
        _write_json(out_dir / "STATUS.json", status)
        print(json.dumps({"status": "blocked", "code": exc.code, "message": exc.message}, ensure_ascii=False))
        return 3
    except Exception as exc:
        status["status"] = "internal_error"
        status["first_blocker"] = {"code": "INTERNAL_ERROR", "message": str(exc)}
        status["blockers"].append(status["first_blocker"])
        _write_json(out_dir / "STATUS.json", status)
        print("[FATAL] internal error: %s" % exc, file=sys.stderr)
        return 1

    _write_json(out_dir / "STATUS.json", status)
    print(json.dumps({
        "status": status["status"],
        "candidate_created": status["candidate_created"],
        "launch": status.get("launch_command", ""),
        "playable_claim": False,
        "scene_executed": False,
        "av_human_verified": False,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
