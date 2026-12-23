"""WINGS-Rating. Local aggregate-only audit. Never emit manuscript or media contents."""
from __future__ import annotations

import argparse
import collections as C
import csv
import hashlib
import io
import json
import re
from pathlib import Path
from fractions import Fraction

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[4]
GAME = ROOT / "成品" / "我们没有翅膀 重制版"
F = GAME / "formal_data"
INPUT = {}
FILES = {}
BLOB = {}


def check(ok, why):
    if not ok:
        raise ValueError(why)


def load(path, expected=None):
    p = (F / path).resolve()
    check(p.is_relative_to(GAME), "成品数据路径越界")
    b = p.read_bytes()
    sha = hashlib.sha256(b).hexdigest()
    if expected is not None:
        check(sha == expected, f"输入摘要不符 {path}")
    INPUT[p.relative_to(GAME).as_posix()] = sha
    return json.loads(b)


def canon(rows):
    return "|".join(sorted(set(rows)))


def tsv(name, rows):
    f = io.StringIO(newline="")
    w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
    w.writeheader()
    for r in rows:
        check(set(r) == set(rows[0]), "字段不一致 " + name)
        w.writerow(r)
    FILES[name + ".tsv"] = f.getvalue().encode("utf-8-sig")


def ogg(uri):
    # Only the Vorbis identification fields, Ogg page boundaries and digest are used.
    if uri in BLOB:
        return BLOB[uri]
    check(re.fullmatch(r"res://media/(?:r05/objects/)?[a-f0-9]{2}/[a-f0-9]{64}\.ogg", uri), "语音路径异常")
    p = F / uri[6:]
    b = p.read_bytes()
    sha = hashlib.sha256(b).hexdigest()
    check(sha == p.stem and b[:4] == b"OggS" and b[28:35] == b"\x01vorbis", "语音摘要或格式不符 " + uri)
    rate = int.from_bytes(b[40:44], "little")
    off = 0
    serial = b[14:18]
    pages = 0
    while off < len(b):
        check(b[off:off + 4] == b"OggS" and b[off + 14:off + 18] == serial, "非单流 Ogg " + uri)
        page = off
        n = b[off + 26]
        off += 27 + n + sum(b[off + 27:off + 27 + n])
        pages += 1
    samples = int.from_bytes(b[page + 6:page + 14], "little", signed=True)
    check(off == len(b) and b[page+5] & 4 and samples > 0 and rate > 0, "无有效 EOS " + uri)
    BLOB[uri] = (sha, samples, rate, len(b), pages)
    return BLOB[uri]


AGE = load("age-rating-r01.json")
GAL = load("gallery-catalog/index.json", AGE["gallery_catalog_sha256"])
SC = AGE["scenes"]
REC = {i["visits"][0]: i for i in GAL["recalls"] if i["id"] in AGE["recall_entries"]}
check(len(REC) == len(AGE["recall_entries"]) == 26, "回想条目")
check(all(len(i["visits"]) == 1 and i["visits"][0] == i["source"] + ":" + i["scene"] and len(i["routes"]) == 1 for i in REC.values()), "回想脚本关系")
MI = load("manuscript-r01/index.json")["scenes"]
SI = {}
for sub in ("执行稿/r07", "ota-compiled-r01"):
    for i in load(sub + "/manifest.json")["scenes"]:
        if (i["source"] == "OTA") == (sub == "ota-compiled-r01"):
            SI[i["source"] + ":" + i["scene"]] = sub + "/" + i["file"], i["sha256"]
