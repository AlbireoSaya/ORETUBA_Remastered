#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Capture one PNG from an exact owned game HWND on a private or current desktop.

This is a thin window-source helper, not a launcher. It consumes the existing
``private-desktop.json`` sidecar written by the 155 private-desktop launcher,
opens that desktop, verifies the target PID + raw creation FILETIME, selects an
owned top-level HWND, and reads pixels only through that HWND's device context
(PrintWindow -> BitBlt). It never crops the desktop, never enumerates
another application's windows as a fallback, never calls SendInput, never
activates or moves the target, and never starts a game.

The same entrypoint also supports an already-authorized normal-desktop owned
window (``--desktop current``) for runs where the game window is intentionally
on the caller's desktop.

The legacy helpers in ``工具/game-window-capture/`` are intentionally untouched;
their byte-for-byte baseline is in the thread-195 H workspace.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import sys
import time
from ctypes import wintypes as wt
from pathlib import Path

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SYNCHRONIZE = 0x00100000
WAIT_TIMEOUT = 258
DESKTOP_READOBJECTS = 0x0001
DESKTOP_WRITEOBJECTS = 0x0002
DESKTOP_ENUMERATE = 0x0040
DESKTOP_ACCESS = DESKTOP_READOBJECTS | DESKTOP_WRITEOBJECTS | DESKTOP_ENUMERATE
PW_CLIENTONLY = 0x00000001
PW_RENDERFULLCONTENT = 0x00000002
SRCCOPY = 0x00CC0020
DIB_RGB_COLORS = 0
BI_RGB = 0

LRESULT = ctypes.c_ssize_t
WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


class FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wt.DWORD), ("dwHighDateTime", wt.DWORD)]


class RECT(ctypes.Structure):
    _fields_ = [("left", wt.LONG), ("top", wt.LONG),
                ("right", wt.LONG), ("bottom", wt.LONG)]


class POINT(ctypes.Structure):
    _fields_ = [("x", wt.LONG), ("y", wt.LONG)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
        ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
        ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD),
    ]


class RGBQUAD(ctypes.Structure):
    _fields_ = [("rgbBlue", ctypes.c_ubyte), ("rgbGreen", ctypes.c_ubyte),
                ("rgbRed", ctypes.c_ubyte), ("rgbReserved", ctypes.c_ubyte)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", RGBQUAD * 3)]


kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
kernel32.OpenProcess.restype = wt.HANDLE
kernel32.GetProcessTimes.argtypes = [
    wt.HANDLE, ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME),
    ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME),
]
kernel32.GetProcessTimes.restype = wt.BOOL
kernel32.QueryFullProcessImageNameW.argtypes = [
    wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD),
]
kernel32.QueryFullProcessImageNameW.restype = wt.BOOL
kernel32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
kernel32.WaitForSingleObject.restype = wt.DWORD
kernel32.CloseHandle.argtypes = [wt.HANDLE]
kernel32.CloseHandle.restype = wt.BOOL
kernel32.GetCurrentThreadId.restype = wt.DWORD

user32.OpenDesktopW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.BOOL, wt.DWORD]
user32.OpenDesktopW.restype = wt.HANDLE
user32.CloseDesktop.argtypes = [wt.HANDLE]
user32.CloseDesktop.restype = wt.BOOL
user32.SetThreadDesktop.argtypes = [wt.HANDLE]
user32.SetThreadDesktop.restype = wt.BOOL
user32.EnumDesktopWindows.argtypes = [wt.HANDLE, WNDENUMPROC, wt.LPARAM]
user32.EnumDesktopWindows.restype = wt.BOOL
user32.EnumWindows.argtypes = [WNDENUMPROC, wt.LPARAM]
user32.EnumWindows.restype = wt.BOOL
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetWindowThreadProcessId.restype = wt.DWORD
user32.GetClassNameW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.IsWindow.argtypes = [wt.HWND]
user32.IsWindow.restype = wt.BOOL
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.IsWindowVisible.restype = wt.BOOL
user32.IsIconic.argtypes = [wt.HWND]
user32.IsIconic.restype = wt.BOOL
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(RECT)]
user32.GetWindowRect.restype = wt.BOOL
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(RECT)]
user32.GetClientRect.restype = wt.BOOL
user32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(POINT)]
user32.ClientToScreen.restype = wt.BOOL
user32.GetForegroundWindow.restype = wt.HWND
user32.GetWindowDC.argtypes = [wt.HWND]
user32.GetWindowDC.restype = wt.HDC
user32.GetDC.argtypes = [wt.HWND]
user32.GetDC.restype = wt.HDC
user32.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.PrintWindow.argtypes = [wt.HWND, wt.HDC, wt.UINT]
user32.PrintWindow.restype = wt.BOOL

gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
gdi32.CreateCompatibleDC.restype = wt.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wt.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wt.HBITMAP
gdi32.SelectObject.argtypes = [wt.HDC, wt.HGDIOBJ]
gdi32.SelectObject.restype = wt.HGDIOBJ
gdi32.DeleteObject.argtypes = [wt.HGDIOBJ]
gdi32.DeleteObject.restype = wt.BOOL
gdi32.DeleteDC.argtypes = [wt.HDC]
gdi32.DeleteDC.restype = wt.BOOL
gdi32.BitBlt.argtypes = [
    wt.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wt.HDC, ctypes.c_int, ctypes.c_int, wt.DWORD,
]
gdi32.BitBlt.restype = wt.BOOL
gdi32.GetDIBits.argtypes = [
    wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT, ctypes.c_void_p,
    ctypes.POINTER(BITMAPINFO), wt.UINT,
]
gdi32.GetDIBits.restype = ctypes.c_int


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_filetime(value) -> int | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        if text.lower().startswith("0x"):
            parsed = int(text, 16)
        else:
            parsed = int(text, 10)
    except ValueError:
        return None
    return parsed if parsed > 0 else None


def process_filetime(handle) -> int | None:
    created, exited, kernel, user = FILETIME(), FILETIME(), FILETIME(), FILETIME()
    if not kernel32.GetProcessTimes(handle, ctypes.byref(created),
                                    ctypes.byref(exited), ctypes.byref(kernel),
                                    ctypes.byref(user)):
        return None
    return (int(created.dwHighDateTime) << 32) | int(created.dwLowDateTime)


def process_image_path(handle) -> str | None:
    size = wt.DWORD(32768)
    buffer = ctypes.create_unicode_buffer(size.value)
    if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer,
                                               ctypes.byref(size)):
        return None
    return buffer.value


def process_alive(handle) -> bool:
    return kernel32.WaitForSingleObject(handle, 0) == WAIT_TIMEOUT


def path_identity_sha256(path: str) -> str:
    return hashlib.sha256(path.casefold().encode("utf-16le")).hexdigest()


def window_pid(hwnd: int) -> int:
    owner = wt.DWORD(0)
    if not user32.GetWindowThreadProcessId(wt.HWND(hwnd), ctypes.byref(owner)):
        return 0
    return int(owner.value)


def window_class(hwnd: int) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    if not user32.GetClassNameW(wt.HWND(hwnd), buffer, len(buffer)):
        return ""
    return buffer.value


def window_rect(hwnd: int) -> dict | None:
    rect = RECT()
    if not user32.GetWindowRect(wt.HWND(hwnd), ctypes.byref(rect)):
        return None
    return {
        "left": int(rect.left), "top": int(rect.top),
        "right": int(rect.right), "bottom": int(rect.bottom),
        "width": int(rect.right - rect.left),
        "height": int(rect.bottom - rect.top),
    }


def client_rect(hwnd: int) -> dict | None:
    rect, point = RECT(), POINT(0, 0)
    if not user32.GetClientRect(wt.HWND(hwnd), ctypes.byref(rect)):
        return None
    if not user32.ClientToScreen(wt.HWND(hwnd), ctypes.byref(point)):
        return None
    return {
        "left": int(point.x), "top": int(point.y),
        "width": int(rect.right - rect.left),
        "height": int(rect.bottom - rect.top),
    }


def load_sidecar(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)
    if not isinstance(data, dict):
        raise ValueError("sidecar is not a JSON object")
    return data


