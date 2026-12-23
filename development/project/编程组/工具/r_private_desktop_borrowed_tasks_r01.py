"""Exact borrowed-task cwd binding for the unchanged shared private launcher.

Only previously authorized small component task roots are enumerated here.
This is not a platform permission grant or a second process/desktop runner.
Normal U/game jobs continue using the original 2083 launcher and heavy mutex.
"""
from pathlib import Path
import hashlib
import importlib.util
import os
import sys
import uuid

VERSION = "private-borrowed-tasks/1"
HERE = Path(__file__).resolve().parent
LEGACY = HERE / "r_private_desktop_process.py"
LEGACY_SHA256 = "2083c726b4a94943d88bc41d4825225c4e7a65915b884a3e2d60baae37419426"
BASE_GUARD = HERE / "r_lpk_reader_verify.py"
BASE_GUARD_SHA256 = "6e6cb0884fdc1618a2eaa083b13d560a4c9367e634304f30e4f59c6180a02320"
BORROWED = Path(r"D:\E盘暂存\codex借用")
APPROVED_TASK_ROOTS = (
    BORROWED / "临时/unified-semantics-20261114/executor2919-ota-page/v2-r01",
    BORROWED / "临时/unified-semantics-20261114/executor2804",
    BORROWED / "临时/unified-semantics-20261114/otv-misaki-product-2920/action655-r02",
    BORROWED / "ISSUE-20261011-02/ot-audio-2921/query-wait-r01",
    BORROWED / "临时/unified-semantics-20261114/unified-startup-2807/helper-selfcheck-r01",
)


def _literal(path):
    path = Path(path)
    if not path.is_absolute():
        raise ValueError("borrowed task paths must be absolute")
    return Path(os.path.abspath(str(path)))


def _legacy_for_task(task_root, cwd):
    task = _literal(task_root)
    if task not in tuple(_literal(p) for p in APPROVED_TASK_ROOTS):
        raise ValueError("unregistered borrowed task root: " + str(task))
    working = _literal(cwd)
    try:
        working.relative_to(task)
    except ValueError as exc:
        raise ValueError("cwd escapes the exact registered task root") from exc
    if hashlib.sha256(LEGACY.read_bytes()).hexdigest() != LEGACY_SHA256:
        raise ValueError("fixed legacy private launcher drift")
    if hashlib.sha256(BASE_GUARD.read_bytes()).hexdigest() != BASE_GUARD_SHA256:
        raise ValueError("fixed base ancestry guard drift")
    spec = importlib.util.spec_from_file_location("_private_borrowed_" + uuid.uuid4().hex, LEGACY)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load the fixed shared private launcher")
    runner = importlib.util.module_from_spec(spec)
    previous_bytecode = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(runner)
    finally:
        sys.dont_write_bytecode = previous_bytecode
    base = runner._load_base()
    # Keep the original ancestry/reparse implementation. Check the whole
    # authorized borrow ancestry before authorizing this one task instance.
    base.reject_reparse_ancestors(_literal(BORROWED), task)
    base.reject_reparse_ancestors(task, working)
    if task.resolve() != task or working.resolve() != working:
        raise ValueError("borrowed task/cwd aliases are not admitted")
    runner._D_TASK_ROOT = task
    return runner, task


def run_private_observed(argv, cwd, env=None, timeout=60, *, task_root,
                         observer=None, poll_interval=0.25):
    """Run one authorized component using the original PID/FILETIME cleanup.

    Caller supplies one exact enumerated task_root, not an arbitrary D parent.
    Unknown paths stay denied. All media/game and input authorization remains
    with the caller's work package and platform controls.
    """
    runner, task = _legacy_for_task(task_root, cwd)
    return runner.run_private_observed(argv, cwd=cwd, env=env, timeout=timeout,
        allowed_cwd_roots=(task,), observer=observer, poll_interval=poll_interval)
