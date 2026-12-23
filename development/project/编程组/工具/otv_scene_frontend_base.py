#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
otv_scene_frontend_base.py — H33H 稳定独立 base
================================================
只提供 wrapper 需要的 source/parser/resource/profile helper，不包含场景语义；
K12 parser 仍复用同 checkout 的 otv_lossless_blocks/otv_lossless_lines。
不读取旧 candidate/bundle；不写生产目录；不打印台词。
"""
import csv
import hashlib
import json
import os
import re
import sys

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r"E:\ZCode Workspace\Galgame"
PARSER_DIR = os.path.join(
    ROOT, r"工程\我们没有翅膀——格雷塔迦露德与柳木原\编程组\工具")
AUDIO_TABLE = os.path.join(
    ROOT, r"工程\我们没有翅膀PSV\美咲线清单\音频清单.tsv")


def load_parser():
    if PARSER_DIR not in sys.path:
        sys.path.insert(0, PARSER_DIR)
    import otv_lossless_blocks
    return otv_lossless_blocks.build_blocks


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def as_int(v):
    if isinstance(v, int):
        return v
    m = re.search(r"-?\d+", str(v))
    return int(m.group(0)) if m else 0


def ints(v):
    return [int(x) for x in re.findall(r"-?\d+", str(v))]


def first_int(v, default=0):
    a = ints(v)
    return a[0] if a else default


def tjs_quote(s):
    return json.dumps(str(s), ensure_ascii=False)


def split_raw_value(raw):
    """Return (value, tail_comment, had_comment); only split // outside quotes."""
    s = str(raw or "").strip()
    quote = False
    cut = -1
    i = 0
    while i < len(s) - 1:
        c = s[i]
        if c == '"':
            quote = not quote
        elif c == "/" and s[i + 1] == "/" and not quote:
            cut = i
            break
        i += 1
    if cut >= 0:
        v, tail = s[:cut].strip(), s[cut:].strip()
    else:
        v, tail = s, ""
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        v = v[1:-1]
        v = v.replace('\\"', '"').replace('\\\\', '\\')
    return v, tail, cut >= 0


def tail_comment_name(tail):
    s = str(tail or "").strip()
    if s.startswith("//"):
        s = s[2:].strip()
    m = re.search(r"([A-Za-z0-9_]+)", s)
    return m.group(1) if m else ""


