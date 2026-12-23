"""Self-contained Wingless source archive entry point. Python 3.10+, standard library."""
from __future__ import annotations
import argparse, hashlib, json, os, re, stat, subprocess, sys, tempfile, zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath

ARCHIVE = Path(sys.argv[0]).resolve()
DATA = ("formal_data", "np-media", "prelude-source", "licenses")

def need(condition, why):
    if not condition:
        raise RuntimeError(why)

def digest_file(path):
    with path.open("rb") as stream:
        return digest_stream(stream)

def digest_stream(stream, out=None):
    h = hashlib.sha256()
    while chunk := stream.read(1024 * 1024):
        h.update(chunk)
        if out is not None:
            out.write(chunk)
    return h.hexdigest()

def safe(name):
    path = PurePosixPath(name)
    need(name and path.as_posix() == name and not path.is_absolute() and
         all(s not in ("", ".", "..") and not s.endswith((" ", ".")) for s in path.parts)
         and not PureWindowsPath(name).anchor and not any(c in name for c in ("\\", ":", "\x00")),
         f"不安全的文件名 {name!r}")
    return name

def load_index(z):
    info = json.loads(z.read("index.json"))
    need(info["schema"] == "wingless-godot-source/1", "档案版本不兼容")
    names = [safe(n) for n in z.namelist()]
    need(len(names) == len(set(n.casefold() for n in names)), "归档中存在重名文件")
    need(set(names) == set(info["files"]) | {"index.json"}, "归档目录不符")
    for n in names:
        need(n in ("__main__.py", "index.json", "说明.md") or n.startswith(("project/", "tools/")), n)
        need(".godot" not in PurePosixPath(n).parts, "归档包含编辑器缓存")
    for n in info["sidecars"]:
        need(safe(n).split("/")[0] in DATA, f"旁置目录不符 {n}")
    return info

def check_archive(z, info):
    for name, h in info["files"].items():
        with z.open(name) as f:
            need(digest_stream(f) == h, f"档案损坏 {name}")
    print("已核对归档内容", len(info["files"]), "项，关联发行 PCK", info["pck"])

def restore(z, info, root):
    need(not os.path.lexists(root), f"请使用未占用的新目录 {root}")
    root.mkdir(parents=True)
    for name, h in info["files"].items():
        if name == "__main__.py":
            continue
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with z.open(name) as src, dest.open("xb") as out:
            need(digest_stream(src, out) == h, f"解包损坏 {name}")
        need(digest_file(dest) == h, f"落盘内容不符 {name}")
    with (root / "index.json").open("xb") as f:
        f.write(z.read("index.json"))
    print("已还原", root / "project" / "project.godot")

def verify_tree(root, info):
    for n,h in info["files"].items():
        if n != "__main__.py":
            f = root / n
            need(f.is_file() and digest_file(f) == h, f"文件已变化或缺失 {f}")
    print("已核对还原目录中的原始文件")

def verify_data(game, info):
    for n, h in info["sidecars"].items():
        f = game / n
        need(f.is_file() and digest_file(f) == h, f"发行资源不匹配 {n}")
    print("已核对发行旁置",len(info["sidecars"]), "件")

def find_editor(arg):
    if arg:
        return arg.resolve()
    for p in ARCHIVE.parents:
        editor = p / "六源统合/Godot/Godot_v4.7.2-stable_win64.exe"
        if editor.is_file():
            return editor
    raise RuntimeError("请用 --godot 指定 Godot 4.7.2 编辑器 EXE 的完整路径")