STEPS, MAN, EDGES, LINKS, GROUP = {}, {}, [], {}, {}
for scene in SC:
    src, s = scene.split(":", 1)
    entry = MI[src][s]
    m = load("manuscript-r01/" + entry["file"], entry["sha256"])
    a = load(*SI[scene])
    check(all(d["source"] == src and d["scene"] == s for d in [a, m]), "执行稿与正文键 " + scene)
    MAN[scene] = m["steps"]
    STEPS[scene] = {r["id"]: r for r in a["steps"]}
    check(len(STEPS[scene]) == len(a["steps"]), "重复步骤 " + scene)
    if SC[scene].get("basis") != "original_adult_bonus_group":
        continue
    for r in a["steps"]:
        cursor = r.get("args", {}).get("native_site", {}) if r["kind"] == "dispatch" else {}
        if r["kind"] == "jump":
            op, target = "jump", r["target"]
        elif cursor.get("kind") == "call":
            op, target = "call", cursor["target"]
        else:
            continue
        dest = target["source"] + ":" + target["scene"]
        if dest in SC and SC[dest].get("full"):
            check(scene not in LINKS, "非唯一路径 " + scene)
            LINKS[scene] = dest
            EDGES.append(dict(scene=scene, step=r["id"], op=op, target=dest,
                              target_pc=target.get("original_offset", ""), resume_pc=cursor.get("resume", {}).get("original_offset", "")))

check(C.Counter(r["op"] for r in EDGES) == {"jump": 5, "call": 7}, "附加故事边数")
CHAINS = {k: [k] for k in REC}
for key in sorted(set(LINKS) - set(LINKS.values())):
    path = [key]
    while path[-1] in LINKS:
        dest = LINKS[path[-1]]
        check(dest not in path, "循环调用 " + key)
        path.append(dest)
    check(path[-1] in REC and len(CHAINS[path[-1]]) == 1, "回想根 " + key)
    CHAINS[path[-1]] = path
for key, chain in CHAINS.items():
    for s in chain:
        check(s not in GROUP, "重复归组 " + s)
        GROUP[s] = key
check(len(GROUP) == 38, "主项脚本数")
for edge in EDGES:
    edge["recall_id"] = REC[GROUP[edge["scene"]]]["id"]
tsv("附加故事连接", EDGES)

PICTURES = []
PICS = C.defaultdict(set)
PG = {}
for p in GAL["pictures"]:
    if p["id"] not in AGE["gallery_entries"]:
        continue
    check(re.fullmatch(r"[A-Z_]+\d+[A-Z]*", p["label"]) is not None, "非技术编号")
    base = re.sub(r"[A-Z]+$", "", p["label"])
    src = "+".join(sorted(p["sources"]))
    g = base + "@" + src
    roots = {GROUP[v] for v in p["visits"] if v in GROUP}
    check(len(roots) == 1, "鉴赏图无唯一主项 " + p["label"])
    root = next(iter(roots))
    rel = "direct" if root in p["visits"] else "bonus"
    visits = set(p["visits"])
    for v in visits:
        PICS[v].add(p["id"])
    PG[p["id"]] = g
    check(p["routes"] == REC[root]["routes"], "路线不符 " + p["label"])
    PICTURES.append(dict(picture_id=p["id"], asset=p["label"], group=g, base=base,
                         source=src, role=p["routes"][0], visits=canon(visits), recall_id=REC[root]["id"],
                         relation=rel, extra_visits=canon((visits & set(SC)) - set(GROUP)),
                         outside=canon(visits - set(SC)), image_sha256=p["image"]["sha256"]))
check(len(PICTURES) == len(set(PG)) == len({p["image_sha256"] for p in PICTURES}) == 219, "鉴赏图去重")
check(len(set(PG.values())) == 62, "鉴赏组去重")
tsv("鉴赏图", PICTURES)
groups = []
for g in sorted(set(PG.values())):
    items = [i for i in PICTURES if i["group"] == g]
    groups.append(dict(group=g, base=items[0]["base"], source=items[0]["source"], role=canon(i["role"] for i in items),
                       pictures=len(items), assets=canon(i["asset"] for i in items),
                       recall_id=canon(i["recall_id"] for i in items), visits=canon(v for i in items for v in i["visits"].split("|"))))
tsv("画组", groups)

NP = load("../np-media/index.json")
ALIASES = {i["old_uri"]: i["chosen_uri"] for i in load("audio-exact-byte-aliases.json")["aliases"]}
OT = {}
for item in load("media-resources.json")["assets"]:
    ref = item["reference"]
    k = "OT:" + ref["scene"] if ref.get("source") == "OT" else ""
    if k not in SC or item["kind"] != "audio" or not ref["step_id"].startswith("line-"):
        continue
    check((k, ref["step_id"]) not in OT, "重复语音")
    OT[k, ref["step_id"]] = (ref["use_id"], ref["asset_key"], item["files"]["main"])
