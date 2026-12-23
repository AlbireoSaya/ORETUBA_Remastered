"""Pinned source equivalence checks for the load_latest candidate. Purely offline."""
from collections import Counter
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace

from diagnose import B, CANDIDATE, HERE, HUB, I, INDEX, PIN, overlay, sha


def pinned():
    data = INDEX.read_bytes()
    assert sha(data) == PIN
    members = {it['path']:it for it in map(json.loads, data.splitlines())}
    def read(key):
        raw = (B / key).read_bytes()
        assert sha(raw) == members[key]['sha256']
        return raw.decode()
    patched = (HERE / "project" / HUB).read_bytes()
    assert sha(patched) == CANDIDATE
    tracked = {HUB}
    extra = "formal/main_opening_preparation.gd"
    if (HERE / "project" / extra).exists():
        assert sha((HERE / "project" / extra).read_bytes()) == "4907b899c644ddc32b75155f560d30f99c882cc9eb7acf420f84634502952575"
        tracked.add(extra)
    assert {p.relative_to(HERE / "project").as_posix() for p in (HERE / "project").rglob("*") if p.is_file()} == tracked
    versions = [read(HUB), patched.decode()]
    def remainder(v):
        return v[:v.index('func load_latest()')] + v[v.index('func _load_quick_key('):]
    assert remainder(versions[0]) == remainder(versions[1])
    hashes = {}
    for key in (HUB, "system/storage.gd", "formal/ui/storage.gd", "formal/ui/player_ui.gd",
                "formal/player_storage.gd", "formal/player.gd", "formal/title_startup.gd",
                "formal/main_opening_preparation.gd", "formal/ui/title_menu.gd"):
        read(key)
        hashes[key] = members[key]["sha256"]
    # Windows raw-script identity checks only. This does not certify runtime data admission.
    closures = {}
    traces = [overlay(v) for v in (False, True)]
    assert traces[0].keys() == traces[1].keys()
    assert [key for key in traces[0] if traces[0][key] != traces[1][key]] == [HUB]
    for name, arrays, expected in (
        ("main_opening_stage_witness.gd", ["VALIDATORS", "VALIDATOR_RESOURCES"], "SOURCE_VALIDATORS_SHA256"),
        ("presentation_optional_inputs.gd", ["CODE_SCRIPTS", "CODE_RESOURCES"], "SOURCE_CODE_SHA256"),
        ("ot_approx_scene_catalog.gd", ["VALIDATORS", "A1_EXTRA"], "A1_RAW_SHA256")
    ):
        gd = read("formal/" + name)
        names = [p for arr in arrays for p in re.findall('"([^"]+)"',
                 re.search(r"const " + arr + r" := \[(.*?)\]", gd, re.S)[1])]
        keys = [k[6:] if k.startswith("res://") else "formal/"+k for k in names]
        assert not set(keys) & traces[0].keys()
        assert all(k+".remap" not in members and k+"c" not in members for k in keys)
        digest = sha("\n".join(sha(read(k).encode()) for k in keys).encode())
        assert digest == re.search("const " + expected + ' := "([a-f0-9]+)"', gd)[1]
        closures[name] = dict(n=len(keys), actual=digest)
    assert 'const SLOTS_PER_PAGE := 6' in read('system/storage.gd')
    assert 'const PAGE_COUNT := 20' in read('system/storage.gd')
    assert 'const QUICK_KEY := "quick"' in read('formal/player_storage.gd')
    assert 'return "slot-%02d" % index' in read('formal/player_storage.gd')
    return versions, read('system/storage.gd'), dict(
        base=hashes, candidate=CANDIDATE, raw_source_chains=closures,
        native_pack_members=len(members), native_member_bytes=sum(m['bytes'] for m in members.values()))


class Key(str):
    def get_slice(self, split, pos):
        return Key(self.split(split)[pos] if pos < len(self.split(split)) else '')
    def to_int(self):
        return int(self or 0)
    def begins_with(self, prefix):
        return self.startswith(prefix)
    def is_empty(self):
        return not self


def method(gd, name, args, panel=False):
    # Only pinned methods above. Control flow, comparisons, slot arithmetic and assignments
    # come from the actual source. Replace GDScript syntax and expose only in-memory doubles.
    src = gd.split("func " + name + "(", 1)[1].split("\n", 1)[1].split("\n\n", 1)[0]
    src = re.sub(r"\bvar (\w+)(?:: \w+)? :?=", r"\1 =", src)
    src = src.replace(".has(\"chapter_row\")", '.__contains__("chapter_row")')
    if panel:
        src = re.sub(r"(?<![\w.])(_blocked|_last|bank|_selected|_limit|_render_page|_quick_visible)\b", r"self.\1", src)
    py = "def restore("+args+"):\n"+src+"\n"
    env = dict(__builtins__={}, true=True, false=False, maxi=max,
               clampi=lambda v,lo,hi:min(hi,max(lo,v)), SLOT_COUNT=120)
    exec(compile(py, "pinned_"+name, "exec"), env)
    return env["restore"]


