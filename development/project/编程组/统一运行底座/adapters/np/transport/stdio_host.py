from __future__ import annotations

import ctypes
import hashlib
import json
import os
import queue
import subprocess
import threading
import time
from pathlib import Path
from typing import Any


TRANSPORT = "np-retained-session-stdio/1"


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


def terminate_if_same_process(pid: int, expected_filetime: int) -> str:
    if os.name != "nt" or pid <= 0 or expected_filetime <= 0:
        return "identity_unavailable_not_touched"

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
    kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    kernel32.WaitForSingleObject.restype = ctypes.c_ulong
    kernel32.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    kernel32.TerminateProcess.restype = ctypes.c_int
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel32.CloseHandle.restype = ctypes.c_int
    handle = kernel32.OpenProcess(0x00100001 | 0x1000, 0, pid)  # SYNCHRONIZE | TERMINATE | QUERY_LIMITED_INFORMATION
    if not handle:
        return f"not_openable_winerror_{ctypes.get_last_error()}_not_touched"
    try:
        created, exited, kernel_time, user_time = FILETIME(), FILETIME(), FILETIME(), FILETIME()
        if not kernel32.GetProcessTimes(
            handle,
            ctypes.byref(created),
            ctypes.byref(exited),
            ctypes.byref(kernel_time),
            ctypes.byref(user_time),
        ):
            return f"identity_query_failed_winerror_{ctypes.get_last_error()}_not_touched"
        actual_filetime = (int(created.high) << 32) | int(created.low)
        if actual_filetime != expected_filetime:
            return "pid_reused_identity_mismatch_not_touched"
        wait_result = kernel32.WaitForSingleObject(handle, 0)
        if wait_result == 0:
            return "already_exited_same_identity"
        if wait_result != 0x00000102:  # WAIT_TIMEOUT means exact process is alive.
            return f"wait_failed_{wait_result}_not_touched"
        if not kernel32.TerminateProcess(handle, 124):
            return f"terminate_failed_winerror_{ctypes.get_last_error()}"
        if kernel32.WaitForSingleObject(handle, 3000) == 0:
            return "terminated_exact_owned_identity"
        return "terminate_requested_wait_timeout"
    finally:
        kernel32.CloseHandle(handle)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def exact_text(path: Path, text: str) -> str:
    if path.exists():
        raise FileExistsError(f"refusing to overwrite R05 session artifact: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = text.encode("utf-8")
    temp = path.with_name(path.name + f".{os.getpid()}.tmp")
    with temp.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.rename(temp, path)
    except Exception:
        temp.unlink(missing_ok=True)
        raise
    return sha256_bytes(data)


def json_artifact(path: Path, value: dict[str, Any]) -> str:
    return exact_text(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


class RetainedStdioHostR05:
    """Owns H session files and bridges source inbox events to one retained CLI process."""

    def __init__(self, session_parent: Path, backend_exe: Path, bootstrap_pin: Path, bootstrap_sha256: str, *, semantic_services: bool = False):
        self.session_parent = session_parent.resolve()
        self.inbox_dir = self.session_parent / "inbox"
        self.backend_exe = backend_exe.resolve()
        self.bootstrap_pin = bootstrap_pin.resolve()
        self.bootstrap_sha256 = bootstrap_sha256
        self.semantic_services = semantic_services
        self.sessions: dict[str, dict[str, Any]] = {}
        self.seen_inbox: set[Path] = set()
        self.client_writers: list[dict[str, Any]] = []
        self.protocol_errors: list[str] = []
        self.backend_observations: dict[str, dict[str, int]] = {}

    @staticmethod
    def _safe_id(value: Any, field: str) -> str:
        if not isinstance(value, str) or not value or len(value) > 96:
            raise ValueError(f"invalid {field}")
        if any(char not in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_-" for char in value):
            raise ValueError(f"invalid {field}")
        return value

    def _writer_observation(self, envelope: dict[str, Any], operation: str, inbox_path: Path) -> dict[str, Any]:
        writer = envelope.get("writer")
        if not isinstance(writer, dict):
            raise ValueError(f"{inbox_path.name}: missing client writer identity")
        pid = int(writer.get("pid", 0))
        claimed_ft_raw = writer.get("creation_time_filetime")
        claimed_ft = int(claimed_ft_raw) if isinstance(claimed_ft_raw, int) else None
        observed_ft = process_creation_filetime(pid)
        observation = {
            "operation": operation,
            "inbox_path": str(inbox_path),
            "pid": pid,
            "claimed_creation_time_filetime": claimed_ft,
            "observed_creation_time_filetime": observed_ft,
            "identity_match": bool(claimed_ft and observed_ft == claimed_ft),
        }
        self.client_writers.append(observation)
        return observation

    def _start_session(self, path: Path, envelope: dict[str, Any]) -> None:
        session_id = self._safe_id(envelope.get("session_id"), "session_id")
        if envelope.get("op") != "start":
            raise ValueError(f"{path.name}: start inbox op mismatch")
        if session_id in self.sessions:
            raise ValueError(f"duplicate retained session start: {session_id}")
        self._writer_observation(envelope, "start", path)
        session_dir = (self.session_parent / session_id).resolve()
        if self.session_parent not in session_dir.parents:
            raise ValueError("session directory escaped the R05 retained-session root")
        session_dir.mkdir(parents=False, exist_ok=False)
        (session_dir / "requests").mkdir()
        (session_dir / "responses").mkdir()
        argv = [
            str(self.backend_exe),
            "serve-stdio",
            "--session-dir",
            str(session_dir),
            "--session-id",
            session_id,
            "--input-pin",
            str(self.bootstrap_pin),
            "--input-pin-sha256",
            self.bootstrap_sha256,
        ]
        process = subprocess.Popen(
            argv,
            cwd=str(session_dir),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        stdout_queue: queue.Queue[tuple[str, str | None]] = queue.Queue()
        stderr_tail: list[str] = []

        def read_stream(name: str, stream: Any, limit: int | None = None) -> None:
            try:
                for line in stream:
                    if limit is None:
                        stdout_queue.put((name, line))
                    else:
                        stderr_tail.append(line.rstrip("\r\n"))
                        if len(stderr_tail) > limit:
                            del stderr_tail[: len(stderr_tail) - limit]
            finally:
                if limit is None:
                    stdout_queue.put(("eof", None))

        threading.Thread(target=read_stream, args=("stdout", process.stdout), daemon=True).start()
        threading.Thread(target=read_stream, args=("stderr", process.stderr, 120), daemon=True).start()
        self.sessions[session_id] = {
            "session_id": session_id,
            "session_dir": session_dir,
            "process": process,
            "process_id": int(process.pid),
            "creation_time_filetime": process_creation_filetime(int(process.pid)),
            "stdout_queue": stdout_queue,
            "stderr_tail": stderr_tail,
            "ready": None,
            "failure": None,
            "pending_call_id": None,
            "call_received": False,
            "response_received": False,
            "call_ids": [],
            "call_history": [],
            "close_sent": False,
            "close_received": False,
            "transport_error": None,
            "launched_argv": argv,
            "source_close_requested": False,
            "host_cleanup_close": False,
            "stdout_eof": False,
        }

    def _send(self, session: dict[str, Any], payload: dict[str, Any]) -> None:
        process = session["process"]
        if process.poll() is not None or process.stdin is None:
            raise RuntimeError(f"retained CLI is not accepting input for {session['session_id']}")
        process.stdin.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
        process.stdin.flush()

    def _source_call(self, path: Path, envelope: dict[str, Any]) -> None:
        session_id = self._safe_id(envelope.get("session_id"), "session_id")
        session = self.sessions.get(session_id)
        if session is None or session.get("ready") is None:
            raise ValueError(f"{path.name}: call arrived before retained session ready")
        request = envelope.get("request")
        semantic = isinstance(request, dict) and request.get("semantic_operation") in {"drawfilm", "sys129", "fade388", "poll388", "wave_init", "wave_poll", "wave_begin", "wave_pause", "wave_resume", "wave_stop", "wave_restart", "wave_fade"}
        allow_next = semantic and self.semantic_services and session["response_received"] and session["pending_call_id"] is None
        if envelope.get("op") != "call" or session["close_sent"] or (session["call_received"] and not allow_next):
            raise ValueError(f"{path.name}: duplicate or invalid source call")
        if semantic and not self.semantic_services:
            raise ValueError(f"{path.name}: semantic service was not declared by the owning CLI")
        self._writer_observation(envelope, "call", path)
        request = envelope.get("request")
        if not isinstance(request, dict):
            raise ValueError(f"{path.name}: source request object is missing")
        call_id = self._safe_id(request.get("call_id"), "call_id")
        if call_id in session["call_ids"]:
            raise ValueError(f"{path.name}: duplicate source call identity")
        if request.get("schema") != "np-retained-backend-slot-request/1" or request.get("session_id") != session_id:
            raise ValueError(f"{path.name}: source request schema/session identity mismatch")
        if envelope.get("call_id") != call_id:
            raise ValueError(f"{path.name}: client call ID does not match source request")
        request_path = session["session_dir"] / "requests" / f"{call_id}.json"
        json_artifact(request_path, request)
        session["pending_call_id"] = call_id
        session["call_received"] = True
        session["call_ids"].append(call_id)
        session["response_received"] = False
        self._send(session, request)

    def _source_close(self, path: Path, envelope: dict[str, Any]) -> None:
        session_id = self._safe_id(envelope.get("session_id"), "session_id")
        session = self.sessions.get(session_id)
        if session is None or session.get("ready") is None:
            raise ValueError(f"{path.name}: close arrived before retained session ready")
        if envelope.get("op") != "close" or session["close_sent"]:
            raise ValueError(f"{path.name}: duplicate or invalid source close")
        self._writer_observation(envelope, "close", path)
        close_request = envelope.get("close")
        if not isinstance(close_request, dict) or close_request.get("session_id") != session_id:
            raise ValueError(f"{path.name}: close request identity mismatch")
        self._safe_id(close_request.get("close_id"), "close_id")
        json_artifact(session["session_dir"] / "close-request.json", close_request)
        session["source_close_requested"] = True
        session["close_sent"] = True
        self._send(session, close_request)

    def _consume_frame(self, session: dict[str, Any], line: str) -> None:
        frame = json.loads(line)
        if not isinstance(frame, dict) or frame.get("transport") != TRANSPORT:
            raise ValueError("retained CLI stdout frame has unexpected transport")
        kind = frame.get("kind")
        session_dir: Path = session["session_dir"]
        if kind in ("ready", "failure"):
            json_text = frame.get("json_text")
            tjs_text = frame.get("tjs_text")
            if not isinstance(json_text, str) or not isinstance(tjs_text, str):
                raise ValueError(f"retained CLI {kind} frame lacks exact JSON/TJS text")
            payload = json.loads(json_text)
            if not isinstance(payload, dict) or payload.get("session_id") != session["session_id"]:
                raise ValueError(f"retained CLI {kind} payload session identity mismatch")
            if kind == "ready":
                receipt_text = frame.get("bootstrap_receipt_json_text")
                receipt_sha = frame.get("bootstrap_receipt_sha256")
                if not isinstance(receipt_text, str) or not isinstance(receipt_sha, str):
                    raise ValueError("retained CLI ready frame lacks bootstrap receipt")
                actual_receipt_sha = sha256_bytes(receipt_text.encode("utf-8"))
                if actual_receipt_sha != receipt_sha or payload.get("bootstrap_receipt_sha256") != receipt_sha:
                    raise ValueError("retained CLI bootstrap receipt SHA mismatch")
                if int(payload.get("process_id", 0)) != session["process_id"]:
                    raise ValueError("retained CLI ready PID differs from owned process handle")
                if payload.get("ready") != 1 or payload.get("initialized_once") is not True or payload.get("event_payloads_seeded") is not False:
                    raise ValueError("retained CLI ready payload does not prove one-time event-free initialization")
                exact_text(session_dir / "bootstrap.receipt.json", receipt_text)
                exact_text(session_dir / "session.ready.json", json_text)
                exact_text(session_dir / "session.ready.tjs", tjs_text)
                session["ready"] = payload
                self.backend_observations[str(session_dir.resolve())] = {
                    "pid": session["process_id"],
                    "creation_time_filetime": int(session["creation_time_filetime"] or 0),
                }
                return
            exact_text(session_dir / "session.failed.json", json_text)
            exact_text(session_dir / "session.failed.tjs", tjs_text)
            session["failure"] = payload
            return

        if kind == "response":
            json_text = frame.get("json_text")
            tjs_text = frame.get("tjs_text")
            call_id = session.get("pending_call_id")
            if not isinstance(json_text, str) or not isinstance(tjs_text, str) or not call_id:
                raise ValueError("retained CLI response frame lacks payload or pending call")
            payload = json.loads(json_text)
            if not isinstance(payload, dict) or payload.get("session_id") != session["session_id"]:
                raise ValueError("retained CLI response session identity mismatch")
            if payload.get("ok") == 1:
                if payload.get("vm_call_id") != call_id:
                    raise ValueError("retained CLI response call identity mismatch")
                receipt_text = frame.get("receipt_json_text")
                receipt_tjs = frame.get("receipt_tjs_text")
                if not isinstance(receipt_text, str) or not isinstance(receipt_tjs, str):
                    raise ValueError("successful retained CLI response lacks helper receipt bindings")
                expected_receipt = session_dir / "responses" / f"{call_id}.receipt.json"
                if Path(str(payload.get("receipt_path", ""))).resolve() != expected_receipt.resolve():
                    raise ValueError("retained CLI receipt path does not match the owned session response path")
                if sha256_bytes(receipt_text.encode("utf-8")) != payload.get("receipt_sha256"):
                    raise ValueError("retained CLI helper receipt SHA mismatch")
                presentation = frame.get("presentation")
                if presentation is not None:
                    expected_image = session_dir / "frames" / f"{call_id}.png"
                    meta = payload.get("presentation")
                    if not isinstance(presentation, dict) or not isinstance(meta, dict):
                        raise ValueError("source presentation metadata absent")
                    if Path(str(presentation.get("path", ""))).resolve() != expected_image.resolve() or Path(str(meta.get("path", ""))).resolve() != expected_image.resolve():
                        raise ValueError("source presentation path escapes owned call")
                    encoded = presentation.get("png_hex")
                    if not isinstance(encoded, str) or len(encoded) > 16 * 1024 * 1024:
                        raise ValueError("source presentation exceeds bounded PNG transport")
                    image_bytes = bytes.fromhex(encoded)
                    digest = sha256_bytes(image_bytes)
                    if digest != presentation.get("png_sha256") or digest != meta.get("png_sha256"):
                        raise ValueError("source presentation SHA mismatch")
                    if image_bytes[:8] != b"\x89PNG\r\n\x1a\n" or image_bytes[16:24] != b"\x00\x00\x05\x00\x00\x00\x02\xd0":
                        raise ValueError("source presentation PNG dimensions/format invalid")
                    expected_image.parent.mkdir(exist_ok=True)
                    with expected_image.open("xb") as output:
                        output.write(image_bytes)
                exact_text(expected_receipt, receipt_text)
                exact_text(session_dir / "responses" / f"{call_id}.receipt.tjs", receipt_tjs)
            exact_text(session_dir / "responses" / f"{call_id}.json", json_text)
            exact_text(session_dir / "responses" / f"{call_id}.tjs", tjs_text)
            session["response_received"] = True
            session["response_payload"] = payload
            session["call_history"].append({"call_id": call_id, "operation": payload.get("operation", "legacy_slot"), "status": payload.get("status"), "ok": payload.get("ok")})
            session["pending_call_id"] = None
            return

        if kind == "close":
            json_text = frame.get("json_text")
            tjs_text = frame.get("tjs_text")
            if not isinstance(json_text, str) or not isinstance(tjs_text, str):
                raise ValueError("retained CLI close frame lacks exact JSON/TJS text")
            payload = json.loads(json_text)
            if not isinstance(payload, dict) or payload.get("session_id") != session["session_id"] or payload.get("status") != "closed":
                raise ValueError("retained CLI close payload identity/status mismatch")
            if int(payload.get("process_id", 0)) != session["process_id"]:
                raise ValueError("retained CLI close PID differs from owned process")
            exact_text(session_dir / "session.final.json", json_text)
            exact_text(session_dir / "session.closed.tjs", tjs_text)
            session["close_received"] = True
            session["final_payload"] = payload
            return

        raise ValueError(f"unknown retained CLI envelope kind {kind!r}")

    def _pump(self, session: dict[str, Any]) -> None:
        output: queue.Queue[tuple[str, str | None]] = session["stdout_queue"]
        while True:
            try:
                channel, line = output.get_nowait()
            except queue.Empty:
                return
            if channel == "eof":
                session["stdout_eof"] = True
                continue
            if channel != "stdout" or line is None:
                continue
            try:
                self._consume_frame(session, line)
            except Exception as exc:
                message = f"{session['session_id']}: {type(exc).__name__}: {exc}"
                self.protocol_errors.append(message)
                session["transport_error"] = message

    def poll(self) -> None:
        if self.inbox_dir.is_dir():
            for pattern, operation in (("*.start.json", "start"), ("*.call.json", "call"), ("*.close.json", "close")):
                for path in sorted(self.inbox_dir.glob(pattern)):
                    resolved = path.resolve()
                    if resolved in self.seen_inbox:
                        continue
                    self.seen_inbox.add(resolved)
                    try:
                        envelope = read_json(path)
                        if operation == "start":
                            self._start_session(path, envelope)
                        elif operation == "call":
                            self._source_call(path, envelope)
                        else:
                            self._source_close(path, envelope)
                    except Exception as exc:
                        self.protocol_errors.append(f"{path.name}: {type(exc).__name__}: {exc}")
        for session in self.sessions.values():
            self._pump(session)

    def finish_after_source(self, grace_seconds: float = 8.0) -> None:
        deadline = time.monotonic() + grace_seconds
        while time.monotonic() < deadline:
            self.poll()
            if all(
                session["close_received"]
                or session["failure"] is not None
                or (session["process"].poll() is not None and session.get("stdout_eof"))
                for session in self.sessions.values()
            ):
                break
            time.sleep(0.025)

        for session in self.sessions.values():
            self.poll()
            process = session["process"]
            if process.poll() is None and session["ready"] is not None and not session["close_sent"]:
                cleanup_id = f"{session['session_id']}_host_cleanup"
                close_request = {"session_id": session["session_id"], "close_id": cleanup_id}
                json_artifact(session["session_dir"] / "host-cleanup-request.json", close_request)
                session["host_cleanup_close"] = True
                session["close_sent"] = True
                try:
                    self._send(session, close_request)
                except Exception as exc:
                    self.protocol_errors.append(f"{session['session_id']}: host cleanup send failed: {exc}")

        cleanup_deadline = time.monotonic() + 5.0
        while time.monotonic() < cleanup_deadline:
            self.poll()
            if all(session["process"].poll() is not None and session.get("stdout_eof") for session in self.sessions.values()):
                break
            time.sleep(0.025)

        for session in self.sessions.values():
            process = session["process"]
            if process.poll() is None:
                # The Popen handle is the exact owned process identity; no name/PID search is used.
                process.terminate()
                try:
                    process.wait(timeout=3.0)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3.0)
            self._pump(session)
            session["return_code"] = process.returncode
            session["stderr_tail_text"] = "\n".join(session["stderr_tail"][-40:])
            pid = int(session["process_id"])
            current_ft = process_creation_filetime(pid)
            session["server_exited_after_close"] = process.poll() is not None
            session["process_identity_still_matches"] = bool(
                session["creation_time_filetime"] and current_ft == session["creation_time_filetime"]
            )
            for item in self.client_writers:
                if item.get("observed_creation_time_filetime"):
                    writer_pid = int(item["pid"])
                    item["cleanup_status"] = terminate_if_same_process(
                        writer_pid, int(item["observed_creation_time_filetime"])
                    )

    def summary(self) -> dict[str, Any]:
        backend_processes = []
        for session in self.sessions.values():
            backend_processes.append(
                {
                    "session_id": session["session_id"],
                    "session_dir": str(session["session_dir"]),
                    "pid": session["process_id"],
                    "creation_time_filetime": session["creation_time_filetime"],
                    "ready_received": session["ready"] is not None,
                    "failure_received": session["failure"] is not None,
                    "source_call_received": session["call_received"],
                    "source_response_received": session["response_received"],
                    "source_call_history": session["call_history"],
                    "source_close_requested": session["source_close_requested"],
                    "close_received": session["close_received"],
                    "host_cleanup_close": session["host_cleanup_close"],
                    "return_code": session.get("return_code"),
                    "process_identity_still_matches": session.get("process_identity_still_matches"),
                    "server_exited_after_close": session.get("server_exited_after_close"),
                    "transport_error": session.get("transport_error"),
                    "stderr_tail": session.get("stderr_tail_text", ""),
                    "launched_argv": session["launched_argv"],
                }
            )
        return {
            "transport": TRANSPORT,
            "session_start_count": len(self.sessions),
            "backend_processes": backend_processes,
            "backend_process_observations": self.backend_observations,
            "client_writer_observations": self.client_writers,
            "protocol_errors": self.protocol_errors,
            "session_parent": str(self.session_parent),
            "inbox_dir": str(self.inbox_dir),
            "backend_file_writer": "R05 outer Python runner writes every session artifact; source-side Python client writes only one atomic inbox message per lifecycle operation",
        }