OTAP = load("audio-payload-r01.json")["entries"]
check(not any(p["owner"]["source"] + ":" + p["owner"]["scene"] in SC for p in OTAP), "需另核替代语音")
kind_of = {"matched_original_R_edition_text_replacement": "text",
           "named_original_flashback_image": "flashback",
           "named_original_montage_images": "montage",
           "original_adult_bonus_group": "bonus"}
SEG, ROWS, VOICES, EXCEPTIONS = [], [], {}, []
voice_steps = set()
voice_lines = set()
for k, rule in SC.items():
    src, short = k.split(":", 1)
    st, man = STEPS[k], MAN[k]
    root = GROUP.get(k, "")
    rid = REC[root]["id"] if root else ""
    role = REC[root]["routes"][0] if root else "unassigned"
    kind = kind_of.get(rule.get("basis"), "recall")
    check((kind in ["recall", "bonus"]) == bool(rid), "回想归属 " + k)
    rp = rule.get("ranges", [])
    check(rp or rule["full"], "缺边界 " + k)
    seen = set()
    for j, r in enumerate(rp or [None], 1):
        ids = set([r["start"], *r.get("steps", [])]) if r else set(st)
        check(not seen & ids, "重叠区间 " + k)
        seen |= ids
        if r:
            check(r["resume"] not in ids, "恢复点误入 " + k)
        seg = k + "#" + str(j)
        common = dict(source=src, scene=k, role=role, recall_id=rid, kind=kind)
        details = dict(segment=seg, **common, protection="range" if r else "full",
                       start=r["start"] if r else "", resume=r["resume"] if r else "",
                       guarded_keys=len(ids), basis=rule.get("basis", ""))
        SEG.append(details)
        if src == "NP":
            # Keep both native occurrences of each reused ID, but never add the line- aliases.
            picks = sorted((i for i in ids & man.keys() if "/CODE/" in i), key=lambda i: int(i.split("/")[-1]))
            check(set(picks) == {q for q in NP["by_print_node"] if q in ids}, "NP 印字节点 " + k)
            check({man[i]["id"] for i in picks} == {man[i]["id"] for i in ids & man.keys() if i.startswith("line-")}, "NP 别名 " + k)
        else:
            picks = [i for i, q in st.items() if q["kind"] == "line" and i in ids]
            check(set(picks) == set(man) & ids, "正文映射 " + k)
            check({q for q in ids if q.startswith("line-")} == set(picks), "行键映射 " + k)
        if src == "OTA":
            for q in st.values():
                if q["id"] in ids and q.get("command") == "audio.ota_chapter":
                    for resource in q["args"].get("resources", []):
                        if resource.get("role") in ("voice_line", "voice_manual"):
                            voice_steps.add((k, q["id"]))
        for step in picks:
            d = man[step]
            value = d["text"]
            hint = int(bool(d["voice_hint"]))
            status, uri, use_id, site, before, cn, outside, sha = "none", "", "", "", 0, 0, 0, ""
            if src == "NP":
                p = NP["by_print_node"][step]
                check(d["seq"] == p["seq"], "NP 序号")
                if p["voice_setup_use_id"] is not None:
                    use_id = p["voice_setup_use_id"]
                    v = NP["by_use_id"][str(use_id)]
                    check(v["scene"] == short and v["node"] in ids and v["reason"] == "np_verified_absent_original_voice"
                          and v["operation"] == "missing" and not v["files"], "NP 语音应复核")
                    site, status = v["node"], "np_original_miss"
            elif src == "OT":
                voice = st[step].get("voice_request", "")
                check(bool(voice) == ((k, step) in OT) and voice == d["voice_hint"], "OT 行语音 " + k + " " + step)
                if voice:
                    use_id, asset, uri = OT[k, step]
                    check(asset.lower() == "ot:voice.lpk/" + voice.lower() + ".ogg", "OT 语音键")
                    site, status = step, "ot_line"
            else:
                page = st[step]["ota_page"]
                if r and r["start"].startswith("ota:"):
                    before = int(page["wait_pc"] < int(r["start"].rsplit(":", 1)[-1]))
                if page["voice_site"] >= 0:
                    ptr = "ota:" + short + ":" + str(page["voice_site"])
                    action = st[ptr]
                    args = action["args"]
                    if args["performance"]["selected"].get("has_named_voice_operand"):
                        check(action["command"] == "audio.ota_chapter" and len(args["resources"]) == 1, "OTA 候选")
                        rr = args["resources"][0]
                        check(rr["role"] == "voice_line" and rr["resolved"] and rr["file_pc"] == page["voice_site"]
                              and rr["asset_binding"]["status"] == "selected_original", "OTA 实际请求")
                        digest = rr["asset_binding"]["canonical_id"].removeprefix("file-sha256-")
                        uri = f"res://media/r05/objects/{digest[:2]}/{digest}.ogg"
                        site, use_id, status = ptr, rr["use_id"], "ota_page"
                        outside = int(ptr not in ids)
                        if not outside:
                            voice_lines.add((k, site))
                if hint and not uri:
                    status = "hint_only"
            if uri:
                uri = ALIASES.get(uri, uri)
                sha, samples, rate, size, pages = ogg(uri)
                if src == "OTA":
                    check(sha == digest, "OTA 路径别名")
                VOICES.setdefault(sha, dict(sha256=sha, samples=samples, sample_rate=rate, bytes=size, pages=pages,
                                             seconds=round(samples/rate, 6), uses=0))["uses"] += 1
            chars = sum(not c.isspace() for c in value)
            cn = sum("\u3400" <= c <= "\u4dbf" or "\u4e00" <= c <= "\u9fff" or "\uf900" <= c <= "\ufaff" or
                     "\U00020000" <= c <= "\U000323af" for c in value)
            row = dict(segment=seg, scene=k, step=step, manuscript_id=d["id"], seq=d["seq"],
                       chars=chars, han=cn, raw_chars=len(value), before_start=before,
                       voice_hint=hint, voice_state=status, voice_site=site, before_voice=outside, use_id=use_id, sha256=sha)
            ROWS.append(row)
            if before or outside or status == "hint_only" or (uri and not hint):
                EXCEPTIONS.append(row)
    for r in rp:
        check(r["resume"] not in seen, "恢复点跨入下一段")
