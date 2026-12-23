#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
build_candidate.py — OTV 统一人测最终几何/角色候选的最小装配/私有桌面运行入口（H33V）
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
import errno
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time

ROOT = r"E:\ZCode Workspace\Galgame"
H = os.path.join(ROOT, r"子代理工作区\ISSUE-20261011-02\dispatch-20261101-node5-otv-ready-graph-isolated")
PROJ = os.path.join(ROOT, r"工程\我们没有翅膀——格雷塔迦露德与柳木原")
G = os.path.join(PROJ, r"编程组")
TOOL = os.path.join(G, r"工具")
OTV = os.path.join(G, r"原作忠实层\OTV")
WORK = os.path.join(ROOT, r"临时\otv-story-components-headless-production-20261101-57")
BUILDER = os.path.join(TOOL, "otv_scene_frontend.py")
FRONTEND = os.path.join(OTV, "otv_task_scene_frontend.tjs")
ADAPTER = os.path.join(OTV, "otv_eyecatch_sync_adapter.tjs")
HG_ADAPTER = os.path.join(OTV, "otv_human_geometry_adapter.tjs")
LIFE_ADAPTER = os.path.join(OTV, "otv_character_lifecycle_adapter.tjs")
LIFE_BRIDGE = os.path.join(OTV, "otv_character_geo_bridge.tjs")
TEST_MUTE = os.path.join(OTV, "otv_audio_test_mute_adapter.tjs")
MOVIE_ADAPTER = os.path.join(OTV, "otv_movie_task_adapter.tjs")
INOUT_ADAPTER = os.path.join(OTV, "otv_inout_act_adapter.tjs")
STORY_ADAPTER = os.path.join(OTV, "otv_global_story_state.tjs")
MAPPING = os.path.join(OTV, "otv_canvas_mapping.tjs")
AUDIO = os.path.join(G, r"krkr\game\ui_audio.tjs")
RUNTIME = os.path.join(PROJ, r"UI组\krkr\runtime")
SOURCE_ROOT = os.path.join(ROOT, r"工程\我们没有翅膀PSV\脚本解包")
SOURCES = [os.path.join(SOURCE_ROOT, "M01_0%d" % i) for i in range(1, 5)] + [os.path.join(SOURCE_ROOT, "M02_0%d" % i) for i in range(1, 9)] + [os.path.join(SOURCE_ROOT, "M03_0%d" % i) for i in range(1, 3)] + [os.path.join(SOURCE_ROOT, "M04_0%d" % i) for i in range(1, 4)] + [os.path.join(SOURCE_ROOT, "M05_0%d" % i) for i in range(1, 3)] + [os.path.join(SOURCE_ROOT, "M06_0%d" % i) for i in range(1, 4)] + [os.path.join(SOURCE_ROOT, "M07_0%d" % i) for i in range(1, 3)] + [os.path.join(SOURCE_ROOT, "M08_01")]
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

# 41 formal resource-demand interface.  The G adapter/service and the frozen
# production index stay read-only; only cache/requests/responses/evidence move
# to the explicit task root written into each candidate.
G_RES_SERVICE = os.path.join(TOOL, "otv_resource_demand_service.py")
G_RES_ADAPTER = os.path.join(OTV, "otv_resource_demand_adapter.tjs")
G_RES_SHARED = (r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
                r"\dispatch-20261101-node5-otv-library-resource-binding"
                r"\materialized\choice-body\assets\otv")
RES_TASK_ROOT = (r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
                 r"\dispatch-20261101-node5-otv-formal-resource-consumption")
RES_CONFIG_NAME = "otv_resource_task_root.tjs"

# 41 frozen resource account (read-only).  The builder only derives a small
# on-demand scene gate from it; the service keeps using this same index.
G_RES_INDEX = (r"D:\E盘暂存\codex借用\子代理工作区\ISSUE-20261011-02"
               r"\thread120-resource-family-production-20261104"
               r"\index\resource_binding_index.json")
G_RES_INDEX_SHA = "fa130afde47167e4b1a4b87ba2519759519764ef442bebcfd38662eeb8cdb115"
ON_DEMAND_NAME = "otv_scene_on_demand.tjs"
CONTROL_MAP_ROOT = (r"D:\E盘暂存\codex借用\子代理工作区\ISSUE-20261011-02"
                    r"\thread167-rule-runtime-production-20261104"
                    r"\map\projection-rule-preset-01")
CONTROL_MAP_PACKAGE_ROOT = (r"D:\E盘暂存\codex借用\子代理工作区\ISSUE-20261011-02"
                            r"\thread167-rule-runtime-production-20261104"
                            r"\map\package-rule-preset-01")
CONTROL_MAP_SOURCE_SHA = "92ce7f97767896a81ff96f78d4fe1b8a0bfd75da16086f12bf44cc51373bf8d9"
CONTROL_MAP_INDEX_SHA = "bab85278c3252d2ab5cb1c4abe94e6463d31322757e31e2d7f289e7032641848"
CONTROL_MAP_PACKAGE_MANIFEST_SHA = "ee090befda4bf789fd0dfa1648021ca3ab82eee5c41e0fd742a861d07fd01483"
CONTROL_MAP_PACKAGE_EVIDENCE_SHA = "598356fd7327395d63ce42e5962e9978fd19d527fcb45a59828dde3392869397"
CONTROL_MAP_PACKAGE_INDEX_SHA = "c71c24a3e8db42e58e1234db7a1b1dacf8c48dc2ffdac402964c8519f2f0a4aa"
CONTROL_MAP_INDEX_NAME = "runtime-index.json"
CONTROL_MAP_RUNTIME_DIR = "otv_control_resource_map"
CONTROL_MAP_RUNTIME_INDEX = "otv_control_resource_map/index.tjs"
CONTROL_MAP_RUNTIME_SCHEMA = "otv-control-resource-runtime-index/1"
SEAM_DIR = "seam"
SEAM_NAME = "otv_continue_seam.tjs"
SEAM_DRIVE_NAME = "otv_test_drive.tjs"

# Task types with an actual otvExecTask handler in the G frontend.  The builder
# verifies each literal exists in that function before publishing the gate, so
# this list cannot silently claim a parser-only type.
SUPPORTED_TASK_TYPES = {
    "StartUp", "LoadTexture", "TaskList", "Tag", "Message",
    "SceneJumpDialog", "SceneJumpDialogEnd", "Window", "BgmPlay", "BgmStop",
    "SePlay", "SeStop", "EffectStart", "EffectEnd", "SpriteBG", "SpriteBS",
    "Sprite", "SpriteDelete", "SpriteDeleteBG", "SpriteMove", "SpriteMoveEnd",
    "SpriteQuake", "CharacterOpen", "CharacterOpenBS", "CharacterAction",
    "CharacterActionEnd", "CharacterDelete", "CharacterWait", "CharacterMove",
    "CharacterPriority", "CharacterStop", "SpritePriority",
    "EffectQuake", "EffectQuakeEnd", "Flash", "InOut", "InOut_Act", "FadeOut",
    "FadeIn", "TimeWait", "EyeCatch", "EyeCatchEnd", "BacklogMessage",
    "NextScene", "Jump_Tag", "FlagOperation", "FlagSwitch_Tag",
    "MessageSwitch_Tag", "End", "MoviePlay", "MovieStop",
    "GlobalFlagOperation", "GlobalFlagSwitch_Tag", "Achievement",
    "SetSceneName",
}
HARD_RESOURCE_MODES = {"missing", "deferred_alias", "semantic",
                       "archive_movie", "local_movie"}

# Traceable continuation seam from the old six-scene run:
#   S01_02C MessageSwitch task239 option0 tag=S01_02C_Q1A0 save_ops=0
#   -> S01_02D1 tasks 0..51, CGFLAGS set=1,2,3
#   -> task51 NextScene S01_02E, blocked only by resource_partial.
# It starts at the exact source task 51; it is not a save and does not replay
# D1.  The overlay must carry the prepared D1 and the 463 index must support
# the D1->E edge.
SEAM_FROM = "S01_02D1"
SEAM_TO = "S01_02E"
SEAM_ENTRY = "S01_02D1"
SEAM_START_TASK = 51
SEAM_CHOICE = 0
SEAM_TAG = "S01_02C_Q1A0"
SEAM_CG_FLAGS = [1, 2, 3]
SEAM_PROVENANCE = (
    "run-20261101-151722-natural-chain: S01_02C MessageSwitch task239 option0 "
    "tag=S01_02C_Q1A0 save_ops=0 -> S01_02D1; D1 tasks 0..51 executed; "
    "CGFLAGS set=1,2,3; LIB_BLOCK id=S01_02E reason=blocked:resource_partial; "
    "no save/state snapshot exists; stage/audio carry not restored"
)

# RULE file ordinals for the source Rule/Type ordinals used by the candidate
# scenes.  Source N>0 -> RULE{N-1}.PNG (0 = Simple); see thread167 contract.
RULE_IDS = (5, 24, 25, 39, 40, 41, 42, 47, 48, 57, 65, 66)


def die(code, msg=""):
    print("[FATAL] %s %s" % (code, msg), file=sys.stderr)
    raise SystemExit(2)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1024 * 1024), b""):
            h.update(c)
    return h.hexdigest()


def stage_prefix_resume(otv_root, game):
    """Carry thread-160's optional helper when present; record the decision.

    The helper remains 160's sole-writer source.  Its absence is a normal
    build state, not a fatal error; its presence is copied byte-for-byte and
    pinned in the candidate manifest.
    """
    path = os.path.join(otv_root, "otv_prefix_resume.tjs")
    meta = {"path": path, "present": os.path.isfile(path),
            "sha256": sha256_file(path) if os.path.isfile(path) else ""}
    if meta["present"]:
        shutil.copy2(path, os.path.join(game, "otv_prefix_resume.tjs"))
    return meta


def tjs_path(path):
    return os.path.abspath(path).replace("\\", "/")


def write_resource_task_root(game, task_root):
    """Write the explicit 41 task root consumed by the G frontend."""
    task_root = os.path.abspath(task_root)
    text = "\n".join([
        "// Generated by build_otv_scene_candidate.py.",
        "// 41 formal resource task root: cache/requests/responses/evidence and",
        "// the preflight consumer_ready.json live below this directory.",
        'var OTV_RES_TASK_ROOT = "%s";' % tjs_path(task_root),
        "",
    ])
    path = os.path.join(game, RES_CONFIG_NAME)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return path


