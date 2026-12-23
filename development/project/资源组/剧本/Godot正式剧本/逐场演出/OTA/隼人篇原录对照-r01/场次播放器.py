from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk


HERE = Path(__file__).resolve().parent
INDEX = HERE / "原片跳点-r01.jsonl"
FFPLAY = shutil.which("ffplay")


def load_index():
    clips = {}
    scenes = []
    branch_points = []
    for line_no, line in enumerate(INDEX.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"跳点索引第 {line_no} 行无法解析：{exc}") from exc
        if row.get("record_type") == "clip":
            clips[row["clip_id"]] = row
        elif row.get("record_type") == "scene":
            scenes.append(row)
        elif row.get("record_type") == "branch_visual_evidence":
            branch_points.append(row)

    by_scene = {scene["scene"]: scene for scene in scenes}
    for point in branch_points:
        scene = by_scene.get(point.get("scene"))
        if scene is None:
            continue
        scene.setdefault("anchors", []).append({
            "clip_id": point["clip_id"],
            "video_time_s": point["video_time_s"],
            "kind": point["record_type"],
            "row": point.get("row"),
            "text_ja": point.get("text_ja"),
            "target_scene": point.get("target_scene"),
            "status": point.get("status", ""),
            "reader_tob_file": point.get("reader_tob_file"),
        })
    return clips, scenes


def media_for(anchor, clips):
    clip = clips[anchor["clip_id"]]
    path = Path(clip["capture_root"]) / Path(clip["clip_path"])
    return clip, path


def seek_text(seconds):
    return str(seconds)


def make_argv(scene, anchor, clips):
    clip, path = media_for(anchor, clips)
    time_arg = seek_text(anchor["video_time_s"])
    title = f"OTA 隼人篇 · {scene['title_zh']} · {time_arg}s"
    # 与路线与读本 r09 的 media_argument 相同：-ss、媒体秒、固定原片路径。
    return [
        FFPLAY or "ffplay",
        "-hide_banner",
        "-autoexit",
        "-window_title",
        title,
        "-ss",
        time_arg,
        str(path),
    ]


def validate_anchor(scene, anchor, clips):
    clip, path = media_for(anchor, clips)
    seconds = anchor.get("video_time_s")
    if not isinstance(seconds, (int, float)) or not math.isfinite(seconds):
        raise ValueError(f"{scene['scene']} 有非有限的媒体时间")
    if seconds < 0 or seconds >= clip["duration_s"]:
        raise ValueError(f"{scene['scene']} 的 {seconds}s 超出 {clip['clip_id']} 媒体范围")
    if not path.is_file():
        raise FileNotFoundError(f"找不到原片：{path}")
    if path.stat().st_size != clip["media_bytes"]:
        raise ValueError(f"原片字节数与封片索引不符：{path}")
    argv = make_argv(scene, anchor, clips)
    if argv[-2] != seek_text(seconds) or argv[-1] != str(path):
        raise ValueError(f"{scene['scene']} 的 ffplay 跳转参数不匹配")
    return path, argv


def dry_run(clips, scenes):
    if not FFPLAY:
        raise FileNotFoundError("PATH 中没有 ffplay.exe")
    checked = 0
    for scene in scenes:
        anchors = scene.get("anchors", [])
        if not anchors:
            print(json.dumps({
                "scene": scene["scene"],
                "title_zh": scene["title_zh"],
                "status": "未定位，播放器将禁用",
            }, ensure_ascii=False))
            continue
        default_argv = None
        for anchor in anchors:
            _, argv = validate_anchor(scene, anchor, clips)
            checked += 1
            if default_argv is None:
                default_argv = argv
        print(json.dumps({
            "scene": scene["scene"],
            "title_zh": scene["title_zh"],
            "anchors_checked": len(anchors),
            "default_argv": default_argv,
            "status": "路径、封片字节数、媒体秒数均匹配；未启动播放器",
        }, ensure_ascii=False))
    print(f"检查完成：{len(scenes)} 场，{checked} 个可跳锚点；dry-run 未启动任何窗口。")


def format_time(seconds):
    total_ms = int(round(float(seconds) * 1000))
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def clip_name(anchor):
    return "休日补片" if anchor["clip_id"] == "weekend-side" else "主卷"


def anchor_description(anchor):
    time = format_time(anchor["video_time_s"])
    kind = anchor.get("kind", "")
    if kind == "voice_match":
        name = anchor.get("voice", "").replace("VOICE/", "")
        use = anchor.get("use_id")
        tob = anchor.get("tob_file")
        detail = name
        if use is not None:
            detail += f" · UseID {use}"
        if tob is not None:
            detail += f" · TOB {tob}"
    elif kind == "visual_match":
        detail = f"画面锚 · {anchor.get('asset', '')}"
    elif kind == "visual_text_match":
        detail = f"画面/原文锚 · byte {anchor.get('original_text_byte', '—')}"
    elif kind == "visual_sample":
        detail = anchor.get("status", "画面采样")
    elif kind == "bgm_match":
        detail = f"{anchor.get('asset', 'BGM')} · UseID {anchor.get('use_id', '—')}"
        if anchor.get("phase_s") is not None:
            detail += f" · 曲相位 {anchor['phase_s']}s"
    elif kind == "branch_visual_evidence":
        row = anchor.get("row")
        detail = f"选单第 {int(row) + 1} 行可见状态"
        if anchor.get("target_scene"):
            detail += f" · 后继 {anchor['target_scene']}"
    else:
        detail = kind or "原片锚"
    status = anchor.get("status", "")
    if "weak" in status:
        detail += " · 弱证"
    elif "parent-reported" in status:
        detail += " · 回执锚"
    return f"{clip_name(anchor)} · {time} · {detail}"