check(voice_steps == voice_lines, "尚有其他 OTA 语音步骤")
check(len(SEG) == 49 and len(SC) == 43 and len(ROWS) == len({(r["scene"], r["step"]) for r in ROWS}), "区间与行数")
tsv("正文行计量", ROWS)
tsv("边界与语音差异", EXCEPTIONS)
tsv("语音文件", list(VOICES.values()))

def metrics(parts):
    ids = {q["segment"] for q in parts}
    scripts = {q["scene"] for q in parts}
    rows = [q for q in ROWS if q["segment"] in ids]
    uniq = {}
    for q in rows:
        rid = (q["scene"], q["manuscript_id"])
        if rid in uniq:
            prev = uniq[rid]
            a, b = MAN[q["scene"]][q["step"]], MAN[q["scene"]][prev["step"]]
            check(a["text"] == b["text"] and a["seq"] == b["seq"], "同稿件异正文")
        uniq[rid] = q
    by_id = list(uniq.values())
    use = [q["sha256"] for q in rows if q["sha256"]]
    sha = set(use)
    pics = set().union(*(PICS[k] for k in scripts))
    return dict(segments=len(ids), scripts=len(scripts), lines=len(by_id),
                chars=sum(q["chars"] for q in by_id), han=sum(q["han"] for q in by_id),
                raw_chars=sum(q["raw_chars"] for q in by_id),
                printed_lines=len(rows), printed_chars=sum(q["chars"] for q in rows),
                voiced_lines=len(use), voice_files=len(sha),
                voice_seconds=round(float(sum(Fraction(VOICES[h]["samples"], VOICES[h]["sample_rate"]) for h in sha)), 6),
                voice_bytes=sum(VOICES[h]["bytes"] for h in sha),
                np_misses=sum(q["voice_state"] == "np_original_miss" for q in rows),
                hint_only=sum(q["voice_state"] == "hint_only" for q in rows),
                no_hint_voiced=sum(bool(q["sha256"]) and not q["voice_hint"] for q in rows),
                before_start=sum(q["before_start"] for q in rows), before_voice=sum(q["before_voice"] for q in rows),
                pictures=len(pics), groups=len({PG[p] for p in pics}))


