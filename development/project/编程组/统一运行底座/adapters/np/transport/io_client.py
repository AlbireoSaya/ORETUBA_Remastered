from __future__ import annotations

import argparse
import ctypes
import json
import os
import time
from pathlib import Path


def process_creation_filetime(pid: int) -> int | None:
    if os.name != "nt" or pid <= 0:
        return None

    class FILETIME(ctypes.Structure):
        _fields_ = [("low", ctypes.c_ulong), ("high", ctypes.c_ulong)]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    kernel32.OpenProcess.restype = ctypes.c_void_p
    kernel32.GetProcessTimes.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(FILETIME),
        ctypes.POINTER(FILETIME),
        ctypes.POINTER(FILETIME),
        ctypes.POINTER(FILETIME),
    ]
    kernel32.GetProcessTimes.restype = ctypes.c_int
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.restype = ctypes.c_int
    handle = kernel32.OpenProcess(0x00100000 | 0x1000, 0, pid)
    if not handle:
        return None
    try:
        created, exited, kernel_time, user_time = FILETIME(), FILETIME(), FILETIME(), FILETIME()
        if not kernel32.GetProcessTimes(
            handle,
            ctypes.byref(created),
            ctypes.byref(exited),
            ctypes.byref(kernel_time),
            ctypes.byref(user_time),
        ):
            return None
        return (int(created.high) << 32) | int(created.low)
    finally:
        kernel32.CloseHandle(handle)


def safe_id(value: str, field: str) -> str:
    allowed = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_-"
    if not value or len(value) > 96 or any(char not in allowed for char in value):
        raise ValueError(f"invalid {field}")
    return value


def parse_int(value: str, field: str) -> int:
    try:
        return int(value, 0)
    except ValueError as exc:
        raise ValueError(f"invalid {field}: {value!r}") from exc


def atomic_write_new(path: Path, payload: dict[str, object]) -> None:
    if not path.parent.is_dir():
        raise FileNotFoundError(f"inbox directory is not present: {path.parent}")
    if path.exists():
        raise FileExistsError(f"refusing to replace existing source request: {path}")
    temp = path.with_name(path.name + f".{os.getpid()}.tmp")
    encoded = (json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    with temp.open("xb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.rename(temp, path)
    except Exception:
        temp.unlink(missing_ok=True)
        raise


def wait_for_receipt(mode: str, session_dir: Path, call_id: str | None, timeout_ms: int) -> bool:
    if mode == "start":
        paths = [session_dir / "session.ready.json", session_dir / "session.failed.json"]
    elif mode == "call":
        assert call_id is not None
        paths = [session_dir / "responses" / f"{call_id}.json"]
    else:
        paths = [session_dir / "session.closed.tjs"]
    deadline = time.monotonic() + max(timeout_ms, 1) / 1000
    while time.monotonic() < deadline:
        if any(path.is_file() for path in paths):
            return True
        time.sleep(0.025)
    return any(path.is_file() for path in paths)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="R05 source-to-retained-session inbox writer")
    parser.add_argument("mode", choices=("start", "call", "close"))
    parser.add_argument("--inbox-dir", required=True)
    parser.add_argument("--session-dir", required=True)
    parser.add_argument("--session-id", required=True)
    parser.add_argument("--timeout-ms", required=True, type=int)
    parser.add_argument("--call-id")
    parser.add_argument("--close-id")
    parser.add_argument("--event-id")
    parser.add_argument("--source-id")
    parser.add_argument("--source-sha")
    parser.add_argument("--source-offset")
    parser.add_argument("--dispatch-offset")
    parser.add_argument("--caller-next-offset")
    parser.add_argument("--framework-sha")
    parser.add_argument("--framework-export")
    parser.add_argument("--framework-entry-offset")
    parser.add_argument("--slot-or-selector")
    parser.add_argument("--ring-cells-bottom-to-top")
    parser.add_argument("--semantic-operation", choices=("drawfilm", "sys129", "fade388", "poll388", "wave_init", "wave_poll", "wave_begin", "wave_pause", "wave_resume", "wave_stop", "wave_restart", "wave_fade"))
    parser.add_argument("--semantic-state66", type=int)
    parser.add_argument("--diagnostic-omit-pixels", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    session_id = safe_id(args.session_id, "session_id")
    session_dir = Path(args.session_dir)
    inbox_dir = Path(args.inbox_dir)
    writer = {
        "pid": os.getpid(),
        "creation_time_filetime": process_creation_filetime(os.getpid()),
    }
    payload: dict[str, object] = {"op": args.mode, "session_id": session_id, "writer": writer}
    call_id: str | None = None
    if args.mode == "call":
        if not args.call_id:
            raise ValueError("call requires --call-id")
        call_id = safe_id(args.call_id, "call_id")
        required = (
            args.event_id,
            args.source_id,
            args.source_sha,
            args.source_offset,
            args.dispatch_offset,
            args.caller_next_offset,
            args.framework_sha,
            args.framework_export,
            args.framework_entry_offset,
            args.slot_or_selector,
            args.ring_cells_bottom_to_top,
        )
        if any(value is None for value in required):
            raise ValueError("call is missing an existing source slot request field")
        cells = [parse_int(value, "ring cell") for value in args.ring_cells_bottom_to_top.split(",") if value != ""]
        payload["call_id"] = call_id
        payload["request"] = {
            "schema": "np-retained-backend-slot-request/1",
            "session_id": session_id,
            "call_id": call_id,
            "event_id": args.event_id,
            "source_id": args.source_id,
            "source_sha": args.source_sha,
            "source_offset": parse_int(args.source_offset, "source_offset"),
            "dispatch_offset": parse_int(args.dispatch_offset, "dispatch_offset"),
            "caller_next_offset": parse_int(args.caller_next_offset, "caller_next_offset"),
            "framework_sha": args.framework_sha,
            "framework_export": args.framework_export,
            "framework_entry_offset": parse_int(args.framework_entry_offset, "framework_entry_offset"),
            "slot_or_selector": parse_int(args.slot_or_selector, "slot_or_selector"),
            "ring_cells_bottom_to_top": cells,
        }
        if args.semantic_operation:
            payload["request"]["semantic_operation"] = args.semantic_operation
            if args.diagnostic_omit_pixels:
                payload["request"]["diagnostic_omit_pixels"] = True
            if args.semantic_state66 is not None:
                if not 0 <= args.semantic_state66 <= 255:
                    raise ValueError("semantic state66 must be an explicitly declared byte")
                payload["request"]["semantic_state66"] = args.semantic_state66
    elif args.mode == "close":
        if not args.close_id:
            raise ValueError("close requires --close-id")
        payload["close"] = {"session_id": session_id, "close_id": safe_id(args.close_id, "close_id")}

    inbox_name = f"{session_id}.{args.mode}.json"
    if args.mode == "call":
        inbox_name = f"{call_id}.call.json"
    atomic_write_new(inbox_dir / inbox_name, payload)
    if wait_for_receipt(args.mode, session_dir, call_id, args.timeout_ms):
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