def read_name_table(path):
    out = {}
    if not os.path.isfile(path):
        return out
    with open(path, encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.reader(f, delimiter="\t"):
            if len(row) < 2:
                continue
            try:
                out[int(row[0])] = row[1]
            except ValueError:
                continue
    return out


def read_ui_contract(path):
    """Parse MainWindow0 Shape/FontScale; defaults match observed OTV."""
    out = {"window_w": 1280, "window_h": 256, "font_scale": 1.0,
           "name_font_scale": 0.8125, "observed": False}
    if not os.path.isfile(path):
        return out
    text = open(path, "rb").read().decode("cp932", errors="replace")
    lines = text.splitlines()
    in_main = False
    for line in lines:
        s = line.strip()
        if s.startswith("[MainWindow0]"):
            in_main = True
            continue
        if in_main and s.startswith("["):
            break
        if not in_main:
            continue
        m = re.match(r":Shape\s+(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)", s)
        if m:
            out["window_w"] = int(m.group(3)) - int(m.group(1))
            out["window_h"] = int(m.group(4)) - int(m.group(2))
            out["observed"] = True
            continue
        m = re.match(r":FontScale\s+([0-9.]+)", s)
        if m:
            out["font_scale"] = float(m.group(1))
            continue
        m = re.match(r":NameFontScale\s+([0-9.]+)", s)
        if m:
            out["name_font_scale"] = float(m.group(1))
    return out


def read_log_text(path):
    raw = open(path, "rb").read()
    for enc in ("utf-16-le", "utf-8-sig", "utf-8"):
        try:
            return raw.decode(enc)
        except Exception:
            pass
    return raw.decode("utf-8", errors="replace")


def parse_events(text):
    out = []
    for line in text.splitlines():
        if "[OTV]" not in line:
            continue
        body = line[line.find("[OTV]") + 5:].strip()
        parts = body.split()
        if not parts:
            continue
        ev = {"kind": parts[0]}
        for p in parts[1:]:
            if "=" in p:
                k, v = p.split("=", 1)
                ev[k] = v
        out.append(ev)
    return out


def png_stats(path):
    try:
        from PIL import Image
        im = Image.open(path).convert("RGB")
        w, h = im.size
        px = im.load()
        step = max(1, min(w, h) // 80)
        total = nonblack = s = 0
        for y in range(0, h, step):
            for x in range(0, w, step):
                r, g, b = px[x, y]
                total += 1
                s += r + g + b
                if r + g + b > 30:
                    nonblack += 1
        return {"w": w, "h": h, "mean": round(s / (3.0 * total), 3),
                "non_black_ratio": round(nonblack / float(total), 4)}
    except Exception:
        return {"w": 0, "h": 0, "mean": 0.0, "non_black_ratio": 0.0}


def parser_meta():
    out = []
    for name in ("otv_lossless_blocks.py", "otv_lossless_lines.py"):
        p = os.path.join(PARSER_DIR, name)
        if os.path.isfile(p):
            out.append({"name": name, "bytes": os.path.getsize(p), "sha256": sha256_file(p)})
    return out


def source_row_ref(source_ref, row):
    """Compact, exact reference to one parser row; raw_b64 retains its bytes."""
    out = {
        "source_ref": source_ref,
        "line": int(row.get("line", 0)),
        "byte_start": int(row.get("start", 0)),
        "byte_end": int(row.get("end", 0)),
        "kind": str(row.get("kind", "")),
        "raw_b64": str(row.get("raw_b64", "")),
    }
    if row.get("key") is not None:
        value_raw = str(row.get("value_raw", ""))
        out["key"] = str(row.get("key", ""))
        out["value_raw"] = value_raw
        out["decoded_value_sha256"] = sha256_bytes(value_raw.encode("utf-8"))
    return out


def source_node_ref(node, records, source_ref, include_rows=True):
    """Preserve task identity, parent/order and exact property occurrences."""
    parent = node.get("parent")
    out = {
        "source_ref": source_ref,
        "node_id": int(node.get("id", -1)),
        "parent_node_id": -1 if parent is None else int(parent),
        "name": str(node.get("name") or ""),
        "header_line": node.get("header_line"),
        "open_line": node.get("open_line"),
        "close_line": node.get("close_line"),
        "byte_start": int(node.get("start", 0)),
        "byte_end": node.get("end"),
    }
    out["task_ref"] = "%s&node=%d" % (source_ref, out["node_id"])
    if include_rows:
        out["properties"] = [source_row_ref(source_ref, records[int(line) - 1])
                              for line in node.get("properties", [])]
        out["unknowns"] = [source_row_ref(source_ref, records[int(line) - 1])
                            for line in node.get("unknowns", [])]
    return out


class AssetIndex:
    """Small, source-independent asset index for OTV PSV 美咲线.

    Texture names come from source // comments; numeric lookup is only a
    fallback for the handful of named assets used by M01_01/M01_02.
    """

    def __init__(self, assets_root):
        self.root = assets_root
        self.files = []
        self.by_stem = {}
        self.audio = {}
        self._scan()
        self._load_audio()

    def _scan(self):
        for base, _dirs, files in os.walk(self.root):
            for name in files:
                p = os.path.join(base, name)
                rel = os.path.relpath(p, self.root).replace(os.sep, "/")
                self.files.append(rel)
                stem = os.path.splitext(name)[0].lower()
                if stem not in self.by_stem:
                    self.by_stem[stem] = rel

    def _load_audio(self):
        if not os.path.isfile(AUDIO_TABLE):
            return
        with open(AUDIO_TABLE, encoding="utf-8-sig", errors="replace", newline="") as f:
            for row in csv.reader(f, delimiter="\t"):
                if len(row) < 6 or row[0] == "类别":
                    continue
                kind, num, _name, _arc, _idx, out = row[:6]
                if out:
                    self.audio[(kind, str(num))] = out.replace("\\", "/")

    def exists(self, rel):
        return bool(rel) and os.path.isfile(os.path.join(self.root, rel.replace("/", os.sep)))

    def _find(self, name, dirs=("images/cg", "images/character", "images/eyecatch", "images/etc")):
        if not name:
            return ""
        n = str(name).strip().strip('"')
        n = os.path.splitext(n)[0].lower()
        if n in self.by_stem:
            return self.by_stem[n]
        if n in ("bg_black", "black"):
            return "images/etc/black.png" if self.exists("images/etc/black.png") else ""
        if n in ("bg_white", "white"):
            return "images/etc/white.png" if self.exists("images/etc/white.png") else ""
        for d in dirs:
            for ext in (".png", ".PNG"):
                rel = "%s/%s%s" % (d, name, ext)
                if self.exists(rel):
                    return rel
        return ""

    def resolve_texture(self, tid, name):
        return self._find(name)

    def resolve_voice(self, vid, name):
        rel = self._find(name, ("audio/voice",))
        if rel:
            return rel
        rel = self.audio.get(("voice", str(vid)), "")
        if rel and not self.exists(rel) and self.exists("audio/" + rel):
            rel = "audio/" + rel
        if rel and self.exists(rel):
            return rel
        # audio table names use voice/<basename>; find by numeric prefix
        pref = str(vid) + "_"
        for rel in self.files:
            if rel.startswith("audio/voice/") and os.path.basename(rel).startswith(pref):
                return rel
        return ""

    def resolve_bgm(self, bid):
        rel = self.audio.get(("bgm", str(bid)), "")
        if rel and not self.exists(rel) and self.exists("audio/" + rel):
            rel = "audio/" + rel
        if rel and self.exists(rel):
            return rel
        rel = "audio/bgm/bgm%03d.ogg" % int(bid)
        return rel if self.exists(rel) else ""

    def resolve_se(self, sid):
        rel = self.audio.get(("se", str(sid)), "")
        if rel and not self.exists(rel) and self.exists("audio/" + rel):
            rel = "audio/" + rel
        if rel and self.exists(rel):
            return rel
        for rel in self.files:
            if rel.startswith("audio/se/") and os.path.basename(rel).startswith(str(sid) + "_"):
                return rel
        return ""

    def resolve_eyecatch(self, mode, fields):
        if str(mode) == "0":
            idx = as_int(fields[1]) if len(fields) > 1 else 0
            for cand in ("EC%d" % (idx + 1), "EC34" if idx == 32 else "EC%d" % idx, "ec%02d" % (idx + 1)):
                for d in ("images/eyecatch", "images/cg"):
                    rel = "%s/%s.png" % (d, cand)
                    if self.exists(rel):
                        return rel
                rel = self._find(cand)
                if rel:
                    return rel
        return self._find(fields[-1] if fields else "")