def filtered(**keys):
    return [q for q in SEG if all(q[key] == val for key, val in keys.items())]


def byfield(key):
    return {i: metrics(filtered(**{key:i})) for i in sorted(set(q[key] for q in SEG))}


srows = []
for k in SC:
    parts = filtered(scene=k)
    common = {i: parts[0][i] for i in ("source", "scene", "role", "recall_id", "kind", "protection")}
    srows.append(dict(**common, **metrics(parts), picture_scope="scene_visits"))
tsv("分级脚本", srows)
# Script-level visits are not interval links. In a multi-interval script do not assign its pictures to each portion.
parts_rows = []
for p in SEG:
    vals = metrics([p])
    parts_rows.append(dict(**p, **vals, picture_scope="scene_visits"))
tsv("连续区间", parts_rows)
rrows = []
for k, rec in REC.items():
    segment = filtered(recall_id=rec["id"])
    a = metrics(segment)
    core = metrics(filtered(scene=k))
    bonus = metrics([q for q in segment if q["kind"] == "bonus"])
    rrows.append(dict(source=rec["source"], scene=k, role=rec["routes"][0], recall_id=rec["id"],
                      kind="bonus_chain" if bonus["scripts"] else "recall",
                      scenes="|".join(CHAINS[k]), **a, recall_start=rec["start"], recall_return=rec["return_site"],
                      entry_lines=core["lines"], entry_chars=core["chars"], entry_voiced_lines=core["voiced_lines"],
                      entry_pictures=core["pictures"], attached_lines=bonus["lines"], attached_chars=bonus["chars"],
                      attached_voiced_lines=bonus["voiced_lines"], attached_pictures=bonus["pictures"]))
tsv("回想", rrows)
# The 37 rows below are accounting units. No inference of play-through continuity across disjoint extras.
joined = []
for q in rrows:
    parts = filtered(recall_id=q["recall_id"])
    joined.append(dict(unit=q["recall_id"], scope="main", source=q["source"], role=q["role"],
                       kind=q["kind"], scenes=q["scenes"], member_segments=canon(p["segment"] for p in parts),
                       **metrics(parts)))
for p in SEG:
    if not p["recall_id"]:
        joined.append(dict(unit=p["segment"], scope="extra", source=p["source"], role=p["role"], kind=p["kind"],
                           scenes=p["scene"], member_segments=p["segment"], **metrics([p])))
check(len(joined) == 37 and sum(i["segments"] for i in joined) == 49, "合并口径")
tsv("归并计量", joined)

# Insertion at a native call separates the caller's entry and return portions. Only count static line nodes.
seqrows = []
by_scene = C.defaultdict(list)
for q in ROWS:
    by_scene[q["scene"]].append(q)
