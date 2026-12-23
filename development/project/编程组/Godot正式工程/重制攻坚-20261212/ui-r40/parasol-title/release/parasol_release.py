"""Fixed input, immutable candidates and QA adapter for the Wingless title update."""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

if not __debug__:
    raise SystemExit("Python assertions must be enabled.")
HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "project"
sys.path.insert(0, str(HERE.parents[1] / "release"))
import pck40 as pk
import publish as pub
import r40paths as v

ROOT, GAME, PACK, DOC = v.ROOT, v.GAME, v.PACK, pub.DOC
BASE = "bd3931450894688f8fdb2d2ac0e537cfa96db8c0e788df930cca94e0706d6827"
DOC_BASE = "a338114fb1177231a255c8c649d3186f8075bfa2deed01dd82d8d13011dbbd66"
ORIGINAL = {PACK: BASE, DOC: DOC_BASE}
SIDECARS = {k: h for k, h in v.BASE.items() if k not in ORIGINAL}
SAVE = ROOT / "备份/我们没有翅膀 重制版/pre-parasol-20261219"
RUNS = ROOT / "临时/Wingless-Parasol-20261219/release"


def plain(path):
    assert path.resolve(strict=True) == path and not path.is_symlink(), path
    return path


def read(path):
    return json.loads(plain(path).read_bytes())


def revision(label):
    assert re.fullmatch(r"parasol[0-9]{2,4}", label), label
    return plain(RUNS) / label


def candidate(label):
    """Same interface as r40paths.candidate, for private.candidate only."""
    folder = plain(revision(label))
    path = plain(folder / PACK)
    delta = read(folder / "delta.json")
    assert delta["base"] == BASE and delta["label"] == label
    assert v.digest(path) == delta["pck"] and path.stat().st_size == delta["bytes"]
    return path, delta["pck"]


def product(expected):
    assert set(expected) == set(ORIGINAL)
    plain(GAME)
    pub.backend["verify"](expected[PACK])
    for name in ("formal_data", "licenses", "np-media", "prelude-source"):
        assert plain(GAME / name).is_dir()
    for name in ("probe.gd", "r40_probe.gd", "trace.gd", "private_boot.tscn"):
        assert not (GAME / name).exists()
    assert len(SIDECARS) == 12
    for name, pin in SIDECARS.items():
        assert v.digest(plain(GAME / name)) == pin, name
    state = {name: pub.facts(plain(GAME / name)) for name in expected}
    for name, facts in state.items():
        assert facts["links"] == 1 and facts["sha256"] == expected[name], (name, facts)
    return state


def verify_backup():
    report = read(plain(SAVE) / "release.json")
    assert report["sidecars"] == SIDECARS
    for name, pin in ORIGINAL.items():
        src = plain(SAVE / name)
        assert not src.samefile(GAME / name) and src.stat().st_nlink == 1
        assert report["backup"][name] == pub.facts(src)
        assert report["original"][name]["sha256"] == v.digest(src) == pin, name
    return report


def backup():
    """Create fresh files only, never reuse a partial or overwritten snapshot."""
    state = product(ORIGINAL)
    if not SAVE.exists():
        assert SAVE.resolve() == SAVE
        SAVE.mkdir(parents=True)
        for name in ORIGINAL:
            pub.copy_fresh(GAME / name, SAVE / name)
        copies = {name: pub.facts(SAVE / name) for name in ORIGINAL}
        assert product(ORIGINAL) == state
        v.emit(SAVE / "release.json", {
            "time": datetime.now().astimezone().isoformat(), "original": state,
            "backup": copies, "sidecars": SIDECARS,
        })
    return verify_backup()


def source():
    verify_backup()
    data = (SAVE / PACK).read_bytes()
    assert v.sha(data) == BASE
    members = pk.parse(data)
    assert len(members) == 631 and pk.encode(data, members) == data
    return data, members


def notes():
    base = (SAVE / DOC).read_bytes()
    assert v.sha(base) == DOC_BASE
    old = "启动后直接显示标题画面。「开始游戏」和「继续游戏」上方的羽毛圆环各自旋转，准备结束后淡出。".encode()
    new = "启动后直接显示「风中的阳伞」标题画面。「开始游戏」和「继续游戏」旁的羽毛圆环各自旋转，准备结束后淡出。".encode()
    assert base.count(old) == 1
    return base.replace(old, new)


if __name__ == "__main__":
    assert sys.argv[1:] == ["backup"]
    print(json.dumps(backup()["backup"], indent=2))

