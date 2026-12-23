#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
build_candidate.py — OTV 统一人测最终几何/角色候选的最小装配/私有桌面运行入口（H33R）
=====================================================================
builder 由 H33O/otv_scene_frontend.py + 同目录 base 承担；本文件只做：
  1) 目标 RULE006/040/041/043/048/049/066/067 从 ETC.cpk 定向提取（只 8 件，不重解全 CPK）；
  2) 调 builder 生成 M01_01..M03_02 scene bundle + 资源；
  3) 复制只读 ui_audio、KiriKiri runtime、OTV 前端和 H44 EC28 adapter；
  4) run 子命令用只读 private-desktop runner 启动 tvpwin32，轮询日志，
     解析安全事件，调用 continuity_probe。

只写 H33L fresh 子目录；stdout 不含台词。
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = r"E:\ZCode Workspace\Galgame"
H = os.path.join(ROOT, r"子代理工作区\ISSUE-20261011-02\dispatch-20261031-node5-otv-next-story-unit")
PROJ = os.path.join(ROOT, r"工程\我们没有翅膀——格雷塔迦露德与柳木原")
G = os.path.join(PROJ, r"编程组")
TOOL = os.path.join(G, r"工具")
OTV = os.path.join(G, r"原作忠实层\OTV")
WORK = os.path.join(ROOT, r"临时\otv-m05-unit-production-20261031-43")
BUILDER = os.path.join(TOOL, "otv_scene_frontend.py")
FRONTEND = os.path.join(OTV, "otv_task_scene_frontend.tjs")
ADAPTER = os.path.join(OTV, "otv_eyecatch_sync_adapter.tjs")
HG_ADAPTER = os.path.join(OTV, "otv_human_geometry_adapter.tjs")
LIFE_ADAPTER = os.path.join(OTV, "otv_character_lifecycle_adapter.tjs")
LIFE_BRIDGE = os.path.join(OTV, "otv_character_geo_bridge.tjs")
MAPPING = os.path.join(OTV, "otv_canvas_mapping.tjs")
AUDIO = os.path.join(G, r"krkr\game\ui_audio.tjs")
RUNTIME = os.path.join(PROJ, r"UI组\krkr\runtime")
SOURCE_ROOT = os.path.join(ROOT, r"工程\我们没有翅膀PSV\脚本解包")
SOURCES = [os.path.join(SOURCE_ROOT, "M05_01"), os.path.join(SOURCE_ROOT, "M05_02")]
ASSETS = os.path.join(ROOT, r"工程\我们没有翅膀PSV\素材\美咲线")
NAMES = os.path.join(ROOT, r"工程\我们没有翅膀PSV\美咲线清单\名字表.tsv")
ADV = os.path.join(ROOT, r"临时\ISSUE-20261011-02\four-source-preservation-20261025-01\OTV-original\adv.txt")
CGMODE = os.path.join(SOURCE_ROOT, "CGMODE")
CHRACT = os.path.join(SOURCE_ROOT, "chract")
RULE_DIR = os.path.join(WORK, "rule-assets")
ETC_CPK = os.path.join(ROOT, r"工程\我们没有翅膀PSV\解密\PCSG00299\media\ETC.cpk")
CRICODECS = os.path.join(ROOT, r"工具\pylibs")
PRIVATE_RUNNER = os.path.join(
    ROOT, r"子代理工作区\ISSUE-20261011-02\r-local-return-and-conditional-20261019"
          r"\assembled\r_private_desktop_process.py")
PY = r"E:\Tools\Python\python.exe"

# Source N>0 -> RULE{N-1}.PNG (0 = Simple); see thread167 contract.
RULE_IDS = (5, 39, 40, 42, 47, 48, 65, 66)


