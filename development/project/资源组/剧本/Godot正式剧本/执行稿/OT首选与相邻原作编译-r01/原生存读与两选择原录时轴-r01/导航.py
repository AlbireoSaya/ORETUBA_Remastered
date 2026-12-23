"""Unify the fixed dialogue indexes and distinguish original visits in the new recording."""
from __future__ import annotations

import argparse
from html import escape
import json
from pathlib import Path
import runpy
import sys
from urllib.parse import unquote, urlsplit

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "原录时轴入口-r02"
FROZEN = HERE / "原生分支原录时轴.json"
LABELS = {
    "prior": "前两批",
    "natural": "首次上项进路",
    "load_c": "读回 C 后走下项",
    "load_e": "读回 E 后走下项",
    "load_03a": "读回浴室",
}


def open_batches():
    nav = runpy.run_path(str(PRIOR / "导航.py"))
    historical = nav["load_artifacts"]()
    _, recordings = nav["catalog"](historical)
    source = json.loads(FROZEN.read_text(encoding="utf-8-sig"))
    groups = {}
    for data in historical:
        for scene, rows in nav["groups"](data):
            groups[("prior", scene)] = rows
    for label, visit in source["visits"].items():
        for clip in visit["recordings"]:
            old = recordings.setdefault(clip["id"], clip)
            if (old["path"], old["sha256"]) != (clip["path"], clip["sha256"]):
                raise ValueError(f"同名原片的身份冲突 {clip['id']}")
        for scene, data in visit["scenes"].items():
            groups[(label, scene)] = data["visible_occurrences"]
    return nav, recordings, groups


def html_id(nav, visit, row):
    prior = nav["row_fragment"](row)
    return prior if visit == "prior" else f"{visit}-{prior}"


def identity(point):
    return (point["anchor"], point["recording"], point["t"], point["track"])


def index_points(nav, groups):
    by_clip, chosen, repeated = {}, {}, []
    rows_by_id = {}
    for (visit, _), rows in groups.items():
        for row in rows:
            current = html_id(nav, visit, row)
            assert current not in rows_by_id
            rows_by_id[current] = row
            for measured in nav["measured_points"](row):
                point = {**measured, "anchor": row["anchor"], "visit": visit,
                         "line": row["original"]["line"], "row": current,
                         "director": nav["director_uri"](row)}
                key = identity(point)
                if key in chosen:
                    repeated.append(point)
                    continue
                chosen[key] = point
                by_clip.setdefault(point["recording"], []).append(point)
    for points in by_clip.values():
        points.sort(key=lambda x: (nav["decimal_time"](x["t"]), x["anchor"], x["track"]))
    return by_clip, repeated, rows_by_id


def find(nav, groups, hint, requested_visit):
    url = urlsplit(hint)
    scene = Path(unquote(url.path)).stem if url.fragment.startswith("h462-") and url.path else None
    wanted = url.fragment if url.fragment.startswith("h462-") else hint.removeprefix("#")
    found = []
    for (visit, owner), rows in groups.items():
        if requested_visit and visit != requested_visit or scene and owner != scene:
            continue
        for row in rows:
            if wanted in (row["anchor"], row["original"]["line"], row["reader"]["fragment"]):
                found.append((visit, row))
    if len(found) != 1:
        matches = "，".join(f"{visit}/{row['anchor']}" for visit, row in found) or "无"
        raise nav["NavigationError"](f"原位 {hint} 对应 {len(found)} 次访问。候选 {matches}")
    return found[0]


def button(point):
    r, t, kind = point["recording"], point["t"], point["track"]
    return f'<button type="button" data-clip="{r}" data-time="{t}" data-track="{kind}">{r} {t}</button>'


