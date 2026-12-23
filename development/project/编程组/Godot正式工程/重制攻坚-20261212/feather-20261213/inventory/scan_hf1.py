"""只读核查指定 HF1 源码和标记，离线运行，证据写入全新或完全相同的目标文件。"""
from pathlib import Path
import argparse, csv, io, json, hashlib, posixpath, re
from collections import deque, Counter

arg = argparse.ArgumentParser()
arg.add_argument("root", type=Path, nargs="?", default=Path.cwd())
args = arg.parse_args()
root = args.root.resolve()
work = root / "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/Godot正式工程/重制攻坚-20261212"
temp = root / "临时/翼重制攻坚-20261212"
base = temp / "B2/release/rc02b/project"
fix = work / "opening-fix-20261213/project"
dest = temp / "D4/inventory"
dest.mkdir(exist_ok=True, parents=True)

def write(name, data):
    blob = data.encode("utf-8")
    file = dest / name
    if file.exists():
        if file.read_bytes() != blob:
            raise RuntimeError(f"{file} 已有不同内容，拒绝覆盖")
    else:
        with file.open("xb") as out:
            out.write(blob)

def tab(name, headings, rows):
    f = io.StringIO()
    writer = csv.writer(f, delimiter="\t", lineterminator="\n")
    writer.writerow(headings)
    writer.writerows(rows)
    write(name, f.getvalue())

source = {}
for directory in (base,fix):
    for f in directory.rglob("*"):
        rel = f.relative_to(directory)
        if ".godot" in rel.parts or not (f.suffix in (".gd",".tscn",".tres") or rel.as_posix()=="project.godot"):
            continue
        source[rel.as_posix()] = f
files = {key: value.read_bytes() for key, value in sorted(source.items())}
texts = {key: data.decode("utf-8-sig") for key,data in files.items()}
# Literal resource edges (including constants resolved by load later). Expand the
# explicit Prelude adapter pattern. This is an overapproximation, not execution.
parents = {"project.godot": ("",0)}
queue = deque(parents)
patterns = re.compile(r"""["']\*?((?:res://)?[\w./%\-]+\.(?:gd|tres|tscn))["']""")
while queue:
    key = queue.popleft()
    for no, line in enumerate(texts[key].splitlines(),1):
        if line.lstrip().startswith(("#",";")):
            continue
        for literal in patterns.findall(line):
            path = (literal[6:] if literal.startswith("res://") else posixpath.normpath(posixpath.join(posixpath.dirname(key),literal)))
            if path=="formal/smoke_driver.gd":
                continue
            candidates = [path] if "%s" not in path else [f for f in files if re.fullmatch(re.escape(path).replace("%s",r"[^/]+"),f)]
            for item in candidates:
                if item not in files or item in parents:
                    continue
                parents[item] = (key,no)
                queue.append(item)

def hits(rx):
    matcher = re.compile(rx)
    return [(key,n) for key in sorted(parents) for n,line in enumerate(texts[key].splitlines(),1)
        if not line.lstrip().startswith(("#",";")) and matcher.search(line)]
flags = {
    "悬停提示赋值或自定义查询":r"\btooltip_text\s*=|func _get_tooltip\(",
    "悬停自定义主题或控件":r"TooltipPanel|TooltipLabel|func _make_custom_tooltip\(",
    "快捷或下拉菜单候选":r"(LineEdit|OptionButton|MenuButton|PopupMenu)\.new\(|type=\"(?:LineEdit|OptionButton|MenuButton|PopupMenu)\"",
    "选单禁用点":r"context_menu_enabled\s*=\s*false",
    "原生对话框候选":r"OS\.alert\(|DisplayServer\.dialog_|(?:AcceptDialog|ConfirmationDialog|FileDialog)\.new\(",
    "旧卡片引用":r"overlay_card\.tres",
}
tally = {name:hits(rx) for name,rx in flags.items()}
tab("代码索引.tsv",["相对路径","来源","资源图中","首次指向","行","sha256"],
    ((key, "HF1" if source[key].is_relative_to(fix) else "RC02b",int(key in parents),*parents.get(key,("",0)),hashlib.sha256(data).hexdigest()) for key,data in files.items()))
tab("组件线索.tsv",["线索","相对路径","行"],((kind,key,n) for kind,groups in tally.items() for key,n in groups))
notice = texts["formal/ota_notice_data.gd"]
gate = re.findall(r'(?m)^\s*"([0-9][a-z0-9_]+)": \{\s*"site": (\d+),',notice)
assert len(gate)==notice.count('"family": "解锁提示"')==17
tab("附加篇解锁.tsv",["场景","源偏移","静态触发标识"],((name,offset,f"ota:{name}:{offset}") for name,offset in gate))
replay = json.loads(texts["formal/ot_gallery_replay_table.gd"].split("const TABLE :=",1)[1].strip())
assert len(replay)==14
assert all(f in parents for f in ["formal/player.tscn","formal/player.gd","formal/ota_notice_view.gd","formal/ui/title_menu.gd","formal/navigation.gd","formal/ui/game_theme.tres","formal/ot_opening_movie.gd","formal/personal_progress_import.gd","flowchart/flow_sheets.gd"])
assert all(f not in parents for f in ["main.tscn","dialogue_log.tscn","route_map.tscn","formal/navigation_graph.gd","formal/np_reader_layout.gd","flowchart/flow_choice_popup.gd"])
summary = {"scope":"RC02b + opening-fix-20261213 (HF1) / 静态资源图，非实测",
           "overlay":[f for f in files if source[f].is_relative_to(fix)],
           "total":dict(Counter(Path(key).suffix for key in files)),
           "graph":dict(Counter(Path(key).suffix for key in sorted(parents))),
           "scenes":[f for f in sorted(parents) if f.endswith(".tscn")],
           "out_of_graph_ui":[f for f in files if f not in parents and f.startswith(("formal/ui/","gallery/","flowchart/","dialogue/","system/"))],
           "hits":{key:{"lines":len(rows),"files":len(set(f for f,_ in rows))} for key, rows in tally.items()},
           "ota_notice_sites":len(gate),
           "replay_rows_per_page":dict(Counter(item["page"] for item in replay)),
           "replay_entry_modes":dict(Counter(item["entry"]["mode"] for item in replay))}
msg=json.dumps(summary,ensure_ascii=False,indent=2)
write("基线核验.json", msg+"\n")
print(msg)
