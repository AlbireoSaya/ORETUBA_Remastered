#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Capture the *actual rendered audio* of one authorized Windows process tree.

This is a thin Win32/WASAPI capture client, not a mixer or an audio engine.  It
uses the documented process-loopback path:

    ActivateAudioInterfaceAsync(
        L"VAD\\Process_Loopback",
        IID_IAudioClient,
        AUDIOCLIENT_ACTIVATION_PARAMS{PROCESS_LOOPBACK, INCLUDE_TARGET_PROCESS_TREE, pid})

and writes a bounded 48 kHz / stereo / 16-bit PCM WAV.  It never captures the
default endpoint, never uses system loopback, never changes the default device,
system/session volume or mute, never injects input, and never starts/stops the
target or any user application.

Why this shape
--------------
Microsoft's ApplicationLoopback sample (Windows-classic-samples) is the
reference for the API sequence and the 16-bit PCM initialization.  This host
has no MSVC/Windows SDK build environment, so the same minimal client is
implemented with Python's stdlib ``ctypes`` only.  There is no third-party
runtime dependency and no installed service.  The official sample source and
license are kept beside the task evidence for audit.

The tool is deliberately one-shot: one authorized PID per invocation.  It
emits a machine receipt containing identity, bounds, PCM metrics and hashes,
but never the audio itself and never story material.

Exit codes
----------
0   WAV written; target identity intact for the capture window.
2   usage / invalid argument (including duration or size above the hard cap).
3   target identity or availability failure (not found, creation/image
    mismatch, exited before/during capture).
4   process-loopback interface unavailable or activation/initialization failed.
5   capture/write/runtime failure.

Typical use (the caller supplies a run-specific directory) ::

    python -B -X utf8 capture_ot_process_audio.py ^
      --pid 1234 --creation-filetime 133... ^
      --expected-image tvpwin32.exe ^
      --out D:\\...\\runs\\s01_02a_audio ^
      --duration 3.0 --label s01_02a

The companion 190 evidence tool consumes the result with::

    --audio-wav <wav> --audio-start-unix <capture.audio_start_unix>