def render(nav, recordings, groups, by_clip, directory):
    facet = []
    sections = []
    live_marks = {}
    by_row = {}
    for clip, marks in by_clip.items():
        live_marks[clip] = [{k: v for k, v in p.items() if k != "director"} |
                            {"replay": nav["replay_point"](p, recordings)["command"]} for p in marks]
        for point in marks:
            by_row.setdefault(point["row"], {})[point["track"]] = point
    for (visit, scene), items in groups.items():
        section = f"{visit}-{scene}"
        facet.append(f'<a href="#{section}">{LABELS[visit]} · {scene.upper()}</a>')
        sections.extend([
            f'<section aria-labelledby="{section}"><h2 id="{section}">{LABELS[visit]} · {scene.upper()} '
            f'<small>{len(items)} 个实见原位</small></h2>',
            '<table><thead><tr><th>原位</th><th>字幕画面</th><th>原声起点</th></tr></thead><tbody>',
        ])
        for row in items:
            current = html_id(nav, visit, row)
            link = nav["local_href"](nav["ROOT"] / row["reader"]["path"], directory) + "#" + row["reader"]["fragment"]
            label = escape(row["original"]["line"])
            k = row["original"]["h462_pc"]
            points = by_row[current]
            caption = button(points["caption"]) if "caption" in points else "待证"
            voice = button(points["voice"]) if "voice" in points else "原记录无语音"
            sections.append(f'<tr id="{current}" data-anchor="{row["anchor"]}">'
                            f'<th scope="row"><a data-director href="{link}">{label} @{k}</a></th>'
                            f'<td>{caption}</td><td>{voice}</td></tr>')
        sections.append("</tbody></table></section>")
    videos = {key: {"href": nav["local_href"](nav["ROOT"] / clip["path"], directory),
                    "label": Path(clip["path"]).name} for key, clip in recordings.items()}
    serialized = json.dumps({"marks": live_marks, "videos": videos}, ensure_ascii=False,
                            separators=(",", ":")).replace("<", "\\u003c")
    template = (PRIOR / "入口模板.html").read_text(encoding="utf-8")
    return (
        template.replace("%%SCENE_LINKS%%", "\n".join(facet))
        .replace("%%CLIPS%%", "".join(f'<option>{key}</option>' for key in recordings))
        .replace("%%TIMELINES%%", "\n".join(sections))
        .replace("%%INDEX%%", serialized)
    )


def verify(nav, recordings, groups, index, repeats):
    old = [point for points in index.values() for point in points if point["visit"] == "prior"]
    old_repeats = [point for point in repeats if point["visit"] == "prior"]
    assert len(old) == 927
    assert {identity(p) for p in old_repeats} == {
        ("OT:s01_02a.sob@3580", "r04", 888.2, "caption_overlap"),
        ("OT:s01_02b.sob@3008", "r06", 3.4, "caption_overlap"),
        ("OT:s01_02b.sob@3764", "r05", 1252.6, "caption_overlap"),
    }
    for points in index.values():
        for point in points:
            result = nav["locate"](index, recordings, point["recording"], point["t"])
            assert sum(identity(other) == identity(point) for other in result["exact"]) == 1
    both = [p for p in index["r07"] if p["anchor"] == "OT:s01_02e.sob@20832" and p["track"] == "voice"]
    assert [p["t"] for p in both] == [686.30375, 1297.884125]
    assert [p["visit"] for p in both] == ["natural", "load_e"]
    return {
        "historical_rows": sum(len(rs) for (visit, _), rs in groups.items() if visit == "prior"),
        "new_visit_rows": sum(len(rs) for (visit, _), rs in groups.items() if visit != "prior"),
        "declared_historical_markers": len(old) + len(old_repeats),
        "effective_historical_markers": len(old),
        "removed_duplicate_mark_descriptors": repeats,
        "all_unique_markers": sum(map(len, index.values())),
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("render", "seek", "locate", "verify"))
    ap.add_argument("--visit", choices=LABELS)
    ap.add_argument("--anchor")
    ap.add_argument("--recording")
    ap.add_argument("--time")
    ap.add_argument("--track", choices=("caption", "voice"), default="caption")
    ap.add_argument("--output", type=Path, default=HERE / "原录时轴.html")
    args = ap.parse_args()
    nav, recordings, groups = open_batches()
    by_clip, repeated, _ = index_points(nav, groups)
    try:
        if args.mode == "render":
            args.output.write_text(render(nav, recordings, groups, by_clip, args.output.resolve().parent),
                                   encoding="utf-8")
            return
        if args.mode == "seek":
            if args.anchor is None:
                raise nav["NavigationError"]("回看需要 --anchor，可用 --visit 区别多次访问")
            _, row = find(nav, groups, args.anchor, args.visit)
            print(nav["seek"](row, recordings, args.track)["command"])
            return
        if args.mode == "locate":
            if args.recording is None or args.time is None:
                raise nav["NavigationError"]("反查需要 --recording 与 --time")
            value = nav["locate"](by_clip, recordings, args.recording, args.time)
        else:
            value = verify(nav, recordings, groups, by_clip, repeated)
    except (ValueError, OSError) as error:
        ap.exit(2, str(error) + "\n")
    print(json.dumps(value, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