def write_scene_library_root(game, library_root):
    """Point this candidate at its own refreshed library index.

    The shared D59 index is never rewritten.  The candidate carries one small
    override file; otv_scene_library.tjs applies it before loading index.tjs.
    """
    library_root = os.path.abspath(library_root)
    text = "\n".join([
        "// Generated by build_otv_scene_candidate.py.",
        "// Candidate-local library root; scene files remain the frozen all463",
        "// bytes through the scenes junction recorded in candidate_manifest.json.",
        'OTV_LIB_ROOT = "%s";' % tjs_path(library_root),
        "",
    ])
    path = os.path.join(game, "otv_scene_library_root.tjs")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return path


def resource_demand_manifest(game, task_root, otv_root=OTV, tool_root=TOOL):
    task_root = os.path.abspath(task_root)
    config = os.path.join(game, RES_CONFIG_NAME)
    adapter_path = os.path.join(otv_root, "otv_resource_demand_adapter.tjs")
    service_path = os.path.join(tool_root, "otv_resource_demand_service.py")
    return {
        "adapter": {"path": adapter_path,
                    "sha256": sha256_file(adapter_path)},
        "service": {"path": service_path,
                    "sha256": sha256_file(service_path)},
        "task_root": tjs_path(task_root),
        "config": {"name": RES_CONFIG_NAME,
                   "sha256": sha256_file(config)},
        "cache": tjs_path(os.path.join(task_root, "cache")),
        "requests": tjs_path(os.path.join(task_root, "requests")),
        "responses": tjs_path(os.path.join(task_root, "responses")),
        "evidence": tjs_path(os.path.join(task_root, "evidence")),
        "shared_root": tjs_path(G_RES_SHARED),
        "sentinel": tjs_path(os.path.join(task_root, "cache", "control",
                                          "consumer_ready.json")),
        "cache_shim": 0,
    }


SOURCE_ONLY_DEFAULT_EXCLUDES = {
    "game/otv_auto.txt",
    "game/otv_audio_test_mute.txt",
    "game/otv_test_drive.tjs",
    "game/otv_resume_state.tjs",
    "game/otv_prefix_fastinput.tjs",
}
_WINDOWS_REPARSE_POINT = 0x400


def _inside(root, path):
    root = os.path.normcase(os.path.abspath(root))
    path = os.path.normcase(os.path.abspath(path))
    try:
        return os.path.commonpath([root, path]) == root
    except ValueError:
        return False


def _safe_source_rel(value):
    rel = str(value).replace("\\", "/")
    if not rel or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
        die("E_SOURCE_ONLY_REL", value)
    parts = rel.split("/")
    if any(part in ("", ".", "..") for part in parts):
        die("E_SOURCE_ONLY_REL", value)
    return "/".join(parts)


def _parse_source_only_mapping(values, label):
    result = {}
    for raw in values or []:
        if "=" not in raw:
            die("E_SOURCE_ONLY_MAPPING", "%s expects REL=ABSOLUTE_TARGET: %s" % (label, raw))
        rel, target = raw.split("=", 1)
        rel = _safe_source_rel(rel)
        if rel.lower() in {x.lower() for x in result}:
            die("E_SOURCE_ONLY_MAPPING_DUPLICATE", rel)
        if not target:
            die("E_SOURCE_ONLY_MAPPING_TARGET", raw)
        result[rel] = os.path.abspath(target)
    return result


def _is_reparse_point(path):
    st = os.lstat(path)
    return (bool(getattr(st, "st_file_attributes", 0) & _WINDOWS_REPARSE_POINT)
            or stat.S_ISLNK(st.st_mode))


def _link_target(path):
    target = os.readlink(path)
    if not os.path.isabs(target):
        target = os.path.abspath(os.path.join(os.path.dirname(path), target))
    return os.path.abspath(target)


def _canonical_link_path(path):
    value = os.path.normcase(os.path.normpath(os.path.realpath(path)))
    if value.startswith("\\\\?\\UNC\\"):
        value = "\\\\" + value[8:]
    elif value.startswith("\\\\?\\"):
        value = value[4:]
    return value