def invoke(args, root, project, action, info):
    editor = find_editor(args.godot)
    need(editor.is_file(), f"没有找到编辑器 {editor}")
    if digest_file(editor) != info["editor"]:
        print("提示：指定编辑器与制作时的 Godot 4.7.2 不同。")
    work = root / ".development"
    env = os.environ.copy()
    for key, name in {"APPDATA":"roaming", "USERPROFILE":"home", "LOCALAPPDATA":"local", "TEMP":"temp", "TMP":"temp"}.items():
        path=work/name
        path.mkdir(parents=True,exist_ok=True)
        env[key]=str(path)
    env["WINGLESS_FORMAL_TEST_PROFILE"] = env["APPDATA"]
    def run(label, flags, user=(), visible=False):
        job = Path(tempfile.mkdtemp(prefix=label+"-",dir=work))
        log = job / "engine.log"
        exe = [str(editor), "--path", str(project), "--log-file", str(log)]
        if not visible:
            exe += ["--headless", "--audio-driver", "Dummy"]
        exe += flags
        if user:
            exe += ["--", *user]
        with (job / "console.log").open("xb") as out:
            res = subprocess.run(exe, cwd=project, env=env, stdout=out, stderr=subprocess.STDOUT,
                                 timeout=None if visible else 900, creationflags=0 if visible else getattr(subprocess,"CREATE_NO_WINDOW",0))
        text = (job/"console.log").read_text("utf-8",errors="replace")
        if log.is_file():
            text += log.read_text("utf-8",errors="replace")
        need(res.returncode == 0 and log.is_file() and not re.search(r"(^|\n)\s*(?:SCRIPT )?ERROR:",text),
             f"{label} 失败，日志见 {job}")
        print(label, "已完成，日志见", job)
    run("import", ["--editor", "--import"])
    run("check", ["--check-only", "--script", "res://formal/player.gd"])
    if action == "export":
        path = args.output.absolute()
        need(path.suffix.lower() == ".pck" and not path.exists() and not path.resolve().is_relative_to(project),
             "请指定工程目录以外尚不存在的 .pck 文件")
        path.parent.mkdir(parents=True,exist_ok=True)
        run("export", ["--export-pack", "Windows Desktop", str(path)])
        need(path.is_file() and path.stat().st_size > 0, "导出结果为空")
        print("PCK",path,digest_file(path))
    if action in ("play","smoke"):
        game = args.game.resolve()
        for key in DATA:
            need((game / key).is_dir(), f"缺少发行旁置 {key}")
        flags = [] if action == "play" else ["--quit-after","180"]
        run(action, flags, ["--formal-data-root="+str(game/"formal_data"),"--np-r10-media-root="+str(game/"np-media")],action=="play")

def main():
    p = argparse.ArgumentParser(description="校验、还原和运行《我们没有翅膀》可编辑 Godot 工程")
    p.add_argument("action",choices=["restore","verify","check","export","play","smoke"])
    p.add_argument("workspace",type=Path,nargs="?",help="工程工作目录，内含 project 子目录")
    p.add_argument("--game",type=Path,help="完整发行目录，只读。verify 会核验全部旁置")
    p.add_argument("--godot",type=Path,help="Godot 4.7.2 Windows x64 编辑器")
    p.add_argument("--output",type=Path,help="导出到新的 .pck 路径")
    args=p.parse_args()
    root = args.workspace.absolute() if args.workspace else None
    if args.action!="verify":
        need(root is not None, "请指定还原工作目录")
    if args.action in ("play","smoke"):
        need(args.game is not None, "请指定 --game 发行目录")
    if args.action=="export":
        need(args.output is not None,"请指定 --output 文件")
    if args.game and root:
        need(not root.resolve().is_relative_to(args.game.resolve()) and not args.game.resolve().is_relative_to(root.resolve()),
             "请分开存放工程和发行目录")
    with zipfile.ZipFile(ARCHIVE) as z:
        info=load_index(z)
        if args.action in ("verify","restore"):
            check_archive(z,info)
        if args.action=="restore":
            restore(z,info,root)
        elif args.action=="verify":
            if root:
                verify_tree(root,info)
            if args.game:
                verify_data(args.game.resolve(),info)
        else:
            project=(root/"project").resolve()
            need((project/"project.godot").is_file() and project.is_relative_to(root.resolve()),"指定目录未还原有效工程")
            invoke(args,root,project,args.action,info)

if __name__=="__main__":
    main()
