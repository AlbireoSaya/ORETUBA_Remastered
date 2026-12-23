"""Create a portable source archive. Uses only the Python standard library."""
import argparse, hashlib, json, os, stat, zipfile
from pathlib import Path
from restore_source import DATA, need, digest_file, safe, load_index, check_archive

HERE=Path(__file__).resolve().parent

def inventory(root, exclude_cache=False):
    need(root.is_dir(),f"缺少目录 {root}")
    files={}
    for folder,dirs,leaves in os.walk(root, onerror=lambda err: (_ for _ in ()).throw(err)):
        base=Path(folder)
        if exclude_cache and base==root and ".godot" in dirs:
            dirs.remove(".godot")
        for n in dirs+leaves:
            p=base/n
            st=p.lstat()
            need(not p.is_symlink() and not getattr(st,"st_file_attributes",0)&stat.FILE_ATTRIBUTE_REPARSE_POINT,
                 f"不接受重解析点 {p}")
        for n in leaves:
            p=base/n
            name=safe(p.relative_to(root).as_posix())
            need(p.is_file() and ".godot" not in name.split("/"), f"非源码项 {name}")
            files[name]=digest_file(p)
    return files

def compact(package, args):
    def put(name, content):
        entry=zipfile.ZipInfo(safe(name),(2026,12,12,0,0,0))
        entry.compress_type=zipfile.ZIP_DEFLATED
        entry.external_attr=0o100644<<16
        package.writestr(entry,content,compresslevel=6)
    project=args.project.resolve()
    source=inventory(project,True)
    for name in ("project.godot","export_presets.cfg","formal/player.gd","formal/title_startup.tscn",
                 "addons/ffmpeg/ffmpeg.gdextension","addons/ffmpeg/win64/libgdffmpeg.windows.template_debug.x86_64.dll",
                 "addons/ffmpeg/win64/libgdffmpeg.windows.template_release.x86_64.dll"):
        need(name in source,f"缺少 Windows 工程文件 {name}")
    for name in source:
        if name.endswith((".import",".uid")):
            need(name.rsplit(".",1)[0] in source, f"孤立的元数据 {name}")
    if args.frozen_sources:
        expected=json.loads(args.frozen_sources.read_bytes())
        need(source==expected,"实际源码与冻结清单不同")
    if args.game:
        game=args.game.resolve()
        need(game.is_dir() and game!=project, "发行目录无效")
        side={root+"/"+n:h for root in DATA for n,h in inventory(game/root).items()}
        pck=digest_file(game/"Wingless.pck")
    else:
        # A rehearsal can reuse the hash table of a verified test host.
        table=json.loads(args.test_index.read_bytes())
        side=table["sidecars"]
        pck=table["pck"]
    need(all(any(n.startswith(root+"/") for n in side) for root in DATA),"旁置目录不完整")
    table={"schema":"wingless-godot-source/1","editor":digest_file(args.godot),"pck":pck,
           "scope":"release" if args.game else "rehearsal","sidecars":side,"files":{}}
    fixed={"__main__.py": HERE/"restore_source.py","说明.md":HERE/"源码留存.md",
           "tools/source_pack.py":HERE/"source_pack.py","tools/restore_source.py":HERE/"restore_source.py",
           "tools/源码留存.md":HERE/"源码留存.md"}
    for file in args.extra_tool:
        key="tools/"+file.name
        need(key not in fixed and file.suffix in (".py",".gd",".md",".json"), f"辅助文件名冲突 {file}")
        fixed[key]=file
    for n,path in sorted(fixed.items()):
        raw=path.read_bytes()
        table["files"][n]=hashlib.sha256(raw).hexdigest()
        put(n,raw)
    for name,h in sorted(source.items()):
        data=(project/name).read_bytes()
        need(hashlib.sha256(data).hexdigest()==h, f"打包时源文件变化 {name}")
        table["files"]["project/"+name]=h
        put("project/"+name,data)
    put("index.json",json.dumps(table,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8"))
    print("工程文件",len(source),"只读旁置",len(side),"工程散列",hashlib.sha256(json.dumps(source,sort_keys=True).encode()).hexdigest())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project",type=Path,required=True)
    p.add_argument("--godot",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--frozen-sources",type=Path)
    p.add_argument("--extra-tool",type=Path,action="append",default=[])
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--game",type=Path)
    mode.add_argument("--test-index",type=Path)
    args=p.parse_args()
    target=args.output.resolve()
    checksum=target.with_suffix(".pyz.sha256")
    need(target.suffix==".pyz" and not target.is_relative_to(args.project.resolve()) and not checksum.exists(),
         "输出必须是源目录以外的新 .pyz 文件")
    need(args.game is None or not target.is_relative_to(args.game.resolve()),"不要将源码放入发行目录")
    target.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(target,"x") as package:
        compact(package,args)
    with zipfile.ZipFile(target) as package:
        check_archive(package,load_index(package))
    sha=digest_file(target)
    with checksum.open("x",encoding="utf-8",newline="\n") as f:
        f.write(sha+"  "+target.name+"\n")
    print("已创建",target, target.stat().st_size,sha)

if __name__=="__main__":
    main()