class Panel:
    def __init__(self, bank, n, quick, blocked):
        self.bank, self._selected, self._quick_visible = bank, n, quick
        self._last = [77, min(quick-1, 8), 5]
        self.guard = blocked
        self.renders = []
        self.focus = self.data = self.detail = None

    def _page_index(self):
        return self._selected//6

    def _blocked(self):
        return self.guard

    def _render_page(self):
        self.data = self.bank, self._page_index()
        self.renders.append(self.data)
        self._render_selection()

    def _render_selection(self):
        assert self.data == (self.bank, self._page_index())
        self.detail = self.bank, self._selected

    def focus_selected_row(self):
        self.focus = self._selected % 6


class World:
    """Only stub the unchanged I/O, validators, and control drawing at method boundaries."""
    _slots = object()
    def __init__(self, initial, quick, blocked, key, mode):
        self.storage = Panel(*initial, quick, blocked)
        self.key, self.mode = Key(key), mode
        self.events = []
        self.checks = 0
        self._overlay = None

    def latest_slot(self):
        self.events.append("pick")
        return self.key

    def _open_slots(self, mode):
        assert mode == "load"
        self.events.append("open")
        if self.mode != "denied":
            self.events.append("paper")
            self._overlay = self._slots
            self.storage._render_page()
            self.storage.focus_selected_row()

    def metadata(self, key, mode, with_texture):
        assert (key, mode, with_texture) == (self.key, "", False)
        self.checks += 1
        return {"chapter_row": 1} if self.mode == "chapter" else {}

    def _load_quick_key(self, key):
        self.events.append(("quick", key))

    def _select_slot(self, key, occupied):
        assert occupied and key == self.key
        self.events.append(("read", key))
        if self.mode == "success":
            self._overlay = None

    def _has_records(self, banks):
        assert banks == [0, 1, 2]
        return self.mode == "damaged"

    def storage_feedback(self, note):
        self.events.append(note)

    def result(self):
        p = self.storage
        return (self.events, p.bank, p._selected, p._last, p.data, p.detail, p.focus, self._overlay is self._slots)


def check():
    versions, storage, evidence = pinned()
    Panel._switch_bank = method(storage, "_switch_bank", "self,index", True)
    Panel._limit = method(storage, "_limit", "self", True)
    functions = [method(v, "load_latest", "host,ui,Store,latest_slot,_load_quick_key,_has_records") for v in versions]
    cases, counts = Counter(), Counter()
    def pair(initial, quick, blocked, target, mode):
        b, n = target
        key = ("slot-%02d", "quick-%02d", "auto-%02d")[b] % (n+1)
        if b == 1 and n == 0:
            key = "quick"
        if mode in {"empty","damaged"}:
            key = ""
        old, new = [World(initial, quick, blocked, key, mode) for _ in functions]
        for run, w in zip(functions, (old,new)):
            run(w,w,w,w.latest_slot,w._load_quick_key,w._has_records)
        assert old.result() == new.result(), (key, mode, old.result(), new.result())
        assert new.checks == int(key.startswith("quick")) and old.checks == int(bool(key))
        cases[mode] += 1
        if not old.storage.renders:
            assert not new.storage.renders
            return
        same = initial[0] == b and initial[1]//6 == n//6
        assert len(old.storage.renders) == (2 if blocked else 3)
        assert len(new.storage.renders) == (1 if same and not blocked else 2)
        assert new.storage.renders[-1] == old.storage.renders[-1]
        if not blocked:
            assert new.storage.detail == target and new.storage.focus == n % 6
            assert new.storage._last[initial[0]] == initial[1]
        assert (new._overlay is new._slots) == (mode == "fail")
        counts[f"{len(old.storage.renders)}->{len(new.storage.renders)}"] += 1
    # All 138x138 visible slot pairs. Simulate both success and failure after a valid rank.
    # Include a blocked bank change, all visible quick limits and disabled/empty/corrupt cases.
    def keys(quick):
        return [(b,n) for b,limit in enumerate((120,quick,6)) for n in range(limit)]
    for initial in keys(12):
        for target in keys(12):
            for mode in ("success","fail"):
                pair(initial,12,False,target,mode)
            pair(initial,12,True,target,"fail")
    for quick in range(1,13):
        for initial in [(0,119),(0,5),(0,0),(1,quick-1),(2,4)]:
            for target in keys(quick):
                pair(initial,quick,False,target,"fail")
                pair(initial,quick,False,target,"denied")
                if target[0] == 1:
                    pair(initial,quick,False,target,"chapter")
            pair(initial,quick,False,(0,0),"empty")
            pair(initial,quick,False,(0,0),"damaged")
    return dict(evidence, method="offline pinned-method replay with modeled control/IO boundaries",
                cases=cases, count=sum(cases.values()), page_calls=counts)


if __name__ == "__main__":
    if not __debug__ or not sys.dont_write_bytecode:
        raise SystemExit("Use python -B without -O")
    obj = check()
    text = json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2)+"\n"
    if "--record" in sys.argv:
        with (I / "startup/offline-r01.json").open("xb") as f:
            f.write(text.encode())
    print(obj["count"], obj["page_calls"], sha(text.encode()))
