"""Build a text-only standalone reading page from the frozen 932-row report."""
from __future__ import annotations

import argparse
import base64
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "preview_report"
ROOT = HERE.parents[5]
TEMP = ROOT / "临时/Wingless-Assets-20261219/preview_lookup"
TITLE = "个人CG查因.html"
TABLE = "个人CG未预览932幅.tsv"
MANIFEST_SHA = "0de18ab419094a316d28b46ba38468f758e583eb8c81dd97c631d9df8657c65c"
TABLE_SHA = "dac0662627af65bde0f0bb09a04da7241cd3edb1150b4184fc54646ed6d6fc89"
REASONS = ["来源明确受限", "全年龄依据齐，缺逐图复核", "旧记录有分级疑问",
           "选用版缺独立分级和逐图复核", "已复核，画面或语境仍待确认"]
VERSIONS = ["同原画，有等比已准版", "同原画，仅有改画幅已准版", "同工单，原始画幅和指纹不同",
            "仅同号，来源不同", "未找到已准对照"]
PEOPLE = ["渡来明日香", "山科京", "林田美咲", "玉泉日和子", "凤鸣", "香田亚衣", "羽田小鸠"]
# No full source keys, indexes of art assets, game data, file locations or media are read.
FIELDS = ("编号", "图号", "个人CG归属", "主因", "具体缺口或限制", "各件对应行与尺寸", "原画尺寸",
          "个人归属依据", "等比已准版可搜", "改画幅已准版可搜", "版本对照结论",
          "仅同工单或同号的可查线索", "浏览页查本卡", "各来源行号")
SOURCES = ("build.py", "page.html.in", "style.css", "lookup.js", "verify.mjs")


def require(ok, note):
    if not ok:
        raise ValueError(note)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def csp_hash(text):
    return base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()


def refs(value):
    items = [] if value == "无" else value.split("、")
    require(all(re.fullmatch(r"#[1-9]\d*", i) for i in items), "行号格式异常")
    return items


def get_data():
    manifest = (SOURCE/"manifest.json").read_bytes()
    require(sha(manifest) == MANIFEST_SHA, "查因表清单版本变化")
    raw = (SOURCE/TABLE).read_bytes()
    require(sha(raw) == json.loads(manifest)["outputs"][TABLE] == TABLE_SHA, "查因表数据版本变化")
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), delimiter="\t")
    header = next(reader)
    require(len(header) == len(set(header)), "列名重复")
    indices = [(name, header.index(name)) for name in FIELDS]
    cards = []
    seen, allowed = set(), set()
    for row in reader:
        require(len(row) == len(header), "表格行长度变化")
        x = {name:row[i] for name,i in indices}
        require(not any(re.search(r"(?i)(?:file:|https?:|data:|[\\/<>]|\.(?:bmp|jpe?g|png|webp|elg)\b)", value)
                        for value in x.values()), "输入包含媒体地址或标记")
        require(set(x["个人CG归属"].split("、")) <= set(PEOPLE), "人物归属异常")
        parts = re.split(r"、(?=#\d+ )", x["各件对应行与尺寸"])
        files = [part.split(" ", 1) for part in parts]
        require(all(len(f)==2 for f in files) and [f[0] for f in files] == refs(x["各来源行号"])
                and files[0][0] == x["浏览页查本卡"], "本卡行号核对失败")
        for ref, _ in files:
            require(ref not in seen, "本卡行号重复")
            seen.add(ref)
        normal, altered = refs(x["等比已准版可搜"]), refs(x["改画幅已准版可搜"])
        clues = refs(x["仅同工单或同号的可查线索"])
        v = VERSIONS.index(x["版本对照结论"])
        require(bool(normal) == (v == 0) and (v != 1 or altered) and (v < 2 or not altered)
                and (bool(clues) == (v in (2,3))), "对照类型与行号不一致")
        allowed.update(normal + altered + clues)
        cards.append({"i":x["编号"], "n":x["图号"], "p":x["个人CG归属"], "c":REASONS.index(x["主因"]),
                      "d":x["具体缺口或限制"], "b":x["个人归属依据"], "z":x["原画尺寸"],
                      "f":files, "a":normal, "x":altered, "l":clues, "v":v})
    counts = Counter(r["c"] for r in cards)
    require(len(seen) == 1404 and not seen & allowed, "未准卡与对照版行号混用")
    require(len(cards) == len({r["i"] for r in cards}) == 932, "未开放卡分母变化")
    require(counts == dict(enumerate([296,235,215,182,4])), "原因统计有误")
    require(Counter(r["v"] for r in cards) == dict(enumerate([124,34,110,3,661])), "版本统计有误")
    return {"cards":cards, "reasons":REASONS, "people":PEOPLE, "counts":[counts[i] for i in range(5)]}


def compile_page():
    pins = {s:sha((HERE/s).read_bytes()) for s in SOURCES}
    def read(name):
        return (HERE / name).read_text("utf-8").strip()
    payload = json.dumps(get_data(), ensure_ascii=False, separators=(",", ":"))
    code = read("lookup.js").replace("REPORT_DATA",payload)
    css = read("style.css")
    page = read("page.html.in").replace("STYLE_HASH",csp_hash(css)).replace("SCRIPT_HASH",csp_hash(code))
    page = page.replace("STYLE_HERE",css).replace("SCRIPT_HERE",code) + "\n"
    require(page.count("<script>")==page.count("</script>")==1, "脚本嵌入失败")
    require(not re.search(r"(?i)(?:<img|<svg|<iframe|<video|<audio|<object|<embed|<form|\bsrc=|"
                          r"file:|https?:|data:image|\.png\b|\.elg\b|fetch\(|XMLHttpRequest|url\()",page),
            "页面不应加载媒体或网络资源")
    require([*re.findall('href="([^"]*)"',page)] == ["../素材总览.html","../preview_report/"+TABLE],
            "链接范围不符")
    metadata = {"task":"WINGS-SPEECH-03/preview_lookup", "revision":"r01", "manifest_sha256":MANIFEST_SHA,
                "source":TABLE, "source_sha256":TABLE_SHA,"fields":FIELDS,"program":pins,
                "page":TITLE, "sha256":sha(page.encode()),"physical_bytes":len(page.encode()),"cards":932}
    return {TITLE:page.encode(),"freeze.json":(json.dumps(metadata, ensure_ascii=False, indent=2)+"\n").encode()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--freeze",action="store_true")
    mode.add_argument("--stage",metavar="NAME")
    args=p.parse_args()
    root=HERE
    if args.stage:
        require(re.fullmatch(r"r\d{2}",args.stage), "试验版本例如 r01")
        root=TEMP/args.stage
    output=compile_page()
    require(root.resolve()==root, "目录不可重定向")
    pending=[]
    for name,data in output.items():
        target=root/name
        require(target.resolve()==target and not target.is_symlink(), "目标不可重定向")
        if target.exists():
            require(target.read_bytes()==data, "已存在不同内容，不能覆盖")
        else:
            require(not args.check, "缺少冻结文件")
            pending.append((target,data))
    for target,data in pending:
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open("xb") as stream:
            stream.write(data)
        require(target.read_bytes()==data,"回读失败")
    print(json.dumps({"page":sha(output[TITLE]),"freeze":sha(output["freeze.json"]),
                      "written":len(pending),"bytes":len(output[TITLE])}))


if __name__ == "__main__":
    main()
