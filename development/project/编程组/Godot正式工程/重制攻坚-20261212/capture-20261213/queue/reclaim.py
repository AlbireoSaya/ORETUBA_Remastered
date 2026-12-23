"""Release only approved scratch media. All checks refer to this run's exact file set."""
import ctypes as C
from ctypes import wintypes as W
import hashlib
import msvcrt
import os
import sys
from pathlib import Path
from contextlib import ExitStack

from deliver import digest, read, require

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "take"))
from media_path import capture_path

kernel = C.WinDLL("kernel32", use_last_error=True)
kernel.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p, W.DWORD, W.DWORD, W.HANDLE]
kernel.CreateFileW.restype = W.HANDLE
kernel.SetFileInformationByHandle.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD]
kernel.CloseHandle.argtypes = [W.HANDLE]


def checked_handle(stack, path, expected, size):
    require(path.resolve() == path and not path.is_symlink(), "Redirected file")
    if not path.exists():
        return None  # A previous release may have been interrupted after one file.
    # GENERIC_READ | DELETE, no sharing, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT.
    handle = kernel.CreateFileW(str(path), 0x80010000, 0, None, 3, 0x00200000, None)
    if handle == W.HANDLE(-1).value:
        raise C.WinError(C.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except BaseException:
        kernel.CloseHandle(handle)
        raise
    stream = stack.enter_context(os.fdopen(fd, "rb"))
    info = os.fstat(fd)
    require(info.st_nlink == 1 and info.st_size == size > 0, "File is linked or size changed")
    require(hashlib.file_digest(stream, "sha256").hexdigest() == expected, "Scratch hash mismatch")
    return handle


def reclaim(root, folder, row, batch):
    name = row["take"]
    take = root / "takes" / name
    require(row.get("owner") == batch and take.resolve() == take and take.parent == root / "takes"
            and not row.get("running") and row["phase"] == "accepted", "Not an approved closed take")
    dest = folder / name
    require(dest.resolve() == dest and digest(dest / "delivery.json") == row["delivery_sha256"]
            and read(dest / "delivery.json") == row["delivery"], "Delivery changed")
    require(digest(take / "receipt.json") == row["receipt_sha256"]
            and digest(take / "encode.json") == row["encode_sha256"], "Receipt changed")
    receipt = read(take / "receipt.json")
    require(receipt["closed"] and receipt["capture_sha256"] and not (take / "STOP").exists(),
            "Take is not sealed")
    files = []
    for entry in row["delivery"]["segments"]:
        movie = dest / entry["path"]
        require(movie.parent == dest and movie.resolve() == movie and movie.stat().st_size == entry["bytes"]
                and digest(movie) == entry["sha256"], "Missing or changed published movie")
        clip = take / "segments" / entry["id"] / "clip.mp4"
        require(clip.parents[2] == take, "Invalid segment path")
        files.append((clip, entry["sha256"], entry["bytes"]))
    require(receipt.get("capture_volume", "X") == row.get("capture_volume", "X"), "Master volume changed")
    master = capture_path(take, receipt, allow_missing=True)
    require(str(master) == row.get("capture_path", str(take / "record.ogv")), "Master path changed")
    files.append((master, receipt["capture_sha256"], receipt["capture_bytes"]))
    with ExitStack() as stack:
        handles = [(checked_handle(stack, *args), args[2]) for args in files]
        # No disposition is set until every present file is exclusively held and rehashed.
        report = root / "reviews" / (name + ".json")
        require(digest(report) == row["review_sha256"] and read(report)["allow_cleanup"] is True,
                "Review changed during verification")
        released = 0
        for handle, size in handles:
            if handle is None:
                continue
            flag = W.BOOL(1)
            if not kernel.SetFileInformationByHandle(handle, 4, C.byref(flag), C.sizeof(flag)):
                raise C.WinError(C.get_last_error())
            released += size
    return released
