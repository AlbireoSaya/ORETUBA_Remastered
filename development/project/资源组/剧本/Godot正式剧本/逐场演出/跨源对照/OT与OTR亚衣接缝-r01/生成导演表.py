import json
from pathlib import Path
import os

HERE = Path(__file__).resolve().parent
PROJECT = Path(__file__).resolve().parents[6]
DATA = HERE / "接缝记录.jsonl"
README = HERE / "README.md"

def cell(value):
    return str(value).replace("|", r"\|").replace("\r\n", "<br>").replace("\n", "<br>")

def source_links(paths):
    result = []
    for item in paths:
        target = PROJECT / item["path"]
        rel = Path(os.path.relpath(target, HERE)).as_posix()
        result.append(f'[{item["label"]}]({rel})')
    return " · ".join(result)

rows = [json.loads(line) for line in DATA.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
lines = [
    "# OT 共通与 OTR 香田亚衣接缝 r01",
    "",
    "本表由同目录 接缝记录.jsonl 生成；每行保留可机器读取的接缝类别、原位边、状态映射、画音/原点、输入恢复、证据边界与来源。这里记录的是原动作与重制接线事实，不代表整条路线已运行通过。",
    "",
    "## 范围与判读",
    "",
    "- OTR 以收录范围的场景与用点清单为准：01D、D1/D2、04B1/04C、06A、19A、20A、23A/24及06J1等只按各自 site_only、scene_uses 或候选用点收录。09A2是候选前史，不因被本表引用而扩大准入。",
    "- source_case 是原作记录支持的源内控制边；source_candidate 仍须原运行确定分支；splice_candidate 是重制新增跨源边且仍受列出的运行条件约束。",
    "- OT 的 G801/G795/G796 与 OTR 的 G763/G757/G758/G766 属不同源状态域。只按已记载的同源 owner 与结果槽传递，不以变量同名或数值相等推定映射。",
    "- 逐位机器稿、原路计划、受控回执、窗口样本与自然整段实播各有证据边界。本文未重跑游戏、未构建引擎、未改存档。",
    "",
    "## 导演接缝表",
    "",
    "| 记录 | 原版边与重制边 | 旗与状态传递 | 背景、音乐、音效、立绘与原点 | 输入与存读恢复 | 证据结论 |",
    "| --- | --- | --- | --- | --- | --- |",
]
for row in rows:
    lines.append("| " + " | ".join([
        cell(row["label"]),
        cell(row["original_edges"] + "<br><br>重制： " + row["product_edge"]),
        cell(row["state_flags"]),
        cell(row["audiovisual"]),
        cell(row["input_save"]),
        cell(row["proof_status"]) + "<br><br>来源：" + source_links(row.get("sources", [])),
    ]) + " |")
asset_rows = []
for row in rows:
    for asset in row.get("assets", []):
        uses = asset.get("use_ids", [asset.get("use_id")])
        use_text = "、".join(str(x) for x in uses if x is not None)
        ids = asset.get("canonical_ids", [asset.get("canonical_id")])
        id_text = "、".join(str(x) for x in ids if x)
        asset_rows.append((row["id"], asset["site"], asset["alias"], use_text, id_text,
                           asset.get("selection_status", ""), asset.get("origin", "")))
lines += [
    "",
    "## 机器记录中的定稿素材用点",
    "",
    "下表直接展开同一 接缝记录.jsonl 的 assets 数组；它区分原别名、原用点、定稿规范ID与原点，不以文件存在代替实际画音运行。",
    "",
    "| 接缝 | 原用点 | 原别名 | use_id | 定稿规范ID | 定稿选择 | 原点/备注 |",
    "| --- | --- | --- | --- | --- | --- | --- |",
]
for values in asset_rows:
    lines.append("| " + " | ".join(cell(v) for v in values) + " |")
lines += ["", "## 外部窗口/受控材料", ""]
external = []
for row in rows:
    external.extend(row.get("external_evidence", []))
for item in dict.fromkeys(external):
    lines.append(f"- {item}")
lines += [
    "",
    "上述外部样本仅按已有回执引用。本表不把私有 Esc 取消续接、合成媒体回执或局部等待样本解释成原版自然片尾、完整路线或真实原生输出通过。",
    "",
]
README.write_text("\n".join(lines), encoding="utf-8")
print(README)


