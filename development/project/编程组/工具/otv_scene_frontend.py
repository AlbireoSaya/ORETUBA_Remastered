#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
otv_scene_frontend.py — OTV 前三章真实连续 wrapper（H33L）
================================================================
复用冻结的 K12 parser 与 H33J 稳定 base（不修改 base）：
  * source → task graph 由同目录 `otv_scene_frontend_base.py` + K12
    `otv_lossless_blocks.build_blocks` 完成；不依赖生产工具自指路径。
  * 本轮新增：多子参数角色开立/动作（CharacterOpen/BS/Action 一次多角色）、
    SpriteBG Rule 遮罩转场（源 N -> RULE{N-1}）、Message FontScale、
    FadeOut SpriteDelete、CharacterDelete Fade/FadeWait。
  * 原文/素材只在本机 bundle/candidate；stdout 只有结构/计数/路径/hash/状态。
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import sys
from functools import lru_cache
from pathlib import Path

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = str(Path(__file__).resolve().parents[4])
FROZEN_BUILDER = os.path.join(HERE, "otv_scene_frontend_base.py")
PARSER_DIR = os.path.join(
    ROOT, r"工程\我们没有翅膀——格雷塔迦露德与柳木原\编程组\工具")
SOURCE_ROOT = os.path.join(
    ROOT, r"工程\我们没有翅膀PSV\脚本解包")
DEFAULT_SOURCES = [
    os.path.join(SOURCE_ROOT, "M01_01"),
    os.path.join(SOURCE_ROOT, "M01_02"),
    os.path.join(SOURCE_ROOT, "M01_03"),
    os.path.join(SOURCE_ROOT, "M01_04"),
    os.path.join(SOURCE_ROOT, "M02_01"),
    os.path.join(SOURCE_ROOT, "M02_02"),
    os.path.join(SOURCE_ROOT, "M02_03"),
    os.path.join(SOURCE_ROOT, "M02_04"),
    os.path.join(SOURCE_ROOT, "M02_05"),
    os.path.join(SOURCE_ROOT, "M02_06"),
    os.path.join(SOURCE_ROOT, "M02_07"),
    os.path.join(SOURCE_ROOT, "M02_08"),
    os.path.join(SOURCE_ROOT, "M03_01"),
    os.path.join(SOURCE_ROOT, "M03_02"),
    os.path.join(SOURCE_ROOT, "M04_01"),
    os.path.join(SOURCE_ROOT, "M04_02"),
    os.path.join(SOURCE_ROOT, "M04_03"),
    os.path.join(SOURCE_ROOT, "M05_01"),
    os.path.join(SOURCE_ROOT, "M05_02"),
    os.path.join(SOURCE_ROOT, "M06_01"),
    os.path.join(SOURCE_ROOT, "M06_02"),
    os.path.join(SOURCE_ROOT, "M06_03"),
    os.path.join(SOURCE_ROOT, "M07_01"),
    os.path.join(SOURCE_ROOT, "M07_02"),
    os.path.join(SOURCE_ROOT, "M08_01"),
]
DEFAULT_ASSETS = os.path.join(ROOT, r"工程\我们没有翅膀PSV\素材\美咲线")
DEFAULT_NAMES = os.path.join(ROOT, r"工程\我们没有翅膀PSV\美咲线清单\名字表.tsv")
DEFAULT_CGMODE = os.path.join(SOURCE_ROOT, "CGMODE")
DEFAULT_CHRACT = os.path.join(SOURCE_ROOT, "chract")
DEFAULT_RULE_DIR = os.path.join(HERE, "rule-assets")

BUNDLE_SCHEMA = "otv-scene-bundle/2"
SUMMARY_SCHEMA = "otv-continuity-build/1"
VERIFY_SCHEMA = "otv-continuity-verification/1"

# The original CG and SystemData archives have independent ordinal spaces.
CPK_LISTS = Path(ROOT) / "工程/我们没有翅膀PSV/工具/美咲线过程脚本/_cpklist"


@lru_cache(maxsize=1)
def eye_file_tables():
    tables = []
    for archive, pattern in (("CG", r"EC[0-9]+\.png"),
                             ("SystemData", r"ec_bg[0-9]+[A-Z]?\.png")):
        listing = (CPK_LISTS / (archive + ".cpk.txt")).read_text("utf-8-sig")
        names = tuple(name.strip() for name in listing.splitlines()
                      if re.fullmatch(pattern, name.strip(), re.IGNORECASE))
        if not names or len(names) != len(set(name.lower() for name in names)):
            raise ValueError("Missing or duplicate eye image in " + archive)
        tables.append(names)
    return tuple(tables)


def eye_image_name(mode, fields):
    if mode == "0" and len(fields) >= 2:
        table, ordinal, base = eye_file_tables()[0], fields[1], 1
    elif mode == "1" and len(fields) >= 3:
        table, ordinal, base = eye_file_tables()[1], fields[2], 0
    else:
        return ""
    if not re.fullmatch(r"[+-]?[0-9]+", str(ordinal).strip()):
        return ""
    index = int(ordinal) - base
    return table[index] if 0 <= index < len(table) else ""


# RULE###.PNG 与 InOut Type / SpriteBG Rule 的对应：源序数 0 = Simple，
# N>0 -> RULE{N-1}.PNG（2026-10-08 Lucifen B4 证伪 N->RULE{N}；金标 rule
# 最大值 111，PC/ETC 均有 111 件 0..110）。M03 实源 0/40/43/66/67 对应
# 文件 0/39/42/65/66。
RULE_EXTRACT_IDS = (39, 42, 65, 66)

TYPE8_PRESET_ANNOTATION = re.compile(r"rule_in\s+(\d+)\s*,\s*(\d+)")


def nearest_rule_in_annotation(recs, header_line):
    """Nearest //rule_in RULE,MS annotation immediately above a task header.

    The annotation is part of the preserved source (the original script's
    rule-in macro call). It is the only surviving rule-number input for the
    InOut Type8 preset: the native 0x82 case itself reads no task payload.
    Stop at the first non-comment record so a comment for an earlier task is
    never re-used.
    """
    line = int(header_line or 0)
    for idx in range(line - 2, max(-1, line - 10), -1):
        if not (0 <= idx < len(recs)):
            continue
        rec = recs[idx]
        kind = rec.get("kind")
        if kind == "blank":
            continue
        if kind != "comment":
            break
        m = TYPE8_PRESET_ANNOTATION.search(rec.get("text", ""))
        if m:
            return int(m.group(1)), int(m.group(2))
    return None, None


