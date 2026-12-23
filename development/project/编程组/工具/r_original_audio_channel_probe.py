#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Read-only audio-channel initialization probe for the pinned Lucifen diagnostic copy.

Safety boundary:
- launches the existing diagnostic copy on a private desktop through the existing
  r_private_desktop_process.run_private helper;
- discovers the exact child PID by baseline/difference and cross-checks it against the
  helper's final PID/creation time;
- uses ReadProcessMemory only for 0x531098 (4-byte manager pointer), manager[0]
  (4-byte vtable), manager+0x1F4 (signed 4-byte count), and manager+0x1F8
  (4-byte table pointer);
- records the actual manager[0] vtable value without comparing it to any
  expected address, and never uses that value to gate the +0x1F4/+0x1F8 reads;
- never writes/injects into the target and never terminates the child itself;
- writes only a small receipt plus the existing profile/snapshot evidence under --out.
"""

import argparse
import ctypes
import hashlib
import importlib.util
import json
import math
import os
import struct
import sys
import threading
import time
import traceback
from pathlib import Path

SCHEMA = "lucifen-audio-channel-probe/1"
DEFAULT_GAME_EXE = "工具/lucifen-diagnostic/runtime-20261022-01/ORETUBAR.EXE"
PINNED_SHA256 = "b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33"
PINNED_SIZE = 1363968
MANAGER_PTR_VA = 0x531098
EXPECTED_MODULE_BASE = 0x400000
COUNT_OFFSET = 0x1F4
TABLE_OFFSET = 0x1F8
MAX_DURATION_SECONDS = 300.0
MAX_SAMPLES = 60

_HANDLE = ctypes.c_void_p
_DWORD = ctypes.c_uint32
_BOOL = ctypes.c_int
_LPWSTR = ctypes.c_wchar_p
_SIZE_T = ctypes.c_size_t
_INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class ProbeError(RuntimeError):
    pass


class _FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", _DWORD), ("dwHighDateTime", _DWORD)]


class _PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", _DWORD),
        ("cntUsage", _DWORD),
        ("th32ProcessID", _DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", _DWORD),
        ("cntThreads", _DWORD),
        ("th32ParentProcessID", _DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", _DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


class _MODULEENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", _DWORD),
        ("th32ModuleID", _DWORD),
        ("th32ProcessID", _DWORD),
        ("GlblcntUsage", _DWORD),
        ("ProccntUsage", _DWORD),
        ("modBaseAddr", _HANDLE),
        ("modBaseSize", _DWORD),
        ("hModule", _HANDLE),
        ("szModule", ctypes.c_wchar * 256),
        ("szExePath", ctypes.c_wchar * 260),
    ]


if os.name == "nt":
    DESKTOPENUMPROC = ctypes.WINFUNCTYPE(_BOOL, _LPWSTR, ctypes.c_void_p)
    WNDENUMPROC = ctypes.WINFUNCTYPE(_BOOL, _HANDLE, ctypes.c_void_p)
else:
    DESKTOPENUMPROC = None
    WNDENUMPROC = None

_K32 = None
_U32 = None


def _short(value, limit=200):
    if value is None:
        return None
    return str(value)[:int(limit)]


def _json_text(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _write_json(path, obj):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name("." + p.name + ".tmp")
    tmp.write_text(_json_text(obj) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def _sha256_file(path, chunk=1024 * 1024):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def _find_workspace(start):
    cur = Path(start).resolve()
    for p in (cur,) + tuple(cur.parents):
        if (p / "AGENTS.md").is_file() and (p / "Galgame.md").is_file():
            return p
    raise ProbeError("workspace root (AGENTS.md + Galgame.md) not found above %s" % cur)


def _resolve_for_containment(root, path):
    root = Path(os.path.realpath(str(root)))
    p = Path(os.path.abspath(str(path)))
    anc = p
    tail = []
    while not anc.exists():
        tail.append(anc.name)
        parent = anc.parent
        if parent == anc:
            break
        anc = parent
    real_anc = Path(os.path.realpath(str(anc)))
    for name in reversed(tail):
        real_anc = real_anc / name
    return real_anc


def _is_inside(root, path):
    a = os.path.normcase(os.path.realpath(str(root)))
    b = os.path.normcase(os.path.realpath(str(path)))
    try:
        return os.path.commonpath([a, b]) == a
    except ValueError:
        return False


def _prepare_out(workspace, value):
    p = Path(value)
    if not p.is_absolute():
        p = workspace / p
    p = Path(os.path.abspath(str(p)))
    resolved = _resolve_for_containment(workspace, p)
    if not _is_inside(workspace, resolved):
        raise ProbeError("--out escapes workspace")
    if p == workspace:
        raise ProbeError("--out must be a child directory of the workspace")
    if p.exists():
        if not p.is_dir():
            raise ProbeError("--out exists and is not a directory")
        try:
            if any(p.iterdir()):
                raise ProbeError("--out must be fresh/empty")
        except OSError as e:
            raise ProbeError("cannot inspect --out: %s" % e)
    else:
        try:
            p.mkdir(parents=True, exist_ok=False)
        except OSError as e:
            raise ProbeError("cannot create --out: %s" % e)
    final = p.resolve(strict=True)
    if not _is_inside(workspace, final):
        raise ProbeError("resolved --out escapes workspace")
    if final == workspace:
        raise ProbeError("--out must be a child directory of the workspace")
    return final


def _resolve_game_exe(workspace, value):
    p = Path(value)
    if not p.is_absolute():
        p = workspace / p
    try:
        p = p.resolve(strict=True)
    except OSError as e:
        raise ProbeError("--game-exe inaccessible: %s" % e)
    if not p.is_file():
        raise ProbeError("--game-exe is not a file")
    if not _is_inside(workspace, p):
        raise ProbeError("--game-exe must be inside the workspace")
    if p.stat().st_size != PINNED_SIZE:
        raise ProbeError("--game-exe size does not match pinned diagnostic copy")
    if _sha256_file(p) != PINNED_SHA256:
        raise ProbeError("--game-exe SHA-256 does not match pinned diagnostic copy")
    return p


def _validate_duration(value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        raise ProbeError("--duration-seconds must be a finite positive number")
    if not math.isfinite(v) or v <= 0 or v > MAX_DURATION_SECONDS:
        raise ProbeError("--duration-seconds must be >0 and <=%d" % int(MAX_DURATION_SECONDS))
    return v


def _load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise ProbeError("cannot load module: %s" % path)
    module = importlib.util.module_from_spec(spec)
    old = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = old
    return module


def _find_legacy_launcher(workspace):
    candidates = [
        workspace / "子代理工作区" / "ISSUE-20261011-02" / "r-local-return-and-conditional-20261019" / "assembled" / "lucifen_native_diagnostic_launch.py",
        workspace / "工具" / "lucifen-diagnostic" / "lucifen_native_diagnostic_launch.py",
    ]
    for p in candidates:
        if p.is_file():
            return p.resolve()
    for dp, dn, fn in os.walk(workspace, followlinks=False):
        d = Path(dp)
        try:
            depth = len(d.relative_to(workspace).parts)
        except ValueError:
            depth = 0
        if depth > 8:
            dn[:] = []
            continue
        dn[:] = [x for x in dn if x not in (".git", "node_modules", "__pycache__", "runtime-20261022-01", "backup", "events") and not x.startswith(".")]
        if "lucifen_native_diagnostic_launch.py" in fn:
            return (d / "lucifen_native_diagnostic_launch.py").resolve()
    raise ProbeError("legacy native diagnostic launcher not found")


def _find_private_helper(workspace):
    p = workspace / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具" / "r_private_desktop_process.py"
    if p.is_file():
        return p.resolve()
    for dp, dn, fn in os.walk(workspace, followlinks=False):
        d = Path(dp)
        try:
            depth = len(d.relative_to(workspace).parts)
        except ValueError:
            depth = 0
        if depth > 8:
            dn[:] = []
            continue
        dn[:] = [x for x in dn if x not in (".git", "node_modules", "__pycache__", "runtime-20261022-01", "backup", "events") and not x.startswith(".")]
        if "r_private_desktop_process.py" in fn:
            return (d / "r_private_desktop_process.py").resolve()
    raise ProbeError("private desktop helper not found")


def _load_legacy(workspace):
    p = _find_legacy_launcher(workspace)
    m = _load_module(p, "_lucifen_legacy_launcher")
    for name in ("_backup_profiles", "_snap_all", "_diff_snap", "_reg_snapshot", "_diff_reg"):
        if not callable(getattr(m, name, None)):
            raise ProbeError("legacy launcher missing %s" % name)
    return m


def _load_private_helper(workspace):
    p = _find_private_helper(workspace)
    m = _load_module(p, "_lucifen_private_desktop_helper")
    fn = getattr(m, "run_private", None)
    if not callable(fn):
        raise ProbeError("private desktop helper missing run_private")
    return fn


def _k32():
    global _K32
    if _K32 is None:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.argtypes = [_DWORD, _BOOL, _DWORD]
        k.OpenProcess.restype = _HANDLE
        k.CloseHandle.argtypes = [_HANDLE]
        k.CloseHandle.restype = _BOOL
        k.ReadProcessMemory.argtypes = [_HANDLE, ctypes.c_void_p, ctypes.c_void_p, _SIZE_T, ctypes.POINTER(_SIZE_T)]
        k.ReadProcessMemory.restype = _BOOL
        k.GetProcessTimes.argtypes = [_HANDLE, ctypes.POINTER(_FILETIME), ctypes.POINTER(_FILETIME), ctypes.POINTER(_FILETIME), ctypes.POINTER(_FILETIME)]
        k.GetProcessTimes.restype = _BOOL
        k.QueryFullProcessImageNameW.argtypes = [_HANDLE, _DWORD, _LPWSTR, ctypes.POINTER(_DWORD)]
        k.QueryFullProcessImageNameW.restype = _BOOL
        k.CreateToolhelp32Snapshot.argtypes = [_DWORD, _DWORD]
        k.CreateToolhelp32Snapshot.restype = _HANDLE
        k.Process32FirstW.argtypes = [_HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
        k.Process32FirstW.restype = _BOOL
        k.Process32NextW.argtypes = [_HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
        k.Process32NextW.restype = _BOOL
        k.Module32FirstW.argtypes = [_HANDLE, ctypes.POINTER(_MODULEENTRY32W)]
        k.Module32FirstW.restype = _BOOL
        k.Module32NextW.argtypes = [_HANDLE, ctypes.POINTER(_MODULEENTRY32W)]
        k.Module32NextW.restype = _BOOL
        _K32 = k
    return _K32


def _user32():
    global _U32
    if _U32 is None:
        u = ctypes.WinDLL("user32", use_last_error=True)
        u.GetProcessWindowStation.argtypes = []
        u.GetProcessWindowStation.restype = _HANDLE
        u.EnumDesktopsW.argtypes = [_HANDLE, DESKTOPENUMPROC, ctypes.c_void_p]
        u.EnumDesktopsW.restype = _BOOL
        u.OpenDesktopW.argtypes = [_LPWSTR, _DWORD, _BOOL, _DWORD]
        u.OpenDesktopW.restype = _HANDLE
        u.CloseDesktop.argtypes = [_HANDLE]
        u.CloseDesktop.restype = _BOOL
        u.EnumDesktopWindows.argtypes = [_HANDLE, WNDENUMPROC, ctypes.c_void_p]
        u.EnumDesktopWindows.restype = _BOOL
        u.GetWindowThreadProcessId.argtypes = [_HANDLE, ctypes.POINTER(_DWORD)]
        u.GetWindowThreadProcessId.restype = _DWORD
        u.GetClassNameW.argtypes = [_HANDLE, _LPWSTR, ctypes.c_int]
        u.GetClassNameW.restype = ctypes.c_int
        u.GetWindowTextLengthW.argtypes = [_HANDLE]
        u.GetWindowTextLengthW.restype = ctypes.c_int
        u.GetWindowTextW.argtypes = [_HANDLE, _LPWSTR, ctypes.c_int]
        u.GetWindowTextW.restype = ctypes.c_int
        _U32 = u
    return _U32


def _open_query_process(pid):
    k = _k32()
    for access in (0x1000, 0x0400):
        h = k.OpenProcess(access, 0, int(pid))
        if h:
            return h
    return None


def _process_path(pid):
    k = _k32()
    h = _open_query_process(pid)
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(32768)
        size = _DWORD(len(buf))
        if not k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return None
        return buf.value
    finally:
        k.CloseHandle(h)


def _creation_time_handle(handle):
    k = _k32()
    c = _FILETIME()
    e = _FILETIME()
    kt = _FILETIME()
    u = _FILETIME()
    if not k.GetProcessTimes(handle, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(u)):
        return None
    return (int(c.dwHighDateTime) << 32) | int(c.dwLowDateTime)


def _iter_processes():
    k = _k32()
    h = k.CreateToolhelp32Snapshot(0x00000002, 0)
    if not h or h == _INVALID_HANDLE_VALUE:
        raise OSError(ctypes.get_last_error(), "CreateToolhelp32Snapshot(process) failed")
    try:
        e = _PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k.Process32FirstW(h, ctypes.byref(e))
        while ok:
            yield int(e.th32ProcessID), str(e.szExeFile)
            ok = k.Process32NextW(h, ctypes.byref(e))
    finally:
        k.CloseHandle(h)


def _exact_process_map(exe_path):
    k = _k32()
    target = os.path.normcase(os.path.realpath(str(exe_path)))
    out = {}
    for pid, _name in _iter_processes():
        if pid <= 0:
            continue
        p = _process_path(pid)
        if not p:
            continue
        if os.path.normcase(os.path.realpath(p)) != target:
            continue
        h = _open_query_process(pid)
        if not h:
            continue
        try:
            ct = _creation_time_handle(h)
        finally:
            k.CloseHandle(h)
        out[pid] = ct
    return out


def _open_read_process(pid):
    k = _k32()
    for access in (0x0010 | 0x1000, 0x0010 | 0x0400):
        h = k.OpenProcess(access, 0, int(pid))
        if h:
            return h
    raise OSError(ctypes.get_last_error(), "OpenProcess(PROCESS_VM_READ) failed")


def _module_base(pid, module_name):
    k = _k32()
    h = None
    for _ in range(5):
        h = k.CreateToolhelp32Snapshot(0x00000008 | 0x00000010, int(pid))
        if h and h != _INVALID_HANDLE_VALUE:
            break
        time.sleep(0.1)
    if not h or h == _INVALID_HANDLE_VALUE:
        raise OSError(ctypes.get_last_error(), "CreateToolhelp32Snapshot(module) failed")
    try:
        e = _MODULEENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k.Module32FirstW(h, ctypes.byref(e))
        while ok:
            if str(e.szModule).casefold() == str(module_name).casefold():
                base = int(e.modBaseAddr or 0)
                return base if base else None
            ok = k.Module32NextW(h, ctypes.byref(e))
        return None
    finally:
        k.CloseHandle(h)


def _read_memory(handle, address, size):
    k = _k32()
    buf = (ctypes.c_ubyte * int(size))()
    read = _SIZE_T(0)
    ok = k.ReadProcessMemory(handle, ctypes.c_void_p(int(address)), ctypes.cast(buf, ctypes.c_void_p), int(size), ctypes.byref(read))
    if not ok:
        raise OSError(ctypes.get_last_error(), "ReadProcessMemory failed")
    if int(read.value) != int(size):
        raise OSError(299, "ReadProcessMemory partial copy")
    return bytes(buf)


def _read_u32(handle, address):
    return struct.unpack("<I", _read_memory(handle, address, 4))[0]


def _read_i32(handle, address):
    return struct.unpack("<i", _read_memory(handle, address, 4))[0]


MODAL_TITLE_KEYWORDS = ("dll", "missing", "not found", "cannot find", "見つかりません", "エラー", "error", "コンポーネント")


def _enumerate_windows_for_pid(pid):
    u = _user32()
    result = {"window_count": 0, "modal": None, "detection": "unavailable", "errors": 0}
    winsta = u.GetProcessWindowStation()
    if not winsta:
        result["errors"] = 1
        return result
    names = []

    @DESKTOPENUMPROC
    def enum_desktop(name, _lparam):
        names.append(str(name))
        return True

    ok = u.EnumDesktopsW(winsta, enum_desktop, None)
    if not ok:
        result["errors"] = 1
        return result

    opened = 0
    errors = 0
    target_windows = 0
    modal = False

    for name in names:
        hdesk = u.OpenDesktopW(name, 0, 0, 0x0001 | 0x0040)
        if not hdesk:
            errors += 1
            continue
        opened += 1
        try:
            @WNDENUMPROC
            def enum_window(hwnd, _lparam):
                nonlocal target_windows, modal
                p = _DWORD(0)
                u.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
                if int(p.value) != int(pid):
                    return True
                target_windows += 1
                cls = ctypes.create_unicode_buffer(256)
                n = u.GetClassNameW(hwnd, cls, len(cls))
                cname = cls.value if n > 0 else ""
                if cname == "#32770":
                    modal = True
                else:
                    ln = u.GetWindowTextLengthW(hwnd)
                    if ln > 0:
                        tb = ctypes.create_unicode_buffer(min(int(ln), 512) + 1)
                        u.GetWindowTextW(hwnd, tb, len(tb))
                        title = tb.value.lower()
                        if any(k in title for k in MODAL_TITLE_KEYWORDS):
                            modal = True
                return True

            if not u.EnumDesktopWindows(hdesk, enum_window, None):
                errors += 1
        finally:
            u.CloseDesktop(hdesk)

    result["window_count"] = target_windows
    if modal:
        result["modal"] = True
    elif target_windows > 0:
        result["modal"] = False
    elif opened > 0 and errors == 0:
        result["modal"] = False
    else:
        result["modal"] = None

    if target_windows > 0:
        result["detection"] = "available"
    elif opened > 0 and errors == 0:
        result["detection"] = "available"
    elif opened > 0:
        result["detection"] = "partial"
    else:
        result["detection"] = "unavailable"
    result["errors"] = errors
    return result


def _sample_target(handle, t):
    s = {
        "t": round(float(t), 3),
        "manager": None,
        "vtable": None,
        "count": None,
        "table": None,
        "ok": False,
        "fields_readable": False,
        "valid_semantics": False,
        "note": None,
    }
    try:
        manager = _read_u32(handle, MANAGER_PTR_VA)
        s["manager"] = int(manager)
        if manager == 0:
            s["ok"] = True
            s["note"] = "manager_null"
            return s
        if manager > 0xFFFFFFFF - 4:
            s["note"] = "address_overflow"
            return s

        # The vtable is recorded as the actual value.  It is never compared to
        # a fixed address and never gates the count/table reads below.
        vtable = _read_u32(handle, manager)
        s["vtable"] = int(vtable)

        if manager > 0xFFFFFFFF - TABLE_OFFSET:
            s["note"] = "address_overflow"
            return s
        count = _read_i32(handle, manager + COUNT_OFFSET)
        table = _read_u32(handle, manager + TABLE_OFFSET)
        s["count"] = int(count)
        s["table"] = int(table)
        s["fields_readable"] = True
        s["ok"] = True
        if count < 0:
            s["note"] = "negative_count"
        elif table == 0:
            s["note"] = "table_null"
        else:
            s["valid_semantics"] = True
        return s
    except OSError as e:
        err = int(getattr(e, "winerror", 0) or 0)
        s["note"] = "read_error" if not err else "read_error_%d" % err
        return s
    except Exception:
        s["note"] = "read_error"
        return s


def _compute_stable(samples):
    best = None
    cur = None
    for s in samples:
        if not s.get("valid_semantics"):
            cur = None
            continue
        key = (s.get("manager"), s.get("vtable"), s.get("count"), s.get("table"))
        if cur is not None and cur["key"] == key:
            cur = {"key": key, "count": cur["count"] + 1}
        else:
            cur = {"key": key, "count": 1}
        if best is None or cur["count"] > best["count"]:
            best = {"key": cur["key"], "count": cur["count"]}
    if best is None:
        return None, 0
    stable_count = int(best["count"])
    if stable_count < 2:
        return None, stable_count
    key = best["key"]
    return {
        "manager": key[0],
        "vtable": key[1],
        "count": key[2],
        "table": key[3],
    }, stable_count


_NOTE_REASON = {
    "manager_null": "manager_pointer_null_not_initialized",
    "table_null": "table_pointer_null_not_initialized",
    "negative_count": "negative_signed_count",
    "address_overflow": "manager_address_overflow",
    "read_error": "read_process_memory_failed",
    "module_base_mismatch": "module_base_not_0x400000",
    "module_base_query_failed": "module_base_query_failed",
    "open_process_read_failed": "open_process_read_failed",
}


def _primary_note(samples):
    counts = {}
    for s in samples:
        n = s.get("note")
        if not n:
            continue
        key = "read_error" if str(n).startswith("read_error") else str(n)
        counts[key] = counts.get(key, 0) + 1
    if not counts:
        return None
    return max(counts.items(), key=lambda kv: kv[1])[0]


def _external_summary(backup, profile_changes, registry_changes, error):
    out = {
        "backup": None,
        "profile": None,
        "registry": None,
        "error": error,
    }
    if isinstance(backup, dict):
        out["backup"] = {
            "complete_for_known_scope": bool(backup.get("complete_for_known_scope")),
            "candidate_count": backup.get("candidate_count"),
            "found_count": backup.get("found_count"),
            "backed_up_count": backup.get("backed_up_count"),
            "scope": backup.get("scope"),
        }
    if isinstance(profile_changes, dict):
        added = list(profile_changes.get("added") or [])
        modified = list(profile_changes.get("modified") or [])
        deleted = list(profile_changes.get("deleted") or [])
        preview = []
        for kind, items in (("added", added), ("modified", modified), ("deleted", deleted)):
            for item in items[:4]:
                preview.append("%s:%s" % (kind, _short(item, 120)))
        out["profile"] = {
            "added": len(added),
            "modified": len(modified),
            "deleted": len(deleted),
            "changed_items_total": len(added) + len(modified) + len(deleted),
            "changed_items_preview": preview[:10],
            "truncated": bool(profile_changes.get("truncated")),
            "scope": profile_changes.get("scope"),
            "coverage_limitation": profile_changes.get("coverage_limitation"),
        }
    if isinstance(registry_changes, dict):
        keys = list(registry_changes.get("keys") or [])
        changed = [x.get("key") for x in keys if isinstance(x, dict) and x.get("changed")]
        counts = registry_changes.get("metadata_counts") or {}
        coverage = registry_changes.get("coverage") or {}
        out["registry"] = {
            "keys_checked": counts.get("keys_checked"),
            "keys_changed": counts.get("keys_changed"),
            "keys_found_before": counts.get("keys_found_before"),
            "keys_found_after": counts.get("keys_found_after"),
            "changed_keys_preview": [_short(x, 120) for x in changed[:6]],
            "scope": coverage.get("scope"),
            "limitation": coverage.get("limitation"),
        }
    return out


def run_probe(args):
    if os.name != "nt":
        raise ProbeError("Windows is required")

    workspace = _find_workspace(Path(__file__).resolve().parent)
    out = _prepare_out(workspace, args.out)
    game_exe = _resolve_game_exe(workspace, args.game_exe)
    duration = _validate_duration(args.duration_seconds)

    tmp = out / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    for key in ("TMP", "TEMP", "TMPDIR"):
        os.environ[key] = str(tmp)
    child_env = {"TMP": str(tmp), "TEMP": str(tmp), "TMPDIR": str(tmp)}

    legacy = _load_legacy(workspace)
    helper_run_private = _load_private_helper(workspace)

    backup = legacy._backup_profiles(out)
    _write_json(out / "profile_backup.json", backup)
    if backup.get("complete_for_known_scope") is not True:
        bad = []
        for candidate in backup.get("candidates") or []:
            if candidate.get("error") or (isinstance(candidate.get("backup"), dict) and candidate["backup"].get("truncated")):
                bad.append(str(candidate.get("id", "unknown")))
        raise ProbeError("profile backup incomplete; refusing to launch: %s" % (",".join(bad) or "unknown"))

    runtime = game_exe.parent
    before = legacy._snap_all(runtime)
    reg_before = legacy._reg_snapshot()
    _write_json(out / "profile_before.json", before)
    _write_json(out / "registry_before.json", reg_before)

    try:
        baseline = _exact_process_map(game_exe)
    except Exception as e:
        raise ProbeError("cannot establish exact-EXE process baseline: %s:%s" % (type(e).__name__, e))

    helper_box = {}

    def _helper_worker():
        try:
            helper_box["result"] = helper_run_private([str(game_exe)], str(runtime), child_env, timeout=duration)
        except BaseException as e:
            helper_box["error"] = "%s:%s" % (type(e).__name__, e)
            helper_box["traceback_tail"] = "\n".join(traceback.format_exc().splitlines()[-8:])

    thread = threading.Thread(target=_helper_worker, name="lucifen-private-desktop-helper", daemon=False)
    helper_start = time.monotonic()
    thread.start()

    samples = []
    pid = None
    creation = None
    read_handle = None
    module_base = None
    modal_seen = False
    modal_detection_status = "unavailable"
    modal_checks = 0
    discovery_ambiguous = False
    monitor_error = None
    consecutive_read_errors = 0
    sampling_enabled = True
    sample_interval = max(0.5, min(2.0, duration / 40.0))
    window_interval = max(0.5, min(2.0, duration / 20.0))
    next_sample_at = 0.0
    next_window_at = 0.0
    helper_deadline = helper_start + duration + 30.0

    try:
        while thread.is_alive():
            now = time.monotonic()
            if now > helper_deadline:
                monitor_error = "monitor_safety_deadline"
                break

            if pid is None:
                try:
                    current = _exact_process_map(game_exe)
                except Exception:
                    time.sleep(0.25)
                    continue
                new = []
                for p, ct in current.items():
                    base_ct = baseline.get(p)
                    if base_ct is None:
                        new.append((p, ct))
                    elif ct is not None and base_ct is not None and int(ct) != int(base_ct):
                        new.append((p, ct))
                if len(new) == 1:
                    pid, creation = new[0]
                elif len(new) > 1:
                    discovery_ambiguous = True
                    time.sleep(0.25)
                    continue

            if pid is None:
                time.sleep(0.1)
                continue

            if read_handle is None:
                try:
                    read_handle = _open_read_process(pid)
                except OSError:
                    read_handle = None

            if module_base is None:
                try:
                    mb = _module_base(pid, game_exe.name)
                except OSError:
                    mb = None
                if mb:
                    module_base = int(mb)
                    if module_base != EXPECTED_MODULE_BASE:
                        sampling_enabled = False

            if time.monotonic() >= next_window_at and not modal_seen:
                try:
                    w = _enumerate_windows_for_pid(pid)
                    modal_checks += 1
                    det = w.get("detection")
                    if det == "available":
                        modal_detection_status = "available"
                    elif det == "partial" and modal_detection_status == "unavailable":
                        modal_detection_status = "partial"
                    if w.get("modal") is True:
                        modal_seen = True
                        sampling_enabled = False
                except Exception:
                    pass
                next_window_at = time.monotonic() + window_interval

            can_sample = (
                sampling_enabled
                and read_handle is not None
                and module_base == EXPECTED_MODULE_BASE
                and len(samples) < MAX_SAMPLES
            )
            if can_sample and time.monotonic() >= next_sample_at:
                s = _sample_target(read_handle, time.monotonic() - helper_start)
                samples.append(s)
                next_sample_at = time.monotonic() + sample_interval
                if s.get("ok"):
                    consecutive_read_errors = 0
                else:
                    consecutive_read_errors += 1
                    if consecutive_read_errors >= 3:
                        sampling_enabled = False

            time.sleep(0.1)
    except Exception as e:
        monitor_error = "monitor_exception:%s:%s" % (type(e).__name__, _short(e, 160))
    finally:
        thread.join(timeout=max(30.0, duration + 30.0))
        helper_finished = not thread.is_alive()
        helper_result = helper_box.get("result") if helper_finished else None
        helper_error = helper_box.get("error")
        read_handle_opened = read_handle is not None
        if read_handle is not None:
            try:
                _k32().CloseHandle(read_handle)
            except Exception:
                pass
            read_handle = None

    helper_pid = helper_result.get("pid") if isinstance(helper_result, dict) else None
    helper_creation = helper_result.get("creation_time") if isinstance(helper_result, dict) else None
    reported_pid = int(helper_pid) if isinstance(helper_pid, int) else (int(pid) if pid is not None else None)
    reported_creation = int(helper_creation) if isinstance(helper_creation, int) else (int(creation) if creation is not None else None)
    pid_crosscheck = bool(
        pid is not None
        and helper_pid is not None
        and int(pid) == int(helper_pid)
        and creation is not None
        and helper_creation is not None
        and int(creation) == int(helper_creation)
    )

    cleanup_errors = []
    if isinstance(helper_result, dict):
        cleanup_errors.extend([_short(x, 200) for x in (helper_result.get("errors") or [])][:20])
        cleanup_ok = bool(helper_result.get("cleanup_ok"))
        helper_timed_out = bool(helper_result.get("timed_out"))
        returncode = helper_result.get("returncode")
        desktop_closed = bool(helper_result.get("desktop_closed"))
        launch_error = _short(helper_result.get("launch_error"), 200) if helper_result.get("launch_error") else None
        process_exited_early = bool(not helper_timed_out and returncode is not None)
    else:
        cleanup_ok = False
        helper_timed_out = None
        returncode = None
        desktop_closed = None
        launch_error = None
        process_exited_early = None
        cleanup_errors.append("helper_result_missing")
    if helper_error:
        cleanup_ok = False
        cleanup_errors.append("helper_exception:" + _short(helper_error, 160))
    if not helper_finished:
        cleanup_ok = False
        cleanup_errors.append("helper_thread_not_finished")
    cleanup = {
        "ok": bool(cleanup_ok),
        "helper_finished": bool(helper_finished),
        "helper_timed_out": helper_timed_out,
        "returncode": returncode,
        "desktop_closed": desktop_closed,
        "errors": cleanup_errors[:20],
        "launch_error": launch_error,
        "process_exited_early": process_exited_early,
    }

    external_error = None
    profile_changes = None
    registry_changes = None
    try:
        after = legacy._snap_all(runtime)
        reg_after = legacy._reg_snapshot()
        profile_changes = legacy._diff_snap(before, after)
        registry_changes = legacy._diff_reg(reg_before, reg_after)
        _write_json(out / "profile_after.json", after)
        _write_json(out / "profile_changes.json", profile_changes)
        _write_json(out / "registry_after.json", reg_after)
        _write_json(out / "registry_changes.json", registry_changes)
    except Exception as e:
        external_error = "%s:%s" % (type(e).__name__, _short(e, 160))

    stable_value, stable_count = _compute_stable(samples)
    count_stable = bool(stable_value is not None and stable_count >= 2)
    semantic_valid = any(bool(s.get("valid_semantics")) for s in samples)
    stable_positive = bool(
        stable_value is not None
        and count_stable
        and int(stable_value["count"]) > 0
    )
    reached_valid_startup = bool(
        semantic_valid
        and stable_positive
        and pid_crosscheck
        and not modal_seen
        and not discovery_ambiguous
    )

    if stable_positive and reached_valid_startup:
        observed_count = int(stable_value["count"])
    else:
        observed_count = None
    count_positive = (stable_value["count"] > 0) if stable_value is not None else None

    if modal_seen:
        startup_modal_present = True
    elif modal_checks > 0 and modal_detection_status != "unavailable":
        startup_modal_present = False
    else:
        startup_modal_present = None

    if reached_valid_startup:
        evidence = (
            "manager_nonnull_fields_readable_table_nonnull_"
            "vtable_0x%08X_count_%d_stable"
            % (int(stable_value["vtable"]), int(stable_value["count"]))
        )
        valid_startup_evidence = evidence
    else:
        valid_startup_evidence = None

    primary_reason = None
    if not semantic_valid:
        if module_base is not None and int(module_base) != EXPECTED_MODULE_BASE:
            primary_reason = "module_base_not_0x400000"
        elif pid is not None and module_base is None:
            primary_reason = "module_base_query_failed"
        elif pid is not None and not read_handle_opened:
            primary_reason = "open_process_read_failed"
        else:
            note = _primary_note(samples)
            primary_reason = _NOTE_REASON.get(note, note) if note else "no_valid_memory_sample"

    reasons = []
    if monitor_error:
        reasons.append(_short(monitor_error, 160))
    if helper_error:
        reasons.append("helper_exception")
    if not isinstance(helper_result, dict):
        reasons.append("helper_result_missing")
    elif helper_result.get("launch_error"):
        reasons.append("helper_launch_failed")
    if reported_pid is None:
        reasons.append("exact_exe_process_not_observed")
    elif not pid_crosscheck:
        reasons.append("helper_pid_crosscheck_mismatch")
    if discovery_ambiguous:
        reasons.append("multiple_new_exact_exe_processes")
    if modal_seen:
        reasons.append("startup_modal_detected")
    if not semantic_valid:
        reasons.append(primary_reason or "not_initialized")
    else:
        if not count_stable:
            reasons.append("count_not_stable")
        elif stable_value is not None and stable_value["count"] <= 0:
            reasons.append("count_not_positive")
    if not cleanup["ok"]:
        reasons.append("cleanup_not_confirmed")
    if external_error:
        reasons.append("external_change_snapshot_failed")

    seen = set()
    reasons = [r for r in reasons if not (r in seen or seen.add(r))]
    status = "ok" if not reasons else "inconclusive"

    receipt = {
        "schema": SCHEMA,
        "status": status,
        "pid": reported_pid,
        "creation_time": reported_creation,
        "pid_crosscheck": bool(pid_crosscheck),
        "duration_seconds": float(duration),
        "samples": samples,
        "sample_count": len(samples),
        "stable_value": stable_value,
        "stable_sample_count": int(stable_count),
        "count_stable": bool(count_stable),
        "observed_count": observed_count,
        "count_positive": count_positive,
        "reached_valid_startup": bool(reached_valid_startup),
        "valid_startup_evidence": valid_startup_evidence,
        "startup_modal_present": startup_modal_present,
        "modal_detection": modal_detection_status,
        "cleanup": cleanup,
        "external_changes": _external_summary(backup, profile_changes, registry_changes, external_error),
        "inconclusive_reason": (";".join(reasons[:4]) if reasons else None),
    }
    _write_json(out / "receipt.json", receipt)
    print(_json_text(receipt))

    if status == "ok":
        return 0
    if not cleanup["ok"]:
        return 3
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only Lucifen audio-channel initialization probe")
    parser.add_argument("--out", required=True, help="fresh workspace output directory")
    parser.add_argument("--duration-seconds", type=float, default=20.0, help="bounded run seconds (default 20)")
    parser.add_argument("--game-exe", default=DEFAULT_GAME_EXE, help="pinned diagnostic ORETUBAR.EXE copy")
    args = parser.parse_args(argv)
    try:
        return run_probe(args)
    except ProbeError as e:
        print(json.dumps({"schema": SCHEMA, "status": "error", "error": str(e)}, ensure_ascii=False, sort_keys=True, separators=(",", ":")), file=sys.stderr)
        return 2
    except Exception as e:
        print(json.dumps({
            "schema": SCHEMA,
            "status": "error",
            "error": "%s:%s" % (type(e).__name__, e),
            "traceback_tail": _short(traceback.format_exc(), 1200),
        }, ensure_ascii=False, sort_keys=True, separators=(",", ":")), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
