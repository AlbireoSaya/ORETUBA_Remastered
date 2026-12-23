"""Bind the selected QA receipts to one release hash. Never launch a game."""
import argparse
from datetime import datetime

from parasol_release import GAME, RUNS, candidate, plain, read, v


def collect(label, tags):
    pack, sha = candidate(label)
    cases = {}
    for tag in tags:
        root = plain(RUNS.parent / "qa" / v.name(tag))
        report = read(root / "assertions.json")
        case = report["case"]
        restored = case in {"slot", "queued", "resume"}
        assert case not in cases and report["ok"] is True, tag
        if restored:
            assert report["checks"]["exact_restore"] and report["checks"]["single_open"]
        else:
            assert not report["issues"]
        assert report["checks"] and all(value is True for value in report["checks"].values())
        launch = read(root / "launch.json")
        end = read(root / "terminal.json")
        assert report["pck"] == launch["pck"] == end["pck"] == sha, tag
        assert launch["case"] == case and launch["revision"] == label
        assert end["desktop_mode"] == "private" and end["desktop_closed"] and end["cleanup_ok"]
        assert end["returncode"] == 0 and not end["timed_out"] and not end["errors"]
        assert not end["observer_errors"] and not end["launch_error"]
        inputs = report["inputs"]
        launch_hash = v.digest(plain(root / "launch.json"))
        assert v.digest(plain(root / "terminal.json")) == inputs["terminal.json"]
        if not restored:
            assert launch_hash == inputs["launch.json"]
        if case == "installed":
            assert launch["probe"] is None and launch["args"] == [str(GAME / "Wingless.exe")]
        else:
            assert launch["probe"] == inputs["probe.gd"] == v.digest(plain(root / "probe.gd"))
            assert inputs["result.json"] == v.digest(plain(root / "result.json"))
        screens = {} if restored else report["screens"]
        for name, digest in screens.items():
            assert (root / name).parent == root and name.endswith(".png")
            assert v.digest(plain(root / name)) == digest
        if "audio" in report:
            assert v.digest(plain(root / "mix.wav")) == report["audio"]["wav"]
        cases[case] = {
            "folder": root.relative_to(v.ROOT).as_posix(), "assertions": v.digest(root / "assertions.json"),
            "launch": launch_hash, "terminal": inputs["terminal.json"],
            "assertion_count": len(report["checks"]), "screenshot_count": len(screens),
        }
    path = pack.parent / datetime.now().strftime("verified-qa-%Y%m%d-%H%M%S-%f.json")
    v.emit(path, {"pck": sha, "label": label, "cases": cases})
    print(path, sorted(cases))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("tags", nargs="+")
    args = cli.parse_args()
    collect(args.label, args.tags)

