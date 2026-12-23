"""Publish one approved PCK or restore parasol02. Run only after review and authorization."""
import argparse
import os
from datetime import datetime
from tempfile import TemporaryDirectory

from choice_release import (BASE, GAME, PACK, RUNS, SAVE, SIDECARS, audit, candidate,
                            plain, pub, snapshot, state, v)
from deploy import exclusive  # parasol-title/release, added by choice_release

LABEL = "choice01"
PIN = "7492da1cce59e504a4e4fa16b60c4f0aec98f749b0186db62a5cb421306841e5"


def swap(target, donor, previous, wanted, guard):
    assert plain(target).stat().st_nlink == plain(donor).stat().st_nlink == 1
    assert not donor.samefile(target) and v.digest(donor) == wanted
    old_runs = pub.RUNS
    try:
        pub.RUNS = plain(RUNS)
        stage = pub.stage_file(donor, wanted)
    finally:
        pub.RUNS = old_runs
    try:
        guard()
        assert plain(stage).parent == RUNS and stage.stat().st_nlink == 1 and v.digest(stage) == wanted
        assert pub.facts(target) == previous
        exclusive(target)
        os.replace(stage, target)
    finally:
        if stage.exists():
            stage.unlink()
    assert v.digest(plain(target)) == wanted and not target.samefile(donor)


def apply(action, approved):
    assert action in ("install", "rollback", "check") and approved == PIN
    undo = action == "rollback"
    before, after = (PIN, BASE) if undo else (BASE, PIN)
    donor = snapshot()
    if not undo:
        assert audit("check", LABEL)["pck"] == PIN
        donor = candidate(LABEL)[0]
    initial = state(before)
    target = GAME / PACK

    def guard():
        snapshot()
        assert state(before) == initial
        pub.backend["closed"]()

    guard()
    exclusive(target)
    if action == "check":
        print("Preflight passed", LABEL, PIN)
        return
    swap(target, donor, initial[PACK], after, guard)
    final = state(after)
    assert final[PACK]["links"] == 1 and snapshot() == SAVE / PACK
    stamp = datetime.now().astimezone()
    receipt = RUNS / stamp.strftime(action + "-%Y%m%d-%H%M%S-%f.json")
    v.emit(receipt, {"action": action, "label": LABEL, "time": stamp.isoformat(),
                     "before": initial, "after": final, "sidecars": SIDECARS,
                     "backup": str(SAVE.relative_to(v.ROOT)), "manifest": v.digest(SAVE / "release.json")})
    print(receipt, final[PACK])


def selftest():
    with TemporaryDirectory(dir=plain(RUNS), prefix="guard-") as temp:
        old, new, target = [RUNS / os.path.basename(temp) / k for k in ("old", "new", "target")]
        for file, value in ((old, b"original"), (new, b"update"), (target, b"original")):
            with file.open("xb") as stream:
                stream.write(value)
        prior = pub.facts(target)
        noop = lambda: None
        for reason in ("occupied", "drift", "guard"):
            try:
                if reason == "occupied":
                    with target.open("rb"):
                        swap(target, new, prior, v.digest(new), noop)
                elif reason == "drift":
                    swap(target, new, pub.facts(new), v.digest(new), noop)
                else:
                    def reject():
                        raise RuntimeError("process running")
                    swap(target, new, prior, v.digest(new), reject)
            except (OSError, AssertionError, RuntimeError) as err:
                assert (reason == "occupied" and getattr(err, "winerror", None) == 32 or
                        reason == "drift" and isinstance(err, AssertionError) or
                        reason == "guard" and str(err) == "process running")
                assert pub.facts(target) == prior
            else:
                raise AssertionError(reason)
        swap(target, new, prior, v.digest(new), noop)
        swap(target, old, pub.facts(target), v.digest(old), noop)
        assert pub.facts(target) == prior
    print("Fixture only: occupied, drift, process guard, replace and restore passed")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("selftest", "check", "install", "rollback"))
    cli.add_argument("approved_sha", nargs="?")
    args = cli.parse_args()
    if args.action == "selftest":
        selftest()
    else:
        apply(args.action, args.approved_sha)