"""

from __future__ import annotations

import argparse
import array
import ctypes
import ctypes.wintypes as wt
import datetime as _dt
import hashlib
import json
import math
import os
import re
import sys
import threading
import time
import uuid
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

TOOL_NAME = "capture_ot_process_audio.py"
TOOL_VERSION = "1.0.0"
RECEIPT_SCHEMA = "ot_process_audio_receipt/1"

# Hard bounds.  The requested duration/size may be lower, never higher.
HARD_MAX_SECONDS = 30.0
HARD_MAX_BYTES = 32 * 1024 * 1024
DEFAULT_MAX_BYTES = 16 * 1024 * 1024
MIN_SECONDS = 0.25
MAX_START_WAIT_SECONDS = 300.0

# Fixed capture format.  The official sample also specifies a format instead of
# asking process loopback for a mix format; AUTOCONVERTPCM lets the engine
# resample when the endpoint is not 48 kHz.
SAMPLE_RATE = 48000
CHANNELS = 2
SAMPLE_WIDTH = 2
BITS_PER_SAMPLE = 16
BLOCK_ALIGN = CHANNELS * SAMPLE_WIDTH
BYTES_PER_SECOND = SAMPLE_RATE * BLOCK_ALIGN
SILENCE_FLOOR_DBFS = -60.0
SILENCE_RMS_FRACTION = 0.001
METRIC_WINDOW_SECONDS = 0.05

# Win32 / WASAPI constants.
S_OK = 0
S_FALSE = 1
E_NOINTERFACE = -2147467262  # 0x80004002
RPC_E_CHANGED_MODE = -2147417850  # 0x80010106
COINIT_MULTITHREADED = 0x0
CLSCTX_ALL = 0x17
VT_BLOB = 65
WAVE_FORMAT_PCM = 1
AUDCLNT_SHAREMODE_SHARED = 0
AUDCLNT_STREAMFLAGS_LOOPBACK = 0x00020000
AUDCLNT_STREAMFLAGS_EVENTCALLBACK = 0x00040000
AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM = 0x80000000
AUDCLNT_BUFFERFLAGS_SILENT = 0x00000002
AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK = 1
PROCESS_LOOPBACK_MODE_INCLUDE_TARGET_PROCESS_TREE = 0
VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK = "VAD\\Process_Loopback"

PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SYNCHRONIZE = 0x00100000
TH32CS_SNAPPROCESS = 0x00000002
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
WAIT_OBJECT_0 = 0x00000000
WAIT_TIMEOUT = 0x00000102
WAIT_FAILED = 0xFFFFFFFF
CREATE_NO_WINDOW = 0x08000000
INFINITE = 0xFFFFFFFF

# Windows FILETIME epoch delta (1601-01-01 -> 1970-01-01), in 100 ns ticks.
FILETIME_UNIX_EPOCH_DELTA = 116444736000000000
FILETIME_TICKS_PER_SECOND = 10_000_000

HRESULT = ctypes.c_int32
ULONG = ctypes.c_uint32
DWORD = ctypes.c_uint32
UINT32 = ctypes.c_uint32
UINT64 = ctypes.c_uint64
REFERENCE_TIME = ctypes.c_int64

IID_IAudioClient = uuid.UUID("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2")
IID_IAudioCaptureClient = uuid.UUID("C8ADBD64-E71E-48a0-A4DE-185C395CD317")
IID_IActivateAudioInterfaceCompletionHandler = uuid.UUID("41D949AB-9862-444A-80F6-C261334DA5EB")
IID_IAgileObject = uuid.UUID("94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90")
IID_IUnknown = uuid.UUID("00000000-0000-0000-C000-000000000046")

_QI_OK_BYTES = {
    IID_IUnknown.bytes_le,
    IID_IActivateAudioInterfaceCompletionHandler.bytes_le,
    IID_IAgileObject.bytes_le,
}

_HR_NAMES = {
    0x00000000: "S_OK",
    0x80004001: "E_NOTIMPL",
    0x80004002: "E_NOINTERFACE",
    0x80004005: "E_FAIL",
    0x80070005: "E_ACCESSDENIED",
    0x80070006: "E_HANDLE",
    0x80070057: "E_INVALIDARG",
    0x8007000E: "E_OUTOFMEMORY",
    0x80010106: "RPC_E_CHANGED_MODE",
    0x88890001: "AUDCLNT_E_NOT_INITIALIZED",
    0x88890002: "AUDCLNT_E_ALREADY_INITIALIZED",
    0x88890003: "AUDCLNT_E_WRONG_ENDPOINT_TYPE",
    0x88890004: "AUDCLNT_E_DEVICE_INVALIDATED",
    0x88890005: "AUDCLNT_E_NOT_STOPPED",
    0x88890006: "AUDCLNT_E_BUFFER_TOO_LARGE",
    0x88890007: "AUDCLNT_E_OUT_OF_ORDER",
    0x88890008: "AUDCLNT_E_UNSUPPORTED_FORMAT",
    0x88890009: "AUDCLNT_E_INVALID_SIZE",
    0x8889000A: "AUDCLNT_E_DEVICE_IN_USE",
    0x8889000B: "AUDCLNT_E_BUFFER_OPERATION_PENDING",
    0x8889000C: "AUDCLNT_THREAD_NOT_REGISTERED",
    0x8889000D: "AUDCLNT_E_NO_SINGLE_PROCESS",
}


# ---------------------------------------------------------------------------
# ctypes structures
# ---------------------------------------------------------------------------
class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]

    @classmethod
    def from_uuid(cls, value: uuid.UUID) -> "GUID":
        b = value.bytes_le
        return cls(
            int.from_bytes(b[0:4], "little"),
            int.from_bytes(b[4:6], "little"),
            int.from_bytes(b[6:8], "little"),
            (ctypes.c_ubyte * 8)(*b[8:16]),
        )


class FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", DWORD), ("dwHighDateTime", DWORD)]


class PROPVARIANT_BLOB(ctypes.Structure):
    _fields_ = [("cbSize", ULONG), ("pBlobData", ctypes.POINTER(ctypes.c_ubyte))]


class PROPVARIANT_UNION(ctypes.Union):
    _fields_ = [("blob", PROPVARIANT_BLOB), ("_pad", ctypes.c_ubyte * 16)]


class PROPVARIANT(ctypes.Structure):
    _fields_ = [
        ("vt", ctypes.c_ushort),
        ("wReserved1", ctypes.c_ushort),
        ("wReserved2", ctypes.c_ushort),
        ("wReserved3", ctypes.c_ushort),
        ("u", PROPVARIANT_UNION),
    ]


class AUDIOCLIENT_PROCESS_LOOPBACK_PARAMS(ctypes.Structure):
    _fields_ = [("TargetProcessId", DWORD), ("ProcessLoopbackMode", ctypes.c_int)]


class AUDIOCLIENT_ACTIVATION_PARAMS(ctypes.Structure):
    _fields_ = [
        ("ActivationType", ctypes.c_int),
        ("ProcessLoopbackParams", AUDIOCLIENT_PROCESS_LOOPBACK_PARAMS),
    ]


class WAVEFORMATEX(ctypes.Structure):
    # The Windows header packs WAVEFORMATEX to 1 byte (18 bytes total).
    _pack_ = 1
    _fields_ = [
        ("wFormatTag", ctypes.c_ushort),
        ("nChannels", ctypes.c_ushort),
        ("nSamplesPerSec", DWORD),
        ("nAvgBytesPerSec", DWORD),
        ("nBlockAlign", ctypes.c_ushort),
        ("wBitsPerSample", ctypes.c_ushort),
        ("cbSize", ctypes.c_ushort),
    ]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", DWORD),
        ("cntUsage", DWORD),
        ("th32ProcessID", DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", DWORD),
        ("cntThreads", DWORD),
        ("th32ParentProcessID", DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", DWORD),
        ("szExeFile", wt.WCHAR * 260),
    ]


# ---------------------------------------------------------------------------
# Win32 / COM bindings
# ---------------------------------------------------------------------------
kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)
ole32 = ctypes.WinDLL("ole32.dll", use_last_error=True)
mmdevapi = ctypes.WinDLL("Mmdevapi.dll", use_last_error=True)

OpenProcess = kernel32.OpenProcess
OpenProcess.argtypes = [DWORD, wt.BOOL, DWORD]
OpenProcess.restype = wt.HANDLE

CloseHandle = kernel32.CloseHandle
CloseHandle.argtypes = [wt.HANDLE]
CloseHandle.restype = wt.BOOL

GetProcessTimes = kernel32.GetProcessTimes
GetProcessTimes.argtypes = [wt.HANDLE, ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME),
                            ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME)]
GetProcessTimes.restype = wt.BOOL

QueryFullProcessImageNameW = kernel32.QueryFullProcessImageNameW
QueryFullProcessImageNameW.argtypes = [wt.HANDLE, DWORD, wt.LPWSTR, ctypes.POINTER(DWORD)]
QueryFullProcessImageNameW.restype = wt.BOOL

ProcessIdToSessionId = kernel32.ProcessIdToSessionId
ProcessIdToSessionId.argtypes = [DWORD, ctypes.POINTER(DWORD)]
ProcessIdToSessionId.restype = wt.BOOL

CreateToolhelp32Snapshot = kernel32.CreateToolhelp32Snapshot
CreateToolhelp32Snapshot.argtypes = [DWORD, DWORD]
CreateToolhelp32Snapshot.restype = wt.HANDLE

Process32FirstW = kernel32.Process32FirstW
Process32FirstW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
Process32FirstW.restype = wt.BOOL

Process32NextW = kernel32.Process32NextW
Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
Process32NextW.restype = wt.BOOL

WaitForSingleObject = kernel32.WaitForSingleObject
WaitForSingleObject.argtypes = [wt.HANDLE, DWORD]
WaitForSingleObject.restype = DWORD

CreateEventW = kernel32.CreateEventW
CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
CreateEventW.restype = wt.HANDLE

GetSystemTimeAsFileTime = kernel32.GetSystemTimeAsFileTime
GetSystemTimeAsFileTime.argtypes = [ctypes.POINTER(FILETIME)]
GetSystemTimeAsFileTime.restype = None
_GetSystemTimePreciseAsFileTime = getattr(kernel32, "GetSystemTimePreciseAsFileTime", None)
if _GetSystemTimePreciseAsFileTime is not None:
    _GetSystemTimePreciseAsFileTime.argtypes = [ctypes.POINTER(FILETIME)]
    _GetSystemTimePreciseAsFileTime.restype = None

QueryPerformanceCounter = kernel32.QueryPerformanceCounter
QueryPerformanceCounter.argtypes = [ctypes.POINTER(ctypes.c_int64)]
QueryPerformanceCounter.restype = wt.BOOL
QueryPerformanceFrequency = kernel32.QueryPerformanceFrequency
QueryPerformanceFrequency.argtypes = [ctypes.POINTER(ctypes.c_int64)]
QueryPerformanceFrequency.restype = wt.BOOL

CoInitializeEx = ole32.CoInitializeEx
CoInitializeEx.argtypes = [ctypes.c_void_p, DWORD]
CoInitializeEx.restype = HRESULT
CoUninitialize = ole32.CoUninitialize
CoUninitialize.argtypes = []
CoUninitialize.restype = None

ActivateAudioInterfaceAsync = getattr(mmdevapi, "ActivateAudioInterfaceAsync", None)
if ActivateAudioInterfaceAsync is not None:
    ActivateAudioInterfaceAsync.argtypes = [
        wt.LPCWSTR,
        ctypes.POINTER(GUID),
        ctypes.POINTER(PROPVARIANT),
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    ActivateAudioInterfaceAsync.restype = HRESULT


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def hr_text(hr: int) -> str:
    code = int(hr) & 0xFFFFFFFF
    name = _HR_NAMES.get(code)
    return f"0x{code:08X}" + (f" ({name})" if name else "")


def win_error_text(code: int) -> str:
    if not code:
        return ""
    try:
        return ctypes.FormatError(code).strip()
    except Exception:
        return f"winerror {code}"


def utc_now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def filetime_to_int(ft: FILETIME) -> int:
    return (int(ft.dwHighDateTime) << 32) | int(ft.dwLowDateTime)


def filetime_to_epoch(ft: int) -> float:
    return (int(ft) - FILETIME_UNIX_EPOCH_DELTA) / float(FILETIME_TICKS_PER_SECOND)


def epoch_to_filetime(epoch: float) -> int:
    return int(round((float(epoch) + FILETIME_UNIX_EPOCH_DELTA / FILETIME_TICKS_PER_SECOND)
                     * FILETIME_TICKS_PER_SECOND))


def now_filetime() -> int:
    ft = FILETIME()
    if _GetSystemTimePreciseAsFileTime is not None:
        _GetSystemTimePreciseAsFileTime(ctypes.byref(ft))
    else:
        GetSystemTimeAsFileTime(ctypes.byref(ft))
    return filetime_to_int(ft)


def now_epoch() -> float:
    return filetime_to_epoch(now_filetime())


def now_qpc() -> Tuple[int, int]:
    freq = ctypes.c_int64(0)
    QueryPerformanceFrequency(ctypes.byref(freq))
    counter = ctypes.c_int64(0)
    QueryPerformanceCounter(ctypes.byref(counter))
    return int(counter.value), int(freq.value)


def sanitize_label(label: str) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", (label or "").strip())
    s = s.strip("._-")[:48]
    return s or "capture"


def unique_path(directory: Path, stem: str, suffix: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    candidate = directory / f"{stem}{suffix}"
    if not candidate.exists():
        return candidate
    for i in range(2, 1000):
        candidate = directory / f"{stem}-{i:02d}{suffix}"
        if not candidate.exists():
            return candidate
    raise RuntimeError(f"could not find a free name for {stem}{suffix} in {directory}")


def image_matches(actual: str, expected: str) -> bool:
    if not expected:
        return True
    actual_n = os.path.normcase(os.path.normpath(actual or ""))
    expected_n = os.path.normcase(os.path.normpath(expected))
    if ("\\" in expected) or ("/" in expected):
        return actual_n == expected_n
    return os.path.basename(actual_n) == expected_n


def format_hresult_message(hr: int) -> str:
    """Best-effort system message for an HRESULT, without leaking anything."""
    if not hr:
        return "S_OK"
    try:
        flags = 0x00001000 | 0x00000200 | 0x00000100  # SYSTEM | IGNORE_INSERTS | ALLOCATE_BUFFER
        buf = ctypes.c_void_p(0)
        fn = kernel32.FormatMessageW
        fn.argtypes = [DWORD, ctypes.c_void_p, DWORD, DWORD,
                       ctypes.POINTER(ctypes.c_void_p), DWORD, ctypes.c_void_p]
        fn.restype = DWORD
        n = fn(flags, None, int(hr), 0, ctypes.byref(buf), 0, None)
        if n and buf.value:
            try:
                return ctypes.wstring_at(buf.value).strip()
            finally:
                kernel32.LocalFree(buf)
    except Exception:
        pass
    return hr_text(hr)


# ---------------------------------------------------------------------------
# COM helpers
# ---------------------------------------------------------------------------
QI_FN = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, ctypes.POINTER(GUID),
                           ctypes.POINTER(ctypes.c_void_p))
AR_FN = ctypes.WINFUNCTYPE(ULONG, ctypes.c_void_p)
AC_FN = ctypes.WINFUNCTYPE(HRESULT, ctypes.c_void_p, ctypes.c_void_p)


class _HandlerVtbl(ctypes.Structure):
    _fields_ = [
        ("QueryInterface", QI_FN),
        ("AddRef", AR_FN),
        ("Release", AR_FN),
        ("ActivateCompleted", AC_FN),
    ]


class _Handler(ctypes.Structure):
    _fields_ = [("lpVtbl", ctypes.POINTER(_HandlerVtbl))]


class _ActivationState:
    def __init__(self) -> None:
        self.event = threading.Event()
        self.op: Optional[ctypes.c_void_p] = None
        self.qi_seen: List[str] = []


def _make_handler(state: _ActivationState):
    """Create a minimal IActivateAudioInterfaceCompletionHandler COM object.

    The object is agile (IAgileObject) because the async activation callback is
    delivered on an MTA thread.  AddRef/Release intentionally keep the Python
    object alive; it is owned by the caller for the whole capture.
    """
    @QI_FN
    def query_interface(this, riid, ppv):  # noqa: ANN001
        raw = ctypes.string_at(riid, 16)
        state.qi_seen.append(uuid.UUID(bytes_le=raw).hex)
        if raw in _QI_OK_BYTES:
            ppv[0] = this
            return S_OK
        ppv[0] = None
        return E_NOINTERFACE

    @AR_FN
    def addref(this):  # noqa: ANN001
        return 1

    @AR_FN
    def release(this):  # noqa: ANN001
        return 1

    @AC_FN
    def completed(this, operation):  # noqa: ANN001
        state.op = ctypes.c_void_p(operation)
        state.event.set()
        return S_OK

    vtbl = _HandlerVtbl(query_interface, addref, release, completed)
    obj = _Handler(ctypes.pointer(vtbl))
    return vtbl, obj


def _vtable_fn(ptr, index: int, restype, *argtypes):
    if isinstance(ptr, int):
        ptr = ctypes.c_void_p(ptr)
    vtable = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    prototype = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
    return prototype(vtable[index])


def _com_release(ptr) -> None:
    if not ptr:
        return
    try:
        _vtable_fn(ptr, 2, ULONG)(ptr)
    except Exception:
        pass


def _com_qI(ptr, iid: uuid.UUID) -> Tuple[int, ctypes.c_void_p]:
    out = ctypes.c_void_p(0)
    hr = _vtable_fn(ptr, 0, HRESULT, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(
        ptr, ctypes.byref(GUID.from_uuid(iid)), ctypes.byref(out)
    )
    return int(hr), out


# ---------------------------------------------------------------------------
# Target identity
# ---------------------------------------------------------------------------
class TargetError(Exception):
    def __init__(self, reason: str, message: str, *, winerror: int = 0) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message
        self.winerror = int(winerror or 0)


class CaptureError(Exception):
    def __init__(self, reason: str, message: str, exit_code: int = 5, *,
                 hresult: Optional[int] = None) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message
        self.exit_code = int(exit_code)
        self.hresult = None if hresult is None else int(hresult)


@dataclass
class ProcessIdentity:
    pid: int
    creation_filetime: int
    creation_epoch: float
    image_path: str
    image_name: str
    session_id: int
    alive: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "pid": int(self.pid),
            "creation_filetime_100ns": int(self.creation_filetime),
            "creation_filetime_hex": f"0x{self.creation_filetime:016X}",
            "creation_epoch": round(float(self.creation_epoch), 6),
            "creation_utc": _dt.datetime.fromtimestamp(
                self.creation_epoch, _dt.timezone.utc
            ).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "image_path": self.image_path,
            "image_name": self.image_name,
            "session_id": int(self.session_id),
            "alive": bool(self.alive),
        }


def _open_process(pid: int) -> Tuple[Any, int]:
    last_err = 0
    for rights in (
        PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE,
        PROCESS_QUERY_INFORMATION | SYNCHRONIZE,
    ):
        handle = OpenProcess(rights, False, int(pid))
        if handle:
            return handle, 0
        last_err = ctypes.get_last_error()
        if last_err not in (5, 87, 2):
            break
        if last_err != 5:
            break  # 87/2 means the PID is gone; do not retry a broader right
    if last_err in (2, 87):
        raise TargetError(
            "target_not_found",
            f"OpenProcess({pid}) failed: no such process ({win_error_text(last_err) or last_err})",
            winerror=last_err,
        )
    if last_err == 5:
        raise TargetError(
            "target_access_denied",
            f"OpenProcess({pid}) failed: access denied; run with the same integrity/user as the target",
            winerror=last_err,
        )
    raise TargetError(
        "target_open_failed",
        f"OpenProcess({pid}) failed: {win_error_text(last_err) or last_err}",
        winerror=last_err,
    )


def _identity_from_handle(pid: int, handle) -> ProcessIdentity:
    created = FILETIME()
    exited = FILETIME()
    kernel = FILETIME()
    user = FILETIME()
    if not GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited),
                           ctypes.byref(kernel), ctypes.byref(user)):
        err = ctypes.get_last_error()
        raise TargetError(
            "target_times_failed",
            f"GetProcessTimes({pid}) failed: {win_error_text(err) or err}",
            winerror=err,
        )
    creation = filetime_to_int(created)

    image_path = ""
    buf = ctypes.create_unicode_buffer(32768)
    size = DWORD(len(buf))
    if QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
        image_path = buf.value
    image_name = os.path.basename(image_path) if image_path else ""

    session = DWORD(0)
    if not ProcessIdToSessionId(pid, ctypes.byref(session)):
        session.value = 0xFFFFFFFF

    rc = WaitForSingleObject(handle, 0)
    alive = rc == WAIT_TIMEOUT
    return ProcessIdentity(
        pid=int(pid),
        creation_filetime=int(creation),
        creation_epoch=filetime_to_epoch(creation),
        image_path=image_path,
        image_name=image_name,
        session_id=int(session.value),
        alive=bool(alive),
    )


def query_process_identity(pid: int) -> ProcessIdentity:
    handle, _ = _open_process(pid)
    try:
        return _identity_from_handle(pid, handle)
    finally:
        CloseHandle(handle)


def process_is_alive(handle) -> Optional[bool]:
    """Return True/False, or None if the wait itself failed."""
    rc = WaitForSingleObject(handle, 0)
    if rc == WAIT_TIMEOUT:
        return True
    if rc == WAIT_OBJECT_0:
        return False
    return None


def process_tree_pids(root_pid: int, limit: int = 512) -> List[int]:
    """Best-effort snapshot of root_pid plus descendants (Toolhelp32)."""
    snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or int(snap) == int(INVALID_HANDLE_VALUE or 0):
        return [int(root_pid)]
    parent_of: Dict[int, int] = {}
    children: Dict[int, List[int]] = {}
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            pid = int(entry.th32ProcessID)
            ppid = int(entry.th32ParentProcessID)
            parent_of[pid] = ppid
            children.setdefault(ppid, []).append(pid)
            ok = Process32NextW(snap, ctypes.byref(entry))
    finally:
        CloseHandle(snap)
    out: List[int] = []
    queue = [int(root_pid)]
    seen = set()
    while queue and len(out) < limit:
        pid = queue.pop(0)
        if pid in seen:
            continue
        seen.add(pid)
        out.append(pid)
        queue.extend(children.get(pid, []))
    if int(root_pid) not in out:
        out.insert(0, int(root_pid))
    return out[:limit]


def helper_in_pid_set(pid_set: List[int]) -> bool:
    return int(os.getpid()) in {int(x) for x in pid_set}


# ---------------------------------------------------------------------------
# Audio capture
# ---------------------------------------------------------------------------
@dataclass
class CaptureRequest:
    pid: int
    creation_filetime: int
    identity_pinned: bool
    expected_image: str
    out_wav: Path
    duration_s: float
    max_bytes: int
    start_at_unix: float
    label: str


@dataclass
class CaptureOutcome:
    ok: bool
    exit_code: int
    reason: str
    target: Dict[str, Any] = field(default_factory=dict)
    capture: Dict[str, Any] = field(default_factory=dict)
    audio: Dict[str, Any] = field(default_factory=dict)
    isolation: Dict[str, Any] = field(default_factory=dict)
    helper: Dict[str, Any] = field(default_factory=dict)
    checks: Dict[str, Any] = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


def _drain_packets(capture_client, data: bytearray, max_bytes: int,
                   counters: Dict[str, Any], now_fn) -> Tuple[str, Optional[str]]:
    """Drain all currently available packets.

    Returns (stop_reason, error_message).  stop_reason is '' to continue,
    'size_cap' or 'capture_error' to stop.
    """
    get_next = _vtable_fn(capture_client, 5, HRESULT, ctypes.POINTER(UINT32))
    get_buffer = _vtable_fn(
        capture_client, 3, HRESULT,
        ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(UINT32), ctypes.POINTER(DWORD),
        ctypes.POINTER(UINT64), ctypes.POINTER(UINT64),
    )
    release_buffer = _vtable_fn(capture_client, 4, HRESULT, UINT32)

    while True:
        frames_available = UINT32(0)
        hr = get_next(capture_client, ctypes.byref(frames_available))
        if hr < 0:
            return "capture_error", f"GetNextPacketSize failed: {hr_text(hr)}"
        if frames_available.value == 0:
            return "", None

        data_ptr = ctypes.c_void_p(0)
        frames = UINT32(0)
        flags = DWORD(0)
        device_pos = UINT64(0)
        qpc_pos = UINT64(0)
        hr = get_buffer(capture_client, ctypes.byref(data_ptr), ctypes.byref(frames),
                        ctypes.byref(flags), ctypes.byref(device_pos), ctypes.byref(qpc_pos))
        if hr < 0:
            return "capture_error", f"GetBuffer failed: {hr_text(hr)}"

        nbytes = int(frames.value) * BLOCK_ALIGN
        room = int(max_bytes) - len(data)
        if nbytes > room:
            nbytes = max(0, room - (room % BLOCK_ALIGN))
        if nbytes > 0:
            if (flags.value & AUDCLNT_BUFFERFLAGS_SILENT) or not data_ptr.value:
                data.extend(b"\x00" * nbytes)
                counters["silent_packets"] = int(counters.get("silent_packets", 0)) + 1
            else:
                data.extend(ctypes.string_at(data_ptr, nbytes))
            counters["packets"] = int(counters.get("packets", 0)) + 1
            counters["frames"] = int(counters.get("frames", 0)) + nbytes // BLOCK_ALIGN
            if not counters.get("first_packet_unix"):
                counters["first_packet_unix"] = now_fn()
            counters["last_packet_unix"] = now_fn()

        release_buffer(capture_client, frames.value)

        if len(data) >= int(max_bytes):
            return "size_cap", None
        if nbytes < int(frames.value) * BLOCK_ALIGN:
            return "size_cap", None


def capture_worker(req: CaptureRequest, state: Dict[str, Any]) -> CaptureOutcome:
    outcome = CaptureOutcome(ok=False, exit_code=5, reason="capture_error")
    outcome.helper = helper_identity()
    data = bytearray()
    counters: Dict[str, Any] = {
        "packets": 0, "silent_packets": 0, "frames": 0,
        "first_packet_unix": 0.0, "last_packet_unix": 0.0,
    }
    stop_reason = "duration"
    target_exited = False
    target_alive_at_end: Optional[bool] = None
    identity_changed = False
    capture_error = ""
    started = False
    start_call_unix = 0.0
    start_return_unix = 0.0
    activation_unix = 0.0
    activation_request_unix = 0.0
    start_requested_unix = float(req.start_at_unix or 0.0)
    start_lateness_s = 0.0
    qpc_counter = 0
    qpc_freq = 0
    hproc = None
    client = None
    capture_client = None
    event = None
    activate_op = None
    handler_refs = None
    co_initialized = False
    process_tree: List[int] = []
    ident: Optional[ProcessIdentity] = None

    def now_ep() -> float:
        return now_epoch()

    try:
        state["phase"] = "coinitialize"
        hr = int(CoInitializeEx(None, COINIT_MULTITHREADED))
        if hr in (S_OK, S_FALSE):
            co_initialized = True
        else:
            raise CaptureError("coinitialize_failed", f"CoInitializeEx failed: {hr_text(hr)}", 4, hresult=hr)

        state["phase"] = "target_identity"
        hproc, _ = _open_process(req.pid)
        ident = _identity_from_handle(req.pid, hproc)
        outcome.target = ident.to_dict()
        outcome.target["identity_pinned_by_caller"] = bool(req.identity_pinned)
        outcome.target["identity_verified"] = (
            int(ident.creation_filetime) == int(req.creation_filetime)
            and image_matches(ident.image_path, req.expected_image)
        )
        if int(ident.creation_filetime) != int(req.creation_filetime):
            raise TargetError(
                "target_creation_mismatch",
                "target creation time changed or does not match the pinned value "
                f"(expected {req.creation_filetime}, observed {ident.creation_filetime})",
            )
        if not image_matches(ident.image_path, req.expected_image):
            raise TargetError(
                "target_image_mismatch",
                f"target image {ident.image_path!r} does not match expected {req.expected_image!r}",
            )
        if not ident.alive:
            raise TargetError("target_not_found", f"target PID {req.pid} is not running")

        process_tree = process_tree_pids(req.pid)
        outcome.target["tree_snapshot_at_start"] = {
            "count": len(process_tree),
            "pids": process_tree[:64],
            "truncated": len(process_tree) > 64,
            "source": "Toolhelp32 snapshot at capture start",
        }
        outcome.target["helper_in_target_tree"] = helper_in_pid_set(process_tree)
        if outcome.target["helper_in_target_tree"]:
            outcome.warnings.append(
                "the capture helper itself is inside the target process tree; "
                "include-tree capture will include the (silent) helper process"
            )

        state["phase"] = "activation"
        activation_request_unix = now_ep()
        activation_state = _ActivationState()
        handler_refs = _make_handler(activation_state)
        params = AUDIOCLIENT_ACTIVATION_PARAMS()
        params.ActivationType = AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK
        params.ProcessLoopbackParams.TargetProcessId = DWORD(req.pid)
        params.ProcessLoopbackParams.ProcessLoopbackMode = PROCESS_LOOPBACK_MODE_INCLUDE_TARGET_PROCESS_TREE
        pv = PROPVARIANT()
        pv.vt = VT_BLOB
        pv.u.blob.cbSize = ctypes.sizeof(params)
        pv.u.blob.pBlobData = ctypes.cast(ctypes.byref(params), ctypes.POINTER(ctypes.c_ubyte))
        iid_client = GUID.from_uuid(IID_IAudioClient)
        activate_op = ctypes.c_void_p(0)
        hr = int(ActivateAudioInterfaceAsync(
            VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK,
            ctypes.byref(iid_client),
            ctypes.byref(pv),
            ctypes.cast(ctypes.byref(handler_refs[1]), ctypes.c_void_p),
            ctypes.byref(activate_op),
        ))
        if hr < 0:
            raise CaptureError("activation_call_failed",
                               f"ActivateAudioInterfaceAsync failed: {hr_text(hr)} {format_hresult_message(hr)}",
                               4, hresult=hr)
        if not activation_state.event.wait(5.0):
            raise CaptureError("activation_timeout", "activation callback did not arrive within 5 s", 4)
        if not activation_state.op:
            raise CaptureError("activation_no_operation", "activation callback had no operation pointer", 4)

        act_hr = HRESULT(0)
        punk = ctypes.c_void_p(0)
        hr = int(_vtable_fn(activation_state.op, 3, HRESULT,
                            ctypes.POINTER(HRESULT), ctypes.POINTER(ctypes.c_void_p))(
            activation_state.op, ctypes.byref(act_hr), ctypes.byref(punk)))
        if hr < 0:
            raise CaptureError("get_activate_result_failed",
                               f"GetActivateResult failed: {hr_text(hr)}", 4, hresult=hr)
        if int(act_hr.value) < 0:
            raise CaptureError("activation_rejected",
                               f"process-loopback activation returned {hr_text(act_hr.value)} "
                               f"{format_hresult_message(act_hr.value)}",
                               4, hresult=int(act_hr.value))
        if not punk.value:
            raise CaptureError("activation_no_client", "activation returned no IAudioClient pointer", 4)
        hr, client = _com_qI(punk, IID_IAudioClient)
        _com_release(punk)
        _com_release(activation_state.op)
        activation_state.op = None
        activate_op = None
        if hr < 0 or not client.value:
            raise CaptureError("audio_client_qi_failed",
                               f"QueryInterface(IAudioClient) failed: {hr_text(hr)}", 4, hresult=hr)
        activation_unix = now_ep()

        state["phase"] = "initialize"
        fmt = WAVEFORMATEX()
        fmt.wFormatTag = WAVE_FORMAT_PCM
        fmt.nChannels = CHANNELS
        fmt.nSamplesPerSec = SAMPLE_RATE
        fmt.wBitsPerSample = BITS_PER_SAMPLE
        fmt.nBlockAlign = BLOCK_ALIGN
        fmt.nAvgBytesPerSec = BYTES_PER_SECOND
        fmt.cbSize = 0
        hr = int(_vtable_fn(client, 3, HRESULT, ctypes.c_int, DWORD, REFERENCE_TIME,
                            REFERENCE_TIME, ctypes.POINTER(WAVEFORMATEX),
                            ctypes.POINTER(GUID))(
            client,
            AUDCLNT_SHAREMODE_SHARED,
            AUDCLNT_STREAMFLAGS_LOOPBACK | AUDCLNT_STREAMFLAGS_EVENTCALLBACK | AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM,
            0, 0, ctypes.byref(fmt), None))
        if hr < 0:
            raise CaptureError("initialize_failed",
                               f"IAudioClient::Initialize failed: {hr_text(hr)} {format_hresult_message(hr)}",
                               4, hresult=hr)

        capture_client = ctypes.c_void_p(0)
        iid_capture = GUID.from_uuid(IID_IAudioCaptureClient)
        hr = int(_vtable_fn(client, 14, HRESULT, ctypes.POINTER(GUID),
                            ctypes.POINTER(ctypes.c_void_p))(
            client, ctypes.byref(iid_capture), ctypes.byref(capture_client)))
        if hr < 0 or not capture_client.value:
            raise CaptureError("getservice_failed",
                               f"IAudioClient::GetService(IAudioCaptureClient) failed: {hr_text(hr)}",
                               4, hresult=hr)

        event = CreateEventW(None, False, False, None)
        if not event:
            err = ctypes.get_last_error()
            raise CaptureError("event_create_failed",
                               f"CreateEventW failed: {win_error_text(err) or err}", 5)
        hr = int(_vtable_fn(client, 13, HRESULT, ctypes.c_void_p)(client, event))
        if hr < 0:
            raise CaptureError("set_event_handle_failed",
                               f"IAudioClient::SetEventHandle failed: {hr_text(hr)}", 4, hresult=hr)

        # Optional scheduling: activation/initialization is done first so Start
        # happens close to the requested epoch.  The target handle is checked
        # while waiting; a dead target cannot be "started".
        if start_requested_unix > 0:
            state["phase"] = "waiting_start"
            while True:
                remaining = start_requested_unix - now_ep()
                if remaining <= 0:
                    break
                if remaining > MAX_START_WAIT_SECONDS + 1.0:
                    raise CaptureError("start_wait_too_long",
                                       f"requested start is {remaining:.1f}s away "
                                       f"(max {MAX_START_WAIT_SECONDS:.0f}s)", 2)
                alive = process_is_alive(hproc)
                if alive is False:
                    raise TargetError("target_exited_before_start",
                                      "target exited while waiting for the requested start epoch")
                if alive is None:
                    raise TargetError("target_wait_failed", "WaitForSingleObject on target failed")
                time.sleep(min(0.1, max(0.001, remaining)))

        state["phase"] = "starting"
        start_call_unix = now_ep()
        qpc_counter, qpc_freq = now_qpc()
        hr = int(_vtable_fn(client, 10, HRESULT)(client))
        start_return_unix = now_ep()
        if hr < 0:
            raise CaptureError("start_failed",
                               f"IAudioClient::Start failed: {hr_text(hr)}", 4, hresult=hr)
        started = True
        if start_requested_unix > 0:
            start_lateness_s = max(0.0, start_call_unix - start_requested_unix)

        state["phase"] = "capturing"
        loop_deadline = time.monotonic() + float(req.duration_s)
        next_identity_check = time.monotonic() + 0.1
        while True:
            loop_now = time.monotonic()
            if loop_now >= loop_deadline:
                stop_reason = "duration"
                break
            if len(data) >= int(req.max_bytes):
                stop_reason = "size_cap"
                break
            if loop_now >= next_identity_check:
                alive = process_is_alive(hproc)
                if alive is False:
                    target_exited = True
                    stop_reason = "target_exited"
                    break
                if alive is None:
                    capture_error = "WaitForSingleObject on target failed"
                    stop_reason = "capture_error"
                    break
                next_identity_check = loop_now + 0.1

            rc = int(WaitForSingleObject(event, 100))
            if rc == WAIT_OBJECT_0:
                reason, err = _drain_packets(capture_client, data, int(req.max_bytes),
                                             counters, now_ep)
                if err:
                    capture_error = err
                    stop_reason = "capture_error"
                    break
                if reason:
                    stop_reason = reason
                    break
            elif rc == WAIT_FAILED:
                capture_error = f"WaitForSingleObject(event) failed: {ctypes.get_last_error()}"
                stop_reason = "capture_error"
                break
            # WAIT_TIMEOUT: loop and re-check the wall deadline / target.

        state["phase"] = "stopping"
        if started:
            stop_hr = int(_vtable_fn(client, 11, HRESULT)(client))
            if stop_hr < 0:
                outcome.warnings.append(f"IAudioClient::Stop returned {hr_text(stop_hr)}")
            started = False

        target_alive_at_end = process_is_alive(hproc)
        if target_alive_at_end is False and stop_reason != "target_exited":
            outcome.warnings.append(
                "target exited after the capture window but before the final identity check"
            )

        state["phase"] = "writing_wav"
        wav_ok, wav_err = write_wav(req.out_wav, bytes(data))
        if not wav_ok:
            raise CaptureError("wav_write_failed", wav_err, 5)

        metrics = analyze_pcm(bytes(data))
        outcome.audio = {
            "wav_path": str(req.out_wav),
            "wav_sha256": sha256_file(req.out_wav),
            "pcm_sha256": hashlib.sha256(bytes(data)).hexdigest(),
            "frames": int(counters["frames"]),
            "bytes": len(data),
            **metrics,
        }
        if metrics.get("result") == "no_packets":
            outcome.reason = "captured_no_packets"
        elif metrics.get("result") == "silent":
            outcome.reason = "captured_silent"
        else:
            outcome.reason = "captured_non_silent"
        if stop_reason == "size_cap":
            outcome.reason = "captured_size_cap"

        outcome.capture = {
            "api": "ActivateAudioInterfaceAsync",
            "activation_type": "AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK",
            "virtual_device": VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK,
            "mode": "include_target_process_tree",
            "mode_note": "the API includes the target PID and any child processes; "
                         "exclude mode is intentionally not implemented",
            "format": {
                "sample_rate": SAMPLE_RATE,
                "channels": CHANNELS,
                "bits_per_sample": BITS_PER_SAMPLE,
                "block_align": BLOCK_ALIGN,
                "wav_codec": "PCM",
            },
            "duration_requested_s": round(float(req.duration_s), 3),
            "duration_actual_s": round(float(counters["frames"]) / SAMPLE_RATE, 3),
            "max_bytes": int(req.max_bytes),
            "start_requested_unix": round(float(start_requested_unix), 6) if start_requested_unix else 0.0,
            "activation_request_unix": round(float(activation_request_unix), 6),
            "activation_complete_unix": round(float(activation_unix), 6),
            "start_call_unix": round(float(start_call_unix), 6),
            "start_return_unix": round(float(start_return_unix), 6),
            "audio_start_unix": round(float(start_call_unix), 6),
            "audio_start_unix_source": "GetSystemTimePreciseAsFileTime immediately before IAudioClient::Start",
            "end_unix": round(float(now_ep()), 6),
            "start_lateness_s": round(float(start_lateness_s), 6),
            "start_qpc": int(qpc_counter),
            "qpc_frequency": int(qpc_freq),
            "packets": int(counters["packets"]),
            "silent_packets": int(counters["silent_packets"]),
            "first_packet_unix": round(float(counters["first_packet_unix"] or 0.0), 6),
            "last_packet_unix": round(float(counters["last_packet_unix"] or 0.0), 6),
            "stop_reason": stop_reason,
            "capture_error": capture_error,
            "started": bool(start_call_unix or started),
        }

        outcome.target["alive_at_start"] = True
        outcome.target["alive_at_end"] = bool(target_alive_at_end)
        outcome.target["exited_during_capture"] = bool(target_exited)
        outcome.target["identity_changed"] = bool(identity_changed)

        outcome.isolation = isolation_facts(outcome.target, process_tree)

        wav_ok = os.path.isfile(req.out_wav)
        outcome.checks = {
            "target_identity_verified": bool(outcome.target.get("identity_verified")),
            "target_alive_at_start": True,
            "target_alive_at_end": bool(target_alive_at_end),
            "wav_written": bool(wav_ok),
            "wav_header_readable": bool(metrics.get("ok")),
            "non_silent": bool(metrics.get("non_silent")),
            "size_cap_respected": len(data) <= int(req.max_bytes),
            "only_include_tree_mode": True,
            "default_device_loopback_used": False,
            "system_loopback_used": False,
        }

        if target_exited:
            outcome.ok = False
            outcome.exit_code = 3
            outcome.reason = "target_exited_during_capture"
            outcome.errors.append("target exited during capture; WAV contains the partial window")
        elif stop_reason == "capture_error":
            outcome.ok = False
            outcome.exit_code = 5
            outcome.reason = "capture_error"
            outcome.errors.append(capture_error or "capture error")
        else:
            outcome.ok = True
            outcome.exit_code = 0
        if not metrics.get("ok"):
            outcome.warnings.append("WAV metrics could not be fully computed")
        return outcome

    except TargetError as exc:
        outcome.ok = False
        outcome.exit_code = 3
        outcome.reason = exc.reason
        outcome.errors.append(exc.message)
        if ident is not None:
            outcome.target.update(ident.to_dict())
        outcome.capture = fallback_capture(start_requested_unix, req, activation_request_unix)
        outcome.isolation = isolation_facts(outcome.target, process_tree)
        outcome.checks = {"target_identity_verified": False, "wav_written": False}
        return outcome
    except CaptureError as exc:
        outcome.ok = False
        outcome.exit_code = exc.exit_code
        outcome.reason = exc.reason
        outcome.errors.append(exc.message)
        if exc.hresult is not None:
            outcome.errors.append(f"hresult={hr_text(exc.hresult)}")
        if ident is not None:
            outcome.target.update(ident.to_dict())
        if process_tree:
            outcome.target["tree_snapshot_at_start"] = {
                "count": len(process_tree), "pids": process_tree[:64],
                "truncated": len(process_tree) > 64,
            }
        outcome.capture = fallback_capture(start_requested_unix, req, activation_request_unix)
        outcome.isolation = isolation_facts(outcome.target, process_tree)
        outcome.checks = {"target_identity_verified": False, "wav_written": False}
        return outcome
    except Exception as exc:  # noqa: BLE001 - a receipt must survive unexpected failures
        outcome.ok = False
        outcome.exit_code = 5
        outcome.reason = "internal_error"
        outcome.errors.append(f"{type(exc).__name__}: {exc}")
        outcome.capture = fallback_capture(start_requested_unix, req, activation_request_unix)
        outcome.isolation = isolation_facts(outcome.target, process_tree)
        outcome.checks = {"target_identity_verified": False, "wav_written": False}
        return outcome
    finally:
        state["phase"] = "cleanup"
        if started and client is not None:
            try:
                _vtable_fn(client, 11, HRESULT)(client)
            except Exception:
                pass
        if event:
            CloseHandle(event)
        if capture_client is not None and capture_client.value:
            _com_release(capture_client)
        if client is not None and getattr(client, "value", 0):
            _com_release(client)
        if activate_op is not None and getattr(activate_op, "value", 0):
            _com_release(activate_op)
        # Keep handler_refs alive until the client is fully released.
        _ = handler_refs
        if hproc:
            CloseHandle(hproc)
        if co_initialized:
            try:
                CoUninitialize()
            except Exception:
                pass


def fallback_capture(start_requested: float, req: CaptureRequest, activation_request: float) -> Dict[str, Any]:
    return {
        "api": "ActivateAudioInterfaceAsync",
        "activation_type": "AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK",
        "virtual_device": VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK,
        "mode": "include_target_process_tree",
        "format": {
            "sample_rate": SAMPLE_RATE, "channels": CHANNELS,
            "bits_per_sample": BITS_PER_SAMPLE, "block_align": BLOCK_ALIGN,
            "wav_codec": "PCM",
        },
        "duration_requested_s": round(float(req.duration_s), 3),
        "max_bytes": int(req.max_bytes),
        "start_requested_unix": round(float(start_requested), 6) if start_requested else 0.0,
        "activation_request_unix": round(float(activation_request), 6),
        "stop_reason": "not_started",
        "started": False,
    }


def not_started_capture(args: argparse.Namespace) -> Dict[str, Any]:
    return {
        "api": "ActivateAudioInterfaceAsync",
        "activation_type": "AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK",
        "virtual_device": VIRTUAL_AUDIO_DEVICE_PROCESS_LOOPBACK,
        "mode": "include_target_process_tree",
        "format": {
            "sample_rate": SAMPLE_RATE, "channels": CHANNELS,
            "bits_per_sample": BITS_PER_SAMPLE, "block_align": BLOCK_ALIGN,
            "wav_codec": "PCM",
        },
        "duration_requested_s": round(float(getattr(args, "duration", 0.0) or 0.0), 3),
        "max_bytes": int(getattr(args, "max_bytes", 0) or 0),
        "start_requested_unix": round(float(getattr(args, "start_at_unix", 0.0) or 0.0), 6),
        "stop_reason": "not_started",
        "started": False,
    }


def isolation_facts(target: Dict[str, Any], process_tree: List[int]) -> Dict[str, Any]:
    return {
        "scope": "target_process_tree_only",
        "mode": "include_target_process_tree",
        "other_user_applications_requested": False,
        "default_endpoint_loopback_used": False,
        "system_loopback_used": False,
        "default_endpoint_queried_for_capture": False,
        "default_device_changed": False,
        "system_or_session_volume_changed": False,
        "system_or_session_mute_changed": False,
        "global_input_injected": False,
        "target_started_or_stopped_by_tool": False,
        "target_tree_snapshot_pid_count": len(process_tree),
        "helper_in_target_tree": bool(target.get("helper_in_target_tree", helper_in_pid_set(process_tree))),
        "helper_renders_audio": False,
        "helper_audio_render_clients_created": 0,
        "note": (
            "ActivateAudioInterfaceAsync + AUDIOCLIENT_ACTIVATION_TYPE_PROCESS_LOOPBACK "
            "with VAD\\Process_Loopback and INCLUDE_TARGET_PROCESS_TREE.  Only the "
            "authorized PID and its children are in scope.  No default-device/system "
            "loopback and no volume/default-device/input calls are made.  Thread 192 "
            "two-tone selftest: a simultaneous non-target 20 kHz tone measured more "
            "than 80 dB below the captured 18 kHz target tone (final PASS: 81.7 dB; "
            "reverse 82.9 dB)."
        ),
    }


def helper_identity() -> Dict[str, Any]:
    try:
        ident = query_process_identity(os.getpid())
        d = ident.to_dict()
    except Exception as exc:  # noqa: BLE001
        d = {"pid": os.getpid(), "error": f"{type(exc).__name__}: {exc}"}
    d.update({
        "role": "capture_helper",
        "renders_audio": False,
        "audio_render_clients_created": 0,
        "argv": [str(x) for x in sys.argv],
        "python": sys.version.split()[0],
    })
    return d


def write_wav(path: Path, pcm: bytes) -> Tuple[bool, str]:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if len(pcm) % BLOCK_ALIGN:
            pcm = pcm[: len(pcm) - (len(pcm) % BLOCK_ALIGN)]
        with wave.open(str(path), "wb") as w:
            w.setnchannels(CHANNELS)
            w.setsampwidth(SAMPLE_WIDTH)
            w.setframerate(SAMPLE_RATE)
            w.writeframes(pcm)
        return True, ""
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {exc}"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def analyze_pcm(pcm: bytes) -> Dict[str, Any]:
    """Compute the exact metrics the 190 gate consumes, without numpy."""
    out: Dict[str, Any] = {
        "ok": False,
        "sample_rate": SAMPLE_RATE,
        "channels": CHANNELS,
        "sample_width": SAMPLE_WIDTH,
        "duration_s": 0.0,
        "rms_dbfs": -120.0,
        "peak_dbfs": -120.0,
        "peak_sample": 0,
        "non_silent_ratio": 0.0,
        "silence_ratio": 1.0,
        "non_silent": False,
        "result": "no_packets",
        "silence_floor_dbfs": SILENCE_FLOOR_DBFS,
        "metric_window_s": METRIC_WINDOW_SECONDS,
        "clipped_samples": 0,
        "dc_offset": 0.0,
    }
    try:
        if len(pcm) % 2:
            pcm = pcm[:-1]
        samples = array.array("h")
        samples.frombytes(pcm)
        if sys.byteorder == "big":
            samples.byteswap()
        n = len(samples)
        out["frames"] = n // CHANNELS
        out["duration_s"] = round(float(n) / (SAMPLE_RATE * CHANNELS), 3)
        out["ok"] = True
        if n == 0:
            return out

        total_sq = 0
        peak = 0
        clipped = 0
        for x in samples:
            ax = x if x >= 0 else -x
            total_sq += x * x
            if ax > peak:
                peak = ax
            if ax >= 32767:
                clipped += 1
        out["peak_sample"] = int(peak)
        out["clipped_samples"] = int(clipped)
        out["dc_offset"] = round(float(sum(samples)) / float(n) / 32768.0, 6)

        mean_sq = float(total_sq) / float(n)
        rms = math.sqrt(mean_sq) / 32768.0
        out["rms_dbfs"] = round(20.0 * math.log10(max(1e-12, rms)), 2)
        out["peak_dbfs"] = round(20.0 * math.log10(max(1e-12, float(peak) / 32768.0)), 2)

        win_samples = max(CHANNELS, int(round(SAMPLE_RATE * METRIC_WINDOW_SECONDS)) * CHANNELS)
        full_windows = n // win_samples
        windows = 0
        non_silent = 0
        for i in range(full_windows):
            start = i * win_samples
            end = start + win_samples
            ws = 0
            for j in range(start, end):
                x = samples[j]
                ws += x * x
            windows += 1
            if ws / float(win_samples) > (SILENCE_RMS_FRACTION * 32768.0) ** 2:
                non_silent += 1
        if windows == 0:
            # Very short capture: treat the available samples as one window.
            ws = 0
            for x in samples:
                ws += x * x
            windows = 1
            if ws / float(n) > (SILENCE_RMS_FRACTION * 32768.0) ** 2:
                non_silent = 1
        out["windows"] = int(windows)
        out["non_silent_windows"] = int(non_silent)
        out["non_silent_ratio"] = round(float(non_silent) / float(max(1, windows)), 4)
        out["silence_ratio"] = round(1.0 - out["non_silent_ratio"], 4)
        out["non_silent"] = bool(
            out["rms_dbfs"] > SILENCE_FLOOR_DBFS and out["non_silent_ratio"] > 0.01
        )
        out["result"] = "non_silent" if out["non_silent"] else "silent"
        return out
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"{type(exc).__name__}: {exc}"
        return out


# ---------------------------------------------------------------------------
# Receipt / CLI
# ---------------------------------------------------------------------------
def build_receipt(outcome: CaptureOutcome, args: argparse.Namespace, out_dir: Path,
                  wav_path: Optional[Path], receipt_path: Path) -> Dict[str, Any]:
    return {
        "schema": RECEIPT_SCHEMA,
        "tool": {
            "name": TOOL_NAME,
            "version": TOOL_VERSION,
            "path": str(Path(__file__).resolve()),
            "sha256": sha256_file(Path(__file__).resolve()),
        },
        "generated_utc": utc_now_iso(),
        "ok": bool(outcome.ok),
        "exit_code": int(outcome.exit_code),
        "reason": outcome.reason,
        "request": {
            "pid": int(args.pid),
            "creation_filetime": str(args.creation_filetime or ""),
            "expected_image": str(args.expected_image or ""),
            "out_dir": str(out_dir),
            "duration_s": float(args.duration),
            "max_bytes": int(args.max_bytes),
            "start_at_unix": float(args.start_at_unix or 0.0),
            "label": sanitize_label(args.label),
        },
        "target": outcome.target,
        "capture": outcome.capture,
        "audio": outcome.audio,
        "isolation": outcome.isolation,
        "helper": outcome.helper,
        "checks": outcome.checks,
        "warnings": outcome.warnings,
        "errors": outcome.errors,
        "wav_path": str(wav_path) if wav_path else "",
        "receipt_path": str(receipt_path),
        "environment": {
            "os_version": sys.getwindowsversion()._asdict() if hasattr(sys.getwindowsversion(), "_asdict")
            else str(sys.getwindowsversion()),
            "python": sys.version,
            "python_executable": sys.executable,
            "process_loopback_min_build_documented": 20348,
            "capture_format": f"{SAMPLE_RATE} Hz / {CHANNELS} ch / {BITS_PER_SAMPLE} bit PCM",
            "third_party_runtime_dependencies": [],
        },
    }


def receipt_markdown(receipt: Dict[str, Any]) -> str:
    t = receipt.get("target") or {}
    c = receipt.get("capture") or {}
    a = receipt.get("audio") or {}
    i = receipt.get("isolation") or {}
    h = receipt.get("helper") or {}
    checks = receipt.get("checks") or {}
    lines = [
        "# OT process audio capture receipt",
        "",
        f"- generated: `{receipt.get('generated_utc')}`",
        f"- ok: **{receipt.get('ok')}** ｜ exit: `{receipt.get('exit_code')}` ｜ reason: `{receipt.get('reason')}`",
        f"- tool: `{receipt.get('tool', {}).get('name')}` v{receipt.get('tool', {}).get('version')}",
        "",
        "## Target",
        "",
        f"- pid: `{t.get('pid')}`",
        f"- creation FILETIME (100 ns): `{t.get('creation_filetime_100ns')}`",
        f"- image: `{t.get('image_path')}`",
        f"- session: `{t.get('session_id')}`",
        f"- alive at start/end: `{t.get('alive_at_start')}` / `{t.get('alive_at_end')}`",
        f"- exited during capture: `{t.get('exited_during_capture')}`",
        f"- identity pinned by caller: `{t.get('identity_pinned_by_caller')}`; verified: `{t.get('identity_verified')}`",
        "",
        "## Capture",
        "",
        f"- API: `{c.get('api')}` / `{c.get('activation_type')}` / `{c.get('virtual_device')}`",
        f"- mode: `{c.get('mode')}`",
        f"- format: `{c.get('format')}`",
        f"- duration requested/actual: `{c.get('duration_requested_s')}` s / `{c.get('duration_actual_s')}` s",
        f"- audio_start_unix: `{c.get('audio_start_unix')}` (pass this to 190 `--audio-start-unix`)",
        f"- packets/silent: `{c.get('packets')}` / `{c.get('silent_packets')}`; frames: `{a.get('frames')}`; bytes: `{a.get('bytes')}`",
        f"- stop reason: `{c.get('stop_reason')}`",
        "",
        "## Audio metrics (no audio content is emitted)",
        "",
        f"- RMS / peak: `{a.get('rms_dbfs')}` dBFS / `{a.get('peak_dbfs')}` dBFS; peak sample `{a.get('peak_sample')}`",
        f"- non-silent ratio: `{a.get('non_silent_ratio')}`; result: `{a.get('result')}`",
        f"- PCM SHA256: `{a.get('pcm_sha256')}`",
        f"- WAV SHA256: `{a.get('wav_sha256')}`",
        "",
        "## Isolation / helper",
        "",
        f"- scope: `{i.get('scope')}`",
        f"- default endpoint loopback: `{i.get('default_endpoint_loopback_used')}`; system loopback: `{i.get('system_loopback_used')}`",
        f"- volume/mute/default-device/input changes: `{i.get('system_or_session_volume_changed')}` / `{i.get('system_or_session_mute_changed')}` / `{i.get('default_device_changed')}` / `{i.get('global_input_injected')}`",
        f"- helper pid: `{h.get('pid')}`; renders audio: `{h.get('renders_audio')}`; inside target tree: `{i.get('helper_in_target_tree')}`",
        "",
        "## Checks",
        "",
    ]
    for k, v in checks.items():
        lines.append(f"- `{k}`: `{v}`")
    if receipt.get("warnings"):
        lines += ["", "## Warnings", ""] + [f"- {x}" for x in receipt["warnings"]]
    if receipt.get("errors"):
        lines += ["", "## Errors", ""] + [f"- {x}" for x in receipt["errors"]]
    lines += [
        "",
        "## Paths",
        "",
        f"- WAV: `{receipt.get('wav_path')}`",
        f"- receipt: `{receipt.get('receipt_path')}`",
        "",
        "> Process loopback captures the target's rendered stream at the current",
        "> endpoint/session volume. The tool does not change volume or mute; if the",
        "> user's volume is muted, the WAV will be silent by design.",
        "",
    ]
    return "\n".join(lines)


def write_receipt(out_dir: Path, receipt: Dict[str, Any]) -> Tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = unique_path(out_dir, "receipt", ".json")
    md_path = json_path.with_suffix(".md")
    receipt["receipt_path"] = str(json_path)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(receipt, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(receipt_markdown(receipt))
    return json_path, md_path


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Capture one authorized Windows PID's actual rendered audio via "
                    "WASAPI process loopback and emit a bounded WAV + receipt.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "The target is identified by PID + creation FILETIME.  Pass the exact\n"
            "creation time from the runner's owned-process receipt when available;\n"
            "the tool then fails closed on PID reuse.  Only the target process tree\n"
            "is captured; exclude mode and default-device loopback are not supported.\n"
        ),
    )
    p.add_argument("--pid", type=int, required=True, help="authorized target process ID")
    p.add_argument("--creation-filetime", default="",
                   help="expected creation FILETIME in 100 ns ticks (decimal or 0x...); "
                        "recommended for exact identity")
    p.add_argument("--expected-image", default="",
                   help="optional expected image basename or full path")
    p.add_argument("--out", required=True, help="output directory for the WAV and receipt")
    p.add_argument("--duration", type=float, default=3.0,
                   help=f"capture seconds (default 3.0; hard max {HARD_MAX_SECONDS:g})")
    p.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES,
                   help=f"hard PCM byte cap (default {DEFAULT_MAX_BYTES}; hard max {HARD_MAX_BYTES})")
    p.add_argument("--start-at-unix", type=float, default=0.0,
                   help="optional wall-clock epoch to call IAudioClient::Start; 0 = immediately")
    p.add_argument("--max-start-wait", type=float, default=MAX_START_WAIT_SECONDS,
                   help=f"max seconds to wait for --start-at-unix (default {MAX_START_WAIT_SECONDS:g})")
    p.add_argument("--label", default="capture", help="short label used in the WAV filename")
    p.add_argument("--quiet", action="store_true", help="do not print the final summary")
    p.add_argument("--json", action="store_true", help="print the receipt JSON to stdout")
    p.add_argument("--version", action="version", version=f"{TOOL_NAME} {TOOL_VERSION}")
    return p.parse_args(argv)


def _arg_error(message: str) -> int:
    print(f"{TOOL_NAME}: {message}", file=sys.stderr)
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    if int(args.pid) <= 0:
        return _arg_error("--pid must be a positive integer")
    if not (MIN_SECONDS <= float(args.duration) <= HARD_MAX_SECONDS):
        return _arg_error(f"--duration must be in [{MIN_SECONDS}, {HARD_MAX_SECONDS}]")
    if not (64 * 1024 <= int(args.max_bytes) <= HARD_MAX_BYTES):
        return _arg_error(f"--max-bytes must be in [65536, {HARD_MAX_BYTES}]")
    if float(args.max_start_wait) < 0 or float(args.max_start_wait) > MAX_START_WAIT_SECONDS:
        return _arg_error(f"--max-start-wait must be in [0, {MAX_START_WAIT_SECONDS:g}]")
    if float(args.start_at_unix or 0.0) > time.time() + float(args.max_start_wait):
        return _arg_error("--start-at-unix is farther away than --max-start-wait")

    creation_arg = str(args.creation_filetime or "").strip()
    if creation_arg:
        try:
            creation_pinned = int(creation_arg, 0)
        except ValueError:
            return _arg_error("--creation-filetime must be decimal or 0x-prefixed")
        if creation_pinned <= 0:
            return _arg_error("--creation-filetime must be positive")
        identity_pinned = True
    else:
        creation_pinned = 0
        identity_pinned = False

    out_dir = Path(args.out).expanduser().resolve()
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
    except Exception as exc:  # noqa: BLE001
        return _arg_error(f"cannot create --out directory {out_dir}: {type(exc).__name__}: {exc}")
    if not out_dir.is_dir():
        return _arg_error(f"--out is not a directory: {out_dir}")

    build = int(sys.getwindowsversion().build)
    if build < 20348:
        outcome = CaptureOutcome(ok=False, exit_code=4, reason="process_loopback_unsupported_build")
        outcome.errors.append(
            f"Windows build {build} is below the documented process-loopback floor 20348; "
            "this tool refuses instead of falling back to system/default-device loopback"
        )
        outcome.target = {"pid": int(args.pid), "alive": None, "identity_verified": False}
        outcome.capture = not_started_capture(args)
        outcome.helper = helper_identity()
        outcome.isolation = isolation_facts({}, [])
        receipt = build_receipt(outcome, args, out_dir, None, out_dir / "receipt.json")
        write_receipt(out_dir, receipt)
        if not args.quiet:
            print(f"FAIL {outcome.reason}: Windows build {build} < 20348", file=sys.stderr)
        return 4
    if ActivateAudioInterfaceAsync is None:
        outcome = CaptureOutcome(ok=False, exit_code=4, reason="process_loopback_api_missing")
        outcome.errors.append(
            "Mmdevapi.dll does not export ActivateAudioInterfaceAsync; process loopback is unavailable"
        )
        outcome.target = {"pid": int(args.pid), "alive": None, "identity_verified": False}
        outcome.capture = not_started_capture(args)
        outcome.helper = helper_identity()
        outcome.isolation = isolation_facts({}, [])
        receipt = build_receipt(outcome, args, out_dir, None, out_dir / "receipt.json")
        write_receipt(out_dir, receipt)
        if not args.quiet:
            print(f"FAIL {outcome.reason}: ActivateAudioInterfaceAsync missing", file=sys.stderr)
        return 4

    # Early, non-COM target check.  The worker repeats it while holding a process
    # handle, which is the authoritative check and also detects exit cheaply.
    try:
        early_ident = query_process_identity(int(args.pid))
    except TargetError as exc:
        outcome = CaptureOutcome(ok=False, exit_code=3, reason=exc.reason)
        outcome.errors.append(exc.message)
        outcome.target = {"pid": int(args.pid), "alive": False, "identity_verified": False}
        outcome.capture = not_started_capture(args)
        outcome.helper = helper_identity()
        outcome.isolation = isolation_facts({}, [])
        receipt = build_receipt(outcome, args, out_dir, None, out_dir / "receipt.json")
        write_receipt(out_dir, receipt)
        if not args.quiet:
            print(f"FAIL {exc.reason}: {exc.message}", file=sys.stderr)
        return 3
    if not early_ident.alive:
        outcome = CaptureOutcome(ok=False, exit_code=3, reason="target_not_found")
        outcome.errors.append(f"target PID {args.pid} is not running")
        outcome.target = early_ident.to_dict()
        outcome.capture = not_started_capture(args)
        outcome.helper = helper_identity()
        outcome.isolation = isolation_facts(outcome.target, [])
        receipt = build_receipt(outcome, args, out_dir, None, out_dir / "receipt.json")
        write_receipt(out_dir, receipt)
        if not args.quiet:
            print(f"FAIL target_not_found: PID {args.pid} is not running", file=sys.stderr)
        return 3
    effective_creation = creation_pinned or early_ident.creation_filetime
    if creation_pinned and int(creation_pinned) != int(early_ident.creation_filetime):
        outcome = CaptureOutcome(ok=False, exit_code=3, reason="target_creation_mismatch")
        outcome.errors.append(
            f"creation mismatch: expected {creation_pinned}, observed {early_ident.creation_filetime}"
        )
        outcome.target = early_ident.to_dict()
        outcome.target["identity_pinned_by_caller"] = True
        outcome.target["identity_verified"] = False
        outcome.capture = not_started_capture(args)
        outcome.helper = helper_identity()
        outcome.isolation = isolation_facts(outcome.target, [])
        receipt = build_receipt(outcome, args, out_dir, None, out_dir / "receipt.json")
        write_receipt(out_dir, receipt)
        if not args.quiet:
            print("FAIL target_creation_mismatch: refusing to capture a reused PID", file=sys.stderr)
        return 3
    if not image_matches(early_ident.image_path, str(args.expected_image or "")):
        outcome = CaptureOutcome(ok=False, exit_code=3, reason="target_image_mismatch")
        outcome.errors.append(
            f"image mismatch: observed {early_ident.image_path!r}, expected {args.expected_image!r}"
        )
        outcome.target = early_ident.to_dict()
        outcome.target["identity_pinned_by_caller"] = bool(identity_pinned)
        outcome.target["identity_verified"] = False
        outcome.capture = not_started_capture(args)
        outcome.helper = helper_identity()
        outcome.isolation = isolation_facts(outcome.target, [])
        receipt = build_receipt(outcome, args, out_dir, None, out_dir / "receipt.json")
        write_receipt(out_dir, receipt)
        if not args.quiet:
            print("FAIL target_image_mismatch", file=sys.stderr)
        return 3

    label = sanitize_label(args.label)
    stamp = _dt.datetime.now(_dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    wav_path = unique_path(out_dir, f"process_audio_{int(args.pid)}_{label}_{stamp}", ".wav")
    req = CaptureRequest(
        pid=int(args.pid),
        creation_filetime=int(effective_creation),
        identity_pinned=bool(identity_pinned),
        expected_image=str(args.expected_image or ""),
        out_wav=wav_path,
        duration_s=float(args.duration),
        max_bytes=min(int(args.max_bytes), HARD_MAX_BYTES),
        start_at_unix=float(args.start_at_unix or 0.0),
        label=label,
    )
    state: Dict[str, Any] = {"phase": "starting"}
    box: Dict[str, Any] = {}

    def run() -> None:
        box["outcome"] = capture_worker(req, state)

    th = threading.Thread(target=run, name="ot-process-audio", daemon=True)
    th.start()
    wait_ahead = max(0.0, float(req.start_at_unix) - time.time()) if req.start_at_unix else 0.0
    join_timeout = wait_ahead + float(req.duration_s) + 30.0
    th.join(timeout=max(10.0, join_timeout))
    if th.is_alive():
        outcome = CaptureOutcome(ok=False, exit_code=5, reason="watchdog_timeout")
        outcome.errors.append(f"capture worker did not finish within {join_timeout:.1f}s")
        outcome.helper = helper_identity()
        outcome.isolation = isolation_facts({}, [])
        receipt = build_receipt(outcome, args, out_dir, None, out_dir / "receipt.json")
        write_receipt(out_dir, receipt)
        if not args.quiet:
            print("FAIL watchdog_timeout", file=sys.stderr)
        return 5

    outcome = box.get("outcome")
    if outcome is None:
        outcome = CaptureOutcome(ok=False, exit_code=5, reason="internal_error_no_outcome")
        outcome.errors.append("capture worker returned no outcome")
        outcome.helper = helper_identity()
        outcome.isolation = isolation_facts({}, [])

    if not outcome.helper:
        outcome.helper = helper_identity()
    if not outcome.isolation:
        outcome.isolation = isolation_facts(outcome.target, [])
    if not outcome.capture:
        outcome.capture = fallback_capture(req.start_at_unix, req, 0.0)

    receipt = build_receipt(outcome, args, out_dir,
                            Path(outcome.audio["wav_path"]) if outcome.audio.get("wav_path") else None,
                            out_dir / "receipt.json")
    json_path, md_path = write_receipt(out_dir, receipt)
    if args.json:
        print(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True))
    elif not args.quiet:
        a = outcome.audio or {}
        c = outcome.capture or {}
        print(f"OT process audio capture: {'PASS' if outcome.ok else 'FAIL'} exit={outcome.exit_code} reason={outcome.reason}")
        print(f"target: pid={args.pid} creation={int(req.creation_filetime)} image={early_ident.image_name}")
        print(f"capture: {c.get('mode')} {SAMPLE_RATE}Hz/{CHANNELS}ch/{BITS_PER_SAMPLE}bit "
              f"requested={c.get('duration_requested_s')}s actual={c.get('duration_actual_s')}s "
              f"stop={c.get('stop_reason')}")
        print(f"audio: frames={a.get('frames')} rms={a.get('rms_dbfs')}dBFS peak={a.get('peak_dbfs')}dBFS "
              f"non_silent_ratio={a.get('non_silent_ratio')} result={a.get('result')}")
        if outcome.audio.get("wav_path"):
            print(f"wav: {outcome.audio['wav_path']}")
        print(f"receipt: {json_path}")
        print(f"190 arg: --audio-wav \"{outcome.audio.get('wav_path', '')}\" --audio-start-unix "
              f"{c.get('audio_start_unix', 0)}")
        if outcome.errors:
            print("errors: " + " | ".join(outcome.errors))
        if outcome.warnings:
            print("warnings: " + " | ".join(outcome.warnings))
    return int(outcome.exit_code)


if __name__ == "__main__":
    sys.exit(main())
