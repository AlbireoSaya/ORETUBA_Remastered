"""Exercise the release guards using tiny local fixtures. Never start the game."""
from datetime import datetime
import os
from tempfile import TemporaryDirectory
from unittest.mock import patch

import build
import deploy
from parasol_release import DOC, ORIGINAL, PACK, RUNS, plain, pub, revision, v


def fixture(folder, payload):
    folder.mkdir()
    for name in ORIGINAL:
        with (folder / name).open("xb") as f:
            f.write(payload + name.encode("utf8"))


def state(folder):
    return {k: pub.facts(folder / k) for k in ORIGINAL}


def expect_failure(fn, error=AssertionError):
    try:
        fn()
    except error:
        return
    raise AssertionError("The guard accepted an invalid input")


def exercise():
    report = {"base": build.baseline()}
    names = build.CHANGED | build.ART | build.AUDIO | build.EXTRA
    build.allowed(names)
    expect_failure(lambda: build.allowed(names | {"formal/player.gd"}))
    expect_failure(lambda: build.allowed(names - {"r40/parasol/sfx/touch.pcm"}))
    expect_failure(lambda: revision("../parasol01"))
    report["allowlist"] = ["reject_backend", "reject_missing_pcm", "reject_traversal"]
    results = []
    with TemporaryDirectory(dir=plain(RUNS), prefix="guard-") as name:
        root = RUNS / os.path.basename(name)
        assert plain(root).parent == RUNS
        prior, proposed, target = [root / k for k in ("before", "after", "host")]
        fixture(prior, b"old")
        fixture(proposed, b"new")
        fixture(target, b"old")
        deploy.exclusive(target / PACK)
        with (target / PACK).open("rb"):
            expect_failure(lambda: deploy.exclusive(target / PACK), OSError)
        results.append("fail_if_open")
        for action in ["drift", "second_rename_denied", "publish", "restore"]:
            undo = action == "restore"
            previous = proposed if undo else prior
            source = prior if undo else proposed
            old = state(previous)
            desired = state(source)
            assert state(target) == old
            pins = {k: desired[k]["sha256"] for k in ORIGINAL}
            staged = {k: deploy.staged(source / k, h) for k, h in pins.items()}
            def replace():
                deploy.swap(target, staged, old, pins, previous / DOC)
            try:
                if action == "drift":
                    old[PACK]["sha256"] = "0" * 64
                    expect_failure(replace)
                    assert state(target) == state(previous)
                elif action == "second_rename_denied":
                    original = os.replace
                    def reject_pack(src, dst):
                        if dst == target / PACK:
                            raise PermissionError("Expected failure")
                        original(src, dst)
                    with patch.object(os, "replace", reject_pack):
                        expect_failure(replace, PermissionError)
                    assert state(target) == state(previous)
                else:
                    replace()
                    assert state(target) == desired
            finally:
                for path in staged.values():
                    assert path.parent == RUNS
                    path.unlink(missing_ok=True)
            results.append(action)
    report["synthetic_pair"] = results
    report["ok"] = True
    dest = RUNS / datetime.now().strftime("guard-test-%Y%m%d-%H%M%S-%f.json")
    v.emit(dest, report)
    print(dest, results)


if __name__ == "__main__":
    exercise()

