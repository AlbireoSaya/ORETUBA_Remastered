"""Pinned Windows cutover. Never auto-start the program or touch progress files."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import shutil
import subprocess
import uuid
from foundation import (BASE, DOC, GAME, INDEX, PACK, PIN, ROOT, RUNS, SIDES, canonical,
                        emit, facts, pinned, plain, relative, require, sha, subdirectory, version)
from assembly import FORMAT, CHECKSUM, GUIDE_MODULES, audit, signature
from baseline import backups, compare, inventory, original

EXE = "Wingless.exe"
SIDECARS = {k for names in SIDES.values() for k in names}


def stopped(game):
    script = """$ErrorActionPreference='Stop'
$procs=Get-CimInstance Win32_Process -Filter "Name='Wingless.exe'"
foreach($p in $procs){if(!$p.ExecutablePath -or $p.ExecutablePath -ieq $env:WINGLESS_TARGET_EXE){exit 1}}"""
    ps = Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
    r = subprocess.run([str(ps),"-NoProfile","-NonInteractive","-Command",script],
        creationflags=subprocess.CREATE_NO_WINDOW, env={**os.environ,"WINGLESS_TARGET_EXE":str(game/EXE)},
        check=False, timeout=45)
    require(r.returncode == 0, "Exit Wingless first. Cannot establish that the executable is closed.")


@contextmanager
def locked(path, expected, *, independent=True):
    plain(path, single=independent)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = (wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,wintypes.LPVOID,
                       wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    handle = create(str(path), 0x80000000, 0, None, 3, 0x80, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except BaseException:
        kernel.CloseHandle(wintypes.HANDLE(handle))
        raise
    with os.fdopen(fd, "rb") as stream:
        item = {"bytes":os.fstat(fd).st_size, "sha256":hashlib.file_digest(stream, "sha256").hexdigest()}
        require(item == expected, f"exclusive file drift: {path}")
        yield item


def exclusive_or_absent(p, expected):
    if expected is None:
        require(not os.path.lexists(p), f"unexpected target: {p}")
    else:
        with locked(p, expected):
            pass


def durable_copy(source, target, expected):
    plain(target.parent, directory=True)
    require(source.stat().st_dev == target.parent.stat().st_dev, "different source volume")
    with plain(source).open("rb") as src, target.open("xb") as dst:
        shutil.copyfileobj(src, dst, length=4*1024*1024)
        dst.flush()
        os.fsync(dst.fileno())
    require(facts(plain(target,single=True)) == expected, f"staging drift: {target}")


def release_spec(label, delta, approved_pck):
    # The signed release manifest and F0 are sufficient to revert, even after source or sidecar loss.
    raw = pinned(RUNS/version(label)/"delta.json", delta)
    obj = json.loads(raw)
    require(raw == canonical(obj) and obj["format"] == FORMAT and obj["label"] == label and
            obj["base"] == PIN and obj["index"] == INDEX and obj["checkpoint"] == CHECKSUM and
            obj["pck"] == approved_pck and approved_pck != PIN, "release identity")
    modules = [signature(s)[0] for s in obj["modules"]]
    require(obj["guide"] and GUIDE_MODULES <= set(modules) and len(set(modules)) == len(modules),
            "test-only/incomplete bundle")
    require(set(obj["controls"]) == {DOC,PACK} and obj["controls"][PACK] ==
            {"bytes":obj["bytes"],"sha256":approved_pck}, "release controls")
    require({"WinglessMotion.assets"} <= obj["sidecars"].keys() <= SIDECARS, "sidecar scope")
    return obj


def desired(obj, baseline):
    sides = {k:{"bytes":v["bytes"],"sha256":v["sha256"]} for k,v in obj["sidecars"].items()}
    require(not sides.keys() & baseline.keys(), "overlapping controls")
    require(all(obj["controls"][k] != baseline[k] for k in (PACK,DOC)), "unchanged control")
    return baseline | obj["controls"] | sides


def assert_state(current, before, after, operation):
    if operation in ("install","preflight"):
        compare(before, current)
    elif operation in ("rollback","installed"):
        compare(after, current)
    else:
        require(operation == "recover", operation)
        require(before.keys() <= current.keys() <= after.keys(), "unrelated layout drift")
        for k in after:
            require(current.get(k) in (before.get(k),after[k]), f"unrelated file drift: {k}")


def move_one(p, prior, new, ready, archive):
    # Replace only existing controls. New file creation and withdrawal must never overwrite.
    if new is not None:
        require(facts(plain(ready, single=True)) == new, ready)
    exclusive_or_absent(p, prior)
    if new is None:
        os.rename(p, archive)
    elif prior is None:
        os.rename(ready, p)
    else:
        os.replace(ready, p)


def capacity(current, target, changes):
    need = sum(target[k]["bytes"] + current.get(k,{}).get("bytes",0) for k in changes if k in target)
    require(shutil.disk_usage(RUNS).free >= need + 1048576, "insufficient same-volume staging space")


def transition(game, current, target, sources, order, tx, exe, *, inspect=inventory, inject=None):
    require(game == GAME or game.is_relative_to(RUNS), "test root")
    require(tx.is_relative_to(RUNS) and plain(tx,directory=True).stat().st_dev ==
            plain(game,directory=True).stat().st_dev, "different transaction volume")
    require(not any(tx.iterdir()), "transaction already used")
    changes = [k for k in order if current.get(k) != target.get(k)]
    require(len(changes) == len(set(changes)) and set(changes) <= SIDECARS | {DOC,PACK} and
            set(changes) == {k for k in current.keys() | target.keys() if current.get(k) != target.get(k)},
            "unexpected changes")
    require(not (set(changes) & current.keys() & target.keys() & SIDECARS), "sidecars are add-only")
    ready = subdirectory(tx, "ready")
    prior = subdirectory(tx, "prior")
    undo = subdirectory(tx, "withdrawn")
    capacity(current,target,changes)
    for k in changes:
        if k in target:
            durable_copy(sources[k], ready/k, target[k])
            if k in current:
                durable_copy(game/k, prior/k, current[k])
    compare(current, inspect(game, exe))
    emit(tx/"prepared.json", canonical({"order":changes,"before":current,"after":target}))
    done = []
    try:
        for k in changes:
            move_one(game/k,current.get(k),target.get(k),ready/k,prior/k)
            done.append(k)
            emit(tx/(f"step-{len(done):02d}.json"),canonical({"file":k}))
            if inject:
                inject(k)
        compare(target, inspect(game, exe))
        emit(tx/"verified.json", canonical({"done":done}))
    except BaseException as error:
        try:
            for k in reversed(done):
                move_one(game/k,target.get(k),current.get(k),prior/k,undo/k)
            compare(current, inspect(game, exe))
            emit(tx/"reverted.json",canonical({"done":done,"error":type(error).__name__}))
        except BaseException as rollback:
            raise RuntimeError(f"incomplete transition; inspect {tx} and run recover with the same pins") from rollback
        raise


def publish(args):
    operation = args.action
    label = version(args.label)
    obj = release_spec(label,args.sha256,args.pck)
    base = backups(reserve_only=operation in ('recover','rollback'))
    for k in (PACK,DOC):
        donor = BASE/'backup'/k
        require(not (donor.exists() and donor.samefile(GAME/k)), f'linked to production: {k}')
    after = desired(obj, base)
    if operation in ("install","preflight"):
        audit(label,args.sha256,sources=True)
    stopped(GAME)
    with locked(GAME/EXE, base[EXE], independent=False) as exe:
        stopped(GAME)
        current = inventory(GAME, exe)
        assert_state(current, base, after, operation)
        for k in [PACK,DOC,*obj["sidecars"]]:
            exclusive_or_absent(GAME/k,current.get(k))
        if operation == "preflight":
            require(plain(RUNS,directory=True).stat().st_dev == GAME.stat().st_dev, "volume")
            capacity(base, after, [PACK,DOC,*obj["sidecars"]])
        if operation in ("preflight","installed"):
            print(operation, label, "verified", args.pck)
            return
        require(args.confirm == f"{operation}-{label}", "confirmation does not match")
        require(plain(RUNS,directory=True).stat().st_dev == GAME.stat().st_dev, "volume")
        sides = sorted(obj["sidecars"])
        if operation == "install":
            target = after
            sources = {k:RUNS/label/k for k in (PACK,DOC)}
            for k,row in obj["sidecars"].items():
                sources[k] = ROOT / relative(row["source"])
            order = [*sides,DOC,PACK]
        else:
            target = base
            sources = {k:BASE/"reserve"/k for k in (PACK,DOC)}
            order = [PACK,DOC,*sides]
        tx = subdirectory(RUNS,"transactions")/(label+"-"+operation+"-"+uuid.uuid4().hex)
        tx.mkdir()
        transition(GAME,current,target,sources,order,tx,exe)
        print(operation, label, tx.relative_to(ROOT), target[PACK]["sha256"])
