"""Encode completed supplementary takes while the legacy production controller is active."""
import argparse
import msvcrt
import os
from pathlib import Path
import sys
import time
from uuid import uuid4
import psutil

from surge import BATCH, ALLOWED, SURGE, locked, parent
from run import BASE, PROD, ROOT, J, G, Child, now, free, read, save, require, digest, encode_reserve
from deliver import checked

BRIDGE = BASE / ("surge-encode-" + BATCH)
GPU = J / "encode/gpu/render.py"


def busy(folder=BRIDGE):
    lock = folder / "bridge.lock"
    return lock.is_file() and locked(lock)


def candidates(folder, primary, skipped):
    candidates = []
    jobs = read(folder / "state.json")["jobs"]
    for key, row in jobs.items():
        if not (key in ALLOWED and row["phase"] == "seed" and row.get("recorded")
                and not row.get("running") and key not in skipped and key not in primary["jobs"]):
            continue
        take = folder / key
        if (take / "STOP").exists() or (take / "encode.json").exists():
            continue
        require(take.resolve() == take and row["take"] == key, "Wrong supplemental directory")
        lock = take / "encode.lock"
        if lock.exists() and locked(lock):
            continue
        # If any previous attempt left files, let the primary retry rather than racing a writer.
        if (take / "segments").exists() or any(take.glob("encode-*")):
            continue
        receipt = read(take / "receipt.json")
        assignment = read(take / "assignment.json")
        require(digest(take / "receipt.json") == row["receipt_sha256"] and receipt["closed"]
                and receipt["status"] == "recorded_review_pending" and receipt["job_id"] == key
                and assignment["job_id"] == key and assignment.get("surge_entry") is True,
                "Changed or incomplete supplemental receipt")
        if not assignment["delivers"]:
            continue
        terminal = receipt["terminal"]
        length = max(0, terminal["end_frame_exclusive"] - terminal["start_frame"])
        candidates.append((length, key, take, row))
    return sorted(candidates)


def safe_to_start(primary, supplementary, candidate):
    # The primary's CPU encoder and this temporary GPU encoder use separate scratch areas.
    room = free(PROD)
    for state in (primary, supplementary):
        for row in state["jobs"].values():
            if not row.get("running"):
                continue
            if row["phase"] == "capture" and row.get("capture_volume", "X") == "X":
                room -= row["cap"]
            if row["phase"] == "encode":
                room -= encode_reserve(row)
            if row["phase"] == "publish" and row.get("volume") == "X":
                room -= row["size"]
    return psutil.virtual_memory().available >= 4*G and room >= 6*G + encode_reserve(candidate)


def stopping():
    return any((p / "STOP").exists() for p in (PROD, SURGE, BRIDGE))


def controller(watch):
    tried = set()
    require(GPU.is_file(), "No approved GPU renderer installed")
    while True:
        if stopping() or any((p / "DRAIN").exists() for p in (PROD, SURGE, BRIDGE)):
            break
        try:
            state = parent()
        except (RuntimeError, psutil.NoSuchProcess, FileNotFoundError):
            break
        options = candidates(SURGE, state, tried)
        if not options or not safe_to_start(state, read(SURGE / "state.json"), options[0][-1]):
            if not watch or not locked(SURGE / "surge.lock"):
                break
            time.sleep(3)
            continue
        _, key, take, row = options[0]
        tried.add(key)
        log = BRIDGE / (key+"-"+uuid4().hex[:8]+".log")
        claim = dict(pid=os.getpid(), current=key, started=now(), log=str(log), seconds=row["seconds"])
        save(BRIDGE / "status.json", claim)
        if not parent() or stopping():
            break
        child = Child([GPU, take], log, ROOT)
        try:
            while child.process.poll() is None:
                if (stopping() or free(PROD) < 5*G or psutil.virtual_memory().available < G
                        or time.monotonic()-child.start > max(3600, row["seconds"]*12)):
                    break
                time.sleep(.5)
        finally:
            child.close()
        result = child.process.returncode
        if result == 0:
            checked(take)
        outcome = dict(claim, ended=now(), code=result, verified=result == 0)
        save(BRIDGE / (log.stem+".json"), outcome)
        print(key, result, flush=True)
        save(BRIDGE / "status.json", dict(pid=os.getpid(), current=None, previous=outcome))
        if not watch:
            break
    save(BRIDGE / "status.json", dict(pid=os.getpid(), current=None, ended=now(), attempted=sorted(tried)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch", action="store_true", help="Watch for closed supplementary takes until handoff")
    parser.add_argument("--check", action="store_true", help="Read-only eligibility check; never invokes the GPU")
    args = parser.parse_args()
    primary = parent()
    require(SURGE.resolve() == SURGE and BRIDGE.resolve() == BRIDGE, "Redirected path")
    if args.check:
        print([key for _, key, _, _ in candidates(SURGE, primary, set())])
        return
    require(GPU.is_file(), "GPU renderer missing")
    BRIDGE.mkdir(exist_ok=True)
    with (BRIDGE / "bridge.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        controller(args.watch)


if __name__=="__main__":
    main()
