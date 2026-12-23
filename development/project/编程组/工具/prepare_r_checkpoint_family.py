#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Derive a restore/continue ready card from a real RNP checkpoint header.

This is the whole-family binding step: checkpoint path/native, capture_run,
active bundle/source sha/source key, wait/resume offsets, and the target
fields are read from the checkpoint's own meta/session/active/view rows.  The
base card/recipe/wrapper only supplies the already-published runner, overlay
entry and capture evidence layout; every source/checkpoint binding value is
overwritten from the input checkpoint.  No game process is started here.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(r"E:\ZCode Workspace\Galgame")
E = ROOT / "子代理工作区" / "ISSUE-20261011-02" / "dispatch-20261103-thread148-r-m1-luna-liveframe" / "nearpoint-canonical-runtime-04"
D = pathlib.Path(r"D:\E盘暂存\codex借用\子代理工作区\ISSUE-20261011-02\dispatch-20261103-thread148-r-m1-luna-liveframe\nearpoint-canonical-runtime-04")
H3_E = ROOT / "子代理工作区" / "ISSUE-20261011-02" / "dispatch-20261103-thread148-r-m1-luna-liveframe" / "nearpoint-state-media-canonical-03"
H3_D = pathlib.Path(r"D:\E盘暂存\codex借用\子代理工作区\ISSUE-20261011-02\dispatch-20261103-thread148-r-m1-luna-liveframe\nearpoint-state-media-canonical-03")
BASE_E = H3_E / "attempts" / "continue-post10-01"
BASE_D = H3_D / "attempts" / "continue-post10-01"
BASE_CARD = BASE_E / "ready-continue-post10-01-14614.json"
BASE_RECIPE = BASE_E / "recipe" / "continue-post10-01-14614.json"
BASE_WRAP = BASE_E / "startup" / "continue-post10-01-14614.tjs"