def die(code, msg=""):
    print("[FATAL] %s %s" % (code, msg), file=sys.stderr)
    raise SystemExit(2)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1024 * 1024), b""):
            h.update(c)
    return h.hexdigest()


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.stdout:
        print(r.stdout.rstrip())
    if r.returncode != 0:
        if r.stderr:
            print(r.stderr.rstrip(), file=sys.stderr)
        die("E_SUBPROCESS", "rc=%d" % r.returncode)
    return r


def ensure_rule_assets():
    os.makedirs(RULE_DIR, exist_ok=True)
    need = []
    for rid in RULE_IDS:
        p = os.path.join(RULE_DIR, "RULE%03d.PNG" % rid)
        if not os.path.isfile(p):
            need.append((rid, p))
    if not need:
        return
    if not os.path.isfile(ETC_CPK):
        die("E_ETC_CPK_MISSING", ETC_CPK)
    if CRICODECS not in sys.path:
        sys.path.insert(0, CRICODECS)
    import cricodecs  # noqa: F401 (targeted ETC entry read)
    media = os.path.dirname(ETC_CPK)
    os.chdir(media)
    c = cricodecs.cpk.load("ETC.cpk")
    found = {}
    for i, e in enumerate(c.files):
        n = (e.filename or "").upper()
        found[n] = (i, e)
    for rid, p in need:
        name = "RULE%03d.PNG" % rid
        if name not in found:
            die("E_RULE_ENTRY_MISSING", name)
        i, e = found[name]
        b = c.file_bytes(i)
        if len(b) != e.file_size:
            die("E_RULE_SIZE", name)
        with open(p, "wb") as f:
            f.write(b)
        print("[rule] %s bytes=%d sha256=%s" % (name, len(b), hashlib.sha256(b).hexdigest()))


def copy_runtime(dst):
    os.makedirs(dst, exist_ok=True)
    for name in ("tvpwin32.exe", "license.txt"):
        s = os.path.join(RUNTIME, name)
        if not os.path.isfile(s):
            die("E_RUNTIME_MISSING", name)
        shutil.copy2(s, os.path.join(dst, name))
    sp = os.path.join(RUNTIME, "plugin")
    dp = os.path.join(dst, "plugin")
    os.makedirs(dp, exist_ok=True)
    for name in os.listdir(sp):
        s = os.path.join(sp, name)
        if os.path.isfile(s):
            shutil.copy2(s, os.path.join(dp, name))
    os.makedirs(os.path.join(dst, "savedata"), exist_ok=True)


def read_log(path):
    raw = open(path, "rb").read()
    if raw.startswith(b"\xff\xfe"):
        return raw[2:].decode("utf-16-le", errors="replace")
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", errors="replace")
    try:
        return raw.decode("utf-16-le")
    except Exception:
        return raw.decode("utf-8", errors="replace")


def otv_lines(text):
    out = []
    for line in text.splitlines():
        s = line.strip()
        hit = s.find("[OTV]")
        if hit >= 0:
            out.append(s[hit:])
    return out


def pick(lines, needle):
    return [x for x in lines if needle in x]