def _create_junction(path, target):
    if not os.path.isdir(target):
        die("E_SOURCE_ONLY_LINK_TARGET", target)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    result = subprocess.run(["cmd", "/c", "mklink", "/J", path, target],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace")
    if result.returncode != 0 or not os.path.isdir(path):
        die("E_SOURCE_ONLY_JUNCTION", "%s -> %s: %s" %
            (path, target, (result.stderr or result.stdout or "mklink failed").strip()))


def _rebase_manifest_paths(value, old_root, new_root):
    old_norm = os.path.abspath(old_root).replace("\\", "/").rstrip("/")
    new_norm = os.path.abspath(new_root).replace("\\", "/").rstrip("/")
    if isinstance(value, dict):
        return {k: _rebase_manifest_paths(v, old_root, new_root)
                for k, v in value.items()}
    if isinstance(value, list):
        return [_rebase_manifest_paths(v, old_root, new_root) for v in value]
    if isinstance(value, str):
        normalized = value.replace("\\", "/")
        if normalized == old_norm or normalized.startswith(old_norm + "/"):
            rebased = new_norm + normalized[len(old_norm):]
            return rebased.replace("/", "\\") if "\\" in value else rebased
    return value


def _patch_resource_shared_root(startup_path, old_shared_root, shared_root):
    with open(startup_path, "r", encoding="utf-8-sig", newline="") as f:
        text = f.read()
    call = re.search(r"OtvResConfigure\s*\(([\s\S]*?)\);", text)
    if not call:
        die("E_SOURCE_ONLY_RESOURCE_CONFIGURE", startup_path)
    old_value = tjs_path(old_shared_root)
    new_value = tjs_path(shared_root)
    body = call.group(1)
    if body.count(old_value) != 1:
        die("E_SOURCE_ONLY_SHARED_ROOT_PIN",
            "expected one old sharedRoot in OtvResConfigure; found %d" % body.count(old_value))
    updated = body.replace(old_value, new_value, 1)
    text = text[:call.start(1)] + updated + text[call.end(1):]
    with open(startup_path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return {"old_shared_root": old_value, "shared_root": new_value,
            "replacements": 1}


def _update_source_only_candidate_manifest(candidate, source_candidate,
                                           task_root="", shared_root=""):
    manifest_path = os.path.join(candidate, "candidate_manifest.json")
    if not os.path.isfile(manifest_path):
        if task_root:
            die("E_SOURCE_ONLY_RESOURCE_MANIFEST", manifest_path)
        return None
    with open(manifest_path, "r", encoding="utf-8-sig") as f:
        manifest = json.load(f)
    manifest = _rebase_manifest_paths(manifest, source_candidate, candidate)
    manifest["candidate"] = os.path.abspath(candidate)
    if task_root:
        demand = manifest.get("resource_demand")
        if not isinstance(demand, dict):
            die("E_SOURCE_ONLY_RESOURCE_MANIFEST", "resource_demand missing")
        adapter = demand.get("adapter")
        adapter_path = os.path.join(candidate, "game", os.path.basename(G_RES_ADAPTER))
        if not isinstance(adapter, dict) or not os.path.isfile(adapter_path):
            die("E_SOURCE_ONLY_RESOURCE_ADAPTER", adapter_path)
        # Source-only overlays are copied before this manifest is finalized.
        # Bind the pin to the adapter bytes the consumer will actually load.
        adapter["path"] = adapter_path
        adapter["sha256"] = sha256_file(adapter_path)
        task_root = os.path.abspath(task_root)
        cache_root = os.path.join(task_root, "cache")
        resource_cache_root = os.path.join(cache_root, "resources")
        demand["task_root"] = tjs_path(task_root)
        demand["cache"] = tjs_path(cache_root)
        demand["requests"] = tjs_path(os.path.join(task_root, "requests"))
        demand["responses"] = tjs_path(os.path.join(task_root, "responses"))
        demand["evidence"] = tjs_path(os.path.join(task_root, "evidence"))
        demand["sentinel"] = tjs_path(os.path.join(
            cache_root, "control", "consumer_ready.json"))
        demand["config"] = {"name": RES_CONFIG_NAME,
                             "sha256": sha256_file(os.path.join(
                                 candidate, "game", RES_CONFIG_NAME))}
        if shared_root:
            demand["shared_root"] = tjs_path(shared_root)
        resource_cache = manifest.get("resource_cache")
        if not isinstance(resource_cache, dict):
            die("E_SOURCE_ONLY_RESOURCE_MANIFEST", "resource_cache missing")
        cache_mount = os.path.join(candidate, "game", "otv_demand_resource_cache")
        resource_cache["root"] = resource_cache_root
        resource_cache["game_junction"] = cache_mount
        resource_cache["target"] = "cache/resources below this attempt task root"
        found = False
        for entry in manifest.get("junctions", []):
            if entry.get("name") == "otv_demand_resource_cache":
                entry["target"] = resource_cache_root
                found = True
        if not found:
            manifest.setdefault("junctions", []).append({
                "name": "otv_demand_resource_cache", "target": resource_cache_root})
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return {"path": manifest_path, "sha256": sha256_file(manifest_path)}


def cmd_source_only(args):
    """Copy regular candidate sources without traversing junction targets.

    Every reparse point must be explicitly shared or rebound to a private
    attempt path.  The five historical OTV control flags are always omitted.
    This command never removes or edits the source candidate.
    """
    source = os.path.abspath(args.source_candidate)
    candidate = os.path.abspath(args.candidate)
    if not os.path.isdir(source):
        die("E_SOURCE_ONLY_SOURCE", source)
    if not _inside(ROOT, candidate) or candidate == source:
        die("E_SOURCE_ONLY_OUTPUT", candidate)
    if _inside(source, candidate) or _inside(candidate, source):
        die("E_SOURCE_ONLY_OVERLAP", "%s <> %s" % (source, candidate))
    if os.path.lexists(candidate):
        die("E_SOURCE_ONLY_CANDIDATE_EXISTS", candidate)

    task_root = os.path.abspath(args.resource_task_root) if args.resource_task_root else ""
    shared_root = os.path.abspath(args.shared_resource_root) if args.shared_resource_root else ""
    if shared_root and not task_root:
        die("E_SOURCE_ONLY_SHARED_WITHOUT_TASK_ROOT")
    if task_root:
        if not _inside(ROOT, task_root) or _inside(source, task_root) or _inside(candidate, task_root):
            die("E_SOURCE_ONLY_TASK_ROOT", task_root)
        if not os.path.isdir(task_root):
            die("E_SOURCE_ONLY_TASK_ROOT_MISSING", task_root)
    if shared_root and not os.path.isdir(shared_root):
        die("E_SOURCE_ONLY_SHARED_ROOT", shared_root)

    shared_links = _parse_source_only_mapping(args.share_link, "--share-link")
    private_links = _parse_source_only_mapping(args.private_link, "--private-link")
    overlap = {x.lower() for x in shared_links} & {x.lower() for x in private_links}
    if overlap:
        die("E_SOURCE_ONLY_LINK_DUPLICATE", ",".join(sorted(overlap)))
    cache_rel = "game/otv_demand_resource_cache"
    if task_root and os.path.lexists(os.path.join(source, *cache_rel.split("/"))):
        if any(k.lower() == cache_rel for k in shared_links):
            die("E_SOURCE_ONLY_PRIVATE_CACHE_SHARED", cache_rel)
        default_cache_target = os.path.join(task_root, "cache", "resources")
        existing_cache_target = next((k for k in private_links if k.lower() == cache_rel), None)
        if existing_cache_target:
            if os.path.normcase(private_links[existing_cache_target]) != os.path.normcase(default_cache_target):
                die("E_SOURCE_ONLY_PRIVATE_CACHE_TARGET", private_links[existing_cache_target])
        else:
            private_links[cache_rel] = default_cache_target
    link_specs = {}
    link_specs.update({k: ("shared", v) for k, v in shared_links.items()})
    link_specs.update({k: ("private", v) for k, v in private_links.items()})
    link_by_lower = {k.lower(): (k, kind, target)
                     for k, (kind, target) in link_specs.items()}

    excludes = set(x.lower() for x in SOURCE_ONLY_DEFAULT_EXCLUDES)
    exclude_roots = set()
    for raw in args.exclude_path or []:
        rel = _safe_source_rel(raw)
        excludes.add(rel.lower())
        exclude_roots.add(rel.lower())
    empty_dirs = [_safe_source_rel(raw) for raw in (args.empty_dir or [])]
    for rel in empty_dirs:
        excludes.add(rel.lower())
        exclude_roots.add(rel.lower())
    max_copy_bytes = int(args.max_copy_bytes)
    if max_copy_bytes <= 0:
        die("E_SOURCE_ONLY_MAX_COPY", str(max_copy_bytes))

    plan_dirs = []
    plan_files = []
    plan_links = []
    excluded_seen = []
    link_seen = set()
    stack = [(source, "")]
    total_bytes = 0
    while stack:
        src_dir, rel_dir = stack.pop()
        try:
            entries = sorted(os.scandir(src_dir), key=lambda ent: ent.name.lower())
        except OSError as exc:
            die("E_SOURCE_ONLY_SCAN", "%s: %s" % (src_dir, exc))
        for entry in entries:
            rel = (rel_dir + "/" if rel_dir else "") + entry.name
            rel_key = rel.replace("\\", "/").lower()
            if rel_key in excludes or any(rel_key.startswith(x + "/") for x in exclude_roots):
                excluded_seen.append(rel.replace("\\", "/"))
                continue
            mapped = link_by_lower.get(rel_key)
            if mapped:
                key, kind, target = mapped
                src_path = entry.path
                st = os.lstat(src_path)
                if stat.S_ISREG(st.st_mode):
                    die("E_SOURCE_ONLY_LINK_NOT_DIRECTORY", rel)
                src_target = _link_target(src_path) if _is_reparse_point(src_path) else ""
                if kind == "shared" and src_target:
                    if _canonical_link_path(src_target) != _canonical_link_path(target):
                        die("E_SOURCE_ONLY_SHARED_TARGET_MISMATCH",
                            "%s source=%s declared=%s" % (rel, src_target, target))
                if kind == "shared" and not os.path.isdir(target):
                    die("E_SOURCE_ONLY_LINK_TARGET", target)
                if kind == "private" and not _inside(task_root, target):
                    die("E_SOURCE_ONLY_PRIVATE_LINK_OUTSIDE_TASK", target)
                if kind == "private" and not os.path.isdir(target):
                    die("E_SOURCE_ONLY_PRIVATE_LINK_TARGET", target)
                plan_links.append({"rel": rel.replace("\\", "/"), "kind": kind,
                                   "target": os.path.abspath(target),
                                   "source_target": src_target})
                link_seen.add(key.lower())
                continue
            if _is_reparse_point(entry.path):
                die("E_SOURCE_ONLY_UNMAPPED_REPARSE_POINT", rel)
            st = os.lstat(entry.path)
            if stat.S_ISDIR(st.st_mode):
                plan_dirs.append(rel.replace("\\", "/"))
                stack.append((entry.path, rel.replace("\\", "/")))
            elif stat.S_ISREG(st.st_mode):
                total_bytes += st.st_size
                if total_bytes > max_copy_bytes:
                    die("E_SOURCE_ONLY_COPY_LIMIT",
                        "regular source bytes %d exceed limit %d before output creation" %
                        (total_bytes, max_copy_bytes))
                plan_files.append({"rel": rel.replace("\\", "/"),
                                   "size": st.st_size})
            else:
                die("E_SOURCE_ONLY_UNSUPPORTED_ENTRY", rel)
    missing_links = sorted(set(link_by_lower) - link_seen)
    if missing_links:
        die("E_SOURCE_ONLY_LINK_NOT_FOUND", ",".join(missing_links))
    overlays = []
    overlay_targets = set()
    for raw in args.overlay or []:
        if "=" not in raw:
            die("E_SOURCE_ONLY_OVERLAY", "expects REL=SOURCE: %s" % raw)
        rel, overlay_source = raw.split("=", 1)
        rel = _safe_source_rel(rel)
        rel_key = rel.lower()
        if rel_key in overlay_targets:
            die("E_SOURCE_ONLY_OVERLAY_DUPLICATE", rel)
        if not os.path.isfile(overlay_source) or _is_reparse_point(overlay_source):
            die("E_SOURCE_ONLY_OVERLAY_SOURCE", overlay_source)
        size = os.path.getsize(overlay_source)
        total_bytes += size
        if total_bytes > max_copy_bytes:
            die("E_SOURCE_ONLY_COPY_LIMIT",
                "source plus overlays %d exceed limit %d before output creation" %
                (total_bytes, max_copy_bytes))
        overlays.append({"rel": rel, "source": os.path.abspath(overlay_source),
                         "size": size})
        overlay_targets.add(rel_key)

    if task_root:
        if not shared_root:
            die("E_SOURCE_ONLY_SHARED_ROOT_REQUIRED", "resource task root requires explicit shared root")
        if not os.path.isfile(os.path.join(source, "candidate_manifest.json")):
            die("E_SOURCE_ONLY_RESOURCE_MANIFEST", source)

    os.makedirs(os.path.dirname(candidate), exist_ok=True)
    os.makedirs(candidate, exist_ok=False)
    for rel in plan_dirs:
        os.makedirs(os.path.join(candidate, *rel.split("/")), exist_ok=True)
    for link in plan_links:
        _create_junction(os.path.join(candidate, *link["rel"].split("/")), link["target"])
    for rel in empty_dirs:
        empty_path = os.path.join(candidate, *rel.split("/"))
        if os.path.lexists(empty_path) and not os.path.isdir(empty_path):
            die("E_SOURCE_ONLY_EMPTY_DIR_CONFLICT", rel)
        os.makedirs(empty_path, exist_ok=True)
    copied = []
    copied_bytes = 0
    for item in plan_files:
        src = os.path.join(source, *item["rel"].split("/"))
        dst = os.path.join(candidate, *item["rel"].split("/"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        if os.path.getsize(dst) != item["size"]:
            die("E_SOURCE_ONLY_COPY_SIZE", item["rel"])
        copied_bytes += item["size"]
        copied.append({"rel": item["rel"], "size": item["size"],
                       "sha256": sha256_file(dst)})
    copied_overlays = []
    for item in overlays:
        dst = os.path.join(candidate, *item["rel"].split("/"))
        parent = os.path.dirname(dst)
        if not os.path.isdir(parent):
            die("E_SOURCE_ONLY_OVERLAY_PARENT", item["rel"])
        if os.path.lexists(dst) and _is_reparse_point(dst):
            die("E_SOURCE_ONLY_OVERLAY_REPARSE", item["rel"])
        shutil.copy2(item["source"], dst)
        copied_overlays.append({"rel": item["rel"], "source": item["source"],
                                "size": item["size"], "sha256": sha256_file(dst)})

    resource_root_change = None
    if task_root:
        game = os.path.join(candidate, "game")
        write_resource_task_root(game, task_root)
        if shared_root:
            old_shared_root = ""
            source_manifest_path = os.path.join(source, "candidate_manifest.json")
            with open(source_manifest_path, "r", encoding="utf-8-sig") as f:
                source_manifest = json.load(f)
            old_shared_root = source_manifest.get("resource_demand", {}).get("shared_root", "")
            if not old_shared_root:
                die("E_SOURCE_ONLY_SHARED_ROOT_PIN", "source manifest has no shared_root")
            resource_root_change = _patch_resource_shared_root(
                os.path.join(game, "startup.tjs"), old_shared_root, shared_root)
    manifest_result = _update_source_only_candidate_manifest(
        candidate, source, task_root, shared_root)
    report = {
        "schema": "source-only-candidate-assembly/1",
        "source_candidate": source,
        "candidate": candidate,
        "source_candidate_manifest_sha256": (
            sha256_file(os.path.join(source, "candidate_manifest.json"))
            if os.path.isfile(os.path.join(source, "candidate_manifest.json")) else ""),
        "candidate_manifest": manifest_result,
        "task_root": task_root,
        "shared_resource_root": shared_root,
        "resource_root_change": resource_root_change,
        "copy": {"files": len(copied), "bytes": copied_bytes,
                 "overlays": len(copied_overlays),
                 "overlay_bytes": sum(x["size"] for x in copied_overlays),
                 "max_copy_bytes": max_copy_bytes,
                 "file_sha256": copied},
        "excluded": sorted(set(excluded_seen)),
        "empty_directories": empty_dirs,
        "links": plan_links,
        "limits": [
            "Regular files only were copied; reparse-point targets were never traversed.",
            "Shared link targets are read-only inputs by contract; private cache links target this attempt task root.",
            "This proves candidate assembly/guard input shape, not scene, story, audio, or AV behavior.",
        ],
    }
    report_path = os.path.join(candidate, "source_only_assembly_manifest.json")
    with open(report_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")
    report_sha = sha256_file(report_path)
    print(json.dumps({"candidate": candidate, "task_root": task_root,
                      "candidate_manifest_sha256": manifest_result["sha256"] if manifest_result else "",
                      "assembly_manifest": report_path,
                      "assembly_manifest_sha256": report_sha,
                      "copied_files": len(copied), "copied_bytes": copied_bytes,
                      "overlay_files": len(copied_overlays),
                      "overlay_bytes": sum(x["size"] for x in copied_overlays),
                      "links": len(plan_links), "excluded": sorted(set(excluded_seen))},
                     ensure_ascii=False, sort_keys=True))
    return 0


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
    sources = SOURCES
    assets_root = ASSETS
    if getattr(args, "sources_file", None):
        sources = json.load(open(args.sources_file, "r", encoding="utf-8"))
        if isinstance(sources, dict):
            sources = sources.get("sources", [])
    if getattr(args, "assets_root", None):
        assets_root = args.assets_root
    cmd = [PY, "-B", "-X", "utf8", BUILDER, "build"]
    for s in sources:
        cmd += ["--source", s]
    cmd += ["--assets", assets_root, "--names", NAMES, "--adv", ADV,
            "--cgmode", CGMODE, "--chract", CHRACT, "--rule-dir", RULE_DIR,
            "--out", game, "--summary", summary]
    if getattr(args, "allow_missing", False):
        cmd.append("--allow-missing")
    run(cmd)

    shutil.copy2(AUDIO, os.path.join(game, "ui_audio.tjs"))
    shutil.copy2(FRONTEND, os.path.join(game, "startup.tjs"))
    shutil.copy2(G_RES_ADAPTER, os.path.join(game, "otv_resource_demand_adapter.tjs"))
    write_resource_task_root(game, args.resource_task_root)
    shutil.copy2(ADAPTER, os.path.join(game, "otv_eyecatch_sync_adapter.tjs"))
    shutil.copy2(HG_ADAPTER, os.path.join(game, "otv_human_geometry_adapter.tjs"))
    shutil.copy2(LIFE_ADAPTER, os.path.join(game, "otv_character_lifecycle_adapter.tjs"))
    shutil.copy2(LIFE_BRIDGE, os.path.join(game, "otv_character_geo_bridge.tjs"))
    shutil.copy2(TEST_MUTE, os.path.join(game, "otv_audio_test_mute_adapter.tjs"))
    movie_adapter = os.path.abspath(args.movie_adapter) if args.movie_adapter else MOVIE_ADAPTER
    shutil.copy2(movie_adapter, os.path.join(game, "otv_movie_task_adapter.tjs"))
    shutil.copy2(INOUT_ADAPTER, os.path.join(game, "otv_inout_act_adapter.tjs"))
    shutil.copy2(STORY_ADAPTER, os.path.join(game, "otv_global_story_state.tjs"))
    # The frontend loads these optional consumers through execStorage with an
    # explicit ERROR log when absent.  A component/scene build must carry the
    # existing modules so the candidate boots without a missing-module block.
    for extra_module in ("otv_runtime_effect_adapter.tjs",
                         "otv_entry_state_adapter.tjs",
                         "otv_story_entry_events.tjs",
                         "otv_story_choice_consumer.tjs",
                         "otv_backlog_message.tjs",
                         "otv_scene_library.tjs"):
        shutil.copy2(os.path.join(OTV, extra_module), os.path.join(game, extra_module))
    # Optional normal-continuation helper owned by thread 160.
    prefix_resume_meta = stage_prefix_resume(OTV, game)
    ec34 = os.path.join(assets_root, "images", "eyecatch", "EC34.png")
    if os.path.isfile(ec34):
        _dst = os.path.join(game, "assets", "otv", "images", "eyecatch")
        os.makedirs(_dst, exist_ok=True)
        shutil.copy2(ec34, os.path.join(_dst, "EC34.png"))
    if getattr(args, "movie_file", ""):
        _md = os.path.join(game, "movies"); os.makedirs(_md, exist_ok=True)
        shutil.copy2(args.movie_file, os.path.join(_md, os.path.basename(args.movie_file)))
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
        "resource_demand": resource_demand_manifest(game, args.resource_task_root),
        "ec28_adapter": {"path": ADAPTER, "sha256": sha256_file(ADAPTER)},
        "human_geometry_adapter": {"path": HG_ADAPTER, "sha256": sha256_file(HG_ADAPTER)},
        "character_lifecycle_adapter": {"path": LIFE_ADAPTER, "sha256": sha256_file(LIFE_ADAPTER)},
        "character_geo_bridge": {"path": LIFE_BRIDGE, "sha256": sha256_file(LIFE_BRIDGE)},
        "audio_test_mute_adapter": {"path": TEST_MUTE, "sha256": sha256_file(TEST_MUTE)},
        "movie_task_adapter": {"path": movie_adapter, "sha256": sha256_file(movie_adapter)},
        "inout_act_adapter": {"path": INOUT_ADAPTER, "sha256": sha256_file(INOUT_ADAPTER)},
        "global_story_adapter": {"path": STORY_ADAPTER, "sha256": sha256_file(STORY_ADAPTER)},
        "prefix_resume": prefix_resume_meta,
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


H37_RUNTIME = r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261101-node5-otv-all-supported-scene-library\candidate\runtime-all"
# S01_01 needs Poem.mp4 / OP01.mp4 which are not in the 27lib movies dir.  The
# old active deployment is the read-only converted-movie source; the builder
# merges both roots into a hardlink overlay (no media copy).
MOVIES_ROOT = r"D:\E盘暂存\codex借用\临时\otv-active-message-choice-20261101\game\movies"
D59_ROOT = r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59"
G_OTV = os.path.join(ROOT, r"工程\我们没有翅膀——格雷塔迦露德与柳木原\编程组\原作忠实层\OTV")
G_FRONTEND = os.path.join(G_OTV, "otv_task_scene_frontend.tjs")
G_INOUT = os.path.join(G_OTV, "otv_inout_act_adapter.tjs")
G_LIBRARY = os.path.join(G_OTV, "otv_scene_library.tjs")
G_RUNTIME_INDEX = os.path.join(G_OTV, "runtime_scene_index.json")
D59_LIBRARY = os.path.join(D59_ROOT, r"data\otv_scene_library")
D_NATURAL_LIBRARY = os.path.join(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02",
    r"dispatch-20261101-node5-otv-natural-integrated-chain\library")


def tjs_string(value):
    """JSON string syntax is valid TJS double-quoted string syntax here."""
    return json.dumps("" + value, ensure_ascii=False)


def verify_frontend_handlers(frontend_path):
    text = open(frontend_path, "r", encoding="utf-8").read()
    start = text.find("function otvExecTask")
    if start < 0:
        die("E_FRONTEND_HANDLERS", "otvExecTask absent")
    end = text.find("\nfunction ", start + 1)
    body = text[start:end if end > 0 else len(text)]
    missing = sorted(t for t in SUPPORTED_TASK_TYPES if ('"%s"' % t) not in body)
    if missing:
        die("E_FRONTEND_HANDLERS", "no handler literal for " + ",".join(missing))
    return len(SUPPORTED_TASK_TYPES)


def _non_file_semantic_entry(ent):
    """True for a semantic sentinel with no file identity (e.g. character:id:0)."""
    if str(ent.get("mode") or "") != "semantic":
        return False
    for key in ("root", "local", "consumer"):
        if str(ent.get(key) or ""):
            return False
    if ent.get("archive"):
        return False
    if int(ent.get("bytes") or 0) != 0:
        return False
    if str(ent.get("sha256") or ""):
        return False
    return True


def derive_on_demand(index, resource_index):
    if resource_index.get("schema") != "otv-library-resource-binding/1":
        die("E_RES_INDEX_SCHEMA", str(resource_index.get("schema")))
    entries = resource_index.get("entries") or {}
    res_scenes = {s.get("id"): s for s in (resource_index.get("scenes") or [])}
    scene_by_id = {s.get("id"): s for s in index.get("scenes") or []}
    eligible = {}
    blocked = {}
    for sc in index.get("scenes") or []:
        sid = sc.get("id")
        if sc.get("loadable"):
            continue
        reasons = []
        if sc.get("component") != 5:
            reasons.append("component=%s" % sc.get("component"))
        if sc.get("inout_type8"):
            reasons.append("type8")
        bad = sorted(t for t in (sc.get("task_types") or [])
                     if t not in SUPPORTED_TASK_TYPES)
        if bad:
            reasons.append("unsupported_task_type=" + ",".join(bad))
        rs = res_scenes.get(sid)
        modes = {}
        if not rs:
            reasons.append("resource_scene_missing")
        else:
            state = rs.get("resource_state")
            if state not in ("files_ready_local", "files_ready_on_demand"):
                reasons.append("resource_state=%s" % state)
            for key in rs.get("bindings") or []:
                ent = entries.get(key)
                if not ent:
                    reasons.append("resource_entry_missing=" + str(key))
                    continue
                mode = ent.get("mode", "?")
                modes[mode] = modes.get(mode, 0) + 1
                if mode in HARD_RESOURCE_MODES and not _non_file_semantic_entry(ent):
                    reasons.append("resource_mode=%s:%s" % (mode, key))
        if reasons:
            blocked[sid] = reasons
            continue
        eligible[sid] = {
            "component": sc.get("component"),
            "resource_state": rs.get("resource_state"),
            "refs": int(sc.get("refs") or 0),
            "bindings": len(rs.get("bindings") or []),
            "task_types": len(sc.get("task_types") or []),
            "modes": modes,
        }
    edges = []
    seen = set()
    for edge in index.get("edges") or []:
        if edge.get("supported") is not True:
            continue
        src = edge.get("from")
        dst = edge.get("to")
        if dst not in eligible:
            continue
        src_scene = scene_by_id.get(src)
        if not src_scene or src_scene.get("component") != 5:
            continue
        key = (src, dst)
        if key in seen:
            continue
        seen.add(key)
        edges.append({"from": src, "to": dst})
    return eligible, edges, blocked


def write_on_demand_table(game, resource_index_path, index, allow_declared_drift=False,
                          expected_sha=""):
    if not os.path.isfile(resource_index_path):
        die("E_RES_INDEX", resource_index_path)
    got = sha256_file(resource_index_path)
    expected = (expected_sha or G_RES_INDEX_SHA).lower()
    if got != expected:
        die("E_RES_INDEX_SHA", "%s != %s" % (got, expected))
    resource_index = json.load(open(resource_index_path, "r", encoding="utf-8"))
    eligible, edges, blocked = derive_on_demand(index, resource_index)
    declared = index.get("counts", {})
    declared_drift = {}
    for key, derived in (("on_demand_eligible", len(eligible)),
                         ("on_demand_edges", len(edges)),
                         ("on_demand_excluded", len(blocked))):
        if key in declared and int(declared[key]) != derived:
            if not allow_declared_drift:
                die("E_ON_DEMAND_COUNTS", "%s declared=%s derived=%d"
                    % (key, declared[key], derived))
            declared_drift[key] = {"declared": int(declared[key]), "derived": derived}
    counts = {
        "eligible": len(eligible),
        "edges": len(edges),
        "excluded": len(blocked),
    }
    reason_counts = {}
    for reasons in blocked.values():
        for r in reasons:
            k = r.split("=", 1)[0]
            reason_counts[k] = reason_counts.get(k, 0) + 1
    lines = [
        "// generated by build_otv_scene_candidate.py - on-demand natural scene gate",
        "// Derived from G runtime_scene_index.json + 41 resource_binding_index.json.",
        "// It does not rewrite the base loadable=27 / effective=34 decision.",
        "var OTV_SCENE_DEMAND = %[",
        '  schema: "otv-scene-on-demand/1",',
        '  criteria: "component5 + all exec task types handled + 41 files_ready + '
        'no missing/deferred/semantic/movie + no type8; runtime still requires a '
        'real source edge, an executed predecessor and a clean resource preflight",',
        "  base: %[scenes: 463, loadable: 27, overlay: 7, effective: 34],",
        "  counts: %%[eligible: %d, edges: %d, excluded: %d],"
        % (counts["eligible"], counts["edges"], counts["excluded"]),
        "  scenes: [",
    ]
    for sid in sorted(eligible):
        e = eligible[sid]
        m = e["modes"]
        lines.append(
            '    %%[id: %s, component: %d, resource_state: %s, refs: %d, '
            'bindings: %d, task_types: %d, archive_audio: %d, local: %d, '
            'local_cache: %d],'
            % (tjs_string(sid), e["component"], tjs_string(e["resource_state"]),
               e["refs"], e["bindings"], e["task_types"],
               m.get("archive_audio", 0), m.get("local", 0),
               m.get("local_cache", 0)))
    lines.append("  ],")
    lines.append("  edges: [")
    for e in edges:
        lines.append('    %%[from: %s, to: %s],'
                     % (tjs_string(e["from"]), tjs_string(e["to"])))
    lines.append("  ]")
    lines.append("];")
    lines.append("")
    path = os.path.join(game, ON_DEMAND_NAME)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    meta = {
        "table": {"path": path, "sha256": sha256_file(path),
                  "bytes": os.path.getsize(path)},
        "resource_index": {"path": resource_index_path,
                           "sha256": got},
        "counts": counts,
        "declared": {k: int(v) for k, v in declared.items() if k.startswith("on_demand_")},
        "declared_drift": declared_drift,
        "excluded_reason_counts": reason_counts,
        "criteria": "component5 + supported handlers + 41 file-ready + "
                    "no hard resource mode + no type8",
    }
    return meta, eligible, edges


def write_control_resource_map(game, projection_root, package_root):
    """Install the frozen no-trailing-delimiter runtime package into candidate game.

    The large source map stays outside the game.  The projection validates every
    scene shard; the fixed package supplies the exact TJS index and shard bytes.
    Runtime adapters load the index and only the current scene's shard directly
    from the candidate game root.
    """
    index_path = os.path.join(projection_root, CONTROL_MAP_INDEX_NAME)
    if not os.path.isfile(index_path):
        die("E_CONTROL_MAP_INDEX", index_path)
    source_index_sha = sha256_file(index_path)
    if source_index_sha != CONTROL_MAP_INDEX_SHA:
        die("E_CONTROL_MAP_INDEX_SHA", "%s != %s" %
            (source_index_sha, CONTROL_MAP_INDEX_SHA))
    source_index = json.load(open(index_path, "r", encoding="utf-8"))
    if source_index.get("schema") != CONTROL_MAP_RUNTIME_SCHEMA:
        die("E_CONTROL_MAP_SCHEMA", str(source_index.get("schema")))
    source_map_sha = str(source_index.get("source_map_sha256") or "").lower()
    if source_map_sha != CONTROL_MAP_SOURCE_SHA:
        die("E_CONTROL_MAP_SOURCE_SHA", "%s != %s" %
            (source_map_sha, CONTROL_MAP_SOURCE_SHA))
    scenes = source_index.get("scenes") or []
    if len(scenes) != 463:
        die("E_CONTROL_MAP_SCENE_COUNT", str(len(scenes)))

    package_manifest_path = os.path.join(package_root, "package-manifest.json")
    package_evidence_path = os.path.join(package_root, "package-evidence.json")
    package_index_path = os.path.join(package_root, CONTROL_MAP_RUNTIME_INDEX)
    for path, expected, code in (
            (package_manifest_path, CONTROL_MAP_PACKAGE_MANIFEST_SHA,
             "E_CONTROL_MAP_PACKAGE_MANIFEST_SHA"),
            (package_evidence_path, CONTROL_MAP_PACKAGE_EVIDENCE_SHA,
             "E_CONTROL_MAP_PACKAGE_EVIDENCE_SHA"),
            (package_index_path, CONTROL_MAP_PACKAGE_INDEX_SHA,
             "E_CONTROL_MAP_PACKAGE_INDEX_SHA")):
        if not os.path.isfile(path):
            die(code, path)
        got = sha256_file(path)
        if got != expected:
            die(code, "%s != %s" % (got, expected))
    package_manifest = json.load(open(package_manifest_path, "r", encoding="utf-8"))
    package_evidence = json.load(open(package_evidence_path, "r", encoding="utf-8"))
    package_counts = package_manifest.get("counts", {})
    if (package_manifest.get("schema") != "otv-control-resource-runtime-package/1"
            or package_manifest.get("source_map_sha256") != CONTROL_MAP_SOURCE_SHA
            or package_manifest.get("source_index_sha256") != CONTROL_MAP_INDEX_SHA
            or package_counts.get("scenes") != 463
            or package_counts.get("control_edges") != 1599
            or package_counts.get("unresolved_control_edges") != 0
            or package_counts.get("resource_binding_groups") != 44326
            or package_manifest.get("shard_bytes") != 22682873
            or package_manifest.get("runtime_index", {}).get("path") != CONTROL_MAP_RUNTIME_INDEX
            or package_manifest.get("runtime_index", {}).get("sha256") != CONTROL_MAP_PACKAGE_INDEX_SHA
            or package_manifest.get("runtime_arrays", {}).get("trailing_delimiters") is not False
            or package_evidence.get("result") != "pass"
            or not all(package_evidence.get("checks", {}).values())):
        die("E_CONTROL_MAP_PACKAGE_CONTRACT", package_root)

    runtime_root = os.path.join(game, CONTROL_MAP_RUNTIME_DIR)
    shard_root = os.path.join(runtime_root, "shards")
    os.makedirs(shard_root, exist_ok=True)
    seen = set()
    runtime_rows = []
    total_bytes = 0
    total_edges = 0
    total_bindings = 0
    projection_real = os.path.realpath(projection_root)
    for row in scenes:
        sid = str(row.get("id") or "")
        if not re.fullmatch(r"[A-Z0-9_]+", sid) or sid in seen:
            die("E_CONTROL_MAP_SCENE_ID", sid)
        seen.add(sid)
        rel = str(row.get("path") or "")
        if not rel or os.path.isabs(rel):
            die("E_CONTROL_MAP_SHARD_PATH", "%s:%s" % (sid, rel))
        source_path = os.path.realpath(os.path.join(projection_root, rel))
        try:
            if os.path.commonpath((projection_real, source_path)) != projection_real:
                die("E_CONTROL_MAP_SHARD_ESCAPE", "%s:%s" % (sid, rel))
        except ValueError:
            die("E_CONTROL_MAP_SHARD_ESCAPE", "%s:%s" % (sid, rel))
        if not os.path.isfile(source_path):
            die("E_CONTROL_MAP_SHARD_MISSING", "%s:%s" % (sid, rel))
        got = sha256_file(source_path)
        want = str(row.get("sha256") or "").lower()
        if got != want:
            die("E_CONTROL_MAP_SHARD_SHA", "%s:%s != %s" % (sid, got, want))
        edge_count = int(row.get("edge_count", -1))
        binding_count = int(row.get("binding_count", -1))
        if edge_count < 0 or binding_count < 0:
            die("E_CONTROL_MAP_SHARD_COUNTS", sid)
        target_name = sid + ".tjs"
        package_shard_path = os.path.join(package_root, CONTROL_MAP_RUNTIME_DIR,
                                          "shards", target_name)
        if not os.path.isfile(package_shard_path):
            die("E_CONTROL_MAP_PACKAGE_SHARD_MISSING", sid)
        package_shard_sha = sha256_file(package_shard_path)
        if package_shard_sha != got:
            die("E_CONTROL_MAP_PACKAGE_SHARD_SHA", "%s:%s != %s" %
                (sid, package_shard_sha, got))
        target_path = os.path.join(shard_root, target_name)
        shutil.copyfile(package_shard_path, target_path)
        target_sha = sha256_file(target_path)
        if target_sha != got:
            die("E_CONTROL_MAP_COPY_SHA", sid)
        size = os.path.getsize(target_path)
        total_bytes += size
        total_edges += edge_count
        total_bindings += binding_count
        runtime_rows.append({
            "id": sid,
            "path": CONTROL_MAP_RUNTIME_DIR + "/shards/" + target_name,
            "sha256": got,
            "edge_count": edge_count,
            "binding_count": binding_count,
            "bytes": size,
        })
    if len(seen) != 463:
        die("E_CONTROL_MAP_SCENE_UNIQUE", str(len(seen)))
    if total_edges != int(source_index.get("control_edge_count", -1)):
        die("E_CONTROL_MAP_EDGE_COUNT", str(total_edges))
    if total_bindings != int(source_index.get("resource_binding_count", -1)):
        die("E_CONTROL_MAP_BINDING_COUNT", str(total_bindings))
    if (total_edges != package_counts["control_edges"]
            or total_bindings != package_counts["resource_binding_groups"]
            or total_bytes != package_manifest["shard_bytes"]):
        die("E_CONTROL_MAP_PACKAGE_COUNTS", package_root)

    runtime_index_path = os.path.join(game, CONTROL_MAP_RUNTIME_INDEX)
    shutil.copyfile(package_index_path, runtime_index_path)
    if sha256_file(runtime_index_path) != CONTROL_MAP_PACKAGE_INDEX_SHA:
        die("E_CONTROL_MAP_PACKAGE_INDEX_COPY_SHA", runtime_index_path)
    return {
        "schema": CONTROL_MAP_RUNTIME_SCHEMA,
        "source_map_sha256": CONTROL_MAP_SOURCE_SHA,
        "source_index": {"path": index_path, "sha256": source_index_sha},
        "package_manifest": {"path": package_manifest_path,
                              "sha256": CONTROL_MAP_PACKAGE_MANIFEST_SHA},
        "package_evidence": {"path": package_evidence_path,
                             "sha256": CONTROL_MAP_PACKAGE_EVIDENCE_SHA},
        "runtime_index": {"path": runtime_index_path,
                          "sha256": sha256_file(runtime_index_path),
                          "bytes": os.path.getsize(runtime_index_path)},
        "shards_root": shard_root,
        "scene_count": len(runtime_rows),
        "edge_count": total_edges,
        "binding_count": total_bindings,
        "shard_bytes": total_bytes,
        "scenes": runtime_rows,
        "runtime_load_policy": "one current-scene shard; no whole-map load",
    }


def validate_seam_source(index, eligible):
    scene_by_id = {s.get("id"): s for s in index.get("scenes") or []}
    src = scene_by_id.get(SEAM_FROM)
    dst = scene_by_id.get(SEAM_TO)
    if not src or not dst:
        die("E_SEAM_SCENE", "%s/%s" % (SEAM_FROM, SEAM_TO))
    if src.get("component") != 5 or dst.get("component") != 5:
        die("E_SEAM_COMPONENT")
    if dst.get("loadable") != 1 and SEAM_TO not in eligible:
        die("E_SEAM_TARGET_NOT_CONSUMABLE", SEAM_TO)
    edge_ok = any(e.get("from") == SEAM_FROM and e.get("to") == SEAM_TO
                  and e.get("supported") is True
                  for e in index.get("edges") or [])
    if not edge_ok:
        die("E_SEAM_EDGE", "%s>%s" % (SEAM_FROM, SEAM_TO))
    path = os.path.join(D_NATURAL_LIBRARY, "scene_library", "scenes",
                        SEAM_ENTRY + ".tjs")
    if not os.path.isfile(path):
        die("E_SEAM_ENTRY_FILE", path)
    text = open(path, "r", encoding="utf-8", errors="replace").read()
    m = re.search(r"exec_task_ids:\s*\[([^\]]*)\]", text)
    if not m:
        die("E_SEAM_EXEC", SEAM_ENTRY)
    exec_ids = {int(x.strip()) for x in m.group(1).split(",") if x.strip().isdigit()}
    if SEAM_START_TASK not in exec_ids:
        die("E_SEAM_TASK", str(SEAM_START_TASK))
    m2 = None
    task_pat = r"\s*%\[id:\s*" + str(SEAM_START_TASK) + r","
    for line in text.splitlines():
        if re.match(task_pat, line) and 'task_type: "NextScene"' in line:
            m2 = re.search(r'next_scene:\s*"([^"]*)"', line)
            break
    if not m2 or m2.group(1) != SEAM_TO:
        die("E_SEAM_NEXT", "%s" % (m2.group(1) if m2 else "absent"))
    return path


def write_continue_seam(cand, index, eligible, args):
    validate_seam_source(index, eligible)
    seam_dir = os.path.join(cand, SEAM_DIR)
    os.makedirs(seam_dir, exist_ok=True)
    seam = [
        "// generated by build_otv_scene_candidate.py - explicit continuation seam",
        "// Source evidence: the old real run ended D1 task51 NextScene S01_02E.",
        "// This is data, not a save: save/global/audio/stage are not restored.",
        "OTV_CONTINUE_SEAM = %[",
        '  mode: "d1_nextscene_on_demand",',
        "  scene: %s," % tjs_string(SEAM_ENTRY),
        "  edge_from: %s," % tjs_string(SEAM_FROM),
        "  edge_to: %s," % tjs_string(SEAM_TO),
        "  start_task: %d," % SEAM_START_TASK,
        "  choice: %d," % SEAM_CHOICE,
        "  tag: %s," % tjs_string(SEAM_TAG),
        "  cg_flags: [%s]," % ", ".join(str(x) for x in SEAM_CG_FLAGS),
        "  cg_flags_text: %s," % tjs_string(",".join(str(x) for x in SEAM_CG_FLAGS)),
        "  stage_carry: 0,",
        "  saved_state: 0,",
        "  provenance: %s" % tjs_string(SEAM_PROVENANCE),
        "];",
        "",
    ]
    seam_path = os.path.join(seam_dir, SEAM_NAME)
    with open(seam_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(seam))
    drive = [
        "// explicit continuation drive: stop at the first body of the target scene",
        "OTV_TEST_DRIVE = %[ mode: \"natural\", select: -1, nojump: 0, "
        "stop: \"scene_body\", stop_scene: " + tjs_string(SEAM_TO) + " ];",
        "",
    ]
    drive_path = os.path.join(seam_dir, SEAM_DRIVE_NAME)
    with open(drive_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(drive))
    cmd_path = os.path.join(cand, "start-continuation.cmd")
    cmd = [
        "@echo off",
        "setlocal",
        'set "CANDIDATE=%~dp0"',
        'if not exist "%CANDIDATE%runtime\\tvpwin32.exe" goto missing',
        'if not exist "%CANDIDATE%game\\startup.tjs" goto missing',
        f'if not exist "%CANDIDATE%seam\\{SEAM_NAME}" goto missing',
        f'if not exist "%CANDIDATE%seam\\{SEAM_DRIVE_NAME}" goto missing',
        'if exist "%CANDIDATE%game\\otv_continue_seam.tjs" goto unsafe',
        'if exist "%CANDIDATE%game\\otv_test_drive.tjs" goto unsafe',
        'if exist "%CANDIDATE%game\\otv_component_test.tjs" goto unsafe',
        'if exist "%CANDIDATE%game\\otv_seam_start.txt" goto unsafe',
        f'copy /y "%CANDIDATE%seam\\{SEAM_NAME}" "%CANDIDATE%game\\{SEAM_NAME}" >nul',
        "if errorlevel 1 goto missing",
        f'copy /y "%CANDIDATE%seam\\{SEAM_DRIVE_NAME}" '
        f'"%CANDIDATE%game\\{SEAM_DRIVE_NAME}" >nul',
        "if errorlevel 1 goto missing",
        '> "%CANDIDATE%game\\otv_auto.txt" echo auto',
        'if not exist "%CANDIDATE%game\\otv_auto.txt" goto missing',
        "echo Starting OTV continuation seam S01_02D1 task51 -> S01_02E "
        "on-demand; stop at scene body.",
        '"%CANDIDATE%runtime\\tvpwin32.exe" "%CANDIDATE%game"',
        'set "RC=%ERRORLEVEL%"',
        f'del /q "%CANDIDATE%game\\{SEAM_NAME}" 2>nul',
        f'del /q "%CANDIDATE%game\\{SEAM_DRIVE_NAME}" 2>nul',
        'del /q "%CANDIDATE%game\\otv_auto.txt" 2>nul',
        "exit /b %RC%",
        ":unsafe",
        "echo Test/seam flag already present; refusing to start.",
        "pause",
        "exit /b 2",
        ":missing",
        "echo Candidate incomplete.",
        "pause",
        "exit /b 1",
        "",
    ]
    with open(cmd_path, "w", encoding="ascii", newline="\n") as f:
        f.write("\n".join(cmd))
    meta = {
        "entry": tjs_path(cmd_path),
        "seam": {"path": seam_path, "sha256": sha256_file(seam_path)},
        "drive": {"path": drive_path, "sha256": sha256_file(drive_path)},
        "from": SEAM_FROM, "to": SEAM_TO, "entry_scene": SEAM_ENTRY,
        "start_task": SEAM_START_TASK, "choice": SEAM_CHOICE,
        "tag": SEAM_TAG, "cg_flags": SEAM_CG_FLAGS,
        "stop": {"kind": "scene_body", "scene": SEAM_TO},
        "saved_state": 0, "stage_carry": 0,
        "provenance": SEAM_PROVENANCE,
    }
    return meta


def make_movie_overlay(cand, roots):
    """Merge read-only movie dirs into a hardlink overlay (no media copy).

    Both the candidate and the movie roots are on D:, so os.link keeps one
    physical copy while giving game/movies a single complete directory.  The
    first root wins on a name collision; identical/ambiguous duplicates are
    rejected instead of silently choosing a different file.
    """
    overlay = os.path.join(cand, "movie-overlay")
    if os.path.exists(overlay):
        die("E_MOVIE_OVERLAY_EXISTS", overlay)
    os.makedirs(overlay)
    rows = {}
    for root in roots:
        if not root or not os.path.isdir(root):
            die("E_MOVIE_ROOT", str(root))
        for name in sorted(os.listdir(root)):
            src = os.path.join(root, name)
            if not os.path.isfile(src):
                continue
            if name in rows:
                if os.path.getsize(src) != rows[name]["bytes"]:
                    die("E_MOVIE_AMBIGUOUS", "%s from %s" % (name, src))
                continue
            dst = os.path.join(overlay, name)
            try:
                os.link(src, dst)
            except OSError as exc:
                die("E_MOVIE_LINK", "%s -> %s: %s" % (src, dst, exc))
            rows[name] = {"source": src, "bytes": os.path.getsize(dst),
                          "sha256": sha256_file(dst)}
    if not rows:
        die("E_MOVIE_EMPTY", ",".join(roots))
    return overlay, rows


def add_local_movie_bindings(overlay, rows, resource_index_path, movie_adapter_path,
                             expected_sha=""):
    """Stage verified local_movie bindings at the path consumed by MoviePlay."""
    if not os.path.isfile(resource_index_path):
        die("E_MOVIE_RESOURCE_INDEX", resource_index_path)
    if sha256_file(resource_index_path) != (expected_sha or G_RES_INDEX_SHA).lower():
        die("E_MOVIE_RESOURCE_INDEX_SHA", resource_index_path)
    if not os.path.isfile(movie_adapter_path):
        die("E_MOVIE_ADAPTER", movie_adapter_path)
    with open(movie_adapter_path, "r", encoding="utf-8") as stream:
        movie_adapter_lines = stream.readlines()
    with open(resource_index_path, "r", encoding="utf-8") as stream:
        resource_index = json.load(stream)
    roots = resource_index.get("roots") or {}
    entries = resource_index.get("entries") or {}
    added = []
    for key, entry in sorted(entries.items()):
        if entry.get("kind") != "movie" or entry.get("mode") != "local_movie":
            continue
        root_name = str(entry.get("root") or "")
        root_raw = str(roots.get(root_name) or "").strip()
        local = str(entry.get("local") or "").replace("/", os.sep).replace("\\", os.sep)
        consumer = str(entry.get("consumer") or "").replace("\\", "/")
        id_match = re.fullmatch(r"movie:(\d+)", str(key))
        if not root_raw or not local or os.path.isabs(local) or not id_match:
            die("E_MOVIE_LOCAL_BINDING", str(key))
        movie_id = id_match.group(1)
        adapter_line = next((line for line in movie_adapter_lines
                             if re.search(r"OTV_MOVIE_ENTRIES\[\s*%s\s*\]" % movie_id,
                                          line)), "")
        key_match = re.search(r'key:\s*"([^"]+)"', adapter_line)
        rel_match = re.search(r'rel:\s*"([^"]+)"', adapter_line)
        adapter_key = key_match.group(1) if key_match else ""
        adapter_rel = rel_match.group(1).replace("\\", "/") if rel_match else ""
        name = os.path.basename(adapter_rel)
        if (adapter_key != key or not adapter_rel.startswith("movies/") or not name
                or os.path.basename(consumer) != name):
            die("E_MOVIE_ADAPTER_BINDING", str(key))
        root = os.path.abspath(root_raw)
        source = os.path.abspath(os.path.join(root, local))
        if os.path.commonpath([root, source]).casefold() != root.casefold():
            die("E_MOVIE_LOCAL_ESCAPE", str(key))
        if os.path.basename(local) != name or not name.lower().endswith(".mp4"):
            die("E_MOVIE_CONSUMER_PATH", "%s -> %s" % (key, consumer))
        if not os.path.isfile(source):
            die("E_MOVIE_LOCAL_MISSING", "%s: %s" % (key, source))
        expected_bytes = int(entry.get("bytes", -1))
        expected_sha = str(entry.get("sha256") or "").lower()
        if (os.path.getsize(source) != expected_bytes or not expected_sha
                or sha256_file(source) != expected_sha):
            die("E_MOVIE_LOCAL_HASH", str(key))

        target = os.path.join(overlay, name)
        if os.path.isfile(target):
            if os.path.getsize(target) != expected_bytes or sha256_file(target) != expected_sha:
                die("E_MOVIE_LOCAL_AMBIGUOUS", "%s: %s" % (key, target))
        else:
            try:
                os.link(source, target)
            except OSError as exc:
                if exc.errno == errno.EXDEV or getattr(exc, "winerror", None) == 17:
                    # Cross-volume hardlinks are unavailable. Copy only this
                    # explicitly indexed movie and verify bytes below.
                    shutil.copy2(source, target)
                else:
                    die("E_MOVIE_LOCAL_STAGE", "%s -> %s: %s" % (source, target, exc))
            if (os.path.getsize(target) != expected_bytes
                    or sha256_file(target) != expected_sha):
                die("E_MOVIE_LOCAL_STAGE_HASH", str(key))
            rows[name] = {"source": source, "bytes": expected_bytes,
                          "sha256": expected_sha}
            added.append({"key": key, "name": name, "source": source,
                          "bytes": expected_bytes, "sha256": expected_sha})
    return added


def cmd_build_library(args):
    """Assemble the D59 all-463 lazy-library normal candidate.

    The 27-scene runtime-all candidate is reused only for its small code and
    read-only assets/movies targets.  The all463 scene data stays in the D37
    root and is linked through D59/data/otv_scene_library; no 293 MB copy.
    """
    cand = os.path.abspath(args.candidate)
    otv_root = os.path.abspath(args.otv_source_root) if args.otv_source_root else G_OTV
    tool_root = otv_root if args.otv_source_root else TOOL
    library_root = (os.path.abspath(args.library_root) if getattr(args, "library_root", "")
                    else D59_LIBRARY)
    task_root = (os.path.abspath(args.resource_task_root)
                 if getattr(args, "resource_task_root", "")
                 else cand + "-task-root")
    if os.path.lexists(task_root):
        die("E_TASK_ROOT_EXISTS", task_root)
    if _inside(cand, task_root) or _inside(task_root, cand):
        die("E_TASK_ROOT_OVERLAP", "%s <> %s" % (cand, task_root))
    frontend = os.path.join(otv_root, "otv_task_scene_frontend.tjs")
    inout_adapter = os.path.join(otv_root, "otv_inout_act_adapter.tjs")
    scene_library = os.path.join(otv_root, "otv_scene_library.tjs")
    movie_adapter = (os.path.abspath(args.movie_adapter) if args.movie_adapter
                    else os.path.join(otv_root, "otv_movie_task_adapter.tjs"))
    if os.path.exists(cand):
        die("E_CANDIDATE_EXISTS", cand)
    if not os.path.isdir(H37_RUNTIME):
        die("E_H37_RUNTIME", H37_RUNTIME)
    src_game = os.path.join(H37_RUNTIME, "game")
    if not os.path.isdir(src_game):
        die("E_H37_GAME", src_game)
    game = os.path.join(cand, "game")
    runtime = os.path.join(cand, "runtime")
    resource_cache_root = os.path.join(task_root, "cache", "resources")
    os.makedirs(resource_cache_root, exist_ok=False)
    os.makedirs(game)
    copied = []
    for name in sorted(os.listdir(src_game)):
        src = os.path.join(src_game, name)
        if not os.path.isfile(src):
            continue
        if not name.lower().endswith(".tjs") or name == "startup.tjs":
            continue
        shutil.copy2(src, os.path.join(game, name))
        copied.append(name)
    module_names = (
        ("otv_task_scene_frontend.tjs", "startup.tjs"),
        ("otv_audio_test_mute_adapter.tjs", "otv_audio_test_mute_adapter.tjs"),
        ("otv_backlog_message.tjs", "otv_backlog_message.tjs"),
        ("otv_canvas_mapping.tjs", "otv_canvas_mapping.tjs"),
        ("otv_character_geo_bridge.tjs", "otv_character_geo_bridge.tjs"),
        ("otv_character_lifecycle_adapter.tjs", "otv_character_lifecycle_adapter.tjs"),
        ("otv_entry_state_adapter.tjs", "otv_entry_state_adapter.tjs"),
        ("otv_eyecatch_sync_adapter.tjs", "otv_eyecatch_sync_adapter.tjs"),
        ("otv_global_story_state.tjs", "otv_global_story_state.tjs"),
        ("otv_human_geometry_adapter.tjs", "otv_human_geometry_adapter.tjs"),
        ("otv_inout_act_adapter.tjs", "otv_inout_act_adapter.tjs"),
        ("otv_movie_task_adapter.tjs", "otv_movie_task_adapter.tjs"),
        ("otv_resource_demand_adapter.tjs", "otv_resource_demand_adapter.tjs"),
        ("otv_runtime_effect_adapter.tjs", "otv_runtime_effect_adapter.tjs"),
        ("otv_scene_library.tjs", "otv_scene_library.tjs"),
        ("otv_story_choice_consumer.tjs", "otv_story_choice_consumer.tjs"),
        ("otv_story_entry_events.tjs", "otv_story_entry_events.tjs"),
    )
    for source_name, name in module_names:
        src = movie_adapter if source_name == "otv_movie_task_adapter.tjs" else os.path.join(otv_root, source_name)
        if not os.path.isfile(src):
            die("E_G_MODULE", src)
        shutil.copy2(src, os.path.join(game, name))
    # Optional thread-160 normal-continuation helper.
    prefix_resume_meta = stage_prefix_resume(otv_root, game)
    write_resource_task_root(game, task_root)
    library_root_config = write_scene_library_root(game, library_root)
    verify_frontend_handlers(frontend)
    if not os.path.isdir(library_root) or not os.path.isfile(
            os.path.join(library_root, "index.tjs")):
        die("E_LIBRARY_ROOT", library_root)
    supplement = os.path.join(D_NATURAL_LIBRARY, "scene_library", "index_supplement.tjs")
    if not os.path.isfile(supplement):
        die("E_NATURAL_SUPPLEMENT", supplement)
    runtime_index = (os.path.abspath(args.runtime_scene_index)
                     if getattr(args, "runtime_scene_index", "")
                     else os.path.join(otv_root, "runtime_scene_index.json"))
    idx = json.load(open(runtime_index, "r", encoding="utf-8"))
    counts = idx.get("counts", {})
    if counts.get("nodes") != 463 or counts.get("loadable") != 27 or counts.get("blocked") != 436:
        die("E_INDEX_COUNTS", json.dumps(counts, ensure_ascii=False))
    overlay = idx.get("production_overlay", {})
    overlay_n = int(overlay.get("overlay_loadable", -1))
    effective_n = int(overlay.get("effective_loadable", -1))
    if overlay_n <= 0 or effective_n != 27 + overlay_n \
            or overlay_n != len(overlay.get("scenes") or []):
        die("E_OVERLAY_COUNTS")
    m09 = [x for x in idx.get("scenes", []) if x.get("id") == "M09_01"]
    if not m09 or not m09[0].get("loadable"):
        die("E_M09_NOT_LOADABLE")

    on_demand_meta, demand_eligible, demand_edges = write_on_demand_table(
        game, args.resource_index, idx, getattr(args, "allow_on_demand_declared_drift", False),
        getattr(args, "resource_index_sha", ""))
    control_resource_map = write_control_resource_map(
        game, args.control_map_root, args.control_map_package_root)
    seam_meta = None
    if getattr(args, "continue_seam", False):
        seam_meta = write_continue_seam(cand, idx, demand_eligible, args)

    assets = os.path.realpath(os.path.join(src_game, "assets"))
    movies_src = os.path.realpath(os.path.join(src_game, "movies"))
    movies_extra = os.path.realpath(args.movies_root)
    movies_extra_roots = [os.path.realpath(p) for p in (args.extra_movies_root or [])]
    runtime_target = os.path.realpath(os.path.join(H37_RUNTIME, "runtime"))
    for target in (assets, movies_src, movies_extra, runtime_target,
                   resource_cache_root, *movies_extra_roots):
        if not os.path.isdir(target):
            die("E_JUNCTION_TARGET", target)
    movie_roots = [movies_src, movies_extra] + movies_extra_roots
    movie_overlay, movie_files = make_movie_overlay(cand, movie_roots)
    local_movie_bindings = add_local_movie_bindings(
        movie_overlay, movie_files, args.resource_index, movie_adapter,
        getattr(args, "resource_index_sha", ""))
    subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(game, "assets"), assets],
                   capture_output=True, text=True, check=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(game, "movies"), movie_overlay],
                   capture_output=True, text=True, check=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", runtime, runtime_target],
                   capture_output=True, text=True, check=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(game, "otv_scene_overlay"),
                    D_NATURAL_LIBRARY], capture_output=True, text=True, check=True)
    resource_cache_junction = os.path.join(game, "otv_demand_resource_cache")
    subprocess.run(["cmd", "/c", "mklink", "/J", resource_cache_junction,
                    resource_cache_root], capture_output=True, text=True, check=True)

    start = os.path.join(cand, "start.cmd")
    start_text = "\n".join([
        "@echo off",
        "setlocal",
        'set "CANDIDATE=%~dp0"',
        'if not exist "%CANDIDATE%runtime\\tvpwin32.exe" goto missing',
        'if not exist "%CANDIDATE%game\\startup.tjs" goto missing',
        'if not exist "%CANDIDATE%game\\otv_scene_overlay\\scene_library\\index_supplement.tjs" goto missing',
        'if not exist "%CANDIDATE%game\\otv_control_resource_map\\index.tjs" goto missing',
        'if exist "%CANDIDATE%game\\otv_auto.txt" goto unsafe',
        'if exist "%CANDIDATE%game\\otv_shot.txt" goto unsafe',
        'if exist "%CANDIDATE%game\\otv_ec_evidence.txt" goto unsafe',
        'if exist "%CANDIDATE%game\\otv_geo_evidence.txt" goto unsafe',
        'if exist "%CANDIDATE%game\\otv_audio_test_mute.txt" goto unsafe',
        'if exist "%CANDIDATE%game\\otv_seam_start.txt" goto unsafe',
        'if exist "%CANDIDATE%game\\otv_component_test.tjs" goto unsafe',
        'if exist "%CANDIDATE%game\\otv_test_drive.tjs" goto unsafe',
        'if exist "%CANDIDATE%game\\otv_continue_seam.tjs" goto unsafe',
        "echo Starting OTV all463 lazy library normal entry (S01_01); no test flag.",
        '"%CANDIDATE%runtime\\tvpwin32.exe" "%CANDIDATE%game"',
        "exit /b 0",
        ":unsafe",
        "echo Test flag found; normal entry refuses to start.",
        "pause",
        "exit /b 2",
        ":missing",
        "echo Candidate incomplete.",
        "pause",
        "exit /b 1",
        "",
    ])
    open(start, "w", encoding="ascii", newline="\n").write(start_text)

    manifest = {
        "schema": "otv-all463-production-candidate/60",
        "candidate": cand,
        "frontend": {"path": frontend, "sha256": sha256_file(frontend)},
        "resource_demand": resource_demand_manifest(game, task_root,
                                                     otv_root, tool_root),
        "inout_act_adapter": {"path": inout_adapter, "sha256": sha256_file(inout_adapter)},
        "movie_task_adapter": {"path": movie_adapter, "sha256": sha256_file(movie_adapter)},
        "scene_library": {"path": scene_library, "sha256": sha256_file(scene_library)},
        "scene_library_root_config": {
            "path": library_root_config,
            "sha256": sha256_file(library_root_config)},
        "prefix_resume": prefix_resume_meta,
        "runtime_scene_index": {"path": runtime_index,
                                "sha256": sha256_file(runtime_index)},
        "library_root": library_root,
        "library_junction": os.path.join(library_root, "scenes"),
        "library_junction_target": os.path.join(
            r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261101-node5-otv-all-supported-scene-library",
            r"scene-library\all463\scenes"),
        "counts": {"nodes": 463, "edges": 514, "components": 6,
                   "loadable": 27, "blocked": 436, "scene_bytes": 292896544,
                   "base_loadable": 27, "overlay_loadable": overlay_n,
                   "effective_loadable": effective_n},
        "production_overlay": {
            "root": D_NATURAL_LIBRARY,
            "junction": os.path.join(game, "otv_scene_overlay"),
            "supplement": supplement,
            "supplement_sha256": sha256_file(supplement),
            "base_loadable": 27,
            "overlay_loadable": overlay_n,
            "effective_loadable": effective_n,
        },
        "resource_cache": {
            "root": resource_cache_root,
            "game_junction": resource_cache_junction,
            "game_storage_prefix": "otv_demand_resource_cache/",
            "target": "cache/resources below the per-run task root",
        },
        "on_demand": on_demand_meta,
        "control_resource_map": control_resource_map,
        "continue_seam": seam_meta,
        "movies": {
            "overlay": movie_overlay,
            "game_junction": os.path.join(game, "movies"),
            "roots": movie_roots,
            "files": movie_files,
            "local_movie_bindings": local_movie_bindings,
            "mode": "hardlink overlay plus hash-verified local_movie staging",
        },
        "junctions": [
            {"name": "assets", "target": assets},
            {"name": "movies", "target": movie_overlay},
            {"name": "runtime", "target": runtime_target},
            {"name": "otv_scene_overlay", "target": D_NATURAL_LIBRARY},
            {"name": "otv_demand_resource_cache", "target": resource_cache_root},
        ],
        "normal_entry": start,
        "continue_entry": (seam_meta["entry"] if seam_meta else ""),
        "normal_volume": "frontend UISettingGet preserved; no mute/test flag",
        "runtime_launched": False,
        "gui_launched": False,
        "sound_launched": False,
        "copied_tjs": len([n for n in os.listdir(game)
                           if n.lower().endswith(".tjs")]),
        "limits": [
            "Static assembly only; no TVP/VM/GUI/audio or 463-scene load was run.",
            "Base index keeps 463/27; explicit overlay scenes are loadable only through the persistent supplement.",
            "On-demand gate keeps loadable=34/463 unchanged; it only permits a natural, source-edged, supported, resource-file-ready scene after a runtime resource preflight.",
            "S01_01 is the normal entry; M01_01 is an explicit mid-story demo only.",
            "48/02 OiaSetType8Strict(1) keeps Type8 explicitly unsupported.",
            "41 nameplate is not an original CharaIcon replacement.",
            "41 resource demand remains disabled until its preflight sentinel and service are present.",
            "48 observed effect 40/0 is a target pale-veil adaptation, not original shader pixels.",
            "48 SpriteQuake detached target is outside the draw lists; no visible shake is claimed for the dangling Texture197 case.",
            "The continuation seam is not a save: only the old run's observed CG flags 1,2,3 are seeded; stage/audio/global carry is not restored.",
            "The thread122 control/resource map is packaged as a verified small index and per-scene shards; runtime loads only the current shard.",
        ],
    }
    with open(os.path.join(cand, "candidate_manifest.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(json.dumps({"candidate": cand, "normal_entry": start,
                      "counts": manifest["counts"],
                      "on_demand": on_demand_meta["counts"],
                      "control_resource_map": {
                          "scene_count": control_resource_map["scene_count"],
                          "edge_count": control_resource_map["edge_count"],
                          "binding_count": control_resource_map["binding_count"],
                          "shard_bytes": control_resource_map["shard_bytes"]},
                      "continue_entry": manifest["continue_entry"],
                      "frontend_sha256": manifest["frontend"]["sha256"],
                      "scene_library_sha256": manifest["scene_library"]["sha256"]},
                     ensure_ascii=False, sort_keys=True))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--candidate", required=True)
    b.add_argument("--sources-file", default="")
    b.add_argument("--assets-root", default="")
    b.add_argument("--allow-missing", action="store_true")
    b.add_argument("--allow-on-demand-declared-drift", action="store_true",
                   help="accept a larger derived on-demand gate after new capability handlers; "
                        "the declared drift is recorded in candidate_manifest.json")
    b.add_argument("--movie-file", default="")
    b.add_argument("--movie-adapter", default="")
    b.add_argument("--resource-task-root", default=RES_TASK_ROOT)
    b.add_argument("--resource-index-sha", default="",
                   help="override the pinned resource-index SHA for an explicit new index")
    r = sub.add_parser("run")
    r.add_argument("--candidate", required=True)
    r.add_argument("--result", default=os.path.join(H, "verify-run", "m03-run-result.json"))
    r.add_argument("--probe", default=os.path.join(H, "evidence", "continuity_probe.json"))
    r.add_argument("--timeout", type=int, default=900)
    lib = sub.add_parser("library")
    lib.add_argument("--candidate", default=os.path.join(D59_ROOT, r"candidate\otv"))
    lib.add_argument("--resource-task-root", default="",
                     help="new unique task root; empty derives <candidate>-task-root")
    lib.add_argument("--resource-index", default=G_RES_INDEX)
    lib.add_argument("--resource-index-sha", default="",
                     help="override the pinned resource-index SHA for an explicit new index")
    lib.add_argument("--control-map-root", default=CONTROL_MAP_ROOT)
    lib.add_argument("--control-map-package-root", default=CONTROL_MAP_PACKAGE_ROOT)
    lib.add_argument("--continue-seam", action="store_true")
    lib.add_argument("--movies-root", default=MOVIES_ROOT)
    lib.add_argument("--extra-movies-root", action="append", default=[])
    lib.add_argument("--movie-adapter", default="")
    lib.add_argument("--allow-on-demand-declared-drift", action="store_true",
                     help="accept a larger derived on-demand gate after new capability handlers; "
                          "the declared drift is recorded in candidate_manifest.json")
    lib.add_argument("--library-root", default="",
                     help="candidate-local refreshed library root (index.tjs + scenes "
                          "junction); empty keeps the shared D59 root")
    lib.add_argument("--otv-source-root", default="")
    lib.add_argument("--runtime-scene-index", default="",
                     help="explicit frozen runtime_scene_index.json; path/SHA are recorded")
    source_only = sub.add_parser(
        "source-only",
        help="copy regular source files only; explicit links are never traversed")
    source_only.add_argument("--source-candidate", required=True,
                             help="existing candidate root, read-only")
    source_only.add_argument("--candidate", required=True,
                             help="new candidate root under the workspace")
    source_only.add_argument("--share-link", action="append", default=[],
                             metavar="REL=TARGET",
                             help="read-only directory link to reuse; required for every source link")
    source_only.add_argument("--private-link", action="append", default=[],
                             metavar="REL=TARGET",
                             help="private link target below --resource-task-root")
    source_only.add_argument("--exclude-path", action="append", default=[],
                             metavar="REL",
                             help="additional source-relative file/directory to exclude")
    source_only.add_argument("--empty-dir", action="append", default=[],
                             metavar="REL",
                             help="exclude any source subtree there and create a new empty candidate directory")
    source_only.add_argument("--overlay", action="append", default=[],
                             metavar="REL=SOURCE",
                             help="copy a small source overlay over the candidate-local path")
    source_only.add_argument("--resource-task-root", default="",
                             help="pre-created, attempt-owned resource task root; only bound, never written")
    source_only.add_argument("--shared-resource-root", default="",
                             help="read-only resource cache input for OtvResConfigure sharedRoot")
    source_only.add_argument("--max-copy-bytes", type=int, default=128 * 1024 * 1024,
                             help="fail before output creation if regular sources exceed this size")
    args = ap.parse_args()
    if args.cmd == "build":
        return cmd_build(args)
    if args.cmd == "run":
        return cmd_run(args)
    if args.cmd == "library":
        return cmd_build_library(args)
    if args.cmd == "source-only":
        return cmd_source_only(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