def launch_gui(clips, scenes):
    root = tk.Tk()
    root.title("OTA 隼人篇原片跳转")
    root.geometry("980x650")
    root.minsize(780, 480)

    wrap = ttk.Frame(root, padding=12)
    wrap.pack(fill="both", expand=True)
    wrap.columnconfigure(0, weight=2)
    wrap.columnconfigure(1, weight=3)
    wrap.rowconfigure(1, weight=1)

    ttk.Label(
        wrap,
        text="选择左侧中文场名，再选一个已定位锚点播放原片。每条锚点标明主卷或休日补片。",
        wraplength=900,
    ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

    scene_box = ttk.LabelFrame(wrap, text="原作场次", padding=8)
    scene_box.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
    scene_box.rowconfigure(0, weight=1)
    scene_box.columnconfigure(0, weight=1)
    scene_list = tk.Listbox(scene_box, exportselection=False, activestyle="dotbox")
    scene_scroll = ttk.Scrollbar(scene_box, orient="vertical", command=scene_list.yview)
    scene_list.configure(yscrollcommand=scene_scroll.set)
    scene_list.grid(row=0, column=0, sticky="nsew")
    scene_scroll.grid(row=0, column=1, sticky="ns")

    detail_box = ttk.LabelFrame(wrap, text="跳片锚点", padding=8)
    detail_box.grid(row=1, column=1, sticky="nsew")
    detail_box.rowconfigure(1, weight=1)
    detail_box.columnconfigure(0, weight=1)
    scene_note = ttk.Label(detail_box, text="先选一个场次。", wraplength=550, justify="left")
    scene_note.grid(row=0, column=0, sticky="ew", pady=(0, 8))
    anchor_list = tk.Listbox(detail_box, exportselection=False, activestyle="dotbox")
    anchor_scroll = ttk.Scrollbar(detail_box, orient="vertical", command=anchor_list.yview)
    anchor_list.configure(yscrollcommand=anchor_scroll.set)
    anchor_list.grid(row=1, column=0, sticky="nsew")
    anchor_scroll.grid(row=1, column=1, sticky="ns")

    status = ttk.Label(wrap, text="", wraplength=850)
    status.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(10, 0))
    play_button = ttk.Button(wrap, text="播放所选原片锚点")
    play_button.grid(row=3, column=1, sticky="e", pady=(8, 0))

    selected_anchors = []
    selected_scene = None

    for scene in scenes:
        anchors = scene.get("anchors", [])
        suffix = f"（{len(anchors)} 个锚点）" if anchors else "（未定位）"
        scene_list.insert("end", f"{scene['scene']}　{scene['title_zh']} {suffix}")
        if not anchors:
            scene_list.itemconfigure("end", foreground="#888888")

    def choose_scene(_event=None):
        nonlocal selected_anchors, selected_scene
        selection = scene_list.curselection()
        anchor_list.delete(0, "end")
        selected_anchors = []
        selected_scene = None
        if not selection:
            scene_note.configure(text="先选一个场次。")
            play_button.configure(state="disabled")
            return
        selected_scene = scenes[selection[0]]
        selected_anchors = selected_scene.get("anchors", [])
        note = selected_scene.get("content_note", "")
        scene_note.configure(text=f"{selected_scene['scene']}　{selected_scene['title_zh']}\n{note}")
        if not selected_anchors:
            scene_note.configure(text=f"{selected_scene['title_zh']}\n本场暂无实证跳点，保留为未定位。")
            status.configure(text="该场没有可核媒体秒数，播放已禁用。")
            play_button.configure(state="disabled")
            return
        for anchor in selected_anchors:
            anchor_list.insert("end", anchor_description(anchor))
        anchor_list.selection_set(0)
        anchor_list.activate(0)
        play_button.configure(state="normal" if FFPLAY else "disabled")
        if FFPLAY:
            status.configure(text="媒体文件路径与封片字节数会在启动播放前核对。")
        else:
            status.configure(text="找不到 ffplay.exe；请确认项目已有 FFmpeg 工具已加入 PATH。")

    def play_selected():
        if selected_scene is None or not selected_anchors:
            return
        selection = anchor_list.curselection()
        index = selection[0] if selection else 0
        anchor = selected_anchors[index]
        try:
            path, argv = validate_anchor(selected_scene, anchor, clips)
            subprocess.Popen(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, ValueError, FileNotFoundError) as exc:
            messagebox.showerror("无法播放原片", str(exc), parent=root)
            return
        status.configure(text=f"已从 {clip_name(anchor)} {format_time(anchor['video_time_s'])} 播放：{path}")

    scene_list.bind("<<ListboxSelect>>", choose_scene)
    anchor_list.bind("<Double-Button-1>", lambda _event: play_selected())
    play_button.configure(command=play_selected, state="disabled")
    if scenes:
        scene_list.selection_set(0)
        scene_list.activate(0)
        choose_scene()
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description="OTA 隼人篇按中文场名跳转原片。")
    parser.add_argument("--dry-run", action="store_true", help="无窗验证每条锚点对应的 ffplay 参数，不启动播放器。")
    args = parser.parse_args()
    try:
        clips, scenes = load_index()
        if args.dry_run:
            dry_run(clips, scenes)
        else:
            launch_gui(clips, scenes)
    except Exception as exc:
        if args.dry_run:
            print(f"失败：{exc}", file=sys.stderr)
            return 1
        try:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("OTA 隼人篇原片跳转", str(exc), parent=root)
            root.destroy()
        except Exception:
            print(f"失败：{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
