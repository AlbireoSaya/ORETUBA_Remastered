from collections import Counter
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
source = HERE / "两卷逐句原声.json"
data = json.loads(source.read_text(encoding="utf8"))
edges = {}
scene_counts = {}
matched_use_ids = set()
all_use_ids = set()
anchors = []
rows = []
for clip, reel in data["recordings"].items():
    for c in reel["calls"]:
        scene = c["scene"]
        label = (clip,scene)
        if label not in scene_counts:
            scene_counts[label] = [0,0,0]
            edges[label] = []
        hit = c["match"]
        scene_counts[label][0] += 1
        all_use_ids.add(c["use_id"])
        edges[label].append(hit is not None)
        if hit:
            w1,w2 = hit["windows"]
            assert w2["source_offset_samples"] >= w1["source_offset_samples"]+w1["sample_count"]
            assert abs(w1["zero_sample"]-w2["zero_sample"])<=16
            scene_counts[label][1] += 1
            if c["next_literal"] and c["next_literal"].get("text_cn"):
                scene_counts[label][2] += 1
            matched_use_ids.add(c["use_id"])
            anchors.append((label,hit["recording_s"]))
    print(clip, reel["confirmed"],len(reel["calls"]))
for (clip,scene),(total,matched,text) in scene_counts.items():
    seq = [t for group,t in anchors if group==(clip,scene)]
    interval = f"{min(seq):.1f}–{max(seq):.1f}" if seq else "—"
    rows.append(f"| {'学校主卷' if clip=='main-school' else '休日补卷'} | {scene} | {matched}/{total} | {text} | {interval} |")
summary = (f"按两个录像分别查找，共有 {sum(x[0] for x in scene_counts.values())} 次逐场查询，其中 {len(anchors)} 处取得两段互不重叠的声音匹配。"
           f"两卷合并去重后，19 场共有 {len(all_use_ids)} 个不同的原语音用点，已在至少一卷取得匹配的有 {len(matched_use_ids)} 个。")
body = """# OTA 隼人篇逐句回看原版

双击[打开逐句回看](<打开逐句回看.vbs>)，选学校主卷或休日补卷下的场名，再选一句台词即可从原配音起点播放。列表有中文时，显示该配音指令紧接的原文记录在中文读本里的对应句。其他位置显示原语音名，用点与原地址可回查。[原有场景、选项及背景跳点](<../隼人篇原录对照-r01/导演稿-r01.md>)

""" + summary + """

| 录像 | 原场 | 取得时间／本场原语音请求 | 其中可直接显示中文 | 最早至最晚的匹配点（录像秒） |
|---|---|---:|---:|---:|
""" + "\n".join(rows) + """

主卷经过学校选项并走到普通标题。休日补卷从另一个选项出发，回到共通的 13_3d 后提前封片，所以这场在两卷分别列出，补卷的分母仍含全场原请求。隐藏结尾 53_1 另有入口依据，尚待原录。原脚本的未定位请求也完整保留，单靠本表无法判定它被跳过、未发声、被玩家打断或只是没有达到匹配门槛。

时间以各自录像为准。程序按用点从 r09 单库读出原语音并复核文件 SHA。以原场、原地址和已有可靠语音位置限定搜索范围，再用同一原文件开头三秒内两个互不重叠的响亮片段回找，两次回推的起点相差最多 2 毫秒，相关系数均至少 0.78，其中一处至少 0.86。两窗同位和先后顺序支持声音定位。字幕出现、画面首帧、未配音旁白和玩家等待须用各自的证据。原录使用同一现成文件，未切片或复制影音。

[逐用点、原文件指纹和匹配窗](<两卷逐句原声.json>) · [原声复算](<对齐两卷原声.py>) · [目录复算](<生成回看目录.py>)
"""
if __name__ == "__main__":
    import sys
    doc = HERE/"导演稿.md"
    if "--write" in sys.argv:
        with doc.open("x",encoding="utf8") as f:
            f.write(body)
    else:
        assert doc.read_text(encoding="utf8") == body
    print(summary)
    print(hashlib.sha256(source.read_bytes()).hexdigest())
