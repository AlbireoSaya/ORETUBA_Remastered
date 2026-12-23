"""Open the established chapter player with the matched lines for each recording."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "隼人篇原录对照-r01/场次播放器.py"


def main():
    parser = argparse.ArgumentParser(description="从隼人篇的一句配音跳回原录")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--use", type=int, help="列出这个原素材用点在两卷的录像位置")
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("hayato_player", PREVIOUS)
    player = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(player)
    clips, original_scenes = player.load_index()
    titles = {s["scene"]: s["title_zh"] for s in original_scenes}
    data = json.loads((HERE / "两卷逐句原声.json").read_text(encoding="utf8"))
    views = []
    found = False
    for clip, reel in data["recordings"].items():
        by_scene = {}
        label = "学校主卷" if clip == "main-school" else "休日补卷"
        for call in reel["calls"]:
            scene = call["scene"]
            if scene not in by_scene:
                by_scene[scene] = {"scene": scene, "title_zh": f"{label} · {titles[scene]}",
                                   "content_note": "时间指原配音文件的起点。字幕可随后出现。",
                                   "anchors": []}
            hit = call["match"]
            if args.use == call["use_id"]:
                found = True
                print(clip, scene, call["pc"], hit["recording_s"] if hit else "未定位")
            if hit:
                caption = call["next_literal"] or {}
                text = caption.get("text_cn") or call["voice"]
                by_scene[scene]["anchors"].append({"clip_id": clip, "video_time_s": hit["recording_s"],
                    "kind": f"{text} · {call['voice']} · 原位 {call['pc']}"})
        views.extend(by_scene.values())
    if args.check:
        player.dry_run(clips, views)
    elif args.use is None:
        player.launch_gui(clips, views)
    return int(args.use is not None and not found)


if __name__ == "__main__":
    sys.exit(main())