ATT_E = E / "attempts" / "restore-14614-r3-11"
ATT_D = D / "attempts" / "restore-14614-r3-11"
OVERLAY = D / "candidate-overlay-34"
GAME = OVERLAY / "game"
NEW_CARD = ATT_E / "ready-restore-14614-r3-11.json"
NEW_RECIPE = ATT_E / "recipe" / "restore-14614-r3-11.json"
NEW_WRAP = ATT_E / "startup" / "restore-14614-r3-11.tjs"
NEW_OUT = ATT_D / "runs" / "restore-14614-r3-11"
NEW_CAP = ATT_D / "restore-14614-r3-11-capture"
POST = NEW_OUT / "rnp_checkpoint_post_14614.txt"
BINDING = ATT_E / "family-binding.json"
MANIFEST = E / "manifest" / "overlay-34.json"
LABEL = "restore-14614-r3-11"
CHAIN = ""
CHAIN_END = 0
CONTINUE_WAIT_RESUME = 0
TIMEOUT = 900
INTERVAL = 600


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def read_json(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def write_json(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_cp(p):
    meta, session, active, views = {}, {}, {}, []
    ext_count = 0
    ext_tags = {}
    with p.open("r", encoding="utf-16") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if line.startswith("meta|"):
                for part in line.split("|")[1:]:
                    if "=" in part:
                        k, v = part.split("=", 1)
                        meta[k] = v
            elif line.startswith("session|"):
                for part in line.split("|")[1:]:
                    if "=" in part:
                        k, v = part.split("=", 1)
                        session[k] = v
            elif line.startswith("active|"):
                for part in line.split("|")[1:]:
                    if "=" in part:
                        k, v = part.split("=", 1)
                        active[k] = v
            elif line.startswith("view|"):
                row = {}
                for part in line.split("|")[1:]:
                    if "=" in part:
                        k, v = part.split("=", 1)
                        row[k] = v
                views.append(row)
            elif line.startswith("ext_line|"):
                ext_count += 1
                raw = line[len("ext_line|line="):] if line.startswith("ext_line|line=") else ""
                # The extension line is escaped by the checkpoint writer.
                try:
                    import urllib.parse
                    decoded = urllib.parse.unquote(raw)
                except Exception:
                    decoded = raw
                tag = decoded.split("|", 1)[0]
                ext_tags[tag] = ext_tags.get(tag, 0) + 1
    return meta, session, active, views, ext_count, ext_tags


def cfg_quote(s):
    return "'" + str(s).replace("\\", "/").replace("'", "\\'") + "'"


def cfg_int(n):
    return str(int(n))


def patch_cfg(text, key, value):
    pat = re.compile(r"(?m)^(\s*" + re.escape(key) + r"\s*:\s*)(?:'[^']*'|\"[^\"]*\"|[^,\n]+)")
    new, n = pat.subn(lambda m: m.group(1) + value, text, count=1)
    if n != 1:
        raise SystemExit(f"config field not found exactly once: {key}")
    return new


def set_cfg_field_after(text, anchor, key, value):
    field = re.compile(r"(?m)^\s*" + re.escape(key) + r"\s*:")
    count = len(list(field.finditer(text)))
    if count == 1:
        return patch_cfg(text, key, value)
    if count != 0:
        raise SystemExit(f"config field not unique: {key}")
    pat = re.compile(r"(?m)^([ \t]*" + re.escape(anchor) + r"\s*:[^\r\n]*)(\r?\n)")
    matches = list(pat.finditer(text))
    if len(matches) != 1:
        raise SystemExit(f"config anchor not unique: {anchor}")
    match = matches[0]
    indent = re.match(r"[ \t]*", match.group(1)).group(0)
    inserted = match.group(1) + match.group(2) + indent + key + ":" + value + "," + match.group(2)
    return text[:match.start()] + inserted + text[match.end():]


def bind_k09_candidate_root(boot_path, game_dir):
    boot_path = pathlib.Path(boot_path)
    game_dir = pathlib.Path(game_dir).expanduser().resolve()
    if not boot_path.is_file():
        raise SystemExit(f"K09 loader missing: {boot_path}")
    raw = boot_path.read_bytes()
    bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    text = raw[len(bom):].decode("utf-8")
    pattern = re.compile(
        r"(?m)^([ \t]*var[ \t]+K09BuildCandidateRoot[ \t]*=[ \t]*)"
        r"(?:'[^'\r\n]*'|\"[^\"\r\n]*\")([ \t]*;[ \t]*)(\r?)$"
    )
    matches = list(pattern.finditer(text))
    if len(matches) != 1:
        raise SystemExit(
            f"K09BuildCandidateRoot assignment must occur exactly once: {boot_path} count={len(matches)}")
    module_root = game_dir.as_posix().rstrip("/") + "/"
    rebound = pattern.sub(
        lambda m: m.group(1) + cfg_quote(module_root) + m.group(2) + m.group(3),
        text, count=1)
    if rebound != text:
        boot_path.write_bytes(bom + rebound.encode("utf-8"))
    check = re.compile(
        r"(?m)^[ \t]*var[ \t]+K09BuildCandidateRoot[ \t]*=[ \t]*"
        + re.escape(cfg_quote(module_root)) + r"[ \t]*;[ \t]*\r?$")
    if len(list(check.finditer(boot_path.read_bytes()[len(bom):].decode("utf-8")))) != 1:
        raise SystemExit("K09 loader root did not bind to this candidate game directory")
    return module_root


def k09_build_module_names(boot_path):
    boot_path = pathlib.Path(boot_path)
    text = boot_path.read_text(encoding="utf-8-sig")
    match = re.search(
        r"(?ms)^[ \t]*var[ \t]+K09BuildModules[ \t]*=[ \t]*\[(.*?)\][ \t]*;",
        text)
    if match is None:
        raise SystemExit(f"K09BuildModules literal list missing: {boot_path}")
    quoted = re.compile(r"'([^'\r\n]*)'|\"([^\"\r\n]*)\"")
    names = [single if single != "" else double for single, double in quoted.findall(match.group(1))]
    residual = quoted.sub("", match.group(1)).strip(" \t\r\n,")
    if residual or not names or len(names) != len(set(names)):
        raise SystemExit(f"K09BuildModules must be a non-empty unique literal list: {boot_path}")
    if any(pathlib.Path(name).name != name or name in ("", ".", "..") for name in names):
        raise SystemExit(f"K09BuildModules contains a non-local module name: {boot_path}")
    return names


def k09_build_direct_targets(boot_path):
    boot_path = pathlib.Path(boot_path)
    text = boot_path.read_text(encoding="utf-8-sig")
    names = []
    for field in ("K09BuildBundleTarget", "K09BuildInitTarget", "K09BuildServiceTarget"):
        match = re.search(
            r"(?m)^[ \t]*var[ \t]+" + re.escape(field) + r"[ \t]*=[ \t]*(?:'([^'\r\n]*)'|\"([^\"\r\n]*)\")[ \t]*;",
            text)
        if match is None:
            raise SystemExit(f"K09 loader target literal missing: {boot_path} {field}")
        name = match.group(1) if match.group(1) is not None else match.group(2)
        if name and (pathlib.Path(name).name != name or name in (".", "..")):
            raise SystemExit(f"K09 loader target is not local to its candidate root: {boot_path} {field}={name}")
        if name:
            names.append(name)
    return names


def set_arg(cmd, flag, value):
    out = list(cmd)
    if flag in out:
        i = out.index(flag)
        if i + 1 < len(out):
            out[i + 1] = value
        else:
            out.append(value)
    else:
        out.extend([flag, value])
    return out


def parse_cli():
    parser = argparse.ArgumentParser(description=(
        "148/216 checkpoint-family restore-card helper. Generation logic derives "
        "checkpoint/source/wait/target bindings from the input checkpoint; all "
        "caller-owned template, overlay and output paths are explicit (no private H default)."))
    parser.add_argument("checkpoint")
    parser.add_argument("--attempt-e", required=True,
                        help="caller-owned E/H attempt root for card/recipe/wrapper/binding")
    parser.add_argument("--attempt-d", required=True,
                        help="caller-owned D attempt root for runs/capture")
    parser.add_argument("--manifest", required=True,
                        help="caller-owned overlay manifest path")
    parser.add_argument("--overlay", required=True,
                        help="caller-owned candidate overlay root (contains game/)")
    parser.add_argument("--base-card", required=True,
                        help="published base ready card template (not this attempt)")
    parser.add_argument("--base-recipe", required=True,
                        help="published base recipe template (not this attempt)")
    parser.add_argument("--base-wrapper", required=True,
                        help="published base startup wrapper template (not this attempt)")
    parser.add_argument("--label", default=LABEL)
    parser.add_argument("--chain", default=CHAIN)
    parser.add_argument("--chain-end", type=int, default=CHAIN_END)
    parser.add_argument("--continue-wait-resume-offset", type=int, default=CONTINUE_WAIT_RESUME,
                        help="observed natural resume cursor paired with --chain-end")
    parser.add_argument("--timeout", type=int, default=TIMEOUT)
    parser.add_argument("--interval", type=float, default=INTERVAL)
    post_readback = parser.add_mutually_exclusive_group()
    post_readback.add_argument("--post-restore-summary", dest="post_restore_summary",
                               action="store_true", default=True,
                               help="write the existing compact post-readback (default)")
    post_readback.add_argument("--post-restore-full-checkpoint", dest="post_restore_summary",
                               action="store_false",
                               help="write a full post-restore checkpoint instead of the compact readback")
    parser.add_argument("--continue-capture-summary", choices=("0", "1"), default="0",
                        help="set RNP continue checkpoint summary mode; 0 writes a full checkpoint (default)")
    parser.add_argument("--runtime-exe", type=pathlib.Path,
                        help="exact runtime executable used by the prior accepted product run")
    parser.add_argument("--ram-gate-mib", type=int, default=None,
                        help="run-specific free-RAM admission gate; default is derived from the measured R working set")
    return parser.parse_args()


def main():
    global ATT_E, ATT_D, MANIFEST, LABEL, NEW_CARD, NEW_RECIPE, NEW_WRAP, NEW_OUT, NEW_CAP
    global POST, BINDING, CHAIN, CHAIN_END, CONTINUE_WAIT_RESUME, TIMEOUT, INTERVAL
    global BASE_CARD, BASE_RECIPE, BASE_WRAP, OVERLAY, GAME
    args = parse_cli()
    ATT_E = pathlib.Path(args.attempt_e).expanduser().resolve()
    ATT_D = pathlib.Path(args.attempt_d).expanduser().resolve()
    MANIFEST = pathlib.Path(args.manifest).expanduser().resolve()
    OVERLAY = pathlib.Path(args.overlay).expanduser().resolve()
    GAME = OVERLAY / "game"
    BASE_CARD = pathlib.Path(args.base_card).expanduser().resolve()
    BASE_RECIPE = pathlib.Path(args.base_recipe).expanduser().resolve()
    BASE_WRAP = pathlib.Path(args.base_wrapper).expanduser().resolve()
    LABEL = args.label
    NEW_CARD = ATT_E / ("ready-" + LABEL + ".json")
    NEW_RECIPE = ATT_E / "recipe" / (LABEL + ".json")
    NEW_WRAP = ATT_E / "startup" / (LABEL + ".tjs")
    NEW_OUT = ATT_D / "runs" / LABEL
    NEW_CAP = ATT_D / (LABEL + "-capture")
    post_summary = 1 if args.post_restore_summary else 0
    continue_summary = int(args.continue_capture_summary)
    post_output_prefix = "rnp_post_readback_" if post_summary else "rnp_checkpoint_post_"
    POST = NEW_OUT / (post_output_prefix + LABEL + ".txt")
    BINDING = ATT_E / "family-binding.json"
    CHAIN = args.chain
    CHAIN_END = args.chain_end
    CONTINUE_WAIT_RESUME = args.continue_wait_resume_offset
    TIMEOUT = args.timeout
    INTERVAL = args.interval
    cp_arg = args.checkpoint
    cp = pathlib.Path(cp_arg).expanduser().resolve()
    if not cp.is_file():
        raise SystemExit(f"checkpoint missing: {cp}")
    meta, session, active, views, ext_count, ext_tags = parse_cp(cp)
    required = ("bundle_id", "source_sha256", "active_source_key", "cursor_offset",
                "wait_source_offset", "wait_resume_offset", "capture_run",
                "extension_line_count", "view_count", "memory_domain_count")
    missing = [k for k in required if not meta.get(k)]
    if missing:
        raise SystemExit("checkpoint meta missing: " + ",".join(missing))
    bundle = meta["bundle_id"]
    source_sha = meta["source_sha256"].lower()
    key = meta["active_source_key"]
    expected_key = bundle + "@" + source_sha
    if key != expected_key:
        raise SystemExit(f"canonical source key mismatch: {key} != {expected_key}")
    if session.get("active_source_key") != key or active.get("source_key") != key:
        raise SystemExit("session/active source key does not agree with meta")
    wait_off = int(meta["wait_source_offset"])
    resume_off = int(meta["wait_resume_offset"])
    cursor = int(meta["cursor_offset"])
    if wait_off <= 0 or resume_off <= 0 or cursor != wait_off:
        raise SystemExit(f"non-canonical wait/cursor: cursor={cursor} wait={wait_off} resume={resume_off}")
    if int(meta["extension_line_count"]) != ext_count:
        raise SystemExit(f"extension count mismatch: meta={meta['extension_line_count']} actual={ext_count}")
    active_views = [v for v in views if v.get("source_key") == key]
    if len(active_views) != 1:
        raise SystemExit(f"active view count={len(active_views)} for {key}")
    active_view = active_views[0]
    if int(active_view.get("cursor_offset", -1)) != cursor:
        raise SystemExit("active view cursor does not agree with meta")

    cp_text = cp.as_posix()
    cp_uri = "file:///" + cp.as_posix().lstrip("/")
    run_receipt = cp.parent / "run-receipt.json"
    capture_card = H3_E / "attempts" / "continue-post11-01" / "ready-continue-post11-01-14614-14744.json"

    for p in (ATT_E / "recipe", ATT_E / "startup", NEW_OUT.parent):
        p.mkdir(parents=True, exist_ok=True)
    # The K09 loader is a runtime input: its generated module root must be this
    # caller-owned per-attempt overlay, not the root from the copied template.
    # The output manifest and recipe pins below read the rebound bytes.
    k09_module_root = bind_k09_candidate_root(GAME / "k09_boot.tjs", GAME)
    k09_module_names = k09_build_module_names(GAME / "k09_boot.tjs")
    k09_direct_names = k09_build_direct_targets(GAME / "k09_boot.tjs")
    file_pins = {}
    for name in ("k09_boot.tjs", "r_nearpoint_retest.tjs", "r_scene_save_restore.tjs",
                 "r_media_object_state.tjs", "r_scene_route_state.tjs",
                 "r_live_record_dispatch_high.tjs", "r_handler76_native.tjs", "ui_boot.tjs"):
        file_pins[name] = {
            "path": str(GAME / name),
            "sha256": sha(GAME / name),
            "bytes": (GAME / name).stat().st_size,
        }
    write_json(MANIFEST, {
        "schema": "r-candidate-overlay/1",
        "created_local": now(),
        "root": str(OVERLAY),
        "game": str(GAME),
        "base_candidate": str(D / "candidate-overlay-23"),
        "files": file_pins,
        "binding": "overlay-24 boot/module/core/r3 real copies; other files hardlinked",
        "note": "manifest generated for the restored 14614 checkpoint attempt; not a formal promotion",
    })

    recipe = read_json(BASE_RECIPE)
    independent_readback_before_continue = str(
        recipe["nearpoint"]["independent_readback_before_continue"])

    # Patch the already-published restore/continue wrapper; every binding value
    # is taken from the input checkpoint, not from the template checkpoint.
    wrap = BASE_WRAP.read_text(encoding="utf-8")
    wrap = patch_cfg(wrap, "run_label", cfg_quote(LABEL))
    wrap = patch_cfg(wrap, "checkpoint_storage", cfg_quote(cp_text))
    wrap = patch_cfg(wrap, "checkpoint_native", cfg_quote(cp_uri))
    wrap = patch_cfg(wrap, "capture_run", cfg_quote(meta["capture_run"]))
    wrap = patch_cfg(wrap, "expected_capture_run", cfg_quote(meta["capture_run"]))
    wrap = patch_cfg(wrap, "target_wait_offset", cfg_int(wait_off))
    wrap = patch_cfg(wrap, "target_wait_resume_offset", cfg_int(resume_off))
    wrap = patch_cfg(wrap, "target_bundle_id", cfg_quote(bundle))
    wrap = patch_cfg(wrap, "target_source_sha256", cfg_quote(source_sha))
    wrap = patch_cfg(wrap, "target_source_key", cfg_quote(key))
    wrap = patch_cfg(wrap, "continue_chain", cfg_quote(CHAIN))
    wrap = patch_cfg(wrap, "continue_to_offset", cfg_int(CHAIN_END))
    wrap = patch_cfg(wrap, "continue_wait_resume_offset", cfg_int(CONTINUE_WAIT_RESUME))
    wrap = patch_cfg(wrap, "continue_checkpoint_prefix", cfg_quote((NEW_OUT / "chain").as_posix()))
    wrap = patch_cfg(wrap, "continue_capture_prefix", cfg_quote(LABEL))
    wrap = patch_cfg(wrap, "post_restore_checkpoint", cfg_quote(POST.as_posix()))
    wrap = patch_cfg(wrap, "post_restore_checkpoint_native", cfg_quote("file:///" + POST.as_posix().lstrip("/")))
    wrap = set_cfg_field_after(wrap, "post_restore_checkpoint_native", "post_restore_summary", cfg_int(post_summary))
    wrap = set_cfg_field_after(wrap, "post_restore_summary", "continue_capture_summary", cfg_int(continue_summary))
    wrap = set_cfg_field_after(
        wrap, "continue_capture_summary", "independent_readback_before_continue",
        cfg_quote(independent_readback_before_continue))
    if cp_text not in wrap or key not in wrap:
        raise SystemExit("wrapper binding assertion failed")
    if not re.search(r"(?m)^\s*post_restore_summary\s*:\s*" + str(post_summary) + r"\s*,?\s*$", wrap):
        raise SystemExit("wrapper post_restore_summary binding assertion failed")
    if not re.search(r"(?m)^\s*continue_capture_summary\s*:\s*" + str(continue_summary) + r"\s*,?\s*$", wrap):
        raise SystemExit("wrapper continue_capture_summary binding assertion failed")
    if "independent_readback_before_continue:" + cfg_quote(independent_readback_before_continue) not in wrap:
        raise SystemExit("wrapper independent_readback_before_continue binding assertion failed")
    for bad in ("continuation-04-9236", "restore-post-04", "v3-normal-05", "target_wait_offset:9236"):
        if bad in wrap:
            raise SystemExit("carried/template binding remains in wrapper: " + bad)
    NEW_WRAP.write_text(wrap, encoding="utf-8", newline="\n")

    runtime_exe = (args.runtime_exe or pathlib.Path(recipe.get("runtime_exe", "")))
    runtime_exe = runtime_exe.expanduser().resolve()
    if not runtime_exe.is_file():
        raise SystemExit(f"runtime executable missing: {runtime_exe}")
    runtime_sha = sha(runtime_exe)
    expected_runtime_sha = str(recipe.get("runtime_expected_sha256", "")).lower()
    if expected_runtime_sha and runtime_sha.lower() != expected_runtime_sha:
        raise SystemExit(
            f"runtime executable hash mismatch: {runtime_exe} has {runtime_sha}, expected {expected_runtime_sha}"
        )
    recipe["runtime_exe"] = str(runtime_exe)
    recipe["created_at"] = now()
    recipe["purpose"] = (
        "Fresh restore from the real 14614 cross-source checkpoint, then continue only at "
        "actual RNP-owned text waits until the observed 14900/14912 boundary and write its "
        "full checkpoint. All source bindings are derived from the input checkpoint; this "
        "run stops at the new capture and does not claim a later handler76 invocation."
    )
    if post_summary:
        recipe["purpose"] += (
            " The post-restore structural/media output is the existing compact readback; "
            "persisted memory value comparison is separately emitted as .independent."
        )
    recipe["run_root"] = str(NEW_OUT.parent)
    recipe["startup"] = str(NEW_WRAP)
    recipe["capture"]["evidence_root"] = str(NEW_CAP)
    capture_stage_run_ids = {}
    for stage in ("startup", "body", "scene", "checkpoint", "final"):
        run_id = LABEL + "-" + stage
        recipe["capture"][stage + "_run_id"] = run_id
        capture_stage_run_ids[stage] = run_id
    recipe["capture"]["window_capture_mode"] = "external_wgc_one_shot"
    recipe["capture"]["wgc_module_path"] = str(
        ROOT / "子代理工作区" / "ISSUE-20261011-02" / "dispatch-20261104-thread195-owned-window-capture"
        / "rev6-one-shot-wgc-entry-195" / "capture_owned_window_wgc_195.mjs")
    recipe["capture"]["wgc_module_sha256"] = "0266217d8b2a49b30125df6107dc59f79660ec66385ed0e16f82cde7b6553a94"
    recipe["capture"]["wgc_preflight_path"] = str(
        ROOT / "子代理工作区" / "ISSUE-20261011-02" / "dispatch-20261104-thread200-r-window-presentation"
        / "tools" / "r200_owned_window_preflight.py")
    recipe["capture"]["wgc_preflight_sha256"] = "9206c94fe1571cb2db96565ef968a8ebaa6396200345b0411577f70d24a6fa5f"
    recipe["capture"]["wgc_policy"] = "fresh-H200-visible-unoccluded-then-single-H195-call; exact PID+creation FILETIME+HWND"
    np = recipe["nearpoint"]
    np["checkpoint_storage"] = cp_text
    np["checkpoint_native"] = cp_uri
    np["capture_run"] = meta["capture_run"]
    np["expected_capture_run"] = meta["capture_run"]
    np["target_wait_offset"] = wait_off
    np["target_wait_resume_offset"] = resume_off
    np["target_bundle_id"] = bundle
    np["target_source_sha256"] = source_sha
    np["target_source_key"] = key
    np["root_source_sha256"] = meta.get("root_source_sha256", "")
    np["run_label"] = LABEL
    np["continue_chain"] = CHAIN
    np["continue_to_offset"] = CHAIN_END
    np["continue_wait_resume_offset"] = CONTINUE_WAIT_RESUME
    np["continue_checkpoint_prefix"] = (NEW_OUT / "chain").as_posix()
    np["continue_capture_prefix"] = LABEL
    np["post_restore_checkpoint"] = str(POST)
    np["post_restore_checkpoint_native"] = "file:///" + POST.as_posix().lstrip("/")
    np["post_restore_summary"] = post_summary
    np["independent_readback_before_continue"] = independent_readback_before_continue
    np["continue_capture_summary"] = str(continue_summary)
    np["timeout_s"] = TIMEOUT
    recipe["target_checkpoint"] = {
        "source_id": meta.get("active_source_id", ""),
        "offset": wait_off,
        "opcode": 12,
        "params": [],
        "note": "bound from checkpoint wait_source_offset and source_id; not carried from the previous restore",
    }
    recipe["timeout_s"] = TIMEOUT
    recipe["interval_s"] = INTERVAL
    recipe["rnp_continuation_owns_inputs"] = 1
    recipe["input_contract"] = {
        "owner": "RNP continuation",
        "rnp_continuation_owns_inputs": 1,
        "runner_owned_hwnd_postmessage": 0,
        "global_sendinput": 0,
        "expected_owned_hwnd_postmessage_count": 0,
    }
    recipe["restore_phase_timeout_s"] = 360
    recipe["post_continue_observation_s"] = 180
    recipe["capture_r3_restore_window"] = 0
    recipe["audio_capture"] = True
    recipe["audio_after_restore"] = True
    recipe["audio_duration"] = 10
    recipe["stop_on_rnp_result"] = 1
    recipe["phase_budget"] = {
        "restore_continue_deadline_s": 360,
        "continue_wait_capture_target_s": 30,
        "full_chain_capture_target_s": 150,
        "post_capture_observation_target_s": 45,
        "capture_settlement_s": 25,
        "post_continue_observation_s": 180,
        "total_hard_deadline_s": 600,
        "runner_enforced": ["restore_phase_timeout_s", "post_continue_observation_s", "timeout_s"],
        "basis": "R11 restore-continue=234.198s; run07 full 30.5MB checkpoint capture=102s from wait; one successful 14900 capture stops the runner before later handler76 execution.",
    }
    # Admission is selected per run. R11 observed 577 MiB peak game RSS during
    # the accepted restore workload. Add the 1536 MiB runtime floor and a 300
    # MiB margin, then round up to 100 MiB. R12's larger 2150 MiB free-memory
    # drop is retained as a separate host-pressure observation: its game RSS
    # was 407 MiB and commit 432 MiB, so the full drop is not attributed to R.
    # The caller can override this per-run estimate after reviewing current
    # free-RAM/commit trend; it is not a permanent machine threshold.
    measured_r_peak_rss_mib = 577
    measured_r_commit_peak_mib = 637
    runtime_floor = 1536
    ram_margin_mib = 300
    derived_ram_gate = ((runtime_floor + measured_r_peak_rss_mib + ram_margin_mib + 99) // 100) * 100
    ram_gate = (args.ram_gate_mib if args.ram_gate_mib is not None
                else max(int(recipe.get("ram_gate_mib", 0) or 0), derived_ram_gate))
    recipe["ram_gate_mib"] = int(ram_gate)
    recipe["ram_floor_mib"] = runtime_floor
    recipe["ram_floor_confirm_samples"] = 2
    recipe["ram_emergency_floor_mib"] = 1024
    recipe["resource_decision"] = {
        "basis_run": "1121-r-freshrestore-14614-11",
        "basis_start_free_mib": 4012,
        "basis_min_free_mib": 3386,
        "observed_drop_mib": 626,
        "observed_game_rss_peak_mib": measured_r_peak_rss_mib,
        "observed_game_commit_peak_mib": measured_r_commit_peak_mib,
        "r12_host_pressure_observation": {
            "run": "1121-r-freshrestore-14900-12",
            "elapsed_s": 43.47,
            "free_start_mib": 3630,
            "free_stop_mib": 1480,
            "free_drop_mib": 2150,
            "game_rss_mib_at_stop": 407,
            "game_commit_mib_at_stop": 432,
            "commit_headroom_mib_at_stop": 9993,
            "attribution": "host-wide drop; not attributed to the R process",
        },
        "runtime_floor_mib": 1536,
        "emergency_floor_mib": 1024,
        "floor_confirm_samples": 2,
        "start_gate_mib": int(ram_gate),
        "commit_gate_headroom_mib": int(recipe.get("ram_gate_commit_headroom_mib", 0) or 0),
        "commit_floor_headroom_mib": int(recipe.get("ram_floor_commit_headroom_mib", 0) or 0),
        "rationale": "Default gate: 1536 runtime floor + 577 observed R11 peak game RSS + 300 MiB margin = 2413 MiB, rounded to 2500. Use an immediate lane-time free-RAM/commit trend check; if free RAM is falling sharply or commit headroom is inadequate, defer regardless of the nominal gate. R12's 2150 MiB host-wide drop is recorded separately and not assigned to the game.",
    }
    recipe["candidate_root"] = str(OVERLAY)
    recipe["game"] = str(GAME)
    recipe["central_assembly"]["candidate_overlay"] = str(OVERLAY)
    recipe["central_assembly"]["core_module"] = str(GAME / "r_nearpoint_retest.tjs")
    recipe["central_assembly"]["core_module_sha256"] = sha(GAME / "r_nearpoint_retest.tjs")
    recipe["central_assembly"]["core_save_restore"] = str(GAME / "r_scene_save_restore.tjs")
    recipe["central_assembly"]["core_save_restore_sha256"] = sha(GAME / "r_scene_save_restore.tjs")
    recipe["central_assembly"]["core_route_state"] = str(GAME / "r_scene_route_state.tjs")
    recipe["central_assembly"]["core_route_state_sha256"] = sha(GAME / "r_scene_route_state.tjs")
    recipe["central_assembly"]["startup_wrapper"] = str(NEW_WRAP)
    recipe["central_assembly"]["startup_wrapper_sha256"] = sha(NEW_WRAP)
    # Bind every expected candidate file to the actual overlay bytes consumed
    # by this attempt.  Some run-specific overlay members (for example the
    # product session shim) can differ from the older base recipe template.
    for name in list(recipe.get("expected_files", {})):
        candidate_file = GAME / name
        if candidate_file.is_file():
            recipe["expected_files"][name] = sha(candidate_file)
    if not (GAME / "ui_boot.tjs").is_file():
        raise SystemExit(f"K09 entry loader missing: {GAME / 'ui_boot.tjs'}")
    recipe.setdefault("expected_files", {})["ui_boot.tjs"] = sha(GAME / "ui_boot.tjs")
    runtime_input_names = set(k09_module_names) | set(k09_direct_names) | {
        "r_nearpoint_retest.tjs", "r_media_object_state.tjs", "k09_snapshot_once.txt"
    }
    for name in sorted(runtime_input_names):
        candidate_file = GAME / name
        if not candidate_file.is_file():
            raise SystemExit(f"K09 runtime input missing from candidate root: {candidate_file}")
        recipe["expected_files"][name] = sha(candidate_file)
    recipe["central_assembly"]["handler76_dispatch"] = str(GAME / "r_live_record_dispatch_high.tjs")
    recipe["central_assembly"]["handler76_dispatch_sha256"] = sha(GAME / "r_live_record_dispatch_high.tjs")
    recipe["central_assembly"]["handler76_native"] = str(GAME / "r_handler76_native.tjs")
    recipe["central_assembly"]["handler76_native_sha256"] = sha(GAME / "r_handler76_native.tjs")
    recipe["central_assembly"]["handler76_module"] = str(GAME / "r_live_record_dispatch_high.tjs")
    recipe["central_assembly"]["handler76_sha256"] = sha(GAME / "r_live_record_dispatch_high.tjs")
    runner_path = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具" / "run_r_m1_scene.py"
    recipe["central_assembly"]["runner"] = str(runner_path)
    recipe["central_assembly"]["runner_sha256"] = sha(runner_path)
    runtime_pins = [pin for pin in recipe.get("external_expected_files", []) if pin.get("name") == "r-runtime"]
    runtime_pin = {
        "name": "r-runtime",
        "path": str(runtime_exe),
        "sha256": runtime_sha,
        "bytes": runtime_exe.stat().st_size,
    }
    if runtime_pins:
        runtime_pins[0].update(runtime_pin)
        recipe["external_expected_files"] = [
            runtime_pins[0] if pin.get("name") == "r-runtime" and index == 0 else pin
            for index, pin in enumerate(recipe["external_expected_files"])
        ]
    else:
        recipe.setdefault("external_expected_files", []).append(runtime_pin)
    loaded = dict(recipe["central_assembly"].get("loaded_candidate_hashes") or {})
    loaded.update({
        "nearpoint": sha(GAME / "r_nearpoint_retest.tjs"),
        "media": sha(GAME / "r_media_object_state.tjs"),
        "save_restore": sha(GAME / "r_scene_save_restore.tjs"),
        "route_state": sha(GAME / "r_scene_route_state.tjs"),
        "handler76": sha(GAME / "r_live_record_dispatch_high.tjs"),
        "handler76_native": sha(GAME / "r_handler76_native.tjs"),
        "startup_tjs": sha(GAME / "startup.tjs"),
        "k09_boot": sha(GAME / "k09_boot.tjs"),
        "startup_wrapper": sha(NEW_WRAP),
    })
    recipe["central_assembly"]["loaded_candidate_hashes"] = loaded
    for pin in recipe.get("external_expected_files") or []:
        if (pin.get("name") in ("r-scene-runner", "thread148-scene-runner")
                or pathlib.Path(str(pin.get("path", ""))).name == "run_r_m1_scene.py"):
            pin["path"] = str(runner_path)
            pin["sha256"] = sha(runner_path)
            pin["bytes"] = runner_path.stat().st_size
    checkpoint_pin = dict(recipe.get("external_input_pins", {}).get("checkpoint") or {})
    checkpoint_pin.update({"path": str(cp), "sha256": sha(cp), "bytes": cp.stat().st_size})
    recipe.setdefault("external_input_pins", {})["checkpoint"] = checkpoint_pin
    np["stage_role"] = "fresh restore from the real 14614 checkpoint; continue only at actual boundaries"
    np["checkpoint_only"] = 0
    np["target_chain_required"] = 1
    np["target_chain_pending"] = 1
    np["target_chain_offsets"] = [wait_off, resume_off]
    if CHAIN_END > 0:
        np["target_chain_offsets"].extend([CHAIN_END, CONTINUE_WAIT_RESUME])
    np["resume_policy"] = (
        "Restore actual wait token at %s/resume %s; after successful restore continue naturally "
        "to the first matching later wait %s/resume %s; no PC injection."
        % (wait_off, resume_off, CHAIN, CONTINUE_WAIT_RESUME)
    )
    if CHAIN_END > 0:
        natural = dict(recipe.get("natural_boundary") or {})
        natural.update({
            "expected_end_scene": meta.get("active_source_id", "S01_02A").lower(),
            "expected_end_offset": CHAIN_END,
            "expected_resume_offset": CONTINUE_WAIT_RESUME,
            "boundary_kind": "fresh_restore_followup_text_wait",
            "note": "Bound to the actual next wait/resume pair observed in the prior same-source continuation; capture is only valid if the RNP-owned continuation reaches it naturally.",
        })
        recipe["natural_boundary"] = natural
    recipe["scene"] = {
        "source_id": meta.get("active_source_id", "S01_02A"),
        "bundle_id": bundle,
        "source_path": "工程/我们没有翅膀R/语料/R版SCRIPT/s01_02a.tob",
        "source_sha256": source_sha,
        "source_size": 54284,
        "entry_offset": 1506,
        "entry_offset_basis": "S01_02A source player entry; 14614 is inside this source",
        "first_wait_offset": wait_off,
        "next_scene": {},
        "note": "active source derived from the 14614 checkpoint; next scene not asserted",
    }
    recipe["initial_state"] = {
        "origin": "real_checkpoint_restore_14614",
        "label": meta["capture_run"],
        "source_sha256": source_sha,
        "source_size": 54284,
        "entry_offset": 1506,
        "legal_initial_state": 0,
        "consumer_initial_state_complete": 0,
        "consumption_allowed": 0,
        "complete_state_payload": 0,
        "note": "checkpoint 14614 supplies the state; no newgame payload is mixed",
    }
    recipe["target_checkpoint"] = {
        "source_id": meta.get("active_source_id", "S01_02A"),
        "offset": wait_off,
        "opcode": 12,
        "params": [],
        "note": "bound from checkpoint wait_source_offset and source_id; not carried from the previous restore",
    }
    recipe["known_defects"] = [
        "14614 checkpoint is captured; this card is the fresh-restore attempt under R3 and has not run yet.",
        "The 14614 capture run continued to 15748 and blocked RECORD_DISPATCH_EXCEPTION:BLOCKED_HANDLER_ACTION_UNPROVEN (opcode76, handler 4458880). 14644/14712/14744 were not reached.",
        "A prior R83 observation at 14744 recorded FRAMEBANK_EFFECT_FAILED:EFFECT_ADAPTER_ACTIVE:1 while an effect transition was active; exact completion ordering remains unproven.",
        "Captured media fields include BGM, voice, SE and three channels; audible/visual human AV is not verified.",
        "Private child desktop name and GetAsyncKeyState isolation are unknown unless observed in the same run.",
        "No legal newgame start, natural EOF/choice, full scene, matched visual effect, or bit-exact native claim.",
    ]
    recipe["non_claims"] = [
        "14614 is captured, but this fresh restore has not run yet; no restore success is claimed before the receipt.",
        "14644/14712/14744 are requested next offsets, not evidence; the actual post-14614 frontier blocked at 15748.",
        "No M1, AV, full-route, legal-entry, or full-media playback claim.",
        "The card is ready under R3; it is not started by this generator.",
    ]
    recipe["candidate_only_patches"] = []
    recipe["promoted_formal_patches"] = []
    write_json(NEW_RECIPE, recipe)

    card = read_json(BASE_CARD)
    card["created_local"] = now()
    card["status"] = "ready"
    card["not_started"] = True
    card["run_label"] = LABEL
    card["window_s"] = TIMEOUT
    card["output"] = str(NEW_OUT)
    card["control_dir"] = str(NEW_OUT) + ".control"
    card["command"] = set_arg(card["command"], "--recipe", str(NEW_RECIPE))
    card["command"] = set_arg(card["command"], "--run", LABEL)
    card["command"] = set_arg(card["command"], "--timeout", str(TIMEOUT))
    card["command"] = set_arg(card["command"], "--interval", str(INTERVAL))
    card["command"] = set_arg(card["command"], "--capture-root", str(NEW_CAP))
    card["nearpoint"] = dict(np)
    card["post_restore_capture"] = {
        "mode": "summary" if post_summary else "full_checkpoint",
        "summary_enabled": bool(post_summary),
        "output": str(POST),
        "content_schema": "r-nearpoint-post-readback/1" if post_summary else "r-nearpoint-checkpoint/3",
        "independent_readback": str(POST) + ".independent",
        "independent_schema": "r-nearpoint-independent-readback/1",
        "sparse_unknown_bytes_remain_unknown": True,
    }
    card["continue_capture"] = {
        "mode": "summary" if continue_summary else "full_checkpoint",
        "summary_enabled": bool(continue_summary),
        "output_prefix": str(NEW_OUT / "chain"),
        "offset": CHAIN_END,
        "wait_resume_offset": CONTINUE_WAIT_RESUME,
        "content_schema": "r-nearpoint-post-readback/1" if continue_summary else "r-nearpoint-checkpoint/3",
    }
    card["precondition"] = {
        "stage1_receipt": str(run_receipt),
        "checkpoint_native": cp_text,
        "capture_handoff": str(capture_card),
        "capture_card": str(capture_card),
        "must_be": (
            "real 14614 checkpoint captured by the continuous chain; root source is "
            "s01_01a, active source is s01_02a; source key derived from its meta: " + key
        ),
    }
    card["overlay"] = {
        "manifest": str(MANIFEST),
        "manifest_sha256": sha(MANIFEST),
        "root": str(OVERLAY),
        "game": str(GAME),
        "base_candidate": str(OVERLAY),
        "base_game": str(GAME),
        "base_boot_sha256": sha(GAME / "k09_boot.tjs"),
        "overlay_boot_sha256": sha(GAME / "k09_boot.tjs"),
        "hardlinked_files": 290,
        "junction_dirs": 13,
        "binding_rule": "overlay-24; boot/module/core/r3 are real copies",
    }
    card["checkpoint"] = {
        "path": cp_text,
        "bytes": cp.stat().st_size,
        "sha256": sha(cp),
        "source_key": key,
        "wait_offset": wait_off,
        "wait_resume_offset": resume_off,
    }
    card.pop("checkpoint_9236", None)
    card["checkpoint_14614"] = dict(card["checkpoint"])
    card["request"] = (
        "fresh restore from the real 14614 cross-source checkpoint "
        "(s01_02a-4a576a27525c@4a576...245be), then naturally capture the observed "
        "14900/14912 wait as a full checkpoint; use the explicit default-desktop owned window "
        "with non-activating show; pending stage tickets are not WGC captures; no carried target"
    )
    card["blocked_by"] = (
        "Awaiting the next one-run resource lane after the currently owned OTV window releases. "
        "The generator does not start a process. The 14900 checkpoint is the target; "
        "this run does not claim handler76 consumption."
    )
    ctl = str(NEW_OUT) + ".control"
    card["owned_terminal"] = {
        "runner_owned": ctl + "\\owned-process.json",
        "game_owned_process": str(NEW_OUT) + "\\owned-process.json",
        "runner_receipt": str(NEW_OUT) + "\\run-receipt.json",
        "terminal_receipt": ctl + "\\terminal-receipt.json",
    }
    card["candidate"] = str(GAME)
    card["candidate_base"] = str(OVERLAY)
    card["production_assembly"] = str(ATT_E)
    card["window"] = {
        "duration_s": TIMEOUT,
        "wait_cap_s": TIMEOUT,
        "audio_on": 1,
        "hidden_helper": True,
        "no_new_watcher": True,
        "desktop": "default",
        "activation_policy": "SW_SHOWNOACTIVATE; no SetForegroundWindow/BringWindowToTop",
        "window_capture_mode": "external_wgc_one_shot",
        "window_capture_contract": (
            "runner emits pending tickets for the listed stages; pending tickets are not captures; "
            "each claimed WGC frame needs "
            "an external fresh H200 preflight and matching H195 receipt for exact PID+creation FILETIME+HWND"
        ),
        "capture_stage_run_ids": capture_stage_run_ids,
        "audio_capture_seconds": 10,
        "capture_settlement_s": 25,
    }
    card["resource_budget"]["timeout_s"] = TIMEOUT
    card["resource_budget"]["runner_hard_gate_mib"] = int(ram_gate)
    card["resource_budget"]["runtime_floor_mib"] = 1536
    card["resource_budget"]["runtime_floor_confirm_samples"] = 2
    card["resource_budget"]["emergency_floor_mib"] = 1024
    card["resource_budget"]["commit_gate_headroom_mib"] = int(recipe.get("ram_gate_commit_headroom_mib", 0) or 0)
    card["resource_budget"]["commit_floor_headroom_mib"] = int(recipe.get("ram_floor_commit_headroom_mib", 0) or 0)
    card["resource_budget"]["restore_phase_timeout_s"] = 360
    card["resource_budget"]["post_continue_observation_s"] = 180
    card["resource_budget"]["total_hard_deadline_s"] = TIMEOUT
    card["resource_budget"]["audio_capture"] = True
    card["resource_budget"]["audio_capture_seconds"] = 10
    card["resource_budget"]["no_default_fallback"] = True
    card["resource_budget"]["resource_basis"] = recipe["resource_decision"]
    card["executor"]["command"] = [
        "E:\\Tools\\Python\\python.exe", "-B",
        "-X", "utf8",
        "E:\\ZCode Workspace\\Galgame\\工程\\我们没有翅膀——格雷塔迦露德与柳木原\\编程组\\工具\\run_r_m1_scene.py",
        "--recipe", str(NEW_RECIPE), "--run", LABEL, "--timeout", str(TIMEOUT),
        "--desktop", "default", "--require-clean-machine",
        "--audio-capture", "--audio-after-restore", "--audio-duration", "10",
    ]
    card["command"] = list(card["executor"]["command"])
    card["runner_pin"] = {
        "path": str(runner_path),
        "sha256": sha(runner_path),
        "bytes": runner_path.stat().st_size,
    }
    if CHAIN or CHAIN_END > 0:
        restore_signal = (
            "restore: [RNP][RESTORE_CONTINUE] ok=1 path=" + cp_text
            + " capture_run=" + meta["capture_run"]
            + " offset=" + str(cursor)
            + " wait_resume=" + str(resume_off)
            + " chain=" + CHAIN
            + " first=" + (CHAIN.split(",")[0] if CHAIN else "")
            + " post_capture=1"
        )
    else:
        restore_signal = (
            "restore: [RNP][RESTORE] ok=1 path=" + cp_text
            + " capture_run=" + meta["capture_run"]
            + " offset=" + str(cursor)
            + " wait_offset=" + str(wait_off)
            + " wait_resume=" + str(resume_off)
            + " restored_domains=" + str(meta.get("memory_domain_count", ""))
            + " views=" + str(len(views))
            + " active_source_key=" + key
        )
    card["success_signals"] = [
        ("post restore: [RNP][POST_RESTORE_READBACK] summary=1; the structural/media summary is separate from "
         "the value-by-value .independent result." if post_summary else "post restore: full checkpoint output is requested."),
        restore_signal,
        "media: [RNP][R3_RESTORE] present=1 audio_rows=3 channels=3 and the post-restore extension readback contains "
        "the three real media rows; BGM/voice/SE fields must be real, not API-only claims.",
        "continue: only a real [RNP][CAPTURE] after the 14900/14912 natural wait with full chain-014900 output; "
        "the 14614 source checkpoint is already captured.",
        "window: pending stage tickets are not captures; any claimed WGC frame needs a fresh H200 preflight and H195 receipt "
        "matching PID+creation FILETIME+HWND and unobscured visibility.",
        "audio: same-run process-loopback is complete only with 10s captured while exact target identity remains alive.",
        "typed failure: any restore mismatch must carry RNP code/detail; no previous target carry or global input.",
    ]
    card["must_not"] = [
        "do not use SendInput, keybd_event, global hooks, SwitchDesktop, or any input beyond the RNP-owned continuation; "
        "window capture is limited to the fixed H200/H195 one-shot contract",
        "do not use old v2 core/save c5ba/1f065/arch03 boot root; no old R101/A07 revival",
        "do not hardcode resume 6584; restore must use the 14614 checkpoint actual wait_resume 14626",
        "do not zero-fill sparse unknown, merge distinct memory domains, or drop world aliases",
        "do not substitute another checkpoint/source key or carry the previous target into 14614",
        "do not claim a 14900 checkpoint without actual chain capture; do not claim handler76 was consumed; do not fabricate media/AV",
        "do not lower profile gates, add 6GB/clean-machine gate, or auto-retry",
        "do not rewrite this card after scheduling",
    ]
    card["non_claims"] = [
        "14614 checkpoint is captured and media rows are present, but a fresh restore of it has not run.",
        "The 14900/14912 checkpoint and later handler76 invocation are not established until this new run produces them; R11's handler error is not a successful invocation.",
        "The compact post-readback is not the independent persisted-value comparison; unobserved sparse bytes remain unknown." if post_summary else "",
        "No M1, AV, full route, legal newgame start, or audible/visual media pass is claimed.",
        "The card is ready under R3; it is not started by this generator.",
    ]
    card["non_claims"] = [item for item in card["non_claims"] if item]
    card["scope"] = {
        "checkpoint_14614_captured": 1,
        "checkpoint_only": 0,
        "target_chain_required": 1,
        "target_chain_pending": 1,
        "target_chain_offsets": [wait_off, resume_off, CHAIN_END, CONTINUE_WAIT_RESUME],
        "not_claimed": [
            "fresh restore 14614",
            "natural full checkpoint at 14900/14912",
            "handler76 invocation at 15748",
            "full media playback",
            "M1/AV/full route",
        ],
    }
    base_frozen = card.get("frozen", {})
    card["frozen"] = {
        "overlay_boot_base": base_frozen.get("overlay_boot_base", {}),
        "overlay_boot_runtime": file_pins["k09_boot.tjs"],
        "candidate_module": file_pins["r_nearpoint_retest.tjs"],
        "candidate_save_restore": file_pins["r_scene_save_restore.tjs"],
        "candidate_route_state": file_pins["r_scene_route_state.tjs"],
        "candidate_handler76_dispatch": file_pins["r_live_record_dispatch_high.tjs"],
        "candidate_handler76_native": file_pins["r_handler76_native.tjs"],
        "candidate_wrapper_restore": {
            "path": str(NEW_WRAP), "sha256": sha(NEW_WRAP), "bytes": NEW_WRAP.stat().st_size,
        },
        "candidate_wrapper_capture": {},
        "g_save_restore": base_frozen.get("g_save_restore", {}),
        "g_route_state": base_frozen.get("g_route_state", {}),
        "builder_provenance": base_frozen.get("builder_provenance", {}),
    }
    card["frozen"]["runtime"] = {
        "path": str(runtime_exe), "sha256": runtime_sha, "bytes": runtime_exe.stat().st_size,
    }
    iface = dict(card.get("interface", {}))
    iface["core_candidate"] = str(GAME)
    iface["target_source"] = {
        "bundle_id": bundle,
        "source_key": key,
        "source_sha256": source_sha,
        "wait_offset": wait_off,
        "resume_policy": "captured actual " + str(resume_off),
        "fault_required": 0,
    }
    iface["actual_restore_proven"] = 0
    iface["target_chain_proven"] = 0
    iface["private_actual_observed"] = 0
    card["interface"] = iface
    card["prepared_input_not_used"] = {
        "note": "not used; this card is derived from the real 14614 checkpoint chain-014614.txt",
    }
    card["input_contract"] = {
        "owner": "RNP continuation",
        "rnp_continuation_owns_inputs": 1,
        "runner_owned_hwnd_postmessage": 0,
        "global_sendinput": 0,
        "expected_owned_hwnd_postmessage_count": 0,
    }
    card["same_source_attempt"] = {
        "attempt_id": LABEL,
        "source_capture_card_sha256": sha(capture_card),
        "source_restore_card_sha256": "",
        "source_business_input_sha256": "",
        "new_attempt": 1,
        "old_attempt_result": "not reused; 14614 checkpoint was captured by continue-post11-01",
    }
    card["snapshot_manifest_path"] = str(BINDING)
    card["overlay"]["manifest"] = str(MANIFEST)
    card["overlay"]["manifest_sha256"] = sha(MANIFEST)
    if not (
        recipe["runtime_exe"] == card["frozen"]["runtime"]["path"]
        and recipe["run_root"] == str(NEW_OUT.parent)
        and recipe["startup"] == str(NEW_WRAP)
        and recipe["capture"]["evidence_root"] == str(NEW_CAP)
        and recipe["candidate_root"] == str(OVERLAY)
        and recipe["game"] == str(GAME)
        and k09_module_root == GAME.resolve().as_posix().rstrip("/") + "/"
        and file_pins["k09_boot.tjs"]["sha256"] == recipe["expected_files"]["k09_boot.tjs"]
        and file_pins["ui_boot.tjs"]["sha256"] == recipe["expected_files"]["ui_boot.tjs"]
        and recipe["central_assembly"]["candidate_overlay"] == str(OVERLAY)
        and card["overlay"]["root"] == str(OVERLAY)
        and card["overlay"]["game"] == str(GAME)
        and card["candidate"] == str(GAME)
        and card["production_assembly"] == str(ATT_E)
        and recipe["nearpoint"]["checkpoint_storage"] == cp_text
        and recipe["nearpoint"]["checkpoint_native"] == cp_uri
        and recipe["rnp_continuation_owns_inputs"] == 1
        and recipe["input_contract"]["rnp_continuation_owns_inputs"] == 1
        and recipe["input_contract"]["runner_owned_hwnd_postmessage"] == 0
        and recipe["input_contract"]["global_sendinput"] == 0
        and card["input_contract"]["rnp_continuation_owns_inputs"] == 1
        and card["window"]["capture_stage_run_ids"] == capture_stage_run_ids
        and card["window"]["window_capture_mode"] == recipe["capture"]["window_capture_mode"]
        and recipe["nearpoint"]["post_restore_summary"] == post_summary
        and recipe["nearpoint"]["independent_readback_before_continue"] == independent_readback_before_continue
        and recipe["nearpoint"]["continue_capture_summary"] == str(continue_summary)
        and card["executor"]["command"][card["executor"]["command"].index("--recipe") + 1] == str(NEW_RECIPE)
        and card["executor"]["command"][card["executor"]["command"].index("--run") + 1] == LABEL
    ):
        raise SystemExit("generated case contract mismatch: runtime, roots, continuation, capture, or summaries diverged")
    write_json(NEW_CARD, card)

    binding = {
        "schema": "r-nearpoint-family-binding/1",
        "created_local": now(),
        "checkpoint": {
            "path": cp_text,
            "bytes": cp.stat().st_size,
            "sha256": sha(cp),
            "meta": {k: meta.get(k, "") for k in sorted(meta)},
            "view_count": len(views),
            "active_view": active_view,
            "ext_line_count": ext_count,
            "ext_tags": ext_tags,
        },
        "derived": {
            "bundle_id": bundle,
            "source_sha256": source_sha,
            "source_key": key,
            "cursor_offset": cursor,
            "wait_offset": wait_off,
            "wait_resume_offset": resume_off,
            "capture_run": meta["capture_run"],
            "run_label": LABEL,
            "post_restore_summary": post_summary,
        },
        "post_restore_summary": post_summary,
        "post_restore_output": str(POST),
        "post_restore_output_schema": "r-nearpoint-post-readback/1" if post_summary else "r-nearpoint-checkpoint/3",
        "independent_readback_path": str(POST) + ".independent",
        "independent_readback_schema": "r-nearpoint-independent-readback/1",
        "derivation_checks": {
            "canonical_key_matches_bundle_and_sha": True,
            "session_active_key_matches": True,
            "active_row_matches": True,
            "active_view_matches": True,
            "extension_count_matches": True,
            "no_template_checkpoint_binding": True,
        },
        "artifacts": {
            "card": str(NEW_CARD),
            "card_sha256": sha(NEW_CARD),
            "recipe": str(NEW_RECIPE),
            "recipe_sha256": sha(NEW_RECIPE),
            "wrapper": str(NEW_WRAP),
            "wrapper_sha256": sha(NEW_WRAP),
            "output": str(NEW_OUT),
            "capture_root": str(NEW_CAP),
        },
        "continue_chain": CHAIN,
        "continue_to_offset": CHAIN_END,
        "continue_wait_resume_offset": CONTINUE_WAIT_RESUME,
        "post_restore_summary": post_summary,
        "continue_capture_summary": continue_summary,
        "r2_started": "not_started_by_generator; this card requires a new authorized start",
        "note": (
            "The checkpoint was produced by continue-post11-01's continuous chain at 14614. "
            "The run then continued and blocked at 15748 with RECORD_DISPATCH_EXCEPTION "
            "(opcode76, BLOCKED_HANDLER_ACTION_UNPROVEN), so 14644/14712/14744 were not "
            "reached and are preserved as the requested/next target list, not as evidence."
        ),
    }
    write_json(BINDING, binding)
    print(json.dumps({
        "ok": True,
        "checkpoint": cp_text,
        "checkpoint_sha256": sha(cp),
        "source_key": key,
        "wait": [wait_off, resume_off],
        "card": str(NEW_CARD),
        "card_sha256": sha(NEW_CARD),
        "recipe": str(NEW_RECIPE),
        "wrapper": str(NEW_WRAP),
        "post_restore_summary": post_summary,
        "continue_capture_summary": continue_summary,
        "post_restore_output": str(POST),
        "binding": str(BINDING),
        "ext_tags": ext_tags,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
