"""Read only. Summarize the original experiments, never follow junctions."""
import os, stat, collections
from b2_build import OUTPUT,save

def scan(origin):
    for entry in os.scandir(origin):
        s=entry.stat(follow_symlinks=False)
        if s.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            yield (entry.path,None)
        elif entry.is_dir(follow_symlinks=False):
            yield from scan(entry.path)
        else:
            yield (entry.path,os.lstat(entry.path))

def main():
    trials=[OUTPUT/f"pre{i:02d}" for i in range(1,7)] + [OUTPUT/"seed-host"]
    files=collections.Counter()
    paths={}
    for folder in trials:
        entries=list(scan(folder))
        paths[str(folder)]=entries
        files.update((s.st_dev,s.st_ino) for p,s in entries if s)
    summarized={}
    seen=set()
    for folder,entries in paths.items():
        counted=sum(s.st_size for _,s in entries if s)
        unique=0
        for _,s in entries:
            if not s:
                continue
            key=(s.st_dev,s.st_ino)
            if files[key]==s.st_nlink and key not in seen:
                seen.add(key)
                unique+=s.st_size
        summarized[folder]={"logical_bytes":counted,"exclusive_payload":unique,"files":sum(bool(s) for _,s in entries),
                            "junctions":[p for p,s in entries if not s]}
    size=sum(i["logical_bytes"] for i in summarized.values())
    payload=sum(i["exclusive_payload"] for i in summarized.values())
    save(OUTPUT/"intermediate-footprint.json",{"roots":summarized,"logical":size,"exclusive":payload})
    lines=["# B2 发行中间目录占用清单","","以下临时素材与编译目录保留原状。平台自动审核拒绝清理 pre01 至 pre05 的中间文件，未进行删除，实际回收 0 字节。pre06 及隔离的 RC01 宿主另列，供后续统一安排。正式候选、源码、实窗取证和用户进度均不在此清单中。","","| 目录 | 文件 | 联接点 | 文件长度合计（字节） | 整组独占数据（字节） |","| --- | ---: | ---: | ---: | ---: |"]
    for folder,item in summarized.items():
        lines.append(f'| `{folder}\\` | {item["files"]} | {len(item["junctions"])} | {item["logical_bytes"]:,} | {item["exclusive_payload"]:,} |')
    lines.extend(["",f"共计 {size:,} 字节，整组独占文件内容 {payload:,} 字节。同一 NTFS 文件只在首次出现的目录计入独占列，有组外硬链接的文件不计入独占。按文件长度计算，不含簇填充、目录或文件系统元数据。","","联接点只统计数量，未遍历目标目录。保留其中的清单和证据便于复核。任何后续整理都应保留联接目标中的原始素材。完整路径见同级 intermediate-footprint.json。"])
    with (OUTPUT/"临时目录占用.md").open("x",encoding="utf-8",newline="\n") as f:
        f.write("\n".join(lines)+"\n")
    print("Logical bytes",size,"exclusive bytes",payload)
if __name__=="__main__":
    main()
