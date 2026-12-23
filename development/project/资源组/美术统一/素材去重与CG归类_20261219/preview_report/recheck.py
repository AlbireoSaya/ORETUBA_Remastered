"""Explain the frozen personal-CG cards. Does not decode or display image data."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
Q = HERE.parent
ROOT = HERE.parents[5]
TEST = ROOT / "临时/Wingless-Assets-20261219/preview_report"
PINS = {
    "browse/freeze.json": "7de55228bd451ab8b51a3d37ae47e38e592b4b345e9a508e9512928f874c0bd0",
    "library/manifest.json": "2d27d7701888ac8fd28cd4ff4b2bf3a3c1d223e6e647239a269007fe9fcd08b8",
    "editions/members.jsonl": "2c421b6b9d35cf8369f36bf293cafd9d5ca0be4382fbc2c036078749f745616b",
}
NAMES = {"asuka": "渡来明日香", "kyo": "山科京", "misaki": "林田美咲", "hiyoko": "玉泉日和子",
         "naru": "凤鸣", "ai": "香田亚衣", "kobato": "羽田小鸠"}
LIBRARY = {"g": "原鉴赏", "h": "高清", "a": "现行"}
BASIS = {"primary": "主角证据", "original_selected": "选用原版的个人页",
         "original_same_native": "原始尺寸与像素相同版本的个人页", "reviewed_np": "NP 既有独立审查"}
AGE = {"all_ages": "全年龄", "restricted": "受限", "unknown": "未知"}
REASONS = {
    "unreviewed": "全年龄依据齐，缺逐图复核",
    "unrated": "选用版缺独立分级和逐图复核",
    "restricted": "来源明确受限",
    "disputed": "旧记录有分级疑问",
    "pending": "已复核，画面或语境仍待确认",
}
RELATION = {
    "same_ratio": "同原画，有等比已准版",
    "different_ratio": "同原画，仅有改画幅已准版",
    "job": "同工单，原始画幅和指纹不同",
    "label": "仅同号，来源不同",
    "none": "未找到已准对照",
}
PENDING = {"AI_34": "互动语境仍待确认", "KOB69": "人物关系与场景语境仍待确认",
           "HIY63": "原场语境仍待确认", "XX_66": "原场语境仍有疑问"}
MAIN, BY_KEY, ALIASES = "个人CG未预览932幅.tsv", "来源键对照.tsv", "同文件别名.tsv"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def pretty(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()


def single(seq):
    items = set(seq)
    require(len(items) == 1, "来源有歧义，需要重新核对")
    return next(iter(items))


def strings(seq):
    return "、".join(dict.fromkeys(str(x) for x in seq if x)) or "无"


def source(name):
    return json.loads((Q / name).read_bytes())


def indexed(name, field="key"):
    rows = {}
    with (Q / name).open("r", encoding="utf-8-sig") as stream:
        for i, line in enumerate(stream, 1):
            row = json.loads(line)
            require(row[field] not in rows, f"{name} 第 {i} 行键重复")
            rows[row[field]] = row
    return rows


def verify_inputs():
    pins = PINS.copy()
    for name, expected in PINS.items():
        require(digest(Q / name) == expected, f"冻结源变化 {name}")
    freeze = source("browse/freeze.json")["files"]
    for name in ("browse/manifest.json", "browse/cards.js", "browse/view.js"):
        pins[name] = freeze[name]
        require(digest(Q / name) == pins[name], f"浏览器版本变化 {name}")
    manifest = source("browse/manifest.json")
    for name in ("library/manifest.json", "library/entries.jsonl", "library/objects.jsonl",
                 "library/纠错明细.tsv", "editions/groups.jsonl", "editions/summary.json",
                 "cast/cast.jsonl", "links/links.jsonl", "links/selected.jsonl"):
        actual = digest(Q / name)
        require(manifest["inputs"][name] == actual, f"浏览页输入已变 {name}")
        pins[name] = actual
    lib = source("library/manifest.json")
    for name in ("aliases.jsonl", "objects.jsonl", "entries.jsonl", "纠错明细.tsv"):
        path = "library/" + name
        require(digest(Q / path) == lib["outputs"][name], f"三库输入已变 {name}")
        pins[path] = lib["outputs"][name]
    for name in ("links/links.jsonl", "links/selected.jsonl", "cast/cast.jsonl"):
        require(lib["inputs"][(Q / name).relative_to(ROOT).as_posix()] == pins[name], name)
    require(source("editions/summary.json")["groups_sha256"] == pins["editions/groups.jsonl"],
            "按画面分组变化")
    return dict(sorted(pins.items()))


def safe_card(row, allow):
    # Same conditions as browse/view.js safe(), including the independent per-row allow list.
    path = row["path"]
    return (row["preview_ok"] is True and row["review"] is False and row["kind"] != "uncertain"
            and allow.get(row["key"]) == [path, row["sha256"], row["width"], row["height"]]
            and bool(re.fullmatch("[a-f0-9]{64}", row["sha256"]))
            and bool(re.fullmatch(r"(工程|成品)/[^:?#%\\]+\.png", path, re.I))
            and all(p not in ("", ".", "..") for p in path.split("/")))


def classify(row):
    selected = row["selected_gate"] or row["gallery_gate"]
    reason = row["preview_reason"]
    if reason == "来源明确受限":
        require(row["age_gate"] == "restricted" or selected == "restricted", "受限依据变化")
        return "restricted"
    if reason == "旧盘点有明确分级疑问":
        require(row["review_labels"] and row["age_gate"] == "unknown", "旧记录待核依据变化")
        return "disputed"
    if reason == "画面或身份待复核":
        require(row["review"] and row["label"].upper() in PENDING, "未识别的待核项")
        return "pending"
    require(reason == "缺逐键画面复核" and row["age_gate"] in ("unknown", "all_ages"), "新增拦截原因")
    if selected == "unknown":
        return "unrated"
    require(selected == row["age_gate"] == "all_ages", "分级组合变化")
    return "unreviewed"


def why(row):
    cause = classify(row)
    chosen = row["selected_gate"] or row["gallery_gate"]
    if cause == "unreviewed":
        return "分级记录明确，仍缺本件的画面和语境核准"
    if cause == "unrated":
        return ("关联资料有全年龄记录，但实际选用版本缺独立分级与查图许可"
                if row["age_gate"] == "all_ages" else "关联分级和选用件分级均未明确，缺逐件核准")
    if cause == "restricted":
        return ("本件有全年龄记录，但直接同源仍有明确受限依据" if chosen == "all_ages"
                else "来源本身受限，保留文字记录")
    if cause == "disputed":
        return ("虽有全年龄记录，旧分级疑问仍未解决" if chosen == "all_ages"
                else "选用版分级未明确，旧分级疑问仍未解决")
    return PENDING[row["label"].upper()]


def tsv(rows):
    require(rows, "空表")
    out = io.StringIO(newline="")
    writer = csv.writer(out, delimiter="\t", lineterminator="\r\n")
    writer.writerow(rows[0].keys())
    for row in rows:
        require(tuple(row) == tuple(rows[0]), "表格列不一致")
        values = [str(value) for value in row.values()]
        for cell in values:
            require(not re.search(r"(?i)(?:\.(?:png|jpe?g|webp|elg|bmp)\b|file:|://|[\\/\t\r\n])", cell)
                    and not cell.lstrip().startswith(("=", "+", "-", "@")), "不应写入可执行内容或媒体地址")
        writer.writerow(values)
    text = out.getvalue()
    require(len(list(csv.DictReader(io.StringIO(text), delimiter="\t"))) == len(rows), "导出行数错误")
    return text.encode("utf-8-sig")


class Report:
    def __init__(self):
        self.pins = verify_inputs()
        self.rows = indexed("library/entries.jsonl")
        self.files = indexed("library/objects.jsonl", "sha256")
        self.aliases = indexed("library/aliases.jsonl")
        self.members = indexed("editions/members.jsonl")
        self.editions = indexed("editions/groups.jsonl", "group_id")
        self.cast = indexed("cast/cast.jsonl")
        self.links = indexed("links/links.jsonl")
        self.selected = indexed("links/selected.jsonl")
        js = (Q / "browse/cards.js").read_text("utf-8").rstrip()
        prefix = "window.WINGS_CARDS="
        require(js.startswith(prefix) and js.endswith(";"), "浏览页索引格式变化")
        self.browser = json.loads(js[len(prefix):-1])
        self.keys = list(self.rows)
        self.line = {k: i for i, k in enumerate(self.keys, 2)}
        self.ed = {}
        self.id = {}
        self.allowed = set()
        self.personal = set()
        self.groups = {}
        self.mixed = {}
        self.replay()
        self.coverage()

    def replay(self):
        rows = self.rows
        card = self.browser
        require(len(set(self.keys)) == len(card["index"]) == 3542, "索引覆盖不足")
        require(rows.keys() == self.links.keys() == self.cast.keys() == self.members.keys() == self.aliases.keys(),
                "来源覆盖有差异")
        with (Q / "library/纠错明细.tsv").open(encoding="utf-8-sig", newline="") as stream:
            line_items = csv.DictReader(stream, delimiter="\t")
            for n, (k, browser_row, tsv_row) in enumerate(zip(self.keys, card["index"], line_items, strict=True), 2):
                item = rows[k]
                require(k == tsv_row["来源键"] == browser_row["key"] and item["sha256"] == tsv_row["SHA256"]
                        and tsv_row["个人CG归属"] == "、".join(item["personal_routes"]), f"行号变化 #{n}")
                require(all(item[f] == val for f, val in browser_row.items() if f != "source_names"),
                        f"浏览页资料不匹配 #{n}")
                require(all(item[f] == self.cast[k][f] for f in ("kind", "personal_routes", "personal_basis")),
                        f"人物记录不匹配 #{n}")
                require(sha(compact(item)) == self.members[k]["entry_sha256"], f"版本证据变化 #{n}")
                require(all(item[f] == self.aliases[k][f] == self.links[k][f] for f in ("path", "sha256")),
                        f"文件记录有异 #{n}")
                can_show = safe_card(browser_row, card["allow"])
                require(can_show == item["preview_ok"], f"浏览页许可有异 #{n}")
                if can_show:
                    self.allowed.add(k)
                if item["kind"] == "cg" and set(item["personal_routes"]) & NAMES.keys():
                    self.personal.add(k)
                self.id[k] = self.native(k)
        require(set(card["allow"]) == self.allowed, "浏览页含多余许可")
        for b in card["editions"]:
            gid = b["id"]
            members = [self.keys[i] for i in b["slots"]]
            ed = self.editions[gid]
            hashes = sorted({rows[k]["sha256"] for k in members})
            require(members == ed["preferred_keys"] and sorted(members) == ed["keys"]
                    and hashes == ed["sha256s"] and gid == "ed:" + sha(compact(hashes)), "画面分组变化")
            for k in members:
                require(k not in self.ed and self.members[k]["group_id"] == gid, "来源键重复")
                self.ed[k] = gid
            personal = [k for k in members if k in self.personal]
            if personal:
                require(len(personal) == len(members), "存在跨类别合并，需分别核算")
                single(tuple(rows[k]["personal_routes"]) for k in personal)
                self.groups[gid] = personal
                permitted = [k for k in personal if k in self.allowed]
                if permitted and len(permitted) < len(personal):
                    self.mixed[gid] = personal
        require(self.ed.keys() == rows.keys() and len(self.editions) == len(card["editions"]), "分组覆盖不足")
        self.shown = {g: ks for g, ks in self.groups.items() if any(k in self.allowed for k in ks)}
        self.held = {g: ks for g, ks in self.groups.items() if g not in self.shown}
        self.blocked = {k for ks in self.held.values() for k in ks}
        for obj, f in self.files.items():
            require(set(f["preview_keys"]) == self.allowed.intersection(f["keys"]), "文件别名许可有异")
            require(all(rows[k]["sha256"] == obj for k in f["keys"]), "文件别名摘要变化")
            single(self.ed[k] for k in f["keys"])
        require(sum(len(f["keys"]) for f in self.files.values()) == len(rows), "别名覆盖不足")

    def native(self, key):
        row, member = self.rows[key], self.members[key]
        if key.startswith("g:"):
            value = f'rgba8:{row["width"]}x{row["height"]}:1:{member["source_rgba8"]}'
        else:
            selected = self.selected[key]
            require(all(row[k] == (selected[k] if selected[k] is not None else "") for k in
                        ("selected_gate", "selected_source_key", "selected_source", "sha256", "path")),
                    "选中件证据不一致")
            origin = [o for o in self.links[key]["origins"] if o["asset_key"] == row["selected_source_key"]
                      and o["source"] == row["selected_source"]]
            if len(origin) != 1:
                require(key not in self.personal and key not in self.allowed, "选源缺少直接证据")
                return ""
            value = origin[0].get("native_identity", "")
        if key in self.personal or key in self.allowed:
            require(bool(re.fullmatch(r"rgba8:\d+x\d+:1:[a-f0-9]{64}", value)), "缺少选中原画身份")
        if member.get("source_rgba8"):
            prefix, dimensions, frame, raster = value.split(":")
            require(member["anchor"] == f"g:picture:{dimensions}:{raster}" and frame == "1"
                    and member["source_rgba8"] == raster, "原画指纹证据不一致")
        return value

    def coverage(self):
        # Look for counterparts across every approved image, not just cards with a matching title.
        native = defaultdict(list)
        titles = defaultdict(list)
        work = defaultdict(list)
        for k in self.keys:
            if k in self.allowed:
                native[self.id[k]].append(k)
                titles[self.rows[k]["label"].casefold()].append(k)
                for j in self.rows[k]["job_ids"]:
                    work[j].append(k)
        self.related = {}
        self.repeated = defaultdict(list)
        for g, keys in self.held.items():
            raw = single(self.id[k] for k in keys)
            self.repeated[raw].append(g)
            require(not any(self.files[self.rows[k]["sha256"]]["preview_keys"] for k in keys),
                    "未准卡出现可查的相同文件")
            single(classify(self.rows[k]) for k in keys)
            counterparts = native[raw]
            same_job = {other for k in keys for job in self.rows[k]["job_ids"] for other in work[job]}
            direct = {other for k in keys for other in self.rows[k]["related_keys"] if other in self.allowed}
            same_label = {other for k in keys for other in titles[self.rows[k]["label"].casefold()]}
            if counterparts:
                require(all(self.members[k].get("source_rgba8") for k in keys + counterparts),
                        "不能仅凭来源同名认定同画")
                require(all(k in self.personal for k in counterparts), "出现跨类别对照")
                require(all(self.same_ratio(k) for k in keys), "待核版本已改画幅")
                relation = "same_ratio" if any(self.same_ratio(k) for k in counterparts) else "different_ratio"
            elif same_job:
                require(all(self.id[k].split(":")[1] != raw.split(":")[1] for k in same_job),
                        "同工单的原始尺寸关系有变化")
                counterparts, relation = list(same_job), "job"
            else:
                require(not direct, "新增直接关联版本待核")
                counterparts = list(same_label)
                relation = "label" if counterparts else "none"
            self.related[g] = (relation, sorted(counterparts, key=self.line.get))
        require(len(self.shown) + len(self.held) == len(self.groups) and len(self.held) == 932, "卡数变化")

    def same_ratio(self, k):
        item = self.rows[k]
        w, h = map(int, self.id[k].split(":")[1].split("x"))
        same = w * item["height"] == h * item["width"]
        require(same == ("aspect_ratio" not in self.members[k]["reasons"]), "画幅证据变化")
        return same

    def check_disk(self):
        # Only file metadata and streaming SHA-256. No content parser, shell or image library.
        sums = {}
        physical = set()
        sizes = Counter()
        for k in self.keys:
            if k not in self.personal:
                continue
            item = self.rows[k]
            p = ROOT / item["path"]
            code = "#" + str(self.line[k])
            require(p.is_relative_to(ROOT) and p.is_file() and not p.is_symlink()
                    and p.resolve(strict=True) == p and p.suffix.lower() == ".png", f"原件路径不符 {code}")
            before = p.stat()
            fid = f"{before.st_dev:016x}:{before.st_ino:032x}"
            require(fid == self.aliases[k]["physical_id"] and before.st_size == item["bytes"], f"原件信息变化 {code}")
            actual = digest(p)
            after = p.stat()
            require(actual == item["sha256"] and before.st_mtime_ns == after.st_mtime_ns
                    and before.st_size == after.st_size and before.st_ino == after.st_ino, f"原件指纹变化 {code}")
            sums[code] = [before.st_size, actual]
            physical.add(fid)
            sizes["personal"] += before.st_size
            if k in self.blocked:
                sizes["held"] += before.st_size
        require(len(physical) == len(self.personal) == len(sums), "样本文件实体数变化")
        return {"checked_paths": len(sums), "distinct_physical_files": len(physical),
                "held_paths": len(self.blocked), "bytes": dict(sizes), "index_sha256": sha(compact(sums)),
                "missing": 0, "mismatches": 0}

    def number(self, k):
        return "#" + str(self.line[k])

    def source_text(self, key):
        row = self.rows[key]
        return row["selected_source"] or strings(row["sources"])

    def display(self, k):
        row = self.rows[k]
        return f"{self.number(k)} {LIBRARY[k[0]]} {self.source_text(k)} {row['width']}×{row['height']}"

    def roles(self, keys):
        return strings(name for code, name in NAMES.items() if any(code in self.rows[k]["personal_routes"] for k in keys))

    def tables(self):
        def sortkey(group):
            k = self.held[group][0]
            return self.rows[k]["label"].casefold(), self.line[k]
        ordered = sorted(self.held, key=sortkey)
        seq = {g: f"未览{i:04d}" for i, g in enumerate(ordered, 1)}
        main, index, alias = [], [], []
        for g in ordered:
            keys = self.held[g]
            best = self.rows[keys[0]]
            reason = classify(best)
            raw = self.id[keys[0]]
            _, dimensions, frame, raster = raw.split(":")
            relation, counterpart = self.related[g]
            same = relation in ("same_ratio", "different_ratio")
            full = [k for k in counterpart if same and self.same_ratio(k)]
            changed = [k for k in counterpart if same and not self.same_ratio(k)]
            origins = strings(self.source_text(k) for k in keys)
            codes = strings(self.number(k) for k in keys)
            grade = single(AGE[self.rows[k]["selected_gate"] or self.rows[k]["gallery_gate"]] for k in keys)
            counts = len(keys), len({self.rows[k]["sha256"] for k in keys})
            extra = sorted(seq[other] for other in self.repeated[raw] if other != g)
            main.append({
                "编号": seq[g], "图号": best["label"], "个人CG归属": self.roles(keys),
                "主因": REASONS[reason], "具体缺口或限制": strings(why(self.rows[k]) for k in keys),
                "浏览页查本卡": self.number(keys[0]), "原文件核对": "在库，大小与指纹相符",
                "同原画已准版本": RELATION[relation] if same else "未找到",
                "等比已准版可搜": strings(self.number(k) for k in full),
                "改画幅已准版可搜": strings(self.number(k) for k in changed),
                "版本对照结论": RELATION[relation],
                "本卡文件画幅": "原比例" if all(self.same_ratio(k) for k in keys) else "改画幅",
                "原版来源": origins, "各件对应行与尺寸": strings(self.display(k) for k in keys),
                "对照版行与尺寸": strings(self.display(k) for k in counterpart) if same else "无",
                "仅同工单或同号的可查线索": strings(self.number(k) for k in counterpart) if not same else "无",
                "仅线索的原始画幅": strings(self.id[k].split(":")[1].replace("x","×")
                                               for k in counterpart if not same),
                "联接分级": AGE[best["age_gate"]], "选用件分级": grade,
                "个人归属依据": strings(BASIS[self.rows[k]["personal_basis"]] for k in keys),
                "原画尺寸": dimensions.replace("x", "×"), "未准卡中同原画的其他卡号": strings(extra),
                "各来源行号": codes, "来源键数": counts[0], "不同文件数": counts[1],
                "卡内同文件别名数": counts[0] - counts[1], "原画RGBA8指纹": raster, "卡片ID": g,
            })
            for k in keys:
                r = self.rows[k]
                index.append({
                    "编号": seq[g], "浏览页精确查找": self.number(k), "该件图号": r["label"],
                    "个人CG归属": self.roles([k]), "主因": REASONS[reason], "限制或缺口": why(r),
                    "来源库": LIBRARY[k[0]], "原版来源": self.source_text(k),
                    "原画尺寸": dimensions.replace("x", "×"), "该件尺寸": f"{r['width']}×{r['height']}",
                    "文件核对": "在库，大小与指纹相符", "文件字节数": r["bytes"],
                    "联接分级": AGE[r["age_gate"]], "选用件分级": AGE[r["selected_gate"] or r["gallery_gate"]],
                    "个人归属依据": BASIS[r["personal_basis"]], "文件SHA256": r["sha256"],
                    "来源键文本SHA256": sha(k.encode()), "原画RGBA8指纹": raster, "卡片ID": g,
                })
        for obj, row in sorted(self.files.items()):
            keys = row["keys"]
            if len(keys) < 2 or not self.personal.intersection(keys):
                continue
            require(set(keys) <= self.personal and len(keys) == 2, "个人 CG 字节别名分组变化")
            g = single(self.ed[k] for k in keys)
            total = sum(k in self.allowed for k in keys)
            a, b = sorted(keys, key=self.line.get)
            alias.append({
                "卡片编号": seq.get(g, "已可预览"), "图号": strings(self.rows[k]["label"] for k in keys),
                "个人CG归属": self.roles(keys), "本卡计入932幅": "是" if g in self.held else "否",
                "该对来源的许可": ["均未获准", "仅一个获准", "均已获准"][total],
                "甲来源": self.display(a), "甲可预览": "是" if a in self.allowed else "否",
                "乙来源": self.display(b), "乙可预览": "是" if b in self.allowed else "否",
                "文件SHA256": obj, "卡片ID": g,
            })
        require(len(index) == len(self.blocked) and len(alias) == len(self.personal) - self.nfiles(self.personal),
                "来源键或别名覆盖不完整")
        return {MAIN: tsv(main), BY_KEY: tsv(index), ALIASES: tsv(alias)}

    def nfiles(self, keys):
        return len({self.rows[k]["sha256"] for k in keys})

    def count(self, keys):
        return {"keys": len(keys), "files": self.nfiles(keys), "cards": len({self.ed[k] for k in keys})}

    def summary(self, disk):
        all_keys = set(self.keys)
        allowed_personal = self.allowed & self.personal
        held_raw = {self.id[k] for k in self.blocked}
        allowed_raw = {self.id[k] for k in allowed_personal}
        overlaps = held_raw & allowed_raw
        per_reason = {}
        by_hero = {}
        def reason_totals(groups):
            amounts = Counter(classify(self.rows[ks[0]]) for ks in groups.values())
            return {code: amounts[code] for code in REASONS}
        for code, name in REASONS.items():
            groups = {g: ks for g, ks in self.held.items() if classify(self.rows[ks[0]]) == code}
            items = {k for ks in groups.values() for k in ks}
            per_reason[code] = dict(reason=name, **self.count(items),
                gates=dict(Counter(self.rows[ks[0]]["age_gate"] for ks in groups.values())),
                direct_gates=dict(Counter(self.rows[ks[0]]["selected_gate"] or self.rows[ks[0]]["gallery_gate"]
                                          for ks in groups.values())),
                counterparts=dict(Counter(self.related[g][0] for g in groups)))
        for code, name in NAMES.items():
            selected = {k for k in self.personal if code in self.rows[k]["personal_routes"]}
            shown = {self.ed[k] for k in selected & self.allowed}
            hidden = {self.ed[k] for k in selected} - shown
            require(hidden <= self.held.keys(), "同卡不同人物的权限存在差别")
            by_hero[name] = dict(total=len(hidden) + len(shown), preview=len(shown), held=len(hidden),
                                 **reason_totals({g:self.held[g] for g in sorted(hidden)}))
        overlaps_by_group = {name: dict(sorted(Counter(len(self.rows[ks[0]]["personal_routes"])
                                   for ks in groups.values()).items()))
                             for name,groups in (("held",self.held), ("preview",self.shown))}
        alias_count = Counter(len(self.allowed.intersection(f["keys"])) for f in self.files.values()
                              if len(f["keys"]) > 1 and self.personal.intersection(f["keys"]))
        family = {name: sum(name == link for link, refs in self.related.values()) for name in RELATION}
        combination = Counter(len(ks) for ks in self.repeated.values())
        both = sum(set(self.same_ratio(k) for k in refs) == {False, True} for relation, refs in self.related.values()
                   if relation == "same_ratio")
        source_cards = {self.ed[k] for k in allowed_personal if self.id[k] in overlaps}
        require(len(overlaps) == family["same_ratio"] + family["different_ratio"], "同原画多卡需另算")
        require(len(self.blocked) + sum(len(set(ks)-self.allowed) for ks in self.mixed.values())
                == len(self.personal - self.allowed), "混合授权来源遗漏")
        return {
            "task": "WINGS-SPEECH-03/preview_report-r01", "all": self.count(all_keys),
            "preview_all": self.count(self.allowed), "personal": self.count(self.personal),
            "personal_preview": self.count(allowed_personal), "personal_held_cards": self.count(self.blocked),
            "personal_unapproved_keys": len(self.personal - self.allowed),
            "partially_visible_cards": len(self.mixed), "same_file_alias_pairs_by_approved_keys": dict(alias_count),
            "hold_reasons": per_reason, "characters": by_hero, "heroines_per_card": overlaps_by_group,
            "counterparts": family, "counterpart_classes": RELATION,
            "held_canvas_changes": sum(any(not self.same_ratio(k) for k in ks) for ks in self.held.values()),
            "held_card_sizes": dict(sorted(Counter(len(ks) for ks in self.held.values()).items())),
            "identity": {"held_native_originals":len(held_raw), "approved_native_originals":len(allowed_raw),
                         "intersection":len(overlaps), "only_held":len(held_raw-allowed_raw),
                         "held_cards_per_native":dict(sorted(combination.items())),
                         "approved_counterpart_cards":len(source_cards), "both_canvas_types":both,
                         "matched_file_sha256":self.nfiles(self.blocked) + self.nfiles(allowed_personal)
                                               - self.nfiles(self.blocked | allowed_personal)},
            "files":disk,
        }

def produce(report, check_disk=True):
    tables = report.tables()
    disk = report.check_disk() if check_disk else None
    totals = report.summary(disk)
    if not check_disk:
        return {}, totals
    require(totals["personal"]["cards"] == 1136 and totals["personal_preview"]["cards"] == 204,
            "个人卡分母变化")
    require(sum(item["cards"] for item in totals["hold_reasons"].values()) == len(report.held),
            "主因重复或遗漏")
    require(report.pins == verify_inputs(), "运行期间输入有变化")
    files = tables | {"summary.json": pretty(totals)}
    metadata = {"task":totals["task"], "inputs":report.pins, "program":digest(HERE/"recheck.py"),
                "guide":digest(HERE/"README.md"), "outputs":{name:sha(blob) for name,blob in files.items()}}
    return files | {"manifest.json":pretty(metadata)}, totals


def publish(content, folder, read_only):
    require(folder in (HERE, TEST) and folder.resolve() == folder, "输出目录不在授权位置")
    pending = []
    for name, data in content.items():
        target = folder / name
        require(target.parent == folder and target.resolve() == target and not target.is_symlink(), "目标被重定向")
        if target.exists():
            require(target.read_bytes() == data, f"文件不同，保留原件 {name}")
        else:
            require(not read_only, f"产物缺失 {name}")
            pending.append((target, data))
    for path, data in pending:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        require(path.read_bytes() == data, "输出回读不符")
    return len(pending)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    flags = parser.add_mutually_exclusive_group(required=True)
    flags.add_argument("--totals", action="store_true", help="只读冻结元数据，复算分母和归因")
    flags.add_argument("--check", action="store_true", help="复算并实读个人图文件指纹，逐件核对已提交报表")
    flags.add_argument("--stage", action="store_true", help="写入试算目录，已有不同文件不覆盖")
    flags.add_argument("--freeze", action="store_true", help="首次输出，已有不同文件不覆盖")
    flags.add_argument("--find-key", help="用本地索引完整来源键查未预览卡的浏览页行号")
    opts = parser.parse_args()
    report = Report()
    if opts.find_key is not None:
        require(opts.find_key in report.blocked, "此键不在 932 幅未预览卡中")
        print(report.number(opts.find_key))
        return
    content, totals = produce(report, not opts.totals)
    if opts.totals:
        print(pretty(totals).decode().rstrip())
        return
    count = publish(content, TEST if opts.stage else HERE, opts.check)
    print(pretty({"manifest":sha(content["manifest.json"]), "written":count, "disk":totals["files"],
                  "held":totals["personal_held_cards"],"counterparts":totals["counterparts"]}).decode().rstrip())


if __name__ == "__main__":
    main()
