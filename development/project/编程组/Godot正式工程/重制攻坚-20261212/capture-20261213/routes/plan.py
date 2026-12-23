"""Stable queue CLI. Let the one legacy controller finish its active captures."""
import os
from pathlib import Path
import sys

from supply import BASE, HERE, main as normal_main, output, plan, read, require

PRODUCTION = BASE / "production"
LEGACY_PID = 26044
LEGACY_BIRTH_MS = 1797158904322
LEGACY_BATCH = "ab24b7941c64"


def legacy_controller(ppid, args):
    if ppid != LEGACY_PID or len(args) != 4 or args[::2] != ["--takes", "--out"]:
        return False
    takes, out = PRODUCTION / "successful.json", PRODUCTION / "plans"
    if Path(args[1]) != takes or Path(args[3]) != out or takes.resolve() != takes or out.resolve() != out:
        return False
    import psutil
    proc = psutil.Process(ppid)
    if round(proc.create_time() * 1000) != LEGACY_BIRTH_MS:
        return False
    command = proc.cmdline()
    if len(command) != 7 or command[1:4] != ["-B", "-X", "utf8"] or command[5:] != ["--adopt", "first-r01"]:
        return False
    if Path(command[4]) != HERE.parent / "queue" / "run.py":
        return False
    return (read(PRODUCTION / "state.json").get("batch") == LEGACY_BATCH
            and read(PRODUCTION / "status.json").get("pid") == ppid)


def draining_plan(inputs, out):
    # Publish an empty frontier atomically. Keep the unfiltered run beside it
    # so the successor can audit exactly what was held during the handoff.
    audit = out / ("handoff-" + LEGACY_BATCH + "-" + str(LEGACY_PID))
    full = plan(inputs, audit, supplemental=False)
    reason = dict(pid=LEGACY_PID, batch=LEGACY_BATCH, reason="交接新版队列，保留在录任务，暂停新录制",
                  held=len(full["jobs"]), unfiltered=audit.name + "/index.json")
    result = dict(full, jobs=[], complete=False, handoff=reason)
    output(out, result, "index.json")
    return result


def main():
    if not legacy_controller(os.getppid(), sys.argv[1:]):
        from cleared import run_if_enabled
        if run_if_enabled(sys.argv[1:]):
            return
        return normal_main()
    paths = read(PRODUCTION / "successful.json")
    require(isinstance(paths, list) and all(isinstance(p, str) for p in paths), "Expected JSON path array")
    result = draining_plan(paths, PRODUCTION / "plans")
    print(result["received"], len(result["jobs"]), len(result["waiting"]), len(result["blocked"]))


if __name__ == "__main__":
    main()
