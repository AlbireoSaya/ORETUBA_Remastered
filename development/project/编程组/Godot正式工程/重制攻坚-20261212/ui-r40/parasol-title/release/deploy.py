"""Publish or restore two named files on the same volume. No profile or settings access."""
import argparse
import ctypes
from datetime import datetime
import json
import os

from build import check
from parasol_release import (BASE, DOC, GAME, ORIGINAL, PACK, RUNS, SAVE, SIDECARS, candidate,
                             notes, plain, product, pub, revision, v, verify_backup)


def exclusive(path):
    """Fail closed on a sharing violation, including a renamed process holding the pack."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                       ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
    create.restype = ctypes.c_void_p
    close = kernel.CloseHandle
    close.argtypes = [ctypes.c_void_p]
    close.restype = ctypes.c_int
    handle = create(str(plain(path)), 0x80000000, 0, None, 3, 0x80, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    if not close(handle):
        raise ctypes.WinError(ctypes.get_last_error())


def idle():
    pub.backend["closed"]()
    for name in ORIGINAL:
        exclusive(GAME / name)


def staged(source, expected):
    # Keep release.py's normal same-volume, fsynced staging lifecycle inside this task.
    original = pub.RUNS
    try:
        pub.RUNS = plain(RUNS)
        return pub.stage_file(plain(source), expected)
    finally:
        pub.RUNS = original


def swap(folder, replacements, old_state, new_hashes, previous_doc):
    # Each file is an atomic rename. Restore the original document if the second rename fails.
    for name, item in replacements.items():
        assert plain(item).parent == RUNS and v.digest(item) == new_hashes[name]
        assert pub.facts(folder / name) == old_state[name]
    assert v.digest(previous_doc) == old_state[DOC]["sha256"]
    os.replace(replacements[DOC], folder / DOC)
    try:
        if pub.facts(folder / PACK) != old_state[PACK]:
            raise RuntimeError("Product pack changed before atomic replacement.")
        os.replace(replacements[PACK], folder / PACK)
    except BaseException:
        if v.digest(folder / DOC) == new_hashes[DOC]:
            os.replace(staged(previous_doc, old_state[DOC]["sha256"]), folder / DOC)
        raise


def approved(label, sha, doc):
    path, pin = candidate(label)
    assert pin == sha != BASE and v.sha(notes()) == doc == v.digest(path.parent / DOC)
    assert path.stat().st_nlink == 1 and not path.samefile(GAME / PACK)
    delta = check(label)
    assert delta["doc"] == doc and delta["pck"] == pin
    return path.parent


def apply(action, label, sha, doc):
    assert action in ("check", "install", "rollback")
    folder = revision(label)
    assert folder.resolve() == folder
    verify_backup()
    current = {PACK: sha, DOC: doc}
    undo = action == "rollback"
    if undo:
        # Recovery does not depend on the overlay or QA files being retained.
        assert v.sha(notes()) == doc and sha != BASE
        donor, prior, expected = SAVE, current, ORIGINAL
        old_doc = GAME / DOC
    else:
        donor, prior, expected = approved(label, sha, doc), ORIGINAL, current
        old_doc = SAVE / DOC
    initial = product(prior)
    idle()
    if action == "check":
        print("Ready for review", label, sha, doc)
        return
    staged_files = {}
    try:
        for name in ORIGINAL:
            staged_files[name] = staged(donor / name, expected[name])
        if undo:
            old_doc = staged(old_doc, doc)
        verify_backup()
        assert product(prior) == initial
        idle()
        swap(GAME, staged_files, initial, expected, old_doc)
    finally:
        for path in [*staged_files.values(), old_doc]:
            if path.parent == RUNS and path.exists():
                path.unlink()
    final = product(expected)
    for name in expected:
        assert not (GAME / name).samefile(donor / name)
    verify_backup()
    stamp = datetime.now().astimezone()
    report = {"action": action, "label": label, "time": stamp.isoformat(),
              "before": initial, "after": final, "backup": str(SAVE.relative_to(v.ROOT)),
              "backup_manifest": v.digest(SAVE / "release.json"),
              "sidecars": {k: v.digest(GAME / k) for k in SIDECARS}}
    receipt = (folder if folder.exists() else RUNS) / stamp.strftime(action + "-%Y%m%d-%H%M%S-%f.json")
    v.emit(receipt, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("check", "install", "rollback"))
    cli.add_argument("label")
    cli.add_argument("approved_sha", type=str.lower)
    cli.add_argument("approved_doc_sha", type=str.lower)
    opts = cli.parse_args()
    apply(opts.action, opts.label, opts.approved_sha, opts.approved_doc_sha)