for k, path in CHAINS.items():
    if len(path) == 1:
        continue
    caller = path[-2]
    call = next(e for e in EDGES if e["scene"] == caller and e["op"] == "call")
    ids = list(STEPS[caller])
    ix = ids.index(call["step"])
    check(STEPS[caller][ids[ix]]["args"]["native_site"]["target"]["original_offset"] == REC[k]["start"], "子脚本入口")
    seq = [(s, "jump", by_scene[s]) for s in path[:-2]]
    seq.append((caller, "before_call", [q for q in by_scene[caller] if ids.index(q["step"]) < ix]))
    seq.append((k, "recall", by_scene[k]))
    seq.append((caller, "after_call", [q for q in by_scene[caller] if ids.index(q["step"]) > ix]))
    for n, (script, phase, rr) in enumerate(seq, 1):
        ss = {q["sha256"] for q in rr if q["sha256"]}
        seqrows.append(dict(recall_id=REC[k]["id"], order=n, scene=script, phase=phase,
                            first_step=rr[0]["step"] if rr else "", last_step=rr[-1]["step"] if rr else "",
                            lines=len(rr), chars=sum(q["chars"] for q in rr), voiced_lines=sum(bool(q["sha256"]) for q in rr),
                            voice_files=len(ss), voice_seconds=round(sum(VOICES[i]["samples"]/VOICES[i]["sample_rate"] for i in sorted(ss)),6)))
    check(sum(len(rr) for _, _, rr in seq) == metrics(filtered(recall_id=REC[k]["id"]))["lines"], "附加故事前后段核算")
tsv("附加脚本顺序", seqrows)
main = [q for q in SEG if q["recall_id"]]
more = [q for q in SEG if not q["recall_id"]]
totals = metrics(SEG)
summary = dict(total=totals, main=metrics(main), extra=metrics(more), source=byfield("source"), role=byfield("role"),
               kind=byfield("kind"), protection=byfield("protection"),
               gallery=dict(total=len(GAL["pictures"]), protected=len(PICTURES), groups=len(groups), base_groups=len({i["base"] for i in groups}),
                            direct=sum(p["relation"] == "direct" for p in PICTURES), attached=sum(p["relation"] == "bonus" for p in PICTURES),
                            extra_refs=sum(bool(p["extra_visits"]) for p in PICTURES), outside=sum(bool(p["outside"]) for p in PICTURES)),
               recalls=len(REC), links=len(EDGES), chains=sum(len(c)>1 for c in CHAINS.values()))
for key in ("lines", "chars", "han", "printed_lines", "printed_chars", "voiced_lines", "segments", "scripts"):
    part_total = len({s["scene"] for s in parts_rows}) if key == "scripts" else sum(s[key] for s in parts_rows)
    check(sum(s[key] for s in srows) == part_total == totals[key], "脚本汇总 " + key)
    check(sum(s[key] for s in rrows) == summary["main"][key] == totals[key] - summary["extra"][key], "回想汇总 " + key)
check(sum(s["pictures"] for s in rrows) == 219 and sum(s["groups"] for s in rrows) == 62, "回想图与组未闭合")
check(sum(s["uses"] for s in VOICES.values()) == totals["voiced_lines"], "语音索引计数")
check(summary["gallery"]["direct"] == 212 and summary["gallery"]["attached"] == 7, "附加故事图计数")
check(len(more) == 11 and len(main) == 38 and summary["extra"]["scripts"] == 5, "零星段数")
tsv("分类汇总", [dict(dimension=d, key=k, **v) for d in ("source", "role", "kind", "protection") for k,v in summary[d].items()] +
    [dict(dimension="scope", key=k, **summary[k]) for k in ("main", "extra", "total")])
tsv("输入清单", [dict(relative_path=p, sha256=sha) for p, sha in sorted(INPUT.items())])
FILES["统计.json"] = (json.dumps(summary, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def emit():
    ap = argparse.ArgumentParser(description="复核本版成品的分级范围，只处理本地数据。默认按字节校验已生成结果。")
    ap.add_argument("--write", action="store_true", help="在脚本旁写入表格和统计 JSON，仅允许创建或写入内容相同的文件")
    args = ap.parse_args()
    for fn, data in FILES.items():
        dest = OUT / fn
        if dest.exists():
            check(dest.read_bytes() == data, "与现有文件不一致，请先排查，未覆盖 " + fn)
        elif args.write:
            with dest.open("xb") as handle:
                handle.write(data)
        else:
            raise ValueError("缺少结果 " + fn)
    print(json.dumps({"outputs":len(FILES), "total":totals, "gallery":summary["gallery"], "main":summary["main"], "extra":summary["extra"]}, ensure_ascii=False))


if __name__ == "__main__":
    emit()