def load_base():
    spec = importlib.util.spec_from_file_location("otv_frozen_base", FROZEN_BUILDER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BASE = load_base()
BASE.PARSER_DIR = PARSER_DIR
BASE.AUDIO_TABLE = os.path.join(ROOT, r"工程\我们没有翅膀PSV\美咲线清单\音频清单.tsv")
BUILD_BLOCKS = BASE.load_parser()


def die(code, msg=""):
    print("[FATAL] %s %s" % (code, msg), file=sys.stderr)
    raise SystemExit(2)


def sha(p):
    return BASE.sha256_file(p)


class SceneAssets:
    def __init__(self, assets_root, rule_dir, chr_dir, chract_path):
        self.root = assets_root
        self.rule_dir = rule_dir
        self.chr_dir = chr_dir
        self.chract_path = chract_path
        self.idx = BASE.AssetIndex(assets_root)
        self.resources = {}
        self.missing = []
        self.chr_cache = {}
        self.action_cache = {}

    def add(self, rel, kind, src, source_note):
        if rel in self.resources:
            return self.resources[rel]["path"]
        if not src or not os.path.isfile(src):
            self.missing.append({"rel": rel, "kind": kind, "source": source_note})
            return ""
        ent = {
            "rel": rel,
            "kind": kind,
            "path": "assets/otv/" + rel,
            "bytes": os.path.getsize(src),
            "sha256": sha(src),
            "src": src,
            "source": source_note,
        }
        self.resources[rel] = ent
        return ent["path"]

    def texture(self, tid, name):
        if str(tid) == "0":
            rel = "images/etc/black.png"
            if self.idx.exists(rel):
                return self.add(rel, "texture", os.path.join(self.root, rel.replace("/", os.sep)),
                                "PSV 素材/美咲线/" + rel)
            return ""
        rel = self.idx.resolve_texture(tid, name)
        if not rel:
            self.missing.append({"rel": "texture:%s:%s" % (tid, name), "kind": "texture"})
            return ""
        return self.add(rel, "texture", os.path.join(self.root, rel.replace("/", os.sep)),
                        "PSV 素材/美咲线/" + rel)

    def voice(self, vid, name):
        rel = self.idx.resolve_voice(vid, name)
        if not rel:
            self.missing.append({"rel": "voice:%s:%s" % (vid, name), "kind": "voice"})
            return ""
        return self.add(rel, "voice", os.path.join(self.root, rel.replace("/", os.sep)),
                        "PSV 素材/美咲线/" + rel)

    def bgm(self, bid):
        rel = self.idx.resolve_bgm(bid)
        if not rel:
            self.missing.append({"rel": "bgm:%s" % bid, "kind": "bgm"})
            return ""
        return self.add(rel, "bgm", os.path.join(self.root, rel.replace("/", os.sep)),
                        "PSV 素材/美咲线/" + rel)

    def se(self, sid):
        rel = self.idx.resolve_se(sid)
        if not rel:
            self.missing.append({"rel": "se:%s" % sid, "kind": "se"})
            return ""
        return self.add(rel, "se", os.path.join(self.root, rel.replace("/", os.sep)),
                        "PSV 素材/美咲线/" + rel)

    def eyecatch(self, mode, fields):
        name = eye_image_name(str(mode), fields)
        if not name:
            return ""
        rel = "images/eyecatch/" + name
        if not self.idx.exists(rel):
            rel = self.idx._find(name, ("images/eyecatch", "images/cg"))
        if not rel:
            self.missing.append({"rel": "eyecatch:" + name, "kind": "eyecatch"})
            return ""
        return self.add(rel, "eyecatch", os.path.join(self.root, rel.replace("/", os.sep)),
                        "PSV 素材/美咲线/" + rel)

    def rule(self, rid):
        name = "RULE%03d.PNG" % rid
        rel = "images/etc/" + name
        src = os.path.join(self.root, rel.replace("/", os.sep))
        if os.path.isfile(src):
            return self.add(rel, "rule", src, "PSV 素材/美咲线/" + rel)
        src2 = os.path.join(self.rule_dir, name)
        if os.path.isfile(src2):
            return self.add(rel, "rule", src2, "ETC.cpk::" + name)
        return ""

    def rule_for_source(self, number):
        """Map the source Rule/InOut Type ordinal to the RULE file ordinal.

        Proven convention: 0 = Simple (no file); N>0 -> RULE{N-1}.PNG.
        Evidence: 2026-10-08 Lucifen B4 falsified N->RULE{N}; gold timeline
        rule max 111, PC/ETC have 111 files 0..110.  Type 8 remains a
        consumer-semantic unknown and is handled by the caller, not here.
        """
        n = int(number)
        if n <= 0:
            return ""
        return self.rule(n - 1)

    def _load_chr(self, c):
        if c in self.chr_cache:
            return self.chr_cache[c]
        path = os.path.join(self.chr_dir, "chr%03d.txt" % c)
        out = {"offset_y": 0, "sprites": {}}
        if os.path.isfile(path):
            try:
                text = open(path, "rb").read().decode("cp932")
            except Exception:
                text = ""
            cur = None
            for line in text.splitlines():
                s = line.strip()
                h = re.match(r"\[Sprite(\d+)\]", s)
                if h:
                    cur = int(h.group(1))
                    out["sprites"].setdefault(cur, {})
                    continue
                q = re.match(r":([^\s]+)\s+(.*)$", s)
                if not q:
                    continue
                k, v = q.group(1), q.group(2)
                if cur is None:
                    if k == "OffsetY":
                        nums = BASE.ints(v)
                        out["offset_y"] = nums[0] if nums else 0
                    continue
                if k in ("Character", "Texture"):
                    out["sprites"][cur][k] = v
            for sp in out["sprites"].values():
                if "Character" not in sp or "Texture" not in sp:
                    continue
                nums = BASE.ints(sp["Character"])
                if len(nums) < 4:
                    continue
                m = re.search(r"//\s*([A-Za-z0-9_]+)", sp["Texture"])
                sp["name"] = m.group(1) if m else ""
                sp["key"] = tuple(nums[:4])
        self.chr_cache[c] = out
        return out

    def character(self, number):
        nums = BASE.ints(number)
        if len(nums) < 5:
            return {}
        c = nums[0]
        key = tuple(nums[1:5])
        table = self._load_chr(c)
        sp = None
        for s in table["sprites"].values():
            if s.get("key") == key:
                sp = s
                break
        if not sp or not sp.get("name"):
            self.missing.append({"rel": "character:%s" % number, "kind": "character"})
            return {}
        name = sp["name"]
        rel = self.idx.by_stem.get(name.lower())
        if not rel:
            self.missing.append({"rel": "character:%s:%s" % (number, name), "kind": "character"})
            return {}
        path = self.add(rel, "character", os.path.join(self.root, rel.replace("/", os.sep)),
                        "CHR.cpk/" + name + " (chr%03d)" % c)
        return {"res": path, "name": name, "key": "%d,%d,%d,%d" % key,
                "number": number, "offset_y": table["offset_y"], "table": c}

    def action(self, aid):
        aid = BASE.as_int(aid)
        if aid in self.action_cache:
            return self.action_cache[aid]
        frames = []
        total = 0
        loop = 0
        if os.path.isfile(self.chract_path):
            text = open(self.chract_path, "rb").read().decode("cp932")
            lines = text.splitlines()
            start = None
            for i, line in enumerate(lines):
                if line.strip() == "[Action%d]" % aid:
                    start = i
                    break
            if start is not None:
                cur = None
                for line in lines[start + 1:]:
                    s = line.strip()
                    if s.startswith("[Action"):
                        break
                    m = re.match(r":Frame\s+(\d+)", s)
                    if m:
                        total = int(m.group(1))
                        continue
                    m = re.match(r":Loop\s+(\d+)", s)
                    if m:
                        loop = int(m.group(1))
                        continue
                    m = re.match(r"\[Frame(\d+)\]", s)
                    if m:
                        cur = {"f": int(m.group(1)), "x": 0, "y": 0, "roll": 0,
                               "alpha": 255, "priority": 0, "scale": 1.0}
                        frames.append(cur)
                        continue
                    q = re.match(r":(X|Y|Roll|Alpha|Priority|Scale)\s+(-?[0-9.]+)", s)
                    if q and cur is not None:
                        cur[q.group(1).lower()] = float(q.group(2)) if "." in q.group(2) else int(q.group(2))
        self.action_cache[aid] = {"id": aid, "frames": frames, "total": total, "loop": loop}
        return self.action_cache[aid]


def load_cgmode(path):
    out = {}
    page = -1
    lst = -1
    textures = []
    if not os.path.isfile(path):
        return out
    for line in open(path, "rb").read().decode("cp932").splitlines():
        s = line.strip()
        m = re.match(r"\[Page(\d+)\]", s)
        if m:
            page = int(m.group(1))
            continue
        m = re.match(r"\[List(\d+)\]", s)
        if m:
            lst = int(m.group(1))
            textures = []
            continue
        m = re.match(r":Texture\s+(.*)$", s)
        if m:
            textures = BASE.ints(m.group(1))
            continue
        m = re.match(r":Flag\s+(.*)$", s)
        if m:
            for f in BASE.ints(m.group(1)):
                out[f] = {"page": page, "list": lst, "textures": textures[:]}
    return out


def emit_tjs_value(value):
    """Serialize additive trace records using the same TJS object literal form."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return BASE.tjs_quote(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(emit_tjs_value(v) for v in value) + "]"
    if isinstance(value, dict):
        return "%[" + ", ".join(
            "%s: %s" % (k, emit_tjs_value(v)) for k, v in value.items()) + "]"
    raise TypeError("E_TJS_VALUE_TYPE:" + type(value).__name__)


def scene_name_text(value):
    """Source :SceneName value.

    split_raw_value() removes a *matched* quote pair.  S03C_04B has three
    lines that open a quote and never close it (StartUp/Task110/Task140, all
    rest-of-line values); the opening quote is the field delimiter, not text,
    so drop only that unmatched delimiter and keep the rest verbatim.
    """
    s = str(value)
    if s.startswith('"') and not s.endswith('"'):
        s = s[1:]
    return s.strip()


def emit_param(p):
    parts = ["id: %d" % p["id"], "name: %s" % BASE.tjs_quote(p["name"]),
             "task_type: %s" % BASE.tjs_quote(p["task_type"]),
             "line: %d" % p["line"]]
    props = ", ".join("%%[k: %s, v: %s]" % (BASE.tjs_quote(it["k"]), BASE.tjs_quote(it["v"]))
                      for it in p["props"])
    parts.append("props: [%s]" % props)
    parts.append("task_ref: %s" % BASE.tjs_quote(p["task_ref"]))
    parts.append("source_node: %s" % emit_tjs_value(p["source_node"]))
    return "%[" + ", ".join(parts) + "]"


def emit_task(t):
    keys = [
        ("id", t["id"]), ("name", t["name"]), ("task_type", t["task_type"]),
        ("tag_name", t["tag_name"]), ("parent", t["parent"]),
        ("line", t["line"]), ("close_line", t["close_line"]),
        ("start", t["start"]), ("end", t["end"]),
        ("text", t["text"]), ("text_kind", t["text_kind"]),
        ("scene_name", t["scene_name"]),
        ("name_id", t["name_id"]), ("name_text", t["name_text"]),
        ("voice_id", t["voice_id"]), ("voice_res", t["voice_res"]),
        ("texture_id", t["texture_id"]), ("texture_name", t["texture_name"]),
        ("texture_res", t["texture_res"]),
        ("texture_role", t["texture_role"]),
        ("texture_asset_id", t["texture_asset_id"]),
        ("texture_asset_path", t["texture_asset_path"]),
        ("texture_asset_name", t["texture_asset_name"]),
        ("live_sprite_key_id", t["live_sprite_key_id"]),
        ("live_sprite_key_selector", t["live_sprite_key_selector"]),
        ("live_sprite_key_selector_known", t["live_sprite_key_selector_known"]),
        ("pos_x", t["pos_x"]), ("pos_y", t["pos_y"]), ("priority", t["priority"]),
        ("fade_in", t["fade_in"]), ("fade_wait", t["fade_wait"]),
        ("time", t["time"]), ("arg_type", t["arg_type"]), ("param", t["param"]),
        ("effect_number", t["effect_number"]), ("effect_id", t["effect_id"]),
        ("effect_fade", t["effect_fade"]), ("fade_frames", t["fade_frames"]),
        ("visible", t["visible"]), ("window_number", t["window_number"]),
        ("div", t["div"]), ("cgflag", t["cgflag"]), ("image_raw", t["image_raw"]),
        ("wait_flag", t["wait_flag"]), ("end_wait", t["end_wait"]),
        ("next_tag", t["next_tag"]), ("jump_tag", t["jump_tag"]),
        ("next_scene", t["next_scene"]),
        ("bgm_id", t["bgm_id"]), ("bgm_res", t["bgm_res"]),
        ("se_id", t["se_id"]), ("se_res", t["se_res"]),
        ("eyecatch_mode", t["eyecatch_mode"]), ("eyecatch_index", t["eyecatch_index"]),
        ("eyecatch_res", t["eyecatch_res"]),
        ("rule_id", t["rule_id"]), ("rule_res", t["rule_res"]),
        ("trans_kind", t["trans_kind"]), ("rule_missing", t["rule_missing"]),
        ("chara_icon_ids", t["chara_icon_ids"]), ("chara_icon_count", t["chara_icon_count"]),
        ("chara_icon_names", t["chara_icon_names"]),
        ("char_res", t["char_res"]), ("char_name", t["char_name"]),
        ("char_key", t["char_key"]), ("char_number", t["char_number"]),
        ("char_offset_y", t["char_offset_y"]), ("char_color", t["char_color"]),
        ("char_priority", t["char_priority"]), ("char_fade", t["char_fade"]),
        ("char_fade_wait", t["char_fade_wait"]), ("char_end_wait", t["char_end_wait"]),
        ("char_bs", t["char_bs"]), ("char_action", t["char_action"]),
        ("char_action_loop", t["char_action_loop"]),
        ("char_action_total", t["char_action_total"]),
        ("char_grayscale", t["char_grayscale"]),
        ("sprite_rule", t["sprite_rule"]), ("sprite_tex_id", t["sprite_tex_id"]),
        ("sprite_tex_res", t["sprite_tex_res"]), ("sprite_scale", t["sprite_scale"]),
        ("sprite_grayscale", t["sprite_grayscale"]),
        ("sprite_number", t["sprite_number"]),
        ("sprite_delete_fade", t["sprite_delete_fade"]),
        ("sprite_delete_wait", t["sprite_delete_wait"]),
        ("sprite_delete_time", t["sprite_delete_time"]),
        ("msg_font_scale", t["msg_font_scale"]),
        ("fadeout_sprite_delete", t["fadeout_sprite_delete"]),
        ("move_time", t["move_time"]), ("move_wait", t["move_wait"]),
        ("char_move_time", t["char_move_time"]), ("char_move_wait", t["char_move_wait"]),
        ("flash_in", t["flash_in"]), ("flash_out", t["flash_out"]), ("flash_color", t["flash_color"]),
        ("quake_time", t["quake_time"]), ("quake_param", t["quake_param"]),
        ("quake_wait", t["quake_wait"]), ("quake_end_wait", t["quake_end_wait"]),
        ("cgflag_page", t["cgflag_page"]), ("cgflag_list", t["cgflag_list"]),
        ("cgflag_textures", t["cgflag_textures"]),
    ]
    parts = []
    for k, v in keys:
        if isinstance(v, str):
            parts.append("%s: %s" % (k, BASE.tjs_quote(v)))
        elif isinstance(v, bool):
            parts.append("%s: %s" % (k, "true" if v else "false"))
        elif isinstance(v, float):
            parts.append("%s: %s" % (k, repr(v)))
        elif isinstance(v, list):
            parts.append("%s: [%s]" % (k, ", ".join(BASE.tjs_quote(x) for x in v)))
        else:
            parts.append("%s: %d" % (k, int(v)))
    frames = ", ".join("%%[f: %d, x: %s, y: %s, roll: %s, alpha: %d, priority: %d, scale: %s]"
                       % (f["f"], repr(f["x"]), repr(f["y"]), repr(f["roll"]),
                          int(f["alpha"]), int(f["priority"]), repr(f["scale"]))
                       for f in t["char_action_frames"])
    parts.append("char_action_frames: [%s]" % frames)
    specs = []
    for s in t.get("char_specs", []):
        sframes = ", ".join("%%[f: %d, x: %s, y: %s, roll: %s, alpha: %d, priority: %d, scale: %s]"
                            % (f["f"], repr(f["x"]), repr(f["y"]), repr(f["roll"]),
                               int(f["alpha"]), int(f["priority"]), repr(f["scale"]))
                            for f in s["action_frames"])
        specs.append(
            "%%[number: %s, res: %s, name: %s, key: %s, offset_y: %d, x: %d, y: %d, "
            "priority: %d, color: %s, grayscale: %d, action: %d, action_loop: %d, "
            "action_total: %d, action_frames: [%s]]"
            % (BASE.tjs_quote(s["number"]), BASE.tjs_quote(s["res"]), BASE.tjs_quote(s["name"]),
               BASE.tjs_quote(s["key"]), int(s["offset_y"]), int(s["x"]), int(s["y"]),
               int(s["priority"]), BASE.tjs_quote(s["color"]), int(s["grayscale"]),
               int(s["action"]), int(s["action_loop"]), int(s["action_total"]), sframes))
    parts.append("char_specs: [%s]" % ", ".join(specs))
    params = ", ".join(emit_param(p) for p in t["params"])
    parts.append("params: [%s]" % params)
    props = ", ".join("%%[k: %s, v: %s]" % (BASE.tjs_quote(p["k"]), BASE.tjs_quote(p["v"]))
                      for p in t["props"])
    parts.append("props: [%s]" % props)
    parts.append("task_ref: %s" % BASE.tjs_quote(t["task_ref"]))
    parts.append("source_node: %s" % emit_tjs_value(t["source_node"]))
    return "%[" + ", ".join(parts) + "]"


def emit_scene(s):
    lines = []
    lines.append("    %[")
    lines.append("      id: %s," % BASE.tjs_quote(s["id"]))
    lines.append("      scene_name: %s," % BASE.tjs_quote(s["scene_name"]))
    lines.append("      scene_name_source: %s," % BASE.tjs_quote(s["scene_name_source"]))
    lines.append("      source: %%[path: %s, bytes: %d, sha256: %s, lines: %d, source_ref: %s],"
                 % (BASE.tjs_quote(s["source"]["path"]), s["source"]["bytes"],
                    BASE.tjs_quote(s["source"]["sha256"]), s["source"]["lines"],
                    BASE.tjs_quote(s["source"]["source_ref"])))
    lines.append("      source_trace: %s," % emit_tjs_value({
        "relative_path": s["source"]["relative_path"],
        "root_properties": s["source"]["root_properties"],
        "root_unknowns": s["source"]["root_unknowns"],
        "diagnostics": s["source"]["diagnostics"],
    }))
    ui = s["ui"]
    lines.append("      ui: %%[window_w: %d, window_h: %d, window_y: %d, font_scale: %s, name_font_scale: %s, observed: %s],"
                 % (ui["window_w"], ui["window_h"], ui["window_y"],
                    repr(float(ui["font_scale"])), repr(float(ui["name_font_scale"])),
                    "true" if ui["observed"] else "false"))
    lines.append("      tasklist_id: %d," % s["tasklist_id"])
    lines.append("      labels: [%s]," % ", ".join(
        "%%[name: %s, id: %d]" % (BASE.tjs_quote(x["name"]), x["id"]) for x in s["labels"]))
    lines.append("      run_task_ids: [%s]," % ", ".join(str(x) for x in s["run_task_ids"]))
    lines.append("      exec_task_ids: [%s]," % ", ".join(str(x) for x in s["exec_task_ids"]))
    lines.append("      source_control_edges: %s," % emit_tjs_value(s["source_control_edges"]))
    lines.append("      tasks: [")
    lines.append(",\n".join("        " + emit_task(t) for t in s["tasks"]))
    lines.append("      ]")
    lines.append("    ]")
    return "\n".join(lines)


def emit_bundle(path, bundle):
    lines = []
    lines.append("// generated by H33B otv_scene_frontend.py — local-only source text")
    lines.append("var OTV_BUNDLE = %[")
    lines.append("  schema: %s," % BASE.tjs_quote(bundle["schema"]))
    lines.append("  scenes: [")
    lines.append(",\n".join(emit_scene(s) for s in bundle["scenes"]))
    lines.append("  ],")
    lines.append("  resources: [%s]," % ", ".join(
        "%%[key: %s, kind: %s, path: %s, bytes: %d, sha256: %s]"
        % (BASE.tjs_quote(r["rel"]), BASE.tjs_quote(r["kind"]), BASE.tjs_quote(r["path"]),
           r["bytes"], BASE.tjs_quote(r["sha256"])) for r in bundle["resources"]))
    lines.append("  cg_flags: [%s]" % ", ".join(
        "%%[id: %d, page: %d, list: %d, textures: %s]"
        % (f["id"], f["page"], f["list"], BASE.tjs_quote(f["textures"]))
        for f in bundle["cg_flags"]))
    lines.append("];")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def emit_bundle_stream(path, scenes, resources, cg_flags):
    """Write the same bundle contract while retaining only one scene at a time."""
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("// generated by H33B otv_scene_frontend.py — local-only source text\n")
        f.write("var OTV_BUNDLE = %[\n")
        f.write("  schema: %s,\n" % BASE.tjs_quote(BUNDLE_SCHEMA))
        f.write("  scenes: [\n")
        first = True
        for scene in scenes:
            if not first:
                f.write(",\n")
            f.write(emit_scene(scene))
            first = False
        f.write("\n  ],\n")
        f.write("  resources: [%s],\n" % ", ".join(
            "%%[key: %s, kind: %s, path: %s, bytes: %d, sha256: %s]"
            % (BASE.tjs_quote(r["rel"]), BASE.tjs_quote(r["kind"]),
               BASE.tjs_quote(r["path"]), r["bytes"], BASE.tjs_quote(r["sha256"]))
            for r in sorted(resources.values(), key=lambda x: x["rel"])))
        f.write("  cg_flags: [%s]\n" % ", ".join(
            "%%[id: %d, page: %d, list: %d, textures: %s]"
            % (entry["id"], entry["page"], entry["list"],
               BASE.tjs_quote(entry["textures"]))
            for entry in cg_flags))
        f.write("];\n")


class SceneBuilder:
    def __init__(self, assets, names, cgmap, source, adv, scene_ids=None):
        self.assets = assets
        self.names = names
        self.cgmap = cgmap
        self.source = source
        self.adv = adv
        self.scene_ids = set(scene_ids or [])

    def build(self):
        data = open(self.source, "rb").read()
        blocks = BUILD_BLOCKS(data)
        recs = blocks["records"]
        nodes = blocks["nodes"]
        source_sha = BASE.sha256_bytes(data)
        sid = os.path.basename(self.source)
        source_ref = "otv-source://%s#sha256=%s" % (sid, source_sha)

        def props_of(n):
            d, tails = {}, {}
            for ln in n["properties"]:
                rec = recs[ln - 1]
                k = rec.get("key") or ""
                v, tail, _ = BASE.split_raw_value(rec.get("value_raw", ""))
                d[k] = v
                tails[k] = tail
            return d, tails

        by_parent = {}
        for n in nodes:
            by_parent.setdefault(n["parent"], []).append(n)

        # Scene title: the StartUp block carries the default :SceneName for
        # every story script; a mid-scene SetSceneName task overrides it on its
        # branch.  Values stay source text and are never printed by the tool.
        scene_name = ""
        scene_name_source = ""
        for node in nodes:
            if node["name"] != "StartUp" or node["parent"] is not None:
                continue
            sp, _st = props_of(node)
            if "SceneName" in sp:
                scene_name = scene_name_text(sp["SceneName"])
                scene_name_source = "StartUp:SceneName"
            break

        tasks = []
        for node in nodes:
            props, tails = props_of(node)
            ty = (props.get("Tasktype", "") or "").strip('"')
            task = {
                "id": node["id"], "name": node["name"] or "", "task_type": ty,
                "task_ref": "%s&node=%d" % (source_ref, int(node["id"])),
                "source_node": BASE.source_node_ref(node, recs, source_ref),
                "tag_name": (props.get("Name", "").strip('"') if ty == "Tag" else ""),
                "parent": -1 if node["parent"] is None else node["parent"],
                "line": node["header_line"] or 0, "close_line": node["close_line"] or 0,
                "start": node["start"], "end": node["end"],
                "text": "", "text_kind": "", "scene_name": "",
                "name_id": BASE.as_int(props.get("Name", "0")),
                "name_text": "", "voice_id": 0, "voice_res": "",
                "texture_id": -1, "texture_name": "", "texture_res": "",
                "texture_role": "none", "texture_asset_id": -1,
                "texture_asset_path": "", "texture_asset_name": "",
                "live_sprite_key_id": -1,
                "live_sprite_key_selector": -1,
                "live_sprite_key_selector_known": 0,
                "pos_x": 640, "pos_y": 360, "priority": 0,
                "fade_in": 0, "fade_wait": 0, "time": 0,
                "arg_type": str(props.get("Type", "")), "param": str(props.get("Param", "")),
                "effect_number": str(props.get("EffectNumber", "")),
                "effect_id": BASE.first_int(props.get("EffectNumber", ""), 0),
                "effect_fade": BASE.as_int(props.get("Fade", "0")),
                "fade_frames": BASE.as_int(props.get("Fade", "0")),
                "visible": BASE.as_int(props.get("Visible", "1")),
                "window_number": BASE.as_int(props.get("WindowNumber", "0")),
                "div": BASE.as_int(props.get("Div", "0")),
                "cgflag": BASE.as_int(props.get("CGFlag", "0")),
                "image_raw": str(props.get("Image", "")),
                "wait_flag": BASE.as_int(props.get("Wait", "0")),
                "end_wait": BASE.as_int(props.get("EndWait", "0")),
                "next_tag": str(props.get("NextTag", "")).strip('"'),
                "jump_tag": str(props.get("JumpNextTag", "")).strip('"'),
                "next_scene": str(props.get("NextScene", "")).strip('"'),
                "bgm_id": -1, "bgm_res": "", "se_id": -1, "se_res": "",
                "eyecatch_mode": "", "eyecatch_index": "", "eyecatch_res": "",
                "rule_id": -1, "rule_res": "", "trans_kind": "", "rule_missing": 0,
                "chara_icon_ids": "", "chara_icon_count": 0, "chara_icon_names": [],
                "char_res": "", "char_name": "", "char_key": "", "char_number": "",
                "char_offset_y": 0, "char_color": "", "char_priority": 0,
                "char_fade": 0, "char_fade_wait": 0, "char_end_wait": 0, "char_bs": 0,
                "char_action": 0, "char_action_loop": 0, "char_action_total": 0,
                "char_action_frames": [], "char_specs": [], "char_grayscale": 0,
                "sprite_rule": 0, "sprite_tex_id": -1, "sprite_tex_res": "",
                "sprite_scale": 1.0, "sprite_grayscale": 0,
                "sprite_number": -1, "sprite_delete_fade": 0,
                "sprite_delete_wait": 0, "sprite_delete_time": 0,
                "move_time": 0, "move_wait": 0,
                "char_move_time": 0, "char_move_wait": 0,
                "msg_font_scale": 1.0, "fadeout_sprite_delete": 0,
                "flash_in": 0, "flash_out": 0, "flash_color": "",
                "quake_time": 0, "quake_param": "", "quake_wait": 0, "quake_end_wait": 0,
                "cgflag_page": -1, "cgflag_list": -1, "cgflag_textures": "",
                "params": [], "props": [{"k": k, "v": v} for k, v in props.items()],
            }
            if ty == "Message" and "Message" in props:
                task["text"] = props["Message"]
                task["text_kind"] = "message"
            elif "Text" in props:
                task["text"] = props["Text"]
                task["text_kind"] = "jump" if ty == "SceneJumpDialog" else "text"
            if ty == "SetSceneName":
                # Source field is :SceneName; keep the literal value for the
                # frontend state setter.  No fallback coercion when absent.
                task["scene_name"] = scene_name_text(props.get("SceneName", ""))
            if task["name_id"]:
                task["name_text"] = self.names.get(task["name_id"], "")
            if "Voice" in props:
                task["voice_id"] = BASE.as_int(props["Voice"])
                task["voice_res"] = self.assets.voice(
                    task["voice_id"], BASE.tail_comment_name(tails.get("Voice", "")))
            if "Texture" in props:
                task["texture_id"] = BASE.as_int(props["Texture"])
                task["texture_name"] = BASE.tail_comment_name(tails.get("Texture", ""))
                task["texture_asset_name"] = task["texture_name"].strip().lower()
                if ty == "SpritePriority":
                    # Native SpritePriority Texture is a live-record selector,
                    # not a drawable file load.  Preserve the source form:
                    # comma tuple -> character selector; <<NAME>> or numeric
                    # -> live sprite record key.  Never resolve a file here.
                    raw_texture = str(props["Texture"]).strip()
                    priority_selector_known = 0
                    if "," in raw_texture:
                        role = "character_selector"
                        tex_id = BASE.first_int(raw_texture, -1)
                    elif re.fullmatch(r"<<[^<>]+>>", raw_texture):
                        role = "live_sprite_record_key"
                        tex_id = -1
                        priority_selector_known = 0
                    elif re.fullmatch(r"-?\d+", raw_texture):
                        role = "live_sprite_record_key"
                        tex_id = int(raw_texture)
                        priority_selector_known = 1
                    else:
                        role = "unknown_sprite_priority_selector"
                        tex_id = -1
                    task["texture_role"] = role
                    task["texture_id"] = tex_id
                    task["texture_res"] = ""
                    task["texture_asset_id"] = -1
                    task["texture_asset_path"] = ""
                    task["live_sprite_key_id"] = (
                        tex_id if role == "live_sprite_record_key" else -1)
                    task["live_sprite_key_selector"] = -1
                    task["live_sprite_key_selector_known"] = (
                        1 if role == "live_sprite_record_key" and priority_selector_known else 0)
                    task["sprite_tex_id"] = -1
                    task["sprite_tex_res"] = ""
                elif ty == "SpriteQuake":
                    # Texture is the live sprite-record primary key here,
                    # not an image request. Native evidence supplies the
                    # constructor's secondary selector (-1); the target must
                    # still be live with this exact pair.
                    task["texture_role"] = "live_sprite_record_key"
                    task["live_sprite_key_id"] = task["texture_id"]
                    task["live_sprite_key_selector"] = -1
                    task["live_sprite_key_selector_known"] = 1
                    task["sprite_tex_id"] = -1
                    task["sprite_tex_res"] = ""
                else:
                    task["texture_role"] = (
                        "drawable_asset_selector"
                        if ty in ("Sprite", "SpriteBG", "SpriteBS")
                        else "asset_selector")
                    raw_texture = str(props["Texture"]).strip()
                    symbolic_texture = bool(re.fullmatch(r"<<[^<>]+>>", raw_texture))
                    if symbolic_texture:
                        # A symbolic source marker with no numeric file identity
                        # must not fall through the numeric 0 -> black.png
                        # shortcut.  Keep it unresolved and let the demand
                        # service/map report the true missing state.
                        task["texture_id"] = -1
                        task["texture_res"] = ""
                        task["texture_asset_id"] = -1
                        task["texture_asset_path"] = ""
                        task["sprite_tex_id"] = -1
                        task["sprite_tex_res"] = ""
                    else:
                        task["texture_asset_id"] = task["texture_id"]
                        if (task["texture_id"] == 197 and
                                task["texture_asset_name"] != "bg41d"):
                            task["texture_res"] = ""
                        else:
                            task["texture_res"] = self.assets.texture(
                                task["texture_id"], task["texture_name"])
                        task["texture_asset_path"] = task["texture_res"]
                        task["sprite_tex_id"] = task["texture_id"]
                        task["sprite_tex_res"] = task["texture_res"]
            pos = BASE.ints(props.get("Position", ""))
            if len(pos) > 0: task["pos_x"] = pos[0]
            if len(pos) > 1: task["pos_y"] = pos[1]
            priority_default = "5" if ty == "SpriteBG" else "0"
            priority_key = "Priority"
            if ty in ("SpriteBG", "SpritePriority") and "Priority" not in props:
                priority_key = "Priolity"
            task["priority"] = BASE.as_int(props.get(priority_key, priority_default))
            task["fade_in"] = BASE.as_int(props.get("FadeIn", "0"))
            task["fade_wait"] = BASE.as_int(props.get("FadeWait", "0"))
            task["time"] = BASE.as_int(props.get("Time", "0"))
            task["sprite_scale"] = float(props.get("Scale", "1") or 1)
            task["sprite_rule"] = BASE.as_int(props.get("Rule", "0"))
            if ty in ("SpriteBG", "SpriteBS", "Sprite"):
                task["sprite_grayscale"] = BASE.as_int(props.get("Grayscale", "0"))
                if task["sprite_rule"] > 0:
                    task["rule_id"] = task["sprite_rule"]
                    task["rule_res"] = self.assets.rule_for_source(task["sprite_rule"])
                    task["rule_missing"] = 0 if task["rule_res"] else 1
            if ty == "Message":
                task["msg_font_scale"] = float(props.get("FontScale", "1") or 1)
            if ty == "FadeOut":
                task["fadeout_sprite_delete"] = BASE.as_int(props.get("SpriteDelete", "0"))
            if "BGM" in props:
                task["bgm_id"] = BASE.as_int(props["BGM"])
                task["bgm_res"] = self.assets.bgm(task["bgm_id"])
            if "SE" in props:
                task["se_id"] = BASE.as_int(props["SE"])
                task["se_res"] = self.assets.se(task["se_id"])
            if "Image" in props:
                parts = [x.strip() for x in str(props["Image"]).split(",")]
                task["eyecatch_mode"] = parts[0] if parts else ""
                task["eyecatch_index"] = parts[1] if len(parts) > 1 else ""
                task["eyecatch_res"] = self.assets.eyecatch(parts[0] if parts else "", parts)
            if ty in ("InOut", "InOut_Act"):
                rid = BASE.first_int(task["arg_type"], -1)
                task["rule_id"] = rid
                if ty == "InOut" and rid >= 0:
                    if rid == 0:
                        # Source convention: 0 = Simple, no RULE file.
                        task["rule_res"] = ""
                        task["trans_kind"] = "crossfade"
                        task["rule_missing"] = 0
                    elif rid == 8:
                        # Source-level Type8 preset: the two remaining rows are
                        # preceded by the preserved //rule_in 4, 200 annotation.
                        # The native 0x82 case reads no Type/Time payload, so the
                        # annotation is the only source input for the rule number.
                        # Do not alias RULE007 or RULE008; rule 4 maps through the
                        # explicit :Rule convention to RULE003.PNG.
                        preset_rule, preset_ms = nearest_rule_in_annotation(
                            recs, node["header_line"])
                        if preset_rule is not None and preset_rule > 0:
                            task["rule_id"] = preset_rule
                            task["rule_res"] = self.assets.rule_for_source(preset_rule)
                            task["trans_kind"] = "rule"
                            task["rule_missing"] = 0 if task["rule_res"] else 1
                            task["type8_preset"] = {
                                "native_type": rid,
                                "source_rule": preset_rule,
                                "source_ms": preset_ms,
                                "source_rule_file": "RULE%03d.PNG" % (preset_rule - 1),
                                "basis": "rule_in_annotation",
                                "time_match": 1 if (
                                    preset_ms is not None
                                    and abs(round(preset_ms * 60 / 1000)
                                            - int(task["time"])) <= 1) else 0,
                            }
                        else:
                            task["rule_res"] = ""
                            task["trans_kind"] = "unknown_type8"
                            task["rule_missing"] = 1
                            task["type8_preset"] = {
                                "native_type": rid,
                                "source_rule": -1,
                                "source_ms": -1,
                                "basis": "missing_rule_in_annotation",
                            }
                    else:
                        task["rule_res"] = self.assets.rule_for_source(rid)
                        task["trans_kind"] = "rule" if task["rule_res"] else "crossfade"
                        task["rule_missing"] = 0 if task["rule_res"] else 1
                else:
                    task["trans_kind"] = "crossfade"
            if ty == "SceneJumpDialog" and "CharaIcon" in props:
                ids = BASE.ints(props["CharaIcon"])
                task["chara_icon_ids"] = ",".join(str(x) for x in ids)
                task["chara_icon_count"] = len(ids)
                task["chara_icon_names"] = [self.names.get(x, "") for x in ids if self.names.get(x, "")]
            if task["cgflag"]:
                ent = self.cgmap.get(task["cgflag"])
                if ent:
                    task["cgflag_page"] = ent["page"]
                    task["cgflag_list"] = ent["list"]
                    task["cgflag_textures"] = ",".join(str(x) for x in ent["textures"])
            for ch in by_parent.get(node["id"], []):
                cp, _ct = props_of(ch)
                cty = (cp.get("Tasktype", "") or "").strip('"')
                task["params"].append({
                    "id": ch["id"], "name": ch["name"] or "", "task_type": cty,
                    "line": ch["header_line"] or 0,
                    "task_ref": "%s&node=%d" % (source_ref, int(ch["id"])),
                    "source_node": BASE.source_node_ref(ch, recs, source_ref, False),
                    "props": [{"k": k, "v": v} for k, v in cp.items()],
                })
            if ty in ("CharacterOpen", "CharacterOpenBS", "CharacterAction"):
                specs = []
                for ch in by_parent.get(node["id"], []):
                    cp, _ = props_of(ch)
                    if "Number" not in cp:
                        continue
                    num = str(cp.get("Number", ""))
                    cinfo = self.assets.character(num)
                    spec = {
                        "number": num, "res": "", "name": "", "key": "", "offset_y": 0,
                        "x": 640, "y": 0, "priority": BASE.as_int(cp.get("Priority", "0")),
                        "color": str(cp.get("Color", "")),
                        "grayscale": BASE.as_int(cp.get("Grayscale", "0")),
                        "action": 0, "action_frames": [], "action_loop": 0, "action_total": 0,
                    }
                    if cinfo:
                        spec["res"] = cinfo["res"]
                        spec["name"] = cinfo["name"]
                        spec["key"] = cinfo["key"]
                        spec["offset_y"] = cinfo["offset_y"]
                    cpos = BASE.ints(cp.get("Position", ""))
                    if len(cpos) > 0: spec["x"] = cpos[0]
                    if len(cpos) > 1: spec["y"] = cpos[1]
                    if ty == "CharacterAction":
                        aid = BASE.as_int(cp.get("Action", "0"))
                        act = self.assets.action(aid)
                        spec["action"] = aid
                        spec["action_frames"] = act["frames"]
                        spec["action_loop"] = act["loop"]
                        spec["action_total"] = act["total"]
                    specs.append(spec)
                task["char_specs"] = specs
                if specs:
                    first = specs[0]
                    task["char_res"] = first["res"]
                    task["char_name"] = first["name"]
                    task["char_key"] = first["key"]
                    task["char_number"] = first["number"]
                    task["char_offset_y"] = first["offset_y"]
                    task["char_color"] = first["color"]
                    task["char_priority"] = first["priority"]
                    task["char_grayscale"] = first["grayscale"]
                    task["pos_x"] = first["x"]
                    task["pos_y"] = first["y"]
                    if ty == "CharacterAction":
                        task["char_action"] = first["action"]
                        task["char_action_frames"] = first["action_frames"]
                        task["char_action_loop"] = first["action_loop"]
                        task["char_action_total"] = first["action_total"]
                task["char_fade"] = BASE.as_int(props.get("Fade", "0"))
                task["char_fade_wait"] = BASE.as_int(props.get("FadeWait", "0"))
                task["char_end_wait"] = BASE.as_int(props.get("EndWait", "0"))
                task["char_bs"] = 1 if ty == "CharacterOpenBS" else 0
            elif ty == "CharacterActionEnd":
                num = str(props.get("Character", ""))
                cinfo = self.assets.character(num)
                if cinfo:
                    task["char_res"] = cinfo["res"]
                    task["char_name"] = cinfo["name"]
                    task["char_key"] = cinfo["key"]
                    task["char_number"] = num
                    task["char_offset_y"] = cinfo["offset_y"]
            elif ty == "CharacterPriority":
                # Source :Number is the same table/individual/expression tuple as
                # CharacterOpen; the lifecycle adapter resolves the live slot by
                # its first two fields.  :Priority is the new layer order.
                task["char_number"] = str(props.get("Number", ""))
                task["char_priority"] = BASE.as_int(props.get("Priority", "0"))
            elif ty == "CharacterMove":
                cprops = props
                for ch in by_parent.get(node["id"], []):
                    cp, _ = props_of(ch)
                    if "Number" in cp:
                        cprops = cp
                        break
                num = str(cprops.get("Number", "") or cprops.get("Character", "") or props.get("Number", ""))
                cinfo = self.assets.character(num)
                if cinfo:
                    task["char_res"] = cinfo["res"]
                    task["char_name"] = cinfo["name"]
                    task["char_key"] = cinfo["key"]
                    task["char_offset_y"] = cinfo["offset_y"]
                task["char_number"] = num
                task["char_color"] = cprops.get("Color", props.get("Color", ""))
                task["char_grayscale"] = BASE.as_int(cprops.get("Grayscale", props.get("Grayscale", "0")))
                task["char_priority"] = BASE.as_int(cprops.get("Priority", props.get("Priority", "0")))
                cpos = BASE.ints(cprops.get("Position", props.get("Position", "")))
                if len(cpos) > 0: task["pos_x"] = cpos[0]
                if len(cpos) > 1: task["pos_y"] = cpos[1]
                task["char_move_time"] = BASE.as_int(props.get("Time", "0"))
                task["char_move_wait"] = BASE.as_int(props.get("Wait", "0"))
            elif ty == "CharacterDelete":
                task["char_fade"] = BASE.as_int(props.get("Fade", "0"))
                task["char_fade_wait"] = BASE.as_int(props.get("FadeWait", "0"))
                task["char_grayscale"] = BASE.as_int(props.get("Grayscale", "0"))
            if ty in ("SpriteMove", "SpriteMoveEnd"):
                if "Texture" in props:
                    task["sprite_tex_id"] = BASE.as_int(props["Texture"])
                    task["sprite_tex_res"] = task["texture_res"]
                elif "Sprite" in props:
                    task["sprite_tex_id"] = BASE.as_int(props["Sprite"])
                    task["sprite_tex_res"] = ""
                task["move_time"] = BASE.as_int(props.get("Time", "0"))
                task["move_wait"] = BASE.as_int(props.get("Wait", "0"))
            elif ty in ("SpriteDelete", "SpriteDeleteBG"):
                task["sprite_number"] = BASE.as_int(props.get("SpriteNumber", "-1"))
                task["sprite_delete_fade"] = BASE.as_int(props.get("FadeOut", "0"))
                task["sprite_delete_wait"] = BASE.as_int(props.get("FadeWait", "0"))
                task["sprite_delete_time"] = BASE.as_int(props.get("Time", "0"))
            elif ty == "Flash":
                task["flash_color"] = props.get("Color", "")
                task["flash_in"] = BASE.as_int(props.get("InTime", "0"))
                task["flash_out"] = BASE.as_int(props.get("OutTime", "0"))
            elif ty == "EffectQuake":
                task["quake_time"] = BASE.as_int(props.get("Time", "0"))
                task["quake_param"] = props.get("Param", "")
                task["quake_wait"] = BASE.as_int(props.get("Wait", "0"))
            elif ty == "EffectQuakeEnd":
                task["quake_end_wait"] = BASE.as_int(props.get("EndWait", "0"))
            tasks.append(task)

        tasklist_id = -1
        for t in tasks:
            if t["name"] == "TaskList":
                tasklist_id = t["id"]
                break
        run = [t for t in tasks if t["parent"] == tasklist_id]
        bidx = len(run) - 1
        for i, t in enumerate(run):
            if t["task_type"] in ("NextScene", "End"):
                bidx = i
                break
        ex = run[:bidx + 1]
        labels = [
            {"name": str(p["v"]).strip('"'), "id": t["id"]}
            for t in tasks if t["task_type"] == "Tag"
            for p in t["props"] if p["k"] == "Name"
        ]
        tags_by_name = {}
        for t in tasks:
            if t["task_type"] == "Tag" and t["tag_name"]:
                tags_by_name.setdefault(t["tag_name"], t["id"])
        source_control_edges = []
        control_fields = {
            "NextScene": "next_scene",
            "NextTag": "next_tag",
            "JumpNextTag": "jump_next_tag",
        }
        for t in tasks:
            for row in t["source_node"].get("properties", []):
                key = row.get("key", "")
                kind = control_fields.get(key)
                if not kind:
                    continue
                value, _tail, _had_comment = BASE.split_raw_value(row.get("value_raw", ""))
                value = str(value).strip()
                if not value:
                    continue
                edge = {
                    "kind": kind,
                    "source_scene": sid,
                    "source_task_id": int(t["id"]),
                    "source_task_ref": t["task_ref"],
                    "source_field": key,
                    "source_line": int(row["line"]),
                    "source_byte_start": int(row["byte_start"]),
                    "source_byte_end": int(row["byte_end"]),
                    "target_value": value,
                }
                if key == "NextScene":
                    edge["target_scene"] = value
                    edge["target_resolved"] = value in self.scene_ids
                else:
                    edge["target_tag"] = value
                    tag_id = tags_by_name.get(value)
                    edge["target_task_id"] = -1 if tag_id is None else int(tag_id)
                    edge["target_resolved"] = tag_id is not None
                source_control_edges.append(edge)
        types = {}
        for t in ex:
            types[t["task_type"]] = types.get(t["task_type"], 0) + 1
        ui = BASE.read_ui_contract(self.adv)
        ui["window_y"] = 720 - ui["window_h"]
        return {
            "id": sid,
            "scene_name": scene_name,
            "scene_name_source": scene_name_source,
            "source": {
                "path": os.path.abspath(self.source), "bytes": len(data), "sha256": source_sha,
                "lines": len(recs), "nodes": len(nodes),
                "relative_path": sid,
                "source_ref": source_ref,
                "root_properties": [BASE.source_row_ref(source_ref, recs[int(line) - 1])
                                    for line in blocks.get("root_properties", [])],
                "root_unknowns": [BASE.source_row_ref(source_ref, recs[int(line) - 1])
                                  for line in blocks.get("root_unknowns", [])],
                "diagnostics": [{"code": str(d.get("code", "")),
                                 "line": int(d.get("line", 0))}
                                for d in blocks.get("diagnostics", [])],
            },
            "ui": ui,
            "tasklist_id": tasklist_id,
            "tasks": tasks,
            "run_task_ids": [t["id"] for t in run],
            "exec_task_ids": [t["id"] for t in ex],
            "source_control_edges": source_control_edges,
            "labels": labels,
            "task_types": types,
            "boundary_id": ex[-1]["id"] if ex else -1,
            "trace": [
                {
                    "id": t["id"], "name": t["name"], "task_type": t["task_type"],
                    "line": t["line"], "close_line": t["close_line"],
                    "start": t["start"], "end": t["end"], "source_sha256": source_sha,
                }
                for t in run
                if t["task_type"] != "End"
                and t["name"] in ("Task100", "Task130", "Task170", "Task180", "Task500",
                                  "Task700", "Task920", "Task940", "Task950", "Task970",
                                  "Task1010", "Task1020", "Task1030", "Task1620", "Task1650",
                                  "Task2020", "Task2040", "Task2460")
            ],
        }


def cmd_build(args):
    sources = list(args.source or [])
    if args.source_list:
        with open(args.source_list, encoding="utf-8-sig") as f:
            sources.extend(line.strip() for line in f if line.strip())
    if not sources:
        sources = list(DEFAULT_SOURCES)
    scene_ids = {os.path.basename(p) for p in sources}
    assets = SceneAssets(args.assets, args.rule_dir, args.chr_dir, args.chract)
    names = BASE.read_name_table(args.names)
    cgmap = load_cgmode(args.cgmode)
    scene_summaries = []
    uniq_missing = []
    missing_seen = set()
    prop_counts = {}
    task_refs = set()
    trace = {
        "source_files": 0, "source_bytes": 0, "source_records": 0,
        "task_nodes": 0, "task_refs": 0, "property_occurrences": 0,
        "root_property_occurrences": 0, "unknown_occurrences": 0,
        "duplicate_property_nodes": 0, "control_edges": 0,
        "control_edges_resolved": 0, "control_edges_unresolved": 0,
    }
    run_count = 0
    exec_count = 0

    def iter_scenes():
        nonlocal run_count, exec_count
        for src in sources:
            s = SceneBuilder(assets, names, cgmap, src, args.adv, scene_ids).build()
            for missing in assets.missing:
                key = json.dumps(missing, sort_keys=True)
                if key not in missing_seen:
                    missing_seen.add(key)
                    uniq_missing.append(missing)
            assets.missing.clear()

            tasks = s["tasks"]
            trace["source_files"] += 1
            trace["source_bytes"] += s["source"]["bytes"]
            trace["source_records"] += s["source"]["lines"]
            trace["task_nodes"] += len(tasks)
            trace["task_refs"] += len(tasks)
            run_count += len(s["run_task_ids"])
            exec_count += len(s["exec_task_ids"])
            trace["root_property_occurrences"] += len(s["source"]["root_properties"])
            trace["unknown_occurrences"] += len(s["source"]["root_unknowns"])
            for task in tasks:
                task_refs.add(task["task_ref"])
                rows = task["source_node"].get("properties", [])
                trace["property_occurrences"] += len(rows)
                trace["unknown_occurrences"] += len(task["source_node"].get("unknowns", []))
                seen_keys = set()
                for row in rows:
                    key = row.get("key", "")
                    prop_counts[key] = prop_counts.get(key, 0) + 1
                    if key in seen_keys:
                        trace["duplicate_property_nodes"] += 1
                        break
                    seen_keys.add(key)
            edges = s["source_control_edges"]
            trace["control_edges"] += len(edges)
            trace["control_edges_resolved"] += sum(
                1 for edge in edges if edge.get("target_resolved"))
            trace["control_edges_unresolved"] += sum(
                1 for edge in edges if not edge.get("target_resolved"))

            scene_summaries.append({
                "id": s["id"], "source": s["source"], "ui": s["ui"],
                "tasklist_id": s["tasklist_id"], "run_count": len(s["run_task_ids"]),
                "exec_count": len(s["exec_task_ids"]),
                "task_types": s["task_types"], "labels": s["labels"],
                "boundary_id": s["boundary_id"], "trace": s["trace"],
            })
            yield s

    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    cg_flags = [
            {"id": k, "page": v["page"], "list": v["list"],
             "textures": ",".join(str(x) for x in v["textures"])}
            for k, v in sorted(cgmap.items())
        ]
    bpath = os.path.join(out, "otv_scene_bundle.tjs")
    partial_path = bpath + ".partial"
    try:
        emit_bundle_stream(partial_path, iter_scenes(), assets.resources, cg_flags)
    except Exception:
        if os.path.isfile(partial_path):
            os.remove(partial_path)
        raise
    if uniq_missing:
        for m in uniq_missing:
            print("[MISS] %s" % json.dumps(m, ensure_ascii=False))
        if not args.allow_missing:
            os.remove(partial_path)
            die("E_RESOURCE_MISSING", "%d" % len(uniq_missing))
        print("[allow-missing] count=%d (explicit dependency coverage; not runtime support)" % len(uniq_missing))
    os.replace(partial_path, bpath)

    if not args.no_copy_resources:
        for ent in sorted(assets.resources.values(), key=lambda x: x["rel"]):
            dst = os.path.join(out, ent["path"].replace("/", os.sep))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(ent["src"], dst)
            if BASE.sha256_file(dst) != ent["sha256"]:
                die("E_RESOURCE_COPY_HASH", ent["rel"])

    total_tasks = trace["task_nodes"]

    summary = {
        "schema": SUMMARY_SCHEMA,
        "scenes": scene_summaries,
        "totals": {
            "scenes": trace["source_files"],
            "tasks": total_tasks,
            "run": run_count,
            "exec": exec_count,
        },
        "traceability": {
            "schema": "otv-taskdsl-trace/1",
            "scope": "selected_scene_sources_only",
            **trace,
            "task_refs_unique": len(task_refs),
            "property_key_count": len(prop_counts),
            "property_keys": sorted(prop_counts),
            "resource_materialized": not args.no_copy_resources,
        },
        "parser": {"files": BASE.parser_meta(), "forbidden_imports": ["otv_source_audit"]},
        "missing": uniq_missing,
        "resources": {
            "unique": len(assets.resources),
            "kinds": kind_counts(assets.resources.values()),
            "entries": [
                {"rel": e["rel"], "kind": e["kind"], "bytes": e["bytes"], "sha256": e["sha256"]}
                for e in sorted(assets.resources.values(), key=lambda x: x["rel"])
            ],
        },
        "rules": [
            {
                "id": i,
                "rel": "images/etc/RULE%03d.PNG" % i,
                "entry": "ETC.cpk::RULE%03d.PNG" % i,
                "bytes": assets.resources.get("images/etc/RULE%03d.PNG" % i, {}).get("bytes", 0),
                "sha256": assets.resources.get("images/etc/RULE%03d.PNG" % i, {}).get("sha256", ""),
            }
            for i in (0,) + RULE_EXTRACT_IDS
        ],
        "character_sources": [
            {"path": os.path.join(SOURCE_ROOT, "chr012.txt"), "bytes": os.path.getsize(os.path.join(SOURCE_ROOT, "chr012.txt")),
             "sha256": BASE.sha256_file(os.path.join(SOURCE_ROOT, "chr012.txt"))},
            {"path": args.chract, "bytes": os.path.getsize(args.chract),
             "sha256": BASE.sha256_file(args.chract)},
        ],
        "cgmode_source": {"path": args.cgmode, "bytes": os.path.getsize(args.cgmode),
                          "sha256": BASE.sha256_file(args.cgmode)},
        "cg_flags": {"count": len(cgmap), "entries": cg_flags},
        "bundle": {"path": bpath, "bytes": os.path.getsize(bpath),
                   "sha256": BASE.sha256_file(bpath), "schema": BUNDLE_SCHEMA},
        "limitations": [
            "M03_01..M03_02 only; stops at M04_01 boundary",
            "InOut_Act type/param semantics remain unknown; crossfade used",
            "CharaIcon icon art unavailable; name-table chips rendered instead",
            "CGFlag is an in-session set mapped to CGMODE; original save/gallery persistence not reproduced",
            "Character Color tint not applied; Grayscale logged but not applied; priority ordering approximate",
            "Effect 53 noise is procedural; fade/Color not fully interpolated",
            "SpriteBG Rule uses KiriKiri universal transition with extracted RULE PNG; original timing/metrics not verified",
            "Message FontScale applied to size/wrap; original line metrics not verified",
            "blur is a 9-tap approximation driven by Param radius",
            "original-machine comparison and human AV acceptance not performed",
        ],
    }
    if args.summary:
        os.makedirs(os.path.dirname(os.path.abspath(args.summary)), exist_ok=True)
        with open(args.summary, "w", encoding="utf-8", newline="\n") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
            f.write("\n")
    print("[ok] scenes=%d tasks=%d run=%d exec=%d resources=%d missing=%d"
          % (trace["source_files"], summary["totals"]["tasks"], summary["totals"]["run"],
             summary["totals"]["exec"], len(assets.resources), len(uniq_missing)))
    print("[bundle] %s sha256=%s bytes=%d" % (bpath, summary["bundle"]["sha256"], summary["bundle"]["bytes"]))
    return summary


def kind_counts(entries):
    out = {}
    for e in entries:
        out[e["kind"]] = out.get(e["kind"], 0) + 1
    return out


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--source", action="append", default=None)
    b.add_argument("--source-list", default="",
                   help="UTF-8 newline-delimited scene source paths")
    b.add_argument("--assets", default=DEFAULT_ASSETS)
    b.add_argument("--chr-dir", default=SOURCE_ROOT)
    b.add_argument("--names", default=DEFAULT_NAMES)
    b.add_argument("--adv", default=os.path.join(SOURCE_ROOT, "adv.txt"))
    b.add_argument("--cgmode", default=DEFAULT_CGMODE)
    b.add_argument("--chract", default=DEFAULT_CHRACT)
    b.add_argument("--rule-dir", default=DEFAULT_RULE_DIR)
    b.add_argument("--out", required=True)
    b.add_argument("--summary", default="")
    b.add_argument("--allow-missing", action="store_true")
    b.add_argument("--no-copy-resources", action="store_true",
                   help="emit a source conversion bundle without materializing assets")
    args = ap.parse_args()
    if args.cmd == "build":
        cmd_build(args)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