def cmd_build(args):
    cand = os.path.abspath(args.candidate)
    if os.path.exists(cand):
        die("E_CANDIDATE_NOT_FRESH", cand)
    ensure_rule_assets()
    game = os.path.join(cand, "game")
    runtime = os.path.join(cand, "runtime")
    os.makedirs(game)
    os.makedirs(runtime)

    summary = os.path.join(cand, "build_summary.json")
    cmd = [PY, "-B", "-X", "utf8", BUILDER, "build"]
    for s in SOURCES:
        cmd += ["--source", s]
    cmd += ["--assets", ASSETS, "--names", NAMES, "--adv", ADV,
            "--cgmode", CGMODE, "--chract", CHRACT, "--rule-dir", RULE_DIR,
            "--out", game, "--summary", summary]
    run(cmd)

    shutil.copy2(AUDIO, os.path.join(game, "ui_audio.tjs"))
    shutil.copy2(FRONTEND, os.path.join(game, "startup.tjs"))
    shutil.copy2(ADAPTER, os.path.join(game, "otv_eyecatch_sync_adapter.tjs"))
    shutil.copy2(HG_ADAPTER, os.path.join(game, "otv_human_geometry_adapter.tjs"))
    shutil.copy2(LIFE_ADAPTER, os.path.join(game, "otv_character_lifecycle_adapter.tjs"))
    shutil.copy2(LIFE_BRIDGE, os.path.join(game, "otv_character_geo_bridge.tjs"))
    shutil.copy2(MAPPING, os.path.join(game, "otv_canvas_mapping.tjs"))
    copy_runtime(runtime)

    s = json.load(open(summary, "r", encoding="utf-8"))
    manifest = {
        "schema": "otv-continuity-candidate-manifest/1",
        "candidate": cand,
        "scenes": [x["id"] for x in s["scenes"]],
        "totals": s["totals"],
        "bundle": s["bundle"],
        "frontend": {"path": FRONTEND, "sha256": sha256_file(FRONTEND)},
        "ec28_adapter": {"path": ADAPTER, "sha256": sha256_file(ADAPTER)},
        "human_geometry_adapter": {"path": HG_ADAPTER, "sha256": sha256_file(HG_ADAPTER)},
        "character_lifecycle_adapter": {"path": LIFE_ADAPTER, "sha256": sha256_file(LIFE_ADAPTER)},
        "character_geo_bridge": {"path": LIFE_BRIDGE, "sha256": sha256_file(LIFE_BRIDGE)},
        "canvas_mapping": {"path": MAPPING, "sha256": sha256_file(MAPPING)},
        "audio_backend": {"path": AUDIO, "sha256": sha256_file(AUDIO)},
        "runtime": {
            "exe": os.path.join(runtime, "tvpwin32.exe"),
            "exe_sha256": sha256_file(os.path.join(runtime, "tvpwin32.exe")),
            "plugins": sorted(n for n in os.listdir(os.path.join(runtime, "plugin"))),
        },
        "rules": [
            {"id": rid,
             "path": os.path.join(RULE_DIR, "RULE%03d.PNG" % rid),
             "sha256": sha256_file(os.path.join(RULE_DIR, "RULE%03d.PNG" % rid))}
            for rid in RULE_IDS
        ],
        "resources": {"unique": s["resources"]["unique"], "kinds": s["resources"]["kinds"]},
        "auto": False,
        "shots": [],
    }
    with open(os.path.join(cand, "candidate_manifest.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("[ok] candidate=%s scenes=%s exec=%d resources=%d"
          % (cand, ",".join(manifest["scenes"]), s["totals"]["exec"], s["resources"]["unique"]))
    return 0


def parse_run(text, runner_result, duration, log_path):
    lines = otv_lines(text)
    return {
        "pid": runner_result.get("pid"),
        "creation_filetime": runner_result.get("creation_time"),
        "desktop_name": runner_result.get("desktop_name"),
        "timed_out": runner_result.get("timed_out"),
        "exited": (runner_result.get("returncode") is not None),
        "exit_code": runner_result.get("returncode"),
        "duration_s": duration,
        "log_bytes": os.path.getsize(log_path),
        "done": pick(lines, "DONE status="),
        "boundary": pick(lines, "BOUNDARY "),
        "switches": pick(lines, "SCENE_SWITCH "),
        "window_close": pick(lines, "WINDOW_CLOSE "),
        "errors": [x for x in lines
                   if " ERROR " in x or "RENDER_ERROR" in x
                   or "unknown_task_type" in x or "FAIL " in x],
        "char_move": pick(lines, "CHAR op=move"),
        "char_wait": pick(lines, "CHAR op=wait"),
        "char_open_multi": pick(lines, "CHAR op=open_multi"),
        "char_action_multi": pick(lines, "CHAR op=action_multi"),
        "char_delete": pick(lines, "CHAR op=delete"),
        "char_color": pick(lines, "color_unapplied=1"),
        "quake": pick(lines, "QUAKE action="),
        "noise": pick(lines, "EFFECT number=53"),
        "rule_trans": pick(lines, "TRANS begin"),
        "trans_end": pick(lines, "TRANS end"),
        "sprite_rule": pick(lines, "SPRITE slot="),
        "sprite_delete": pick(lines, "SPRITE_DELETE "),
        "fontscale": pick(lines, "TEXT_FONTSCALE "),
        "scenes": pick(lines, "SCENE id="),
        "cgflags": pick(lines, "CGFLAGS set="),
        "choice_waits": pick(lines, "kind=choice"),
        "jumps": pick(lines, "JUMP from="),
        "unknown": [x for x in lines if "unknown_task_type" in x or "UNKNOWN_TYPE" in x],
        "events": len(lines),
    }


def cmd_run(args):
    cand = os.path.abspath(args.candidate)
    game = os.path.join(cand, "game")
    runtime = os.path.join(cand, "runtime")
    exe = os.path.join(runtime, "tvpwin32.exe")
    log = os.path.join(runtime, "savedata", "krkr.console.log")
    if not os.path.isfile(exe) or not os.path.isfile(os.path.join(game, "startup.tjs")):
        die("E_CANDIDATE_INCOMPLETE", cand)
    if os.path.exists(log):
        os.remove(log)
    auto = os.path.join(game, "otv_auto.txt")
    if os.path.exists(os.path.join(game, "otv_shot.txt")):
        os.remove(os.path.join(game, "otv_shot.txt"))
    open(auto, "w", encoding="ascii", newline="\n").write("auto\n")

    if not os.path.isfile(PRIVATE_RUNNER):
        die("E_PRIVATE_RUNNER_MISSING", PRIVATE_RUNNER)
    import importlib.util
    spec = importlib.util.spec_from_file_location("otv_private_runner", PRIVATE_RUNNER)
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)

    t0 = time.time()
    try:
        result = runner.run_private([exe, game], cwd=runtime, env=None, timeout=args.timeout)
    finally:
        if os.path.exists(auto):
            os.remove(auto)
    duration = round(time.time() - t0, 2)
    if not os.path.isfile(log):
        die("E_NO_LOG", log)
    text = read_log(log)
    parsed = parse_run(text, result, duration, log)
    result_path = os.path.abspath(args.result)
    os.makedirs(os.path.dirname(result_path), exist_ok=True)
    with open(result_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(parsed, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("[run] done=%s exit=%s duration=%.2fs events=%d rules=%d multi=%d fontscale=%d"
          % (bool(parsed["done"]), parsed["exit_code"], duration, parsed["events"],
             len(parsed["rule_trans"]), len(parsed["char_open_multi"]), len(parsed["fontscale"])))
    run([PY, "-B", "-X", "utf8", os.path.join(H, "human_fix_probe.py"),
         "--wrapper", BUILDER, "--base", os.path.join(H, "otv_scene_frontend_base.py"),
         "--manifest", os.path.join(cand, "candidate_manifest.json"),
         "--bundle", os.path.join(game, "otv_scene_bundle.tjs"),
         "--source-root", SOURCE_ROOT, "--run-result", result_path,
         "--run-log", log, "--out", os.path.abspath(args.probe)])
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--candidate", required=True)
    r = sub.add_parser("run")
    r.add_argument("--candidate", required=True)
    r.add_argument("--result", default=os.path.join(H, "verify-run", "m03-run-result.json"))
    r.add_argument("--probe", default=os.path.join(H, "evidence", "continuity_probe.json"))
    r.add_argument("--timeout", type=int, default=900)
    args = ap.parse_args()
    if args.cmd == "build":
        return cmd_build(args)
    if args.cmd == "run":
        return cmd_run(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