def sidecar_filetime(sidecar: dict) -> int | None:
    for key in ("creation_filetime_decimal", "creation_filetime_hex",
                "creation_time", "original_creation_filetime_decimal"):
        parsed = parse_filetime(sidecar.get(key))
        if parsed is not None:
            return parsed
    return None


def enumerate_owned_windows(desktop, pid: int, class_filter: str,
                            expected_hwnd: int) -> tuple[list[dict], list[dict]]:
    all_owned: list[dict] = []

    @WNDENUMPROC
    def visit(hwnd, _lparam):
        owner = wt.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if int(owner.value) != int(pid):
            return True
        cls = window_class(int(hwnd))
        rect = window_rect(int(hwnd))
        if rect is None:
            return True
        all_owned.append({
            "hwnd": int(hwnd), "class": cls,
            "visible": bool(user32.IsWindowVisible(hwnd)),
            "iconic": bool(user32.IsIconic(hwnd)),
            "rect": rect,
            "area": max(0, rect["width"]) * max(0, rect["height"]),
        })
        return True

    if desktop is not None:
        user32.EnumDesktopWindows(desktop, visit, 0)
    else:
        user32.EnumWindows(visit, 0)
    matched = []
    for row in all_owned:
        if class_filter and row["class"] != class_filter:
            continue
        if expected_hwnd and row["hwnd"] != expected_hwnd:
            continue
        matched.append(row)
    return matched, all_owned


def choose_window(matched: list[dict], expected_hwnd: int) -> dict | None:
    if not matched:
        return None
    if expected_hwnd:
        for row in matched:
            if row["hwnd"] == expected_hwnd:
                return row
        return None
    usable = [row for row in matched if row["area"] > 0 and not row["iconic"]]
    if not usable:
        usable = [row for row in matched if row["area"] > 0]
    if not usable:
        return None
    usable.sort(key=lambda row: (row["visible"], row["area"]), reverse=True)
    return usable[0]


def pixel_stats(image) -> dict:
    from PIL import ImageStat
    stat = ImageStat.Stat(image)
    width, height = image.size
    sampled = image.resize((32, 32))
    colors = {tuple(pixel) for pixel in sampled.getdata()}
    channel_ranges = [max(pixel[channel] for pixel in sampled.getdata()) -
                      min(pixel[channel] for pixel in sampled.getdata())
                      for channel in range(3)]
    return {
        "width": int(width), "height": int(height),
        "pixel_mean_rgb": [round(float(value), 2) for value in stat.mean[:3]],
        "pixel_stddev_rgb": [round(float(value), 2) for value in stat.stddev[:3]],
        "sampled_distinct_colors": int(len(colors)),
        "sampled_channel_ranges": [int(value) for value in channel_ranges],
        "nonuniform": bool(len(colors) > 1 or max(channel_ranges) > 2),
    }


