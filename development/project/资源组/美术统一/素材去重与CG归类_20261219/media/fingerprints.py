"""Read-only single-threaded inventory for the two live Wingless media roots."""
import ctypes as ct
from ctypes import wintypes
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import re
import sqlite3
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
R = HERE.parents[2].relative_to(ROOT)
S = R / "游戏资源库/六源运行库"
B = S / "音频闭包/Prelude六章-r01"
F = Path("成品/我们没有翅膀 重制版")
D = F / "formal_data"
DB = S / "r05/catalog.sqlite3"
PLAN = B / "permanent-plan.json"
WORK = Path("临时/Wingless-Assets-20261219/media")
STAGE = WORK / "scan-r01.jsonl"
EXTS = {".ogg": "audio", ".wav": "audio", ".mp4": "video"}
SPEED = 28 * 1024**2
CATALOG_SHA = "6588d2b6910656fe536f34406df448aa7078b0d2e5ccbed2db8ef7b6ebde5b2e"
PLAN_SHA = "76585d7fe361be6cbac10395582b696d4fbd2af49cef9fa0667d36a3e013bb50"
BINDINGS = Path("prelude-chapter-finish/prelude-chapter-audio-bindings-r01.json")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(path):
    return json.loads(path.read_bytes())


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def digest(path):
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def catalog():
    return sqlite3.connect(DB.absolute().as_uri() + "?mode=ro&immutable=1", uri=True)


def library():
    lock = read(S / "current.json")
    require((lock["version"], lock["usage_scope"], lock["catalog_file"], lock["catalog_sha256"]) ==
            ("r05", "development_query", "r05/catalog.sqlite3", CATALOG_SHA), "development lock changed")
    require(digest(DB) == CATALOG_SHA and digest(PLAN) == PLAN_SHA, "catalog or audio plan changed")
    db = catalog()
    objs = {}
    for sha, path, kind, size in db.execute(
            "SELECT sha256,path,kind,bytes FROM object WHERE kind IN ('audio','video')"):
        require(path == f"objects/{sha[:2]}/{sha}{Path(path).suffix}" and
                EXTS[Path(path).suffix] == kind and re.fullmatch("[0-9a-f]{64}", sha), path)
        objs[S / path] = [size, ["r05"]]
    db.close()
    plan = read(PLAN)
    require(digest(B / "formal_data" / BINDINGS) == plan["runtime_binding_sha256"], "Prelude bindings")
    for obj in plan["objects"]:
        sha = obj["sha256"]
        path = S / obj["object_path"]
        require(re.fullmatch("[0-9a-f]{64}", sha) and path == S / f"objects/{sha[:2]}/{sha}.ogg", sha)
        size, labels = objs.setdefault(path, [obj["bytes"], []])
        require(size == obj["bytes"] and "Prelude" not in labels, path)
        labels.append("Prelude")
    return objs


def files():
    objs = library()
    for path in sorted(objs):
        size, labels = objs[path]
        yield path, size, labels
    # Only the current package, with no directory junction traversal.
    for base, dirs, names in os.walk(F, onerror=lambda exc: (_ for _ in ()).throw(exc)):
        dirs.sort()
        for sub in dirs:
            p = Path(base) / sub
            require(not (p.is_symlink() or p.is_junction()), p)
        for name in sorted(names):
            p = Path(base) / name
            if p.suffix.lower() in EXTS:
                require(p.is_relative_to(D / "media"), p)
                yield p, None, ["release"]
            else:
                require(p.suffix.lower() in {
                    ".png", ".jpg", ".webp", ".json", ".jsonl", ".txt", ".md", ".bin",
                    ".tsv", ".csv", ".gd", ".cfg", ".exe", ".pck", ".cmd", ".dll",
                    ".dat", ".tob", ".sob", ".gz"
                }, f"unknown file format, review first: {p}")


class StandardInfo(ct.Structure):
    _fields_ = [("AllocationSize", ct.c_longlong), ("EndOfFile", ct.c_longlong),
                ("NumberOfLinks", wintypes.DWORD), ("DeletePending", ct.c_ubyte),
                ("Directory", ct.c_ubyte)]


_info = ct.WinDLL("kernel32", use_last_error=True).GetFileInformationByHandleEx
_info.argtypes = [wintypes.HANDLE, ct.c_int, ct.c_void_p, wintypes.DWORD]
_info.restype = wintypes.BOOL


def allocation(fh, st):
    info = StandardInfo()
    if not _info(msvcrt.get_osfhandle(fh.fileno()), 1, ct.byref(info), ct.sizeof(info)):
        raise ct.WinError(ct.get_last_error())
    require(not info.Directory and not info.DeletePending and st.st_size == info.EndOfFile
            and info.NumberOfLinks == st.st_nlink, fh.name)
    return info.AllocationSize


def stamp(st):
    require(st.st_dev and st.st_ino and st.st_nlink and st.st_size > 0, "invalid file metadata")
    return f"{st.st_dev:x}:{st.st_ino:x}", st.st_size, st.st_mtime_ns


def measure(stream):
    cache = {}
    checked = set()
    deadline = time.monotonic()
    for i, (p, size, labels) in enumerate(files(), 1):
        if p.parent not in checked:
            for ancestor in p.parents:
                require(not (ancestor.is_symlink() or ancestor.is_junction()), ancestor)
            checked.add(p.parent)
        require(not p.is_symlink(), p)
        with p.open("rb") as fh:
            st = os.fstat(fh.fileno())
            key, n, mtime = stamp(st)
            require(size is None or size == n, p)
            if key not in cache:
                hasher = hashlib.sha256()
                while data := fh.read(512 * 1024):
                    hasher.update(data)
                    now = time.monotonic()
                    deadline = max(deadline, now - 0.12) + len(data) / SPEED
                    if deadline - now > 0.025:
                        time.sleep(deadline - now)
                cache[key] = (n, mtime, hasher.hexdigest(), allocation(fh, st))
            n0, t0, sha, allocated = cache[key]
            require((n0, t0) == (n, mtime) and stamp(p.stat()) == (key, n, mtime), p)
            require(sha == p.stem or labels == ["release"], f"library digest mismatch: {p}")
            stream.write(dump([p.as_posix(), labels, key, n, mtime, st.st_nlink, sha, allocated]) + "\n")
        if i % 5000 == 0:
            stream.flush()
            print(f"{i} paths / {len(cache)} files", flush=True, file=sys.stderr)
    print(f"{i} paths / {len(cache)} files", flush=True, file=sys.stderr)


if __name__ == "__main__":
    os.chdir(ROOT)
    WORK.mkdir(exist_ok=True, parents=True)
    with STAGE.open("x", encoding="utf-8", newline="\n") as stream:
        measure(stream)
