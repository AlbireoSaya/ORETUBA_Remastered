"""Offline checks against the pinned GDScript subset. Run from the project root.
This verifies the selected pure function bodies and constants without running Godot.
It does not check engine parsing, loading, the actual storage or host lifecycle.
"""
import ast
import copy
import hashlib
import json
import re
from pathlib import Path
from types import SimpleNamespace

if not __debug__:
    raise SystemExit("Run without -O")
ROOT = Path.cwd()
S = ROOT / "工程/我们没有翅膀——格雷塔迦露德与柳木原/UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01"
B = ROOT / "临时/Wingless-FullMotion-20261219/formal/base"
E = ROOT / "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/Godot正式工程/重制攻坚-20261212/motion-20261220/endings"
RULES = E / "project/motion/endings.gd"
PCK_SHA = "ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0"
PROOF = "flow_good_end_returns_v1"
BRANCH = "h12_confirmed_endings"
PAIRS = {
    "asuka": ("asu21", "asu20"), "kyo": ("miy01", "miy05"),
    "hiyoko": ("hiy10a", "hiy09"), "naru": ("nar25", "nar13"),
    "ai": ("ai_36a", "ai_38"), "kobato": ("kob28a", "kob27"),
    "misaki": ("mis76", "mis74a"),
}
PERSONAL = "personal"
CLEARED = "cleared"
ALL = [item for pair in PAIRS.values() for item in pair] + ["tl2_bg1"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return path.read_text(encoding="utf-8-sig")


def constant(source, name):
    lines = source.splitlines()
    for index, item in enumerate(lines):
        match = re.fullmatch(r"const " + re.escape(name) + r"\s*:?=\s*(.+)", item)
        if match:
            value = match[1]
            if value.startswith(("[", "{")):
                end = "]" if value.startswith("[") else "}"
                while not value.rstrip().endswith(end):
                    index += 1
                    value += "\n" + lines[index]
            return ast.literal_eval(value)
    raise AssertionError(name)


def pinned_inputs():
    pins = {
        B / "members.jsonl": "df03e26d59cf074dad75436dd569a9199f0316dee65276d16c8ee92b04a50627",
        RULES: "bcea26db469f8be39089967f7de5a6854572407c639c45f22d6e9d2d1962a27b",
        S / "project/main.gd": "c72ccda0365dca087c73aa2156e181c1f04620d4eb1fc9e8d2fdeacfd8230003",
        S / "project/overlay.gd": "d6027799ae532bfc54ffdeb247c20e10bf22d7ab5a028bb69523fae2d1d3b28c",
        S / "全量制作/project/motion/gateway/title_unlock.gd": "d92cee2c689171ac6c23e03a2b5d545f4b60d1b47318afa7ad87cc3919143d52",
    }
    assert json.loads((B / "root.json").read_bytes())["Wingless.pck"]["sha256"] == PCK_SHA
    assert sha(B / "members.jsonl") == pins[B / "members.jsonl"]
    members = {row["path"]: row for row in map(json.loads, read(B / "members.jsonl").splitlines())}
    for item in ("ui/ending/library", "flow_product_progress", "ui/story_completion", "session",
                 "player", "player_progress_mode", "progress_domain", "slot_progress",
                 "title_startup_preparation", "cleared_progress", "personal_progress_import"):
        path = "formal/" + item + ".gd"
        pins[B / "project" / path] = members[path]["sha256"]
    assert "motion/endings.gd" not in members
    assert read(E / "production.txt").splitlines() == ["motion/endings.gd"]
    for path, pin in pins.items():
        assert sha(path) == pin, path
    return {str(path.relative_to(ROOT).as_posix()): pin for path, pin in pins.items()}


def lower(source, names, constants, **dependencies):
    # Translate only the pinned, non-I/O expression subset under test. No project
    # imports, member accesses, callbacks or dynamic targets other than these.
    scope = {"__builtins__": {}, "range": range, "len": len, "type": type,
             "Dictionary": dict, "String": str, "bool": bool, "false": False, "true": True,
             "lookup": lambda keys, key: keys.index(key) if key in keys else -1, **dependencies}
    for key in constants:
        scope[key] = constant(source, key)
    definitions = []
    for name in names:
        match = re.search(r"^static func " + name + r"\(([^)]*)\) -> [^:\n]+:\n((?:\t[^\n]*\n)+)", source + "\n", re.M)
        assert match, name
        args = [s.split(":", 1)[0].strip() for s in match[1].split(",")]
        body = re.sub(r"\bvar (\w+): [^=\n]+ = ", r"\1 = ", match[2])
        body = re.sub(r"(\w+(?:\.get\(\w+\))?) is (Dictionary|String|bool)\b", r"type(\1) is \2", body)
        body = body.replace("for index in IDS.size():", "for index in range(len(IDS)):")
        body = body.replace("IDS.size()", "len(IDS)").replace("IDS.find(requested)", "lookup(IDS,requested)")
        definitions.append("def " + name + "(" + ", ".join(args) + "):\n" + body)
    tree = ast.parse("\n".join(definitions))
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            assert node.attr in {"get", "append", "NAMES", "PEOPLE", "cleared", "has_return"}
        if isinstance(node, ast.Name):
            assert "__" not in node.id
        assert not isinstance(node, (ast.Import, ast.ImportFrom, ast.Global, ast.Nonlocal))
    exec(compile(tree, "<pinned scalar rules>", "exec"), scope)
    return SimpleNamespace(**{k: scope[k] for k in names + constants})


def fixture(mask):
    progress = {PROOF: {}, BRANCH: {}}
    for i, name in enumerate(PAIRS):
        if mask & (1 << i):
            progress[BRANCH if name == "ai" else PROOF][name] = True
    return progress


def expected(mask):
    return [s for i, pair in enumerate(PAIRS.values()) if mask & (1 << i) for s in pair] + (
        ["tl2_bg1"] if mask & 32 else [])


def check():
    pins = pinned_inputs()
    formal = B / "project/formal"
    progress = lower(read(formal / "flow_product_progress.gd"), ["has_return"], ["BANK", "ROUTES"])
    library = lower(read(formal / "ui/ending/library.gd"), ["marked", "cleared"],
                    ["BRANCH", "PEOPLE", "NAMES"], Progress=progress)
    api = lower(read(RULES), ["_owner", "_allowed", "unlocked", "choices", "resolve"], ["IDS", "_NAMES"], Ending=library)
    trial = read(S / "全量制作/project/motion/gateway/title_unlock.gd")
    menu = read(S / "project/overlay.gd")
    assert library.BRANCH == BRANCH and progress.BANK == PROOF and "ai" not in progress.ROUTES
    assert library.PEOPLE == list(PAIRS) == constant(trial, "HEROES")
    assert api.IDS == ALL == constant(trial, "SCENES") == constant(read(S / "project/main.gd"), "SCENE_IDS")
    assert len(set(ALL)) == 15
    assert api._NAMES == constant(menu, "SCENES")
    original_names = constant(menu, "PEOPLE")
    assert [library.NAMES[k] for k in PAIRS] == original_names[:7]
    labels = {key: original_names[n // 2] + " · " + api._NAMES[n] for n,key in enumerate(ALL[:-1])}
    labels["tl2_bg1"] = "初晴 · 四人"
    positives = [fixture(mask) for mask in range(128)]
    for mask, p in enumerate(positives):
        untouched = copy.deepcopy(p)
        want = expected(mask)
        have = api.unlocked(p, PERSONAL)
        choices = api.choices(p, PERSONAL)
        assert have == want
        assert choices == [{"id": key, "label": labels[key]} for key in want]
        assert api.unlocked(p, CLEARED) == ALL and api.unlocked({}, CLEARED) == ALL
        for selected in ALL:
            answer = selected if selected in want else ""
            assert api.resolve(selected, p, PERSONAL) == answer
            assert api.resolve(selected, {}, CLEARED) == selected
            assert api.resolve(selected, p, "") == ""
            assert api.resolve(selected, p, PERSONAL) == answer
        have.clear()
        if choices:
            choices[0]["label"] = "edited"
        assert api.unlocked(p, PERSONAL) == want and api.choices(p, PERSONAL) == [{"id": key, "label": labels[key]} for key in want]
        assert untouched == p
    # Reuse a selected scene while replacing the domain's profile. Every ordered
    # pair is checked, including revocation from a previously qualified profile.
    transitions = 0
    for old, previous in enumerate(positives):
        for new, current in enumerate(positives):
            allowed = set(expected(new))
            for selected in expected(old):
                assert api.resolve(selected, previous, PERSONAL) == selected
                assert api.resolve(selected, current, PERSONAL) == (selected if selected in allowed else "")
                transitions += 1
    bait = {PROOF: {"ai": True, "miy": True, "all": True}, BRANCH: {"all": True, **{k: True for k in PAIRS if k != "ai"}},
            "ot_flags": {str(i): 1 for i in range(893)}, "otr_flags": {str(i): 1 for i in range(900)},
            "side_ota": {"0": 1, "1": 1, "2": 1, "3": 2, "movie_v25": 1},
            "np_asuka_clear": True, "np_asuka_flag1921": 1, "prelude_source": {"1": 1},
            "otv_read_bank": {str(i): 1 for i in range(418,445)}, "otv_misaki_clear": True,
            "otv_misaki_movie_viewed": True, "otv_cg_flags": {"39": 1},
            "h12_seen_films": dict.fromkeys(PAIRS, True), "h12_heard_music": dict.fromkeys(PAIRS, True),
            "motion_title": "tl2_bg1", "mode": CLEARED, "profile": fixture(127), "progress": fixture(127)}
    traps = [{}, bait] + [{k: v} for k, v in bait.items()]
    for value in (False, None, 1, 0, -1, 1.0, "true", "1", {}, [], [True]):
        traps.append({PROOF: dict.fromkeys(PAIRS,value), BRANCH: {"ai": value}})
        traps.append({PROOF: value, BRANCH: value})
    for p in traps:
        assert api.unlocked(p, PERSONAL) == [] and api.choices(p, PERSONAL) == []
        assert all(api.resolve(key, p, PERSONAL) == "" for key in ALL)
    malformed = ["", "auto", "Auto", "asu21 ", "ASU21", "miy", "kobato", "tl2_bg", "res://art/routes/asu21.png",
                 None, 0, True, ["asu21"], {"id": "asu21"}]
    for bad in malformed:
        assert not api.resolve(bad, {}, CLEARED)
        if type(bad) is not dict:
            assert not api.unlocked(bad, CLEARED) and not api.choices(bad, CLEARED)
        assert not api.unlocked(positives[-1], bad)
    for invalid_mode in ("Cleared", "personal ", "switching", "loading", "none"):
        assert not api.choices(positives[-1], invalid_mode)
        assert not api.resolve("tl2_bg1", positives[-1], invalid_mode)
    dynamic = fixture(0)
    dynamic[BRANCH]["ai"] = True
    assert api.resolve("ai_36a", dynamic, PERSONAL) == "ai_36a"
    dynamic[BRANCH].clear()
    assert not api.resolve("ai_36a", dynamic, PERSONAL)
    return {"scope": "offline scalar subset only", "pck": PCK_SHA, "combinations": len(positives),
            "ordered_profile_pairs": len(positives)**2, "selected_scene_transitions": transitions,
            "unqualified_profiles": len(traps), "malformed_values": len(malformed), "inputs": pins}


if __name__ == "__main__":
    print(json.dumps(check(), ensure_ascii=False, indent=2))