def capture_attempt(hwnd: int, width: int, height: int, scope: str,
                    method: str) -> tuple[object | None, dict]:
    from PIL import Image
    info = {"method": method, "ok": False, "error": None,
            "width": int(width), "height": int(height)}
    if width <= 0 or height <= 0 or width * height > 40000000:
        info["error"] = "invalid_capture_size"
        return None, info
    hdc = (user32.GetDC(hwnd) if scope == "client"
           else user32.GetWindowDC(hwnd))
    if not hdc:
        info["error"] = "get_dc_failed:%d" % ctypes.get_last_error()
        return None, info
    mdc = bmp = old = None
    try:
        mdc = gdi32.CreateCompatibleDC(hdc)
        bmp = gdi32.CreateCompatibleBitmap(hdc, width, height)
        if not mdc or not bmp:
            info["error"] = "create_compatible_dc_bitmap_failed"
            return None, info
        old = gdi32.SelectObject(mdc, bmp)
        if not old:
            info["error"] = "select_object_failed"
            return None, info
        painted = False
        if method == "printwindow":
            flags = (PW_CLIENTONLY if scope == "client" else 0) | PW_RENDERFULLCONTENT
            painted = bool(user32.PrintWindow(hwnd, mdc, flags))
            info["flags"] = "PW_CLIENTONLY|PW_RENDERFULLCONTENT" if scope == "client" else "PW_RENDERFULLCONTENT"
            if not painted:
                info["fallback"] = "PrintWindow(0)"
                flags = PW_CLIENTONLY if scope == "client" else 0
                painted = bool(user32.PrintWindow(hwnd, mdc, flags))
                info["flags_fallback"] = "PW_CLIENTONLY" if scope == "client" else "0"
        elif method == "bitblt":
            painted = bool(gdi32.BitBlt(mdc, 0, 0, width, height, hdc,
                                        0, 0, SRCCOPY))
        else:
            info["error"] = "unknown_method"
            return None, info
        if not painted:
            info["error"] = "paint_call_returned_false"
            return None, info
        gdi32.SelectObject(mdc, old)
        old = None
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = width
        bmi.bmiHeader.biHeight = -height
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = BI_RGB
        buffer = ctypes.create_string_buffer(width * height * 4)
        scanned = gdi32.GetDIBits(hdc, bmp, 0, height, buffer,
                                  ctypes.byref(bmi), DIB_RGB_COLORS)
        if scanned != height:
            info["error"] = "get_dibits_%d_of_%d" % (scanned, height)
            return None, info
        image = Image.frombuffer("RGBA", (width, height), buffer,
                                 "raw", "BGRA", 0, 1).convert("RGB")
        info["ok"] = True
        return image, info
    except Exception as exc:
        info["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:200])
        return None, info
    finally:
        if old and mdc:
            gdi32.SelectObject(mdc, old)
        if bmp:
            gdi32.DeleteObject(bmp)
        if mdc:
            gdi32.DeleteDC(mdc)
        user32.ReleaseDC(hwnd, hdc)


def capture(hwnd: int, scope: str, method: str) -> tuple[object | None, dict, list[dict]]:
    rect = client_rect(hwnd) if scope == "client" else window_rect(hwnd)
    if rect is None or rect["width"] <= 0 or rect["height"] <= 0:
        return None, {"error": "invalid_target_rect"}, []
    width, height = rect["width"], rect["height"]
    methods = [method] if method != "auto" else ["printwindow", "bitblt"]
    attempts = []
    best = None
    best_info = None
    for candidate in methods:
        image, info = capture_attempt(hwnd, width, height, scope, candidate)
        attempts.append(info)
        if image is None:
            continue
        stats = pixel_stats(image)
        info["pixel_stats"] = stats
        if best is None:
            best, best_info = image, info
        if stats["nonuniform"]:
            return image, info, attempts
    if best is not None:
        return best, best_info, attempts
    return None, {"error": "all_capture_methods_failed"}, attempts


def resolve_identity(args) -> dict:
    sidecar = None
    sidecar_path = Path(args.sidecar).resolve() if args.sidecar else None
    if sidecar_path is not None:
        if not sidecar_path.is_file():
            raise FileNotFoundError("sidecar not found: %s" % sidecar_path)
        sidecar = load_sidecar(sidecar_path)
    desktop_name = args.desktop_name or ""
    desktop_mode = args.desktop
    if sidecar is not None:
        desktop_name = desktop_name or str(sidecar.get("desktop_name") or "")
        desktop_mode = "private" if desktop_mode == "auto" else desktop_mode
    else:
        desktop_mode = "current" if desktop_mode == "auto" else desktop_mode
    sidecar_pid = int(sidecar.get("pid")) if sidecar and sidecar.get("pid") else 0
    if args.pid and sidecar_pid and int(args.pid) != sidecar_pid:
        raise ValueError("explicit --pid does not match sidecar pid")
    pid = args.pid if args.pid else sidecar_pid
    creation = (parse_filetime(args.creation_filetime)
                if args.creation_filetime else None)
    if creation is None and sidecar is not None:
        creation = sidecar_filetime(sidecar)
    sidecar_creation = sidecar_filetime(sidecar) if sidecar is not None else None
    if creation is not None and sidecar_creation is not None and creation != sidecar_creation:
        raise ValueError("explicit --creation-filetime does not match sidecar")
    expected_hwnd = args.hwnd if args.hwnd else 0
    if not expected_hwnd and sidecar is not None and sidecar.get("hwnd"):
        expected_hwnd = int(sidecar["hwnd"])
    return {
        "sidecar": sidecar,
        "sidecar_path": sidecar_path,
        "desktop_mode": desktop_mode,
        "desktop_name": desktop_name,
        "pid": int(pid),
        "creation_filetime": creation,
        "expected_hwnd": int(expected_hwnd),
    }


def make_receipt(identity: dict, args) -> dict:
    return {
        "schema": "owned-game-window-capture/195",
        "status": "pending",
        "capture_local": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "desktop_mode": identity["desktop_mode"],
        "desktop_name": identity["desktop_name"] or None,
        "sidecar_path": str(identity["sidecar_path"]) if identity["sidecar_path"] else None,
        "sidecar_sha256": (sha256_file(identity["sidecar_path"])
                           if identity["sidecar_path"] and identity["sidecar_path"].is_file()
                           else None),
        "pid": identity["pid"],
        "creation_filetime_raw": (str(identity["creation_filetime"])
                                  if identity["creation_filetime"] else None),
        "expected_hwnd": identity["expected_hwnd"] or None,
        "window_class_filter": args.window_class or None,
        "scope": args.scope,
        "requested_method": args.method,
        "method": None,
        "pixel_source": None,
        "desktop_switched": False,
        "desktop_switch_error": None,
        "foreground_match": None,
        "foreground_required": False,
        "occlusion_check": "not_performed",
        "no_desktop_crop": True,
        "no_send_input": True,
        "no_window_activation": True,
        "window_rect": None,
        "client_rect": None,
        "candidates": [],
        "attempts": [],
        "trigger_file": args.trigger_file,
        "trigger_observed": None,
        "trigger_wait_ms": None,
        "image": None,
        "image_quality": None,
         "error": None,
         "elapsed_ms": None,
     }


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def emit(payload: dict) -> None:
    """Best-effort stdout for python.exe; pythonw.exe has no stdout."""
    try:
        print(json.dumps(payload, ensure_ascii=True))
    except Exception:
        pass


def write_failure_receipt(args, status: str, error: str | None,
                          sidecar_path: Path | None) -> None:
    out_dir = (Path(args.run_dir).resolve() if args.run_dir
               else (sidecar_path.parent if sidecar_path else None))
    if out_dir is None:
        return
    path = out_dir / args.receipt_name
    if path.exists():
        return
    try:
        write_json(path, {
            "schema": "owned-game-window-capture/195",
            "status": status,
            "error": error,
            "sidecar_path": str(sidecar_path) if sidecar_path else None,
            "capture_local": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "no_desktop_crop": True,
            "no_send_input": True,
            "no_window_activation": True,
        })
    except Exception:
        pass


def run(args) -> int:
    started = time.monotonic()
    sidecar_path = Path(args.sidecar).resolve() if args.sidecar else None
    if sidecar_path is not None and not sidecar_path.is_file():
        deadline = time.monotonic() + max(0.0, float(args.wait_seconds))
        while not sidecar_path.is_file() and time.monotonic() < deadline:
            time.sleep(0.2)
        if not sidecar_path.is_file():
            write_failure_receipt(args, "sidecar_wait_timeout", None, sidecar_path)
            emit({"schema": "owned-game-window-capture/195",
                  "status": "sidecar_wait_timeout",
                  "sidecar_path": str(sidecar_path)})
            return 2
    try:
        identity = resolve_identity(args)
    except Exception as exc:
        error = "%s: %s" % (type(exc).__name__, str(exc)[:240])
        write_failure_receipt(args, "identity_error", error, sidecar_path)
        emit({"schema": "owned-game-window-capture/195",
              "status": "identity_error",
              "error": error,
              "sidecar_path": str(sidecar_path) if sidecar_path else None})
        return 2
    out_dir = (Path(args.run_dir).resolve() if args.run_dir
               else (identity["sidecar_path"].parent if identity["sidecar_path"]
                     else Path.cwd()))
    out_dir.mkdir(parents=True, exist_ok=True)
    image_path = out_dir / args.out_name
    receipt_path = out_dir / args.receipt_name
    if image_path.exists() or receipt_path.exists():
        emit({"status": "output_exists", "image": str(image_path),
              "receipt": str(receipt_path)})
        return 2
    receipt = make_receipt(identity, args)

    deadline = time.monotonic() + max(0.0, float(args.wait_seconds))
    process = None
    desktop = None
    try:
        while True:
            if identity["sidecar_path"] and not identity["sidecar_path"].is_file():
                if time.monotonic() >= deadline:
                    receipt.update(status="sidecar_wait_timeout")
                    break
                time.sleep(0.2)
                continue
            if identity["pid"] <= 0:
                receipt.update(status="invalid_pid")
                break
            if process is None:
                process = kernel32.OpenProcess(
                    PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE,
                    False, identity["pid"])
                if not process:
                    if time.monotonic() >= deadline:
                        receipt.update(status="open_process_failed",
                                       error=int(ctypes.get_last_error()))
                        break
                    time.sleep(0.2)
                    continue
            if not process_alive(process):
                receipt.update(status="target_exited")
                break
            observed_filetime = process_filetime(process)
            if identity["creation_filetime"] is None:
                identity["creation_filetime"] = observed_filetime
                receipt["creation_filetime_raw"] = str(observed_filetime)
            if observed_filetime != identity["creation_filetime"]:
                receipt.update(status="creation_filetime_mismatch",
                               observed_creation_filetime_raw=str(observed_filetime))
                break
            exe_path = process_image_path(process)
            exe_sha = path_identity_sha256(exe_path) if exe_path else None
            receipt["executable_path_sha256"] = exe_sha
            receipt["executable_name"] = os.path.basename(exe_path) if exe_path else None
            if args.expected_exe:
                if not exe_path or not os.path.normcase(exe_path) == os.path.normcase(args.expected_exe):
                    receipt.update(status="executable_mismatch")
                    break
            if args.expected_exe_path_sha256:
                if exe_sha != args.expected_exe_path_sha256.lower():
                    receipt.update(status="executable_path_hash_mismatch")
                    break

            if desktop is None and identity["desktop_mode"] == "private":
                if not identity["desktop_name"]:
                    receipt.update(status="desktop_name_missing")
                    break
                desktop = user32.OpenDesktopW(
                    identity["desktop_name"], 0, False, DESKTOP_ACCESS)
                if not desktop:
                    if time.monotonic() >= deadline:
                        receipt.update(status="open_desktop_failed",
                                       error=int(ctypes.get_last_error()))
                        break
                    time.sleep(0.2)
                    continue
                ctypes.set_last_error(0)
                if user32.SetThreadDesktop(desktop):
                    receipt["desktop_switched"] = True
                else:
                    receipt["desktop_switch_error"] = int(ctypes.get_last_error())

            matched, all_owned = enumerate_owned_windows(
                desktop, identity["pid"], args.window_class,
                identity["expected_hwnd"])
            receipt["all_owned_window_count"] = len(all_owned)
            receipt["candidates"] = matched
            if not matched:
                if time.monotonic() >= deadline:
                    receipt.update(status="owned_window_not_found")
                    break
                time.sleep(0.2)
                continue
            selected = choose_window(matched, identity["expected_hwnd"])
            if selected is None:
                receipt.update(status="owned_window_ambiguous")
                break
            hwnd = selected["hwnd"]
            receipt["hwnd"] = hwnd
            receipt["window_class"] = selected["class"]
            receipt["window_rect"] = window_rect(hwnd)
            receipt["client_rect"] = client_rect(hwnd)
            receipt["foreground_match"] = int(user32.GetForegroundWindow() or 0) == hwnd
            if selected["iconic"]:
                receipt.update(status="window_minimized")
                break

            if args.trigger_file:
                trigger_path = Path(args.trigger_file).resolve()
                receipt["trigger_file"] = str(trigger_path)
                trigger_started = time.monotonic()
                trigger_ok = True
                while not trigger_path.is_file():
                    if not process_alive(process):
                        receipt.update(status="target_exited_before_trigger")
                        trigger_ok = False
                        break
                    if time.monotonic() >= deadline:
                        receipt.update(status="trigger_wait_timeout")
                        trigger_ok = False
                        break
                    time.sleep(0.1)
                if not trigger_ok:
                    break
                receipt["trigger_observed"] = True
                receipt["trigger_wait_ms"] = round(
                    (time.monotonic() - trigger_started) * 1000)

            image, info, attempts = capture(hwnd, args.scope, args.method)
            receipt["attempts"] = attempts
            if image is None:
                receipt.update(status="window_capture_failed",
                               error=info.get("error"))
                break
            receipt["method"] = info.get("method")
            receipt["capture_flags"] = info.get("flags")
            receipt["pixel_source"] = (
                "explicit HWND device context on %s desktop; no desktop crop"
                % ("private" if identity["desktop_mode"] == "private" else "current"))
            stats = pixel_stats(image)
            receipt["image"] = stats
            receipt["image_quality"] = (
                "nonuniform" if stats["nonuniform"] else "uniform")

            still_same = (
                process_alive(process)
                and process_filetime(process) == identity["creation_filetime"]
                and (not args.expected_exe
                     or os.path.normcase(process_image_path(process) or "")
                     == os.path.normcase(args.expected_exe))
                and (not args.expected_exe_path_sha256
                     or path_identity_sha256(process_image_path(process) or "")
                     == args.expected_exe_path_sha256.lower())
                and bool(user32.IsWindow(hwnd))
                and window_pid(hwnd) == identity["pid"]
                and (not args.window_class or window_class(hwnd) == args.window_class)
            )
            if not still_same:
                receipt.update(status="identity_changed_during_capture")
                break

            image.save(image_path, format="PNG")
            receipt["image"]["path"] = image_path.name
            receipt["image"]["bytes"] = image_path.stat().st_size
            receipt["image"]["sha256"] = sha256_file(image_path)
            receipt["status"] = (
                "captured" if stats["nonuniform"] else "captured_uniform")
            break
    except Exception as exc:
        receipt.update(status="capture_exception",
                       error="%s: %s" % (type(exc).__name__, str(exc)[:240]))
    finally:
        if process is not None:
            kernel32.CloseHandle(process)
        if desktop is not None:
            user32.CloseDesktop(desktop)

    receipt["elapsed_ms"] = round((time.monotonic() - started) * 1000)
    receipt["capture_local"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    try:
        write_json(receipt_path, receipt)
    except FileExistsError:
        pass
    emit(receipt)
    return 0 if receipt["status"] == "captured" else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sidecar", help="existing private-desktop.json")
    parser.add_argument("--desktop", choices=("auto", "private", "current"),
                        default="auto")
    parser.add_argument("--desktop-name")
    parser.add_argument("--pid", type=int, default=0)
    parser.add_argument("--creation-filetime")
    parser.add_argument("--hwnd", type=int, default=0)
    parser.add_argument("--window-class", default="TVPMainWindow")
    parser.add_argument("--expected-exe")
    parser.add_argument("--expected-exe-path-sha256")
    parser.add_argument("--scope", choices=("client", "window"), default="client")
    parser.add_argument("--method", choices=("auto", "printwindow", "bitblt"),
                        default="auto")
    parser.add_argument("--run-dir")
    parser.add_argument("--out-name", default="window-frame.png")
    parser.add_argument("--receipt-name", default="window-capture.json")
    parser.add_argument("--wait-seconds", type=float, default=0.0)
    parser.add_argument("--trigger-file",
                        help="optional one-shot trigger; capture only after it exists")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,120}", args.out_name):
        parser.error("out-name contains unsupported characters")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,120}", args.receipt_name):
        parser.error("receipt-name contains unsupported characters")
    if args.expected_exe_path_sha256 and not re.fullmatch(
            r"[0-9a-fA-F]{64}", args.expected_exe_path_sha256):
        parser.error("expected-exe-path-sha256 must be SHA-256")
    if not args.sidecar and args.pid <= 0:
        parser.error("provide --sidecar or a positive --pid")
    if not args.sidecar and not args.run_dir:
        parser.error("--run-dir is required without --sidecar")
    if args.desktop == "private" and not args.sidecar and not args.desktop_name:
        parser.error("--desktop private requires --sidecar or --desktop-name")
    if args.wait_seconds < 0:
        parser.error("--wait-seconds must be non-negative")
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
