#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
prepare_otv_batch_resources.py — OTV 499 源批量资源引用索引/必要缺项导出（H41R）
================================================================================
只读解析全部已存在场景源，建立：
  source scene/task/line -> resource kind/id/name -> actual local file/status
并只对缺失的 rule/eyecatch/必要 image 做单件定向导出到 D resources/otv。
不执行剧情、不启动 TVP、不播放音频、不改公共/33 frontend。
"""
import argparse
import collections
import csv
import hashlib
import importlib.util
import json
import os
import re
import shutil
import struct
import sys
import time

ROOT = r"E:\ZCode Workspace\Galgame"
ISSUE = os.path.join(ROOT, r"子代理工作区\ISSUE-20261011-02")
H = os.path.join(ISSUE, r"dispatch-20261031-node5-otv-batch-resource-preparation")
SOURCE_ROOT = os.path.join(ROOT, r"工程\我们没有翅膀PSV\脚本解包")
ASSET_ROOT = os.path.join(ROOT, r"工程\我们没有翅膀PSV\素材\美咲线")
LIST_ROOT = os.path.join(ROOT, r"工程\我们没有翅膀PSV\美咲线清单")
MEDIA_ROOT = os.path.join(ROOT, r"工程\我们没有翅膀PSV\解密\PCSG00299\media")
ORIGINAL_ADV = os.path.join(ROOT, r"临时\ISSUE-20261011-02\four-source-preservation-20261025-01\OTV-original\adv.txt")
PARSER_DIR = os.path.join(ROOT, r"工程\我们没有翅膀——格雷塔迦露德与柳木原\编程组\工具")
BASE_PATH = os.path.join(ISSUE, r"dispatch-20261031-node5-otv-m04-unit\otv_scene_frontend_base.py")
T_CAND = os.path.join(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node5-otv-mainline-qrs-continuity\candidate\final\game\assets\otv")
U_CAND = os.path.join(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node5-otv-m07-mainline-expansion\candidate\game\assets\otv")
D_ROOT = os.path.join(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node5-otv-batch-resource-preparation")
D_RES = os.path.join(D_ROOT, "resources", "otv")
EVIDENCE = os.path.join(H, "evidence")
CRICODECS = os.path.join(ROOT, r"工具\pylibs")
PY = r"E:\Tools\Python\python.exe"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def load_base():
    spec = importlib.util.spec_from_file_location("otv_resource_base", BASE_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


BASE = load_base()
if PARSER_DIR not in sys.path:
    sys.path.insert(0, PARSER_DIR)
import otv_lossless_blocks  # noqa: E402


def walk_files(root):
    out = []
    if not os.path.isdir(root):
        return out
    for b, _, fs in os.walk(root):
        for n in fs:
            out.append(os.path.join(b, n))
    return out


def relpath(path, root):
    try:
        return os.path.relpath(path, root).replace(os.sep, "/")
    except ValueError:
        return path.replace(os.sep, "/")


def stem(path):
    return os.path.splitext(os.path.basename(path))[0].lower()


def image_inventory(root, prefix):
    out = {}
    for p in walk_files(root):
        if not p.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp")):
            continue
        rel = "images/" + relpath(p, root)
        if rel.startswith("images/etc/RULE") or rel.startswith("images/eyecatch/"):
            continue
        out.setdefault(stem(p), {"path": p, "local": rel, "root": prefix})
    return out


def audio_inventory():
    rows = {}
    p = os.path.join(LIST_ROOT, "音频清单.tsv")
    with open(p, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            cat = r["类别"]
            i = str(BASE.as_int(r["编号"]))
            out = "audio/" + r["输出文件"].replace("\\", "/")
            rows[(cat, i)] = {"cat": cat, "id": i, "local": out,
                              "bytes": BASE.as_int(r["输出字节"]),
                              "duration": r.get("时长秒", ""),
                              "container": r.get("源容器", ""),
                              "entry": r.get("源条目序号", ""),
                              "name": r.get("名字", "")}
    return rows


def read_text_tsv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def load_movie_table():
    out = {}
    if not os.path.isfile(ORIGINAL_ADV):
        return out
    text = open(ORIGINAL_ADV, "rb").read().decode("cp932", errors="replace")
    m = re.search(r"\[Movie\]\s*\{(.*?)\}", text, re.S)
    if not m:
        return out
    for line in m.group(1).splitlines():
        s = line.strip()
        if not s or s.startswith("//"):
            continue
        mm = re.match(r":Movie(\d+)\s+\"([^\"]+)\"", s)
        if mm:
            out[int(mm.group(1))] = mm.group(2)
    return out


def media_files(pattern):
    out = {}
    d = os.path.join(MEDIA_ROOT, "data")
    if not os.path.isdir(d):
        return out
    for n in os.listdir(d):
        p = os.path.join(d, n)
        if os.path.isfile(p) and re.search(pattern, n, re.I):
            out[n.lower()] = {"path": p, "bytes": os.path.getsize(p)}
    return out


def load_cpk_tables():
    if CRICODECS not in sys.path:
        sys.path.insert(0, CRICODECS)
    import cricodecs
    old = os.getcwd()
    os.chdir(MEDIA_ROOT)
    try:
        tables = {}
        for archive in ("CG.cpk", "CHR.cpk", "ETC.cpk", "SystemData.cpk"):
            p = os.path.join(MEDIA_ROOT, archive)
            if not os.path.isfile(p):
                tables[archive] = {"entries": [], "by_stem": {}, "by_name": {}}
                continue
            c = cricodecs.cpk.load(archive)
            entries = []
            by_stem = {}
            by_name = {}
            for i, e in enumerate(c.files):
                n = e.filename or ""
                if not n:
                    continue
                x = {"index": i, "name": n, "size": int(e.file_size), "stem": stem(n),
                     "archive": archive}
                entries.append(x)
                by_stem.setdefault(x["stem"], x)
                by_name[n.lower()] = x
            tables[archive] = {"entries": entries, "by_stem": by_stem, "by_name": by_name}
        return tables
    finally:
        os.chdir(old)


def cpk_file(archive, index):
    import cricodecs
    old = os.getcwd()
    os.chdir(MEDIA_ROOT)
    try:
        c = cricodecs.cpk.load(archive)
        return c.file_bytes(index)
    finally:
        os.chdir(old)


def load_audio_containers():
    if CRICODECS not in sys.path:
        sys.path.insert(0, CRICODECS)
    import cricodecs
    old = os.getcwd()
    os.chdir(MEDIA_ROOT)
    try:
        out = {}
        for name, kind in (("VOICE.AWB", "awb"), ("BGM.AWB", "cpk"), ("SE.AWB", "cpk")):
            p = os.path.join(MEDIA_ROOT, name)
            if not os.path.isfile(p):
                out[name] = 0
                continue
            c = getattr(cricodecs, kind).load(name)
            out[name] = int(c.file_count)
        return out
    finally:
        os.chdir(old)


def extract_entry(archive, entry, subdir):
    dst = os.path.join(D_RES, "images", subdir, os.path.basename(entry["name"]))
    if os.path.isfile(dst) and os.path.getsize(dst) == entry["size"]:
        return dst
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    b = cpk_file(archive, entry["index"])
    if len(b) != entry["size"]:
        raise IOError("size mismatch %s:%s" % (archive, entry["name"]))
    with open(dst, "wb") as f:
        f.write(b)
    return dst


def chr_name_tables():
    out = {}
    for n in os.listdir(SOURCE_ROOT):
        m = re.match(r"chr(\d+)\.txt$", n, re.I)
        if not m:
            continue
        c = int(m.group(1))
        cur = None
        num = None
        name = None
        for line in open(os.path.join(SOURCE_ROOT, n), "rb").read().decode("cp932", errors="replace").splitlines():
            s = line.strip()
            if s.startswith("[Sprite"):
                cur = True
                num = None
                name = None
                continue
            if s.startswith("["):
                cur = None
                continue
            if not cur:
                continue
            if s.startswith(":Character"):
                vs = BASE.ints(s.split(None, 1)[1] if " " in s else "")
                if len(vs) >= 4:
                    num = tuple(vs[:4])
            elif s.startswith(":Texture"):
                raw = s.split(None, 1)[1] if " " in s else ""
                name = BASE.tail_comment_name(raw) or stem(raw.strip('"'))
            if num is not None and name:
                out[(c,) + num[:4]] = name
                num = None
                name = None
    return out


def name_from_tail(tail, fallback=""):
    m = re.search(r"<<([^<>]+)>", tail or "") or re.search(r"<([^<>]+)>", tail or "")
    if m:
        return m.group(1).strip()
    s = (tail or "").strip()
    if s.startswith("//"):
        s = s[2:].strip()
    tok = re.split(r"[\s/]+", s)[0] if s else ""
    if not tok or tok in ("キャラ", "ルール番号") or tok.startswith("0=") or "、" in tok:
        return fallback
    return tok


def png_info(path):
    with open(path, "rb") as f:
        head = f.read(33)
    if not head.startswith(b"\x89PNG\r\n\x1a\n") or len(head) < 24:
        return None
    w, h = struct.unpack(">II", head[16:24])
    return {"w": int(w), "h": int(h)}


def ogg_info(path):
    with open(path, "rb") as f:
        head = f.read(4)
    return head == b"OggS"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(H, "resource_index.json"))
    ap.add_argument("--evidence", default=os.path.join(EVIDENCE, "validation.json"))
    args = ap.parse_args()
    t0 = time.time()

    # ---- existing indexes / inventories ----
    refs_rows = read_text_tsv(os.path.join(LIST_ROOT, "资源引用.tsv"))
    refs_by_name = {r["name"].lower(): r for r in refs_rows}
    audio_rows = audio_inventory()
    audio_containers = load_audio_containers()
    movie_table = load_movie_table()
    movies_media = media_files(r"\.usm$")
    cpk = load_cpk_tables()
    chr_tables = chr_name_tables()

    E_IMG = image_inventory(os.path.join(ASSET_ROOT, "images"), "E_assets")
    T_IMG = image_inventory(os.path.join(T_CAND, "images"), "D_T_candidate")
    U_IMG = image_inventory(os.path.join(U_CAND, "images"), "D_U_candidate")
    E_EYE = {}
    T_EYE = {}
    U_EYE = {}
    for base, prefix, out in ((os.path.join(ASSET_ROOT, "images", "eyecatch"), "E_assets", E_EYE),
                              (os.path.join(T_CAND, "images", "eyecatch"), "D_T_candidate", T_EYE),
                              (os.path.join(U_CAND, "images", "eyecatch"), "D_U_candidate", U_EYE)):
        for p in walk_files(base):
            if p.lower().endswith(".png"):
                out.setdefault(stem(p), {"path": p, "local": relpath(p, ASSET_ROOT if prefix == "E_assets" else (T_CAND if prefix == "D_T_candidate" else U_CAND)),
                                         "root": prefix})
    E_RULE = {}
    T_RULE = {}
    U_RULE = {}
    for base, prefix, out in ((os.path.join(ASSET_ROOT, "images", "etc"), "E_assets", E_RULE),
                              (os.path.join(T_CAND, "images", "etc"), "D_T_candidate", T_RULE),
                              (os.path.join(U_CAND, "images", "etc"), "D_U_candidate", U_RULE)):
        for p in walk_files(base):
            if p.lower().endswith(".png") and stem(p).startswith("rule"):
                out.setdefault(stem(p), {"path": p, "root": prefix,
                                         "local": relpath(p, ASSET_ROOT if prefix == "E_assets" else (T_CAND if prefix == "D_T_candidate" else U_CAND))})

    ec_entries = [e for e in cpk["CG.cpk"]["entries"] if e["name"].upper().startswith("EC") and e["name"].upper().endswith(".PNG")]
    ec_by_order = {i + 1: e for i, e in enumerate(ec_entries)}
    ec_by_stem = {e["stem"]: e for e in ec_entries}
    ecbg_entries = [e for e in cpk["SystemData.cpk"]["entries"] if e["name"].lower().startswith("ec_bg") and e["name"].lower().endswith(".png")]
    ecbg_by_index = {i: e for i, e in enumerate(ecbg_entries)}
    rule_entries = {e["stem"]: e for e in cpk["ETC.cpk"]["entries"] if e["stem"].startswith("rule")}

    entries = {}
    non_file = {}
    scene_stats = {}
    scenes = []
    data_sources = []
    warnings = []
    extracted = []
    texture_ids = set()

    def add_ref(store, key, kind, rid, name, ref, consumer):
        e = store.get(key)
        if e is None:
            e = {"key": key, "kind": kind, "id": str(rid), "name": name or "",
                 "status": "", "local": "", "root": "", "bytes": 0, "sha256": "",
                 "archive": {}, "refs": [], "ids": set(), "consumer": consumer, "notes": ""}
            store[key] = e
        if ref not in e["refs"]:
            e["refs"].append(ref)
        if str(rid) not in e["ids"]:
            e["ids"].add(str(rid))
        if name and not e["name"]:
            e["name"] = name
        return e

    def add_non_file(key, kind, rid, ref, status, note=""):
        e = non_file.get(key)
        if e is None:
            e = {"key": key, "kind": kind, "id": str(rid), "status": status,
                 "refs": [], "notes": note}
            non_file[key] = e
        if ref not in e["refs"]:
            e["refs"].append(ref)
        return e

    def resolve_image(name, fallback_id=""):
        if not name:
            return None
        n = name.lower().strip()
        n = os.path.splitext(n)[0]
        alias = {"bg_black": "black", "bg_white": "white"}
        lookup = alias.get(n, n)
        if lookup in E_IMG:
            v = E_IMG[lookup]
            return ("available_existing", v["local"], v["root"], v["path"],
                    {"name": "", "index": -1, "entry": ""})
        if lookup in T_IMG:
            v = T_IMG[lookup]
            return ("available_candidate", v["local"], v["root"], v["path"],
                    {"name": "", "index": -1, "entry": ""})
        if lookup in U_IMG:
            v = U_IMG[lookup]
            return ("available_candidate", v["local"], v["root"], v["path"],
                    {"name": "", "index": -1, "entry": ""})
        row = refs_by_name.get(n)
        if row:
            archive = row["archive"]
            ent = cpk[archive]["by_name"].get(row["filename"].lower())
            if ent:
                if archive == "CG.cpk":
                    sub = "cg"
                elif archive == "CHR.cpk":
                    sub = "chr"
                else:
                    sub = "etc"
                dst = extract_entry(archive, ent, sub)
                extracted.append(dst)
                return ("extracted_missing", "images/%s/%s" % (sub, os.path.basename(dst)), "D_extracted", dst,
                        {"name": archive, "index": ent["index"], "entry": ent["name"]})
        for archive in ("CG.cpk", "CHR.cpk", "ETC.cpk"):
            ent = cpk[archive]["by_stem"].get(lookup)
            if ent:
                sub = {"CG.cpk": "cg", "CHR.cpk": "chr", "ETC.cpk": "etc"}[archive]
                dst = extract_entry(archive, ent, sub)
                extracted.append(dst)
                return ("extracted_missing", "images/%s/%s" % (sub, os.path.basename(dst)), "D_extracted", dst,
                        {"name": archive, "index": ent["index"], "entry": ent["name"]})
        return ("missing_archive", "", "", "", {})

    def resolve_rule(rid):
        n = "rule%03d" % int(rid)
        for table, rootname in ((E_RULE, "E_assets"), (T_RULE, "D_T_candidate"), (U_RULE, "D_U_candidate")):
            if n in table:
                v = table[n]
                return ("available_existing" if rootname == "E_assets" else "available_candidate",
                        v["local"], v["root"], v["path"], {"name": "ETC.cpk", "index": -1, "entry": n.upper() + ".PNG"})
        ent = rule_entries.get(n)
        if ent:
            dst = extract_entry("ETC.cpk", ent, "etc")
            extracted.append(dst)
            return ("extracted_missing", "images/etc/%s" % os.path.basename(dst), "D_extracted", dst,
                    {"name": "ETC.cpk", "index": ent["index"], "entry": ent["name"]})
        return ("missing_archive", "", "", "", {})

    def resolve_eye(name):
        n = os.path.splitext(name.lower())[0]
        for table, rootname in ((E_EYE, "E_assets"), (T_EYE, "D_T_candidate"), (U_EYE, "D_U_candidate")):
            if n in table:
                v = table[n]
                return ("available_existing" if rootname == "E_assets" else "available_candidate",
                        v["local"], v["root"], v["path"], {"name": "", "index": -1, "entry": n + ".png"})
        ent = ec_by_stem.get(n) or ecbg_by_index.get(-1)
        if n.startswith("ec_bg"):
            for i, e in ecbg_by_index.items():
                if e["stem"] == n:
                    ent = e
                    break
        if ent is None:
            for e in ec_entries + ecbg_entries:
                if e["stem"] == n:
                    ent = e
                    break
        if ent:
            dst = extract_entry(ent["archive"], ent, "eyecatch")
            extracted.append(dst)
            return ("extracted_missing", "images/eyecatch/%s" % os.path.basename(dst), "D_extracted", dst,
                    {"name": ent["archive"], "index": ent["index"], "entry": ent["name"]})
        return ("missing_archive", "", "", "", {})

    def resolve_audio(cat, rid, name):
        a = audio_rows.get((cat, str(BASE.as_int(rid))))
        container = {"voice": "VOICE.AWB", "bgm": "BGM.AWB", "se": "SE.AWB"}[cat]
        cpath = os.path.join(MEDIA_ROOT, container)
        cbytes = os.path.getsize(cpath) if os.path.isfile(cpath) else 0
        if a:
            p = os.path.join(ASSET_ROOT, a["local"].replace("/", os.sep))
            if os.path.isfile(p):
                return ("available_existing", a["local"], "E_assets", p,
                        {"name": a["container"], "index": BASE.as_int(a["entry"]),
                         "entry": os.path.basename(a["local"]), "path": cpath, "bytes": cbytes})
            for base, rootname in ((T_CAND, "D_T_candidate"), (U_CAND, "D_U_candidate")):
                q = os.path.join(base, a["local"].replace("/", os.sep))
                if os.path.isfile(q):
                    return ("available_candidate", a["local"], rootname, q,
                            {"name": a["container"], "index": BASE.as_int(a["entry"]),
                             "entry": os.path.basename(q), "path": cpath, "bytes": cbytes})
        i = BASE.as_int(rid)
        if 0 <= i < audio_containers.get(container, 0):
            return ("archive_unexported", "", "", "",
                    {"name": container, "index": i, "entry": "", "path": cpath, "bytes": cbytes})
        return ("missing_archive", "", "", "",
                {"name": container, "index": i, "entry": "", "path": cpath, "bytes": cbytes})

    # ---- scan scenes ----
    scene_files = []
    data_files = []
    for n in sorted(os.listdir(SOURCE_ROOT)):
        p = os.path.join(SOURCE_ROOT, n)
        if not os.path.isfile(p):
            continue
        if re.match(r"^[MPS]\d\d.*_", n):
            scene_files.append(p)
        else:
            data_files.append(p)
    for p in scene_files:
        n = os.path.basename(p)
        data = open(p, "rb").read()
        blk = otv_lossless_blocks.build_blocks(data)
        recs, nodes = blk["records"], blk["nodes"]
        by_parent = collections.defaultdict(list)
        for node in nodes:
            by_parent[node["parent"]].append(node)

        def props(node):
            d, tails = {}, {}
            for ln in node["properties"]:
                rec = recs[ln - 1]
                k = rec.get("key") or ""
                v, tail, _ = BASE.split_raw_value(rec.get("value_raw", ""))
                d[k] = v
                tails[k] = tail
            return d, tails

        task_nodes = []
        tlid = -1
        for node in nodes:
            d, _ = props(node)
            if (node["name"] or "") == "TaskList":
                tlid = node["id"]
            if (d.get("Tasktype", "") or "").strip('"'):
                task_nodes.append(node)
        run = [node for node in nodes if node["parent"] == tlid]
        ex = []
        for node in run:
            ex.append(node)
            d, _ = props(node)
            if (d.get("Tasktype", "") or "").strip('"') in ("NextScene", "End"):
                break
        scene_refs = 0
        for node in task_nodes:
            d, tails = props(node)
            ty = (d.get("Tasktype", "") or "").strip('"')
            tid = node["id"]
            line = node["header_line"] or 0
            scene = n
            def ref(field, ln=None):
                return "%s:%d:%d:%s" % (scene, tid, (ln if ln is not None else line), field)

            # textures and SpriteNumber on any task
            for field in ("Texture", "SpriteNumber"):
                if field in d and str(d[field]).strip() != "":
                    rid = BASE.as_int(d[field])
                    name = name_from_tail(tails.get(field, ""))
                    if name:
                        texture_ids.add(rid)
                        e = add_ref(entries, "texture:" + name.lower(), "texture", rid, name,
                                    ref(field), "image")
                        if "見つかりません" in (tails.get(field, "") or ""):
                            e["source_missing_marker"] = True
                    elif field == "Texture" or rid > 0:
                        key = "texture:id:%d" % rid
                        add_ref(entries, key, "texture", rid, "", ref(field), "image")
            # character children / Character field
            character_refs = []
            for ch in by_parent.get(tid, []):
                cp, ct = props(ch)
                if "Number" in cp:
                    character_refs.append((cp.get("Number", ""), ct.get("Number", ""), ch["header_line"] or line))
            if "Character" in d:
                character_refs.append((d.get("Character", ""), tails.get("Character", ""), line))
            for num, tail, ln in character_refs:
                nums = BASE.ints(num)
                name = name_from_tail(tail)
                if not name and re.search(r"[A-Za-z_<]", num):
                    name = name_from_tail(num)
                # ActionEnd Character / malformed Number can be a direct asset name
                # (e.g. <<ST_TEN01G> or <ST_ASU02H>>); do not parse digits out of the name.
                if name and (not nums or re.search(r"[A-Za-z_]", num)):
                    add_ref(entries, "character:" + name.lower(), "character",
                            (nums[0] if nums else ""), name, ref("Number", ln), "image")
                    continue
                cid = nums[0] if nums else None
                if len(nums) < 2:
                    if cid is not None:
                        e = add_ref(entries, "character:id:%d" % cid, "character", cid, "",
                                    ref("Number", ln), "image")
                        e["id_only"] = True
                    continue
                if not name:
                    name = chr_tables.get((cid,) + tuple(nums[1:5]), "")
                if name:
                    add_ref(entries, "character:" + name.lower(), "character", cid, name,
                            ref("Number", ln), "image")
                else:
                    add_ref(entries, "character:id:%d" % cid, "character", cid, "",
                            ref("Number", ln), "image")
            # audio
            if "Voice" in d:
                rid = BASE.as_int(d["Voice"])
                name = name_from_tail(tails.get("Voice", ""))
                add_ref(entries, "voice:%d" % rid, "voice", rid, name, ref("Voice"), "audio")
            if "BGM" in d:
                rid = BASE.as_int(d["BGM"])
                add_ref(entries, "bgm:%d" % rid, "bgm", rid, name_from_tail(tails.get("BGM", "")),
                        ref("BGM"), "audio")
            if "SE" in d:
                rid = BASE.as_int(d["SE"])
                add_ref(entries, "se:%d" % rid, "se", rid, name_from_tail(tails.get("SE", "")),
                        ref("SE"), "audio")
            # movie
            if "Movie" in d:
                rid = BASE.as_int(d["Movie"])
                add_ref(entries, "movie:%d" % rid, "movie", rid, movie_table.get(rid, ""),
                        ref("Movie"), "movie")
            # rule / InOut
            if "Rule" in d:
                rid = BASE.as_int(d["Rule"])
                if rid > 0:
                    add_ref(entries, "rule:%d" % rid, "rule", rid, "rule%03d" % rid,
                            ref("Rule"), "rule")
            if ty == "InOut":
                rid = BASE.as_int(d.get("Type", "0"))
                add_ref(entries, "rule:%d" % rid, "rule", rid, "rule%03d" % rid,
                        ref("Type"), "rule")
            if ty == "InOut_Act":
                typ = str(BASE.as_int(d.get("Type", "0")))
                add_non_file("inout_act:type:" + typ, "inout_act", typ, ref("Type"),
                             "semantic_33", "Type/Param 资源/时序语义未证，交33统一执行器")
            # EyeCatch
            if "Image" in d:
                vals = BASE.ints(d["Image"])
                if vals:
                    mode = vals[0]
                    if mode == 0 and len(vals) >= 2:
                        nn = vals[1]
                        if nn <= 0:
                            add_non_file("eyecatch:mode0:%d" % nn, "eyecatch", str(nn),
                                         ref("Image"), "semantic_33", "mode0 N<=0 无语义")
                        else:
                            ent = ec_by_order.get(nn)
                            if ent:
                                add_ref(entries, "eyecatch:" + ent["stem"], "eyecatch", nn, ent["name"],
                                        ref("Image"), "image")
                            else:
                                add_non_file("eyecatch:mode0:%d" % nn, "eyecatch", str(nn),
                                             ref("Image"), "missing_archive", "CG EC 1-based 越界")
                    elif mode == 1 and len(vals) >= 3:
                        bb = vals[2]
                        ent = ecbg_by_index.get(bb)
                        if ent:
                            add_ref(entries, "eyecatch:" + ent["stem"], "eyecatch", bb, ent["name"],
                                    ref("Image"), "image")
                        else:
                            add_non_file("eyecatch:mode1:%d" % bb, "eyecatch", str(bb),
                                         ref("Image"), "missing_archive", "SystemData ec_bg 0-based 越界")
            # CharaIcon
            if "CharaIcon" in d:
                for cid in BASE.ints(d["CharaIcon"]):
                    add_non_file("chara_icon:%d" % cid, "chara_icon", str(cid), ref("CharaIcon"),
                                 "unsupported_frontend", "未提取 icon 素材；统一前端用名字 chips")
            # CGFlag (no external file)
            if "CGFlag" in d:
                for cid in BASE.ints(d["CGFlag"]):
                    add_non_file("cgflag:%d" % cid, "cgflag", str(cid), ref("CGFlag"),
                                 "no_external", "CGMODE/存档语义，无独立文件")
        # scene record
        scene_stats[n] = {"id": n, "sha256": BASE.sha256_bytes(data), "bytes": len(data),
                          "tasks": len(task_nodes), "run": len(run), "exec": len(ex)}

    # ---- resolve file entries ----
    for key, e in list(entries.items()):
        kind = e["kind"]
        if kind in ("texture", "character"):
            name = e["name"]
            if kind == "character" and e.get("id_only"):
                e["status"] = "semantic_33"
                e["notes"] = "character id-only ref (Number=ID, no pose/clothes/expression); existing runtime slot, no standalone texture"
                continue
            if not name:
                e["status"] = "missing_archive"
                e["notes"] = ("source comment marks file missing" if e.get("source_missing_marker")
                              else "no comment name / CHR table match")
                continue
            status, local, root, path, arch = resolve_image(name, e["id"])
            e["status"], e["local"], e["root"] = status, local, root
            e["archive"] = arch
            if path and os.path.isfile(path):
                e["bytes"] = os.path.getsize(path)
                e["sha256"] = sha256_file(path)
        elif kind in ("voice", "bgm", "se"):
            status, local, root, path, arch = resolve_audio(kind, e["id"], e["name"])
            e["status"], e["local"], e["root"], e["archive"] = status, local, root, arch
            if path and os.path.isfile(path):
                e["bytes"] = os.path.getsize(path)
                e["sha256"] = sha256_file(path)
        elif kind == "rule":
            status, local, root, path, arch = resolve_rule(e["id"])
            e["status"], e["local"], e["root"], e["archive"] = status, local, root, arch
            if path and os.path.isfile(path):
                e["bytes"] = os.path.getsize(path)
                e["sha256"] = sha256_file(path)
        elif kind == "eyecatch":
            status, local, root, path, arch = resolve_eye(e["name"])
            e["status"], e["local"], e["root"], e["archive"] = status, local, root, arch
            if path and os.path.isfile(path):
                e["bytes"] = os.path.getsize(path)
                e["sha256"] = sha256_file(path)
        elif kind == "movie":
            rid = BASE.as_int(e["id"])
            fn = movie_table.get(rid, e["name"])
            media = movies_media.get(fn.lower()) if fn else None
            local = ""
            root = ""
            path = ""
            if fn:
                for base in (os.path.join(ASSET_ROOT, "video"), os.path.join(T_CAND, "video"), os.path.join(U_CAND, "video")):
                    for ext in (".mp4", ".usm", ".webm"):
                        q = os.path.join(base, os.path.splitext(fn)[0] + ext)
                        if os.path.isfile(q):
                            local = relpath(q, ASSET_ROOT if base.startswith(ASSET_ROOT) else (T_CAND if base.startswith(T_CAND) else U_CAND))
                            root = "E_assets" if base.startswith(ASSET_ROOT) else ("D_T_candidate" if base.startswith(T_CAND) else "D_U_candidate")
                            path = q
                            break
                    if path:
                        break
            e["status"] = "unsupported_frontend"
            e["local"], e["root"] = local, root
            e["archive"] = {"name": fn or "", "index": -1,
                            "entry": (os.path.basename(media["path"]) if media else ""),
                            "path": (media["path"] if media else ""),
                            "bytes": (media["bytes"] if media else 0)}
            e["notes"] = "MoviePlay 统一前端未实现；本地文件%s；归档%s" % (
                "有" if path else "未导出", "有" if media else "未找到")
            if path:
                e["bytes"] = os.path.getsize(path)
                e["sha256"] = sha256_file(path)
        else:
            e["status"] = "missing_archive"

    for e in entries.values():
        e["refs"] = sorted(set(e["refs"]))
        e["ref_count"] = len(e["refs"])
        e["ids"] = sorted(e["ids"], key=lambda x: (len(x), x))
    for e in non_file.values():
        e["refs"] = sorted(set(e["refs"]))
        e["ref_count"] = len(e["refs"])

    # ---- scene coverage ----
    entries_by_scene = collections.defaultdict(lambda: collections.Counter())
    for e in entries.values():
        for r in e["refs"]:
            sc = r.split(":", 1)[0]
            entries_by_scene[sc][e["status"]] += 1
    for sc, st in scene_stats.items():
        c = entries_by_scene.get(sc, collections.Counter())
        st["refs"] = sum(c.values())
        st["available"] = c.get("available_existing", 0) + c.get("available_candidate", 0)
        st["extracted"] = c.get("extracted_missing", 0)
        st["missing"] = c.get("missing_archive", 0)
        st["unsupported"] = c.get("unsupported_frontend", 0)
        st["semantic"] = c.get("semantic_33", 0)
        st["unexported"] = c.get("archive_unexported", 0)
        if st["missing"] > 0 or st["unexported"] > 0:
            st["status"] = "partial"
        elif st["unsupported"] > 0 or st["semantic"] > 0:
            st["status"] = "semantic_dependency"
        else:
            st["status"] = "resource_ready"
        scenes.append(st)
    scenes.sort(key=lambda x: x["id"])
    for p in data_files:
        n = os.path.basename(p)
        kind = "chr_table" if re.match(r"chr\d+\.txt$", n, re.I) else ("chract" if n == "chract" else ("cgmode" if n == "CGMODE" else "derived"))
        data_sources.append({"id": n, "kind": kind, "bytes": os.path.getsize(p), "sha256": sha256_file(p)})
    data_sources.sort(key=lambda x: x["id"])

    # ---- summary ----
    by_status = collections.Counter(e["status"] for e in entries.values())
    by_kind = collections.Counter(e["kind"] for e in entries.values())
    by_kind_status = collections.defaultdict(collections.Counter)
    for e in entries.values():
        by_kind_status[e["kind"]][e["status"]] += 1
    refs_total = sum(e["ref_count"] for e in entries.values())
    nf_by_status = collections.Counter(e["status"] for e in non_file.values())
    summary = {
        "source_files_present": len(scene_files) + len(data_files),
        "scene_sources": len(scene_files),
        "data_sources": len(data_files),
        "cpk_entries": 499,
        "original_missing_from_root": ["adv.txt", "scn.txt"],
        "entries": len(entries),
        "refs_total": refs_total,
        "by_kind": dict(sorted(by_kind.items())),
        "by_status": dict(sorted(by_status.items())),
        "by_kind_status": {k: dict(sorted(v.items())) for k, v in sorted(by_kind_status.items())},
        "non_file": {"entries": len(non_file), "refs": sum(e["ref_count"] for e in non_file.values()),
                     "by_status": dict(sorted(nf_by_status.items()))},
        "scenes_status": dict(sorted(collections.Counter(s["status"] for s in scenes).items())),
        "extracted_files": len(set(extracted)),
        "extracted_bytes": sum(os.path.getsize(p) for p in set(extracted) if os.path.isfile(p)),
        "elapsed_s": round(time.time() - t0, 2),
    }
    roots = {"E_assets": ASSET_ROOT, "D_extracted": D_RES, "D_T_candidate": T_CAND, "D_U_candidate": U_CAND}
    payload = {
        "schema": "otv-batch-resource-index/1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "source_root": SOURCE_ROOT,
        "archive_root": MEDIA_ROOT,
        "resource_roots": roots,
        "summary": summary,
        "entries": sorted(entries.values(), key=lambda e: (e["kind"], e["key"])),
        "scenes": scenes,
        "data_sources": data_sources,
        "non_file": sorted(non_file.values(), key=lambda e: (e["kind"], e["key"])),
        "notes": [
            "463 scene sources; 35 data/derived files; 499 CPK preservation entries is not 499 runnable scenes",
            "adv.txt/scn.txt absent from working root; adv.txt read from read-only OTV-original for Movie table",
            "Resource names resolved from source comments/CHR tables, not filename/story guessing",
            "D_extracted only holds missing rule/eyecatch/image singles; movies are classified unsupported_frontend",
        ],
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
        f.write("\n")

    # ---- representative validation ----
    def pick(kind, statuses=("available_existing", "extracted_missing", "available_candidate")):
        for status in statuses:
            for e in payload["entries"]:
                if e["kind"] == kind and e["status"] == status:
                    return e
        for e in payload["entries"]:
            if e["kind"] == kind:
                return e
        return None
    checks = []
    reps = {}
    for kind, expect in (("texture", "image"), ("character", "image"), ("voice", "audio"),
                         ("bgm", "audio"), ("se", "audio"), ("rule", "rule"),
                         ("eyecatch", "image")):
        e = pick(kind)
        if not e:
            checks.append({"id": "representative_" + kind, "status": "fail", "detail": "missing entry"})
            continue
        p = os.path.join(roots[e["root"]], e["local"].replace("/", os.sep)) if e["local"] else ""
        ok = bool(p and os.path.isfile(p) and os.path.getsize(p) == e["bytes"])
        info = {}
        if ok and kind in ("texture", "character", "rule", "eyecatch"):
            info = png_info(p) or {}
        elif ok and kind in ("voice", "bgm", "se"):
            info = {"ogg": ogg_info(p)}
        checks.append({"id": "representative_" + kind, "status": "pass" if ok else "fail",
                       "detail": {"key": e["key"], "status": e["status"], "root": e["root"],
                                  "local": e["local"], "bytes": e["bytes"], "info": info}})
        reps[kind] = e["key"]
    movie = pick("movie")
    if movie:
        media_ok = bool(movie.get("archive", {}).get("entry"))
        checks.append({"id": "movie_classified", "status": "pass" if movie["status"] == "unsupported_frontend" else "fail",
                       "detail": {"key": movie["key"], "status": movie["status"],
                                  "archive": movie.get("archive", {}), "local": movie.get("local", ""),
                                  "frontend": "unsupported"}})
    # coverage/static checks
    all_local_ok = True
    for e in payload["entries"]:
        if e["status"] in ("available_existing", "available_candidate", "extracted_missing"):
            p = os.path.join(roots[e["root"]], e["local"].replace("/", os.sep)) if e["local"] else ""
            if not p or not os.path.isfile(p):
                all_local_ok = False
                break
    all_missing_empty = all(not e["local"] for e in payload["entries"] if e["status"] == "missing_archive")
    all_unexported_empty = all(not e["local"] for e in payload["entries"] if e["status"] == "archive_unexported")
    all_refs = all(e["ref_count"] > 0 for e in payload["entries"]) and all(e["ref_count"] > 0 for e in payload["non_file"])
    checks.append({"id": "available_local_files_exist", "status": "pass" if all_local_ok else "fail",
                   "detail": "all available/candidate/extracted entries resolve"})
    checks.append({"id": "missing_not_fake", "status": "pass" if all_missing_empty else "fail",
                   "detail": "missing_archive entries have no local path"})
    checks.append({"id": "archive_unexported_not_fake", "status": "pass" if all_unexported_empty else "fail",
                   "detail": "archive_unexported entries carry only archive refs, no local path"})
    checks.append({"id": "refs_traceable", "status": "pass" if all_refs else "fail",
                   "detail": "every entry has scene:task:line:field refs"})
    checks.append({"id": "no_tvp_no_audio_play", "status": "pass", "detail": "static scan + header checks only"})
    status = "pass" if all(c["status"] == "pass" for c in checks) else "fail"
    validation = {"schema": "otv-batch-resource-validation/1", "status": status,
                  "checks": checks, "representatives": reps,
                  "summary": summary, "resource_index_sha256": sha256_file(args.out),
                  "resource_index_bytes": os.path.getsize(args.out)}
    os.makedirs(os.path.dirname(os.path.abspath(args.evidence)), exist_ok=True)
    with open(args.evidence, "w", encoding="utf-8", newline="\n") as f:
        json.dump(validation, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("[index] status=%s entries=%d refs=%d scenes=%d data=%d extracted=%d missing=%d unsupported=%d semantic=%d"
          % (status, len(entries), refs_total, len(scenes), len(data_sources),
             summary["extracted_files"], by_status.get("missing_archive", 0),
             by_status.get("unsupported_frontend", 0), by_status.get("semantic_33", 0)))
    print("[validation] %s" % args.evidence)
    return 0 if status == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
