"""Static checks for the settings02 overlay. Does not run Godot or read a user profile."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

if not __debug__:
    raise SystemExit("Use Python without -O")
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
F = HERE.parent
ROOT = next(p for p in F.parents if (p / "Galgame.md").is_file())
WORK = ROOT / "临时/Wingless-FullMotion-20261219"
I = WORK / "formal"
TEMP = I / "options"
assert ROOT.drive.upper() == "X:" and TEMP.resolve() == TEMP
TEMP.mkdir(exist_ok=True)
for key in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "TMPDIR"):
    os.environ[key] = str(TEMP)
sys.path.insert(0, str(WORK / "gateway/parser"))
from gdtoolkit.parser import parser
from PIL import ImageFont

BASE = I / "base/project"
KEYS = {"motion_quality": "auto", "motion_title": "auto"}
DISPLAY = ["自动", "高质量", "低负载", "原画"]


def read(path):
    return path.read_text(encoding="utf-8")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def constant(source, name):
    at = re.search(r"(?m)^const " + name + r"\s*:?=\s*", source)
    assert at, name
    return json.JSONDecoder().raw_decode(source[at.end():])[0]


def methods(source):
    return {k: v.strip() for k, v in re.findall(
        r"(?ms)^func (\w+)(\(.*?)(?=^(?:func |const )|\Z)", source)}


def check_legacy(old, new):
    for name in ("TABS", "ORDER", "ICONS", "ENGLISH", "HINTS"):
        assert constant(new, name) == constant(old, name)
    left = constant(new, "DEFAULT_GROUPS")
    assert len(left) == 10 and {k: left[0].pop(k) for k in KEYS} == KEYS
    assert left == constant(old, "DEFAULT_GROUPS")
    before, after = (constant(src, "GROUPS") for src in (old, new))
    assert len(after) == 10 and before[1:] == after[1:] and before[0][0] == after[0][0]
    assert after[0][1][3:5] == [["动态效果", "motion_quality"], ["标题画面", "motion_title"]]
    assert after[0][1][5:] == before[0][1][3:]
    assert '"motion_quality":["auto","high","low","off"]' in new
    assert '"motion_quality":["自动","高质量","低负载","原画"]' in new
    assert "口型" in constant(new, "SEARCH_TERMS")["动态效果"]
    assert "主菜单" in constant(new, "SEARCH_TERMS")["标题画面"]
    base_funcs, funcs = methods(old), methods(new)
    changed = {k for k, v in base_funcs.items() if funcs.get(k) != v}
    assert changed == {"apply_settings", "_column", "_row_control", "_change"}, changed
    assert funcs["_change"].endswith(base_funcs["_change"].split("\n", 1)[1])
    assert funcs["apply_settings"].endswith(base_funcs["apply_settings"].split("if existing is bool", 1)[1])
    assert 'incoming is String and incoming in TitleEndings.IDS else "auto"' in funcs["apply_settings"]
    assert 'incoming is String and incoming in OPTIONS.motion_quality else "auto"' in funcs["apply_settings"]
    assert "hub.host._progress_modes.busy" in funcs["_motion_domain"]
    assert "not MotionBridge.title_ready(hub.host)" in funcs["_motion_domain"]
    assert "MotionBridge.title_choices(hub.host)" in funcs["_title_choices"]
    assert "choices.get(_values.motion_title,choices.auto)" in funcs["_title_control"]
    old = HERE / "history/r01/system/settings.gd"
    assert digest(old) == json.loads(read(HERE / "seals/r01.json"))["files"]["system/settings.gd"]["sha256"]
    old_funcs = methods(read(old))
    assert set(old_funcs) == set(funcs)
    assert {k for k in old_funcs if old_funcs[k] != funcs[k]} == {"_motion_domain", "_title_control"}
    row = funcs["_title_control"]
    assert "not hub.host.ready_to_play.is_connected(refresh)" in row
    assert "hub.host.ready_to_play.connect(refresh)" in row
    assert "hub.host.progress_mode_changed.connect(refresh.unbind(1))" in row
    assert "pick.disabled = _motion_domain().is_empty()" in row
    assert 'note.text = "正在读取进度……"' in row
    assert "grab_focus" not in row and "_build_page" not in row and "_change(" not in row
    assert "domain.is_empty()" in funcs["_title_menu"]
    assert "not _title_choices().has(value)" in funcs["_change"]
    assert "value not in OPTIONS.motion_quality" in funcs["_change"]
    assert "domain != _motion_domain()" in funcs["_select_title"]
    assert 'Callable(sheet,"dismiss").unbind(1)' in funcs["_title_menu"]
    assert "sheet.prior = pick" in funcs["_title_menu"] and "current.grab_focus()" in funcs["_title_menu"]
    for fn in set(funcs) - set(base_funcs):
        assert not any(word in funcs[fn] for word in
                       ("AudioServer", "ConfigFile", "FileAccess", "_profile", "get_tree()", "_set_story("))
    player = read(BASE / "formal/ui/player_ui.gd")
    hub = read(BASE / "system/hub.gd")
    assert "for key: String in _default_preferences:" in player
    assert "preferences.apply_settings(_default_preferences)\n\tpreferences.apply_settings(stored)" in player
    assert "if not busy and path != _loaded_settings_path:" in player
    assert 'write_settings({"formal_ui":{key:value}})' in hub
    return sorted(changed)


def check_geometry(new):
    # Coordinate bounds and font advances only. Rendering and input belong to the integrated run.
    fonts = {s: ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", s) for s in (15, 17, 18, 19, 22)}
    scale = lambda text, size: fonts[size].getlength(text)
    groups = constant(new, "GROUPS")
    pitch = (846 - 184 - 90) / (len(groups[0][1]) - 3)
    assert "Rect2(21,47,411,25)" in new and 47 + 25 < pitch
    assert "Rect2(142,6,290,40)" in new and 142 + 290 < 453
    assert "Rect2(left_pad,7,118,38)" in new
    start = 435 - sum(max(49, scale(text, 17) + 15) for text in DISPLAY)
    assert min(start, 142) > 21 + max(scale(n, 19) for n in ("动态效果", "标题画面"))
    notes = re.findall(r'(?:note.text =|return) "([^"]+[。…])"', new[new.index("func _quality_note"):new.index("func _title_menu")])
    assert len(notes) == 10 and max(scale(text.replace("%d", "15"), 15) for text in notes) <= 411
    endings = read(F / "endings/project/motion/endings.gd")
    original = read(BASE / "formal/ui/ending/library.gd")
    ids, scenes = constant(endings, "IDS"), constant(endings, "_NAMES")
    names, people = constant(original, "NAMES"), constant(original, "PEOPLE")
    assert len(ids) == len(set(ids)) == len(scenes) == 15 and "auto" not in ids
    titles = ["风中的阳伞", *[names[people[i // 2]] + " · " + scenes[i] for i in range(14)], scenes[-1]]
    assert len(set(titles)) == 16
    assert max(scale(t, 18) for t in titles) + 16 + 8 + 16 <= 290
    assert max(scale(t, 22) for t in titles) + 18 + 8 + 16 <= 310
    assert "224.0+56.0*rows" in new and "44+322*(i%2),112+56*floori(i/2.0)" in new
    assert "310 if choices.size()>1 else 632,46" in new
    assert "buttons[mini(i+2,buttons.size()-1)]" in new
    for count in range(1, 17):
        rows = (count + 1) // 2
        height = 224 + 56 * rows
        assert height <= 960
        edges = {i: set() for i in range(count)}
        for i in range(count):
            x, y = 44 + 322 * (i % 2), 112 + 56 * (i // 2)
            width = 310 if count > 1 else 632
            assert 40 <= x and x + width <= 680 and 95 < y and y + 46 < height - 96
            if i % 2:
                edges[i].add(i - 1)
                edges[i - 1].add(i)
            if i >= 2:
                edges[i].add(i - 2)
            if i // 2 < rows - 1:
                edges[i].add(min(i + 2, count - 1))
        for start_index in range(count):
            todo, visited = {start_index}, set()
            while todo:
                here = todo.pop()
                visited.add(here)
                todo.update(edges[here] - visited)
            assert visited == set(edges)
    return dict(heights=[280, 672], title_count=len(ids)+1, layouts=16, focus_starts=sum(range(1, 17)),
                row_pitch=round(pitch, 2), max_title_advance_px=round(max(scale(t, 22) for t in titles), 2))


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--linked", action="store_true", help="Also check the bridge script once supplied.")
    linked = args.parse_args().linked
    old, new = BASE / "system/settings.gd", HERE / "project/system/settings.gd"
    assert digest(old) == "b2e00c40f934086be895f8d9f3a2d179e55abe19aceb1821de7060d56823482d"
    assert (HERE / "production.txt").read_text("utf-8").splitlines() == ["system/settings.gd"]
    assert {p.relative_to(HERE / "project").as_posix() for p in (HERE / "project").rglob("*") if p.is_file()} == {"system/settings.gd"}
    for script in [old, new]:
        assert parser.parse(read(script)).data == "start"
    result = dict(static_only=True, source=digest(old), candidate=digest(new),
                  touched=check_legacy(read(old), read(new)), geometry=check_geometry(read(new)))
    if linked:
        bridge = F / "bridge/project/motion/bridge.gd"
        assert re.search(r"static func title_ready\([^)]*\)\s*->\s*bool", read(bridge))
        assert re.search(r"static func title_choices\([^)]*\)\s*->\s*Array\[Dictionary\]", read(bridge))
        assert "motion_title" in read(bridge) and "motion_quality" in read(bridge)
        result["bridge"] = digest(bridge)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
