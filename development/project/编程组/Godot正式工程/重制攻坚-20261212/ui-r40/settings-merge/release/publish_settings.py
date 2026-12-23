"""Apply or restore a reviewed settings release. All writes use the choice01 swap guard."""
import argparse
from datetime import datetime

from settings_release import BASE, GAME, PACK, RUNS, SAVE, archive, audit, candidate, pins, v
import publish_choice as publisher

# Keep the previous fixture and same-volume staging helper in this job's work area.
publisher.RUNS = RUNS


def apply(action, label, approved):
    assert action in ("install", "rollback", "check") and pins(label)["pck"] == approved
    undo = action == "rollback"
    before, after = (approved, BASE) if undo else (BASE, approved)
    donor = archive.snapshot()
    if not undo:
        assert audit("check", label)["pck"] == approved
        donor = candidate(label)[0]
    initial = archive.state(before)
    target = GAME / PACK

    def guard():
        archive.snapshot()
        assert archive.state(before) == initial
        archive.pub.backend["closed"]()

    guard()
    publisher.exclusive(target)
    if action == "check":
        print("Preflight passed", label, approved)
        return
    publisher.swap(target, donor, initial[PACK], after, guard)
    final = archive.state(after)
    assert archive.snapshot() == SAVE / PACK
    stamp = datetime.now().astimezone()
    receipt = RUNS / stamp.strftime(action + "-%Y%m%d-%H%M%S-%f.json")
    v.emit(receipt, {"action": action, "label": label, "time": stamp.isoformat(),
                     "before": initial, "after": final, "sidecars": archive.SIDECARS,
                     "backup": str(SAVE.relative_to(v.ROOT)), "manifest": v.digest(SAVE / "release.json")})
    print(receipt, final[PACK])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("selftest", "check", "install", "rollback"))
    cli.add_argument("label", nargs="?")
    cli.add_argument("approved_sha", nargs="?")
    args = cli.parse_args()
    if args.action == "selftest":
        publisher.selftest()
    else:
        apply(args.action, args.label, args.approved_sha)
