"""Read the fixed original OT timeline batches through a single navigation contract."""

from __future__ import annotations

import argparse
from bisect import bisect_left
from decimal import Decimal, InvalidOperation
from hashlib import file_digest
from html import escape
from html.parser import HTMLParser
import json
from functools import lru_cache
from os.path import relpath
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote, unquote, urlsplit


HERE = Path(__file__).resolve().parent
ROOT = next(parent for parent in HERE.parents if (parent / "Galgame.md").is_file())
FIXED = (
    (HERE.parent / "连续原录对齐-r01/逐句原录时轴.json",
     "16ffaf9b7a13fcd109ff95101debb33a9aff48fd23e2cf539ffdd4184a844772"),
    (HERE.parent / "后续自然场原录对齐-r01/整批原录时轴.json",
     "cce61e4dbd36b17de3edcc0ecf164b1c9e8107bec0c3dc72e4987ac44893b8af"),
)
SINGLE = "ot-original-recording-caption-alignment/1"
MULTIPLE = "ot-original-recording-scenes-alignment/1"


class NavigationError(ValueError):
    """An input doesn't name a known, unique source or recording point."""


class PageAnchors(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = {}
        self.body_links = {}
        self.row = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        element_id = attrs.get("id")
        if element_id:
            self.ids.setdefault(element_id, []).append(tag)
        if tag == "tr":
            self.row = element_id
        if self.row and tag == "a" and "data-body-line" in attrs:
            self.body_links.setdefault(self.row, []).append(attrs.get("href"))

    def handle_endtag(self, tag):
        if tag == "tr":
            self.row = None


@lru_cache(maxsize=None)
def page_anchors(path):
    page = PageAnchors()
    page.feed(path.read_text(encoding="utf-8-sig"))
    page.close()
    return page


def file_sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def groups(artifact):
    if artifact.get("schema") == SINGLE:
        yield str(artifact["target_scene"]).removesuffix(".sob"), artifact["rows"]
    elif artifact.get("schema") == MULTIPLE:
        for scene, group in artifact["scenes"].items():
            yield scene, group["rows"]
    else:
        raise NavigationError(f"未知时轴结构 {artifact.get('schema')!r}")


def published_reader(row):
    original = row["original"]
    key = original["h462_pc"]
    expected = f"{original['source']}:{original['scene']}@{key}"
    if row["anchor"] != expected:
        raise NavigationError(f"根原位不一致 {row['anchor']}")
    director = (ROOT / row["reader"]["path"]).resolve()
    fragment = f"h462-{key}"
    if page_anchors(director).ids.get(fragment) != ["tr"]:
        raise NavigationError(f"导演稿缺失唯一正文行 {director}#{fragment}")
    return {**row["reader"], "fragment": fragment}


def load_artifacts(path=None):
    inputs = [(path.resolve(), None)] if path else FIXED
    prepared = []
    for source, expected in inputs:
        if expected and file_sha(source) != expected:
            raise NavigationError(f"固定机读稿指纹不符 {source}")
        artifact = json.loads(source.read_text(encoding="utf-8-sig"))
        for scene, rows in groups(artifact):
            for row in rows:
                if row["original"]["scene"] != f"{scene}.sob":
                    raise NavigationError(f"场与原位不一致 {row['anchor']}")
                row["reader"] = published_reader(row)
        prepared.append(artifact)
    return prepared


def catalog(artifacts):
    rows, recordings = {}, {}
    for artifact in artifacts:
        for clip in artifact["recordings"]:
            identity = recordings.setdefault(clip["id"], clip)
            if (clip["path"], clip["sha256"]) != (identity["path"], identity["sha256"]):
                raise NavigationError(f"录片名重复且身份不同 {clip['id']}")
        for _, scene_rows in groups(artifact):
            for row in scene_rows:
                key = row["anchor"]
                if key in rows:
                    raise NavigationError(f"时轴存在重复的根原位 {key}")
                rows[key] = row
    return rows, recordings


def find_anchor(rows, reference, scene=None):
    split = urlsplit(reference)
    if split.fragment.startswith("h462-"):
        if split.path:
            scene = Path(unquote(split.path)).stem
        anchor_key = split.fragment
    else:
        anchor_key = reference.removeprefix("#")
    hits = []
    for key, row in rows.items():
        original = row["original"]
        if scene and original["scene"] != scene.removesuffix(".sob") + ".sob":
            continue
        if anchor_key in (key, original.get("line"), row["reader"]["fragment"]):
            hits.append(row)
    if len(hits) != 1:
        found = "，".join(row["anchor"] for row in hits) or "无"
        raise NavigationError(f"锚 {reference!r} 对应 {len(hits)} 行。候选 {found}")
    return hits[0]


def measured_points(row):
    caption, voice = row["caption"], row["voice"]
    if caption:
        yield {"recording": caption["recording"], "t": caption["observed_caption_s"], "track": "caption"}
        for other in caption.get("overlap_alternates", []):
            yield {"recording": other["recording"], "t": other["best_s"], "track": "caption_overlap"}
    if voice.get("onset_s") is not None:
        yield {"recording": voice["recording"], "t": voice["onset_s"], "track": "voice"}


def director_uri(row):
    reader = row["reader"]
    return (ROOT / reader["path"]).as_uri() + "#" + reader["fragment"]


def replay_point(point, recordings):
    clip = recordings[point["recording"]]
    file = ROOT / clip["path"]
    if not file.is_file():
        raise NavigationError(f"找不到原录像 {file}")
    start = max(0, round(point["t"] - .45, 3))
    return {**point, "path": str(file), "sha256": clip["sha256"],
            "command": subprocess.list2cmdline(["ffplay", "-ss", str(start), "-autoexit", "-t", "4", str(file)])}


def seek(row, recordings, track="caption"):
    points = list(measured_points(row))
    point = next((p for p in points if p["track"] == track), None)
    if point is None and track == "caption":
        point = next((p for p in points if p["track"] == "voice"), None)
    if point is None:
        raise NavigationError(f"该原位缺少可定位的 {track} 时点 {row['anchor']}")
    return replay_point(point, recordings)


def decimal_time(value):
    try:
        seconds = Decimal(str(value))
    except InvalidOperation as error:
        raise NavigationError(f"非法片内时间 {value!r}") from error
    if not seconds.is_finite() or seconds < 0:
        raise NavigationError(f"非法片内时间 {value!r}")
    return seconds


def make_reverse(rows):
    by_recording = {}
    for row in rows.values():
        for point in measured_points(row):
            by_recording.setdefault(point["recording"], []).append({
                **point, "anchor": row["anchor"], "line": row["original"]["line"],
                "director": director_uri(row),
            })
    for marks in by_recording.values():
        marks.sort(key=lambda item: (decimal_time(item["t"]), item["anchor"], item["track"]))
    return by_recording


def locate(reverse, recordings, recording, seconds):
    t = decimal_time(seconds)
    if recording not in recordings:
        raise NavigationError(f"未知原录像编号 {recording!r}。现有 {', '.join(recordings)}")
    marks = reverse.get(recording, [])
    values = [decimal_time(p["t"]) for p in marks]
    i = bisect_left(values, t)
    exact = []
    for v, mark in zip(values[i:], marks[i:], strict=True):
        if v != t:
            break
        exact.append(mark)
    return {
        "recording": recording, "seconds": str(t),
        "exact": exact,
        "before": marks[i - 1] if i and not exact else None,
        "after": marks[i] if i < len(marks) and not exact else None,
    }


def row_fragment(row):
    return f"{row['original']['scene'].removesuffix('.sob')}-{row['reader']['fragment']}"


def local_href(path, directory):
    return quote(Path(relpath(path, directory)).as_posix(), safe="/")


def render(artifacts, rows, recordings, directory):
    video_names = {
        key: {"href": local_href(ROOT / value["path"], directory),
              "label": Path(value["path"]).name}
        for key, value in recordings.items()
    }
    by_frame = make_reverse(rows)
    for items in by_frame.values():
        for mark in items:
            row = rows[mark["anchor"]]
            mark["row"] = row_fragment(row)
            mark.pop("director")
            mark["replay"] = replay_point(mark, recordings)["command"]
    data = json.dumps({"marks": by_frame, "videos": video_names},
                      ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    sections = []
    links = []
    for artifact in artifacts:
        for scene, scene_rows in groups(artifact):
            links.append(f'<a href="#{scene}">{scene.upper()}</a>')
            counts = f"{len(scene_rows)} 个原位"
            sections.extend([f'<section aria-labelledby="{scene}">',
                             f'<h2 id="{scene}">{scene.upper()} <small>{counts}</small></h2>',
                             '<table><thead><tr><th scope="col">原位</th><th scope="col">字幕画面</th>'
                             '<th scope="col">原声起点</th></tr></thead><tbody>'])
            for row in scene_rows:
                cell = row_fragment(row)
                reader = row["reader"]
                href = local_href(ROOT / reader["path"], directory) + "#" + reader["fragment"]
                label = escape(row["original"]["line"] or reader["fragment"])
                pc = row["original"]["h462_pc"]
                marks = {mark["track"]: mark for mark in measured_points(row)}
                parts = []
                for name in ("caption", "voice"):
                    if mark := marks.get(name):
                        rec, t = mark["recording"], mark["t"]
                        parts.append(f'<button type="button" data-clip="{rec}" data-time="{t}" '
                                     f'data-track="{name}">{rec} {t}</button>')
                    else:
                        parts.append("原记录无语音" if name == "voice" and
                                     row["voice"]["status"] == "no_source_voice_token" else "待证")
                sections.append(f'<tr id="{cell}" data-anchor="{row["anchor"]}">'
                                f'<th scope="row"><a data-director href="{href}">{label} @{pc}</a></th>'
                                f'<td>{parts[0]}</td><td>{parts[1]}</td></tr>')
            sections.extend(["</tbody></table>", "</section>"])
    select = "".join(f'<option>{key}</option>' for key in recordings)
    template = (HERE / "入口模板.html").read_text(encoding="utf-8")
    return (template.replace("%%SCENE_LINKS%%", "\n".join(links))
            .replace("%%CLIPS%%", select)
            .replace("%%TIMELINES%%", "\n".join(sections))
            .replace("%%INDEX%%", data))


def validate(artifacts, rows, recordings):
    reverse = make_reverse(rows)
    direct = 0
    for row in rows.values():
        director, fragment = row["reader"]["path"], row["reader"]["fragment"]
        if find_anchor(rows, f"{director}#{fragment}")["anchor"] != row["anchor"]:
            raise NavigationError(f"导演稿反查不再对应 {row['anchor']}")
        page = page_anchors(ROOT / director)
        links, = [links for key, links in page.body_links.items() if key == fragment]
        inner, = links
        relative = urlsplit(inner)
        target = (ROOT / director).parent / unquote(relative.path)
        if len(page_anchors(target.resolve()).ids.get(relative.fragment, [])) != 1:
            raise NavigationError(f"导演稿的中文读本锚点无唯一目标 {inner}")
        for point in measured_points(row):
            response = locate(reverse, recordings, point["recording"], point["t"])
            if not any(item["anchor"] == row["anchor"] and item["track"] == point["track"]
                       for item in response["exact"]):
                raise NavigationError(f"回看时点反查不再对应 {row['anchor']}")
            direct += 1
    return {"source_rows": len(rows), "verified_mark_round_trips": direct,
            "director_pages": len({row["reader"]["path"] for row in rows.values()}),
            "input_schemas": [a["schema"] for a in artifacts]}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("read", "seek", "locate", "render", "verify"))
    p.add_argument("--artifact", type=Path, help="时轴文件，两种结构共用")
    p.add_argument("--anchor", help="完整原位、导演页 URL 或本场正文号")
    p.add_argument("--scene")
    p.add_argument("--track", default="caption", choices=("caption", "voice"))
    p.add_argument("--recording")
    p.add_argument("--time")
    p.add_argument("--output", type=Path, default=HERE / "原录时轴.html")
    args = p.parse_args()

    try:
        inputs = load_artifacts(args.artifact)
        rows, recordings = catalog(inputs)
        if args.mode == "render":
            args.output.write_text(render(inputs, rows, recordings, args.output.resolve().parent), encoding="utf-8")
            return
        if args.mode == "verify":
            value = validate(inputs, rows, recordings)
        elif args.mode == "locate":
            if args.recording is None or args.time is None:
                raise NavigationError("反查需要 --recording 和 --time")
            value = locate(make_reverse(rows), recordings, args.recording, args.time)
        elif args.mode == "seek":
            if not args.anchor:
                raise NavigationError("回看片需要 --anchor")
            print(seek(find_anchor(rows, args.anchor, args.scene), recordings, args.track)["command"])
            return
        elif args.anchor:
            value = find_anchor(rows, args.anchor, args.scene)
        else:
            value = inputs[0] if args.artifact else {"batches": inputs}
    except (NavigationError, OSError, json.JSONDecodeError) as error:
        p.exit(2, f"{error}\n")
    print(json.dumps(value, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
