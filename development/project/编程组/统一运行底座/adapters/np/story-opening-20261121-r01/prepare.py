"""NP story profile setup and lifecycle integration for the unified runner."""
import concurrent.futures
import hashlib
import importlib.util
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
WORKSPACE = Path(r"X:\ZCode Workspace\Galgame")
PROGRAMMING = WORKSPACE / "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组"
BORROW = Path(r"X:\E盘暂存\codex借用\临时\unified-semantics-20261114")
ADAPTERS = PROGRAMMING / "统一运行底座/adapters/np"
ASSETS = PROGRAMMING.parent / "资源组/krkr素材库/np"
DEPS = {
    "transport": ADAPTERS / "runtime/bridge.tjs",
    "soundGain": ADAPTERS / "np_audio_semantics_2922_target_r03.tjs",
    "sound": BORROW / "np-20261121-sound/choice_sound.tjs",
    "choice": BORROW / "np-20261121-window/r02/choice_window.tjs",
    "textRenderer": BORROW / "astra-3018-np-text/text_layer.tjs",
    "bgmBinding": BORROW / "executor2806/resume-20261114-170041/np_audio_source_bound_2806_r09.tjs",
    "bgmDevice": HERE / "story_bgm.tjs",
}
PRIVATE = PROGRAMMING / "工具/r_private_desktop_process.py"


def storage(path, directory=False):
    raw = path.resolve().as_posix()
    uri = "file://./" + raw[0].lower() + raw[2:]
    return uri.rstrip("/") + "/" if directory else uri


def read_text(path):
    raw = path.read_bytes()
    return raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig").strip()


def publish(path, content):
    draft = path.with_suffix(".publish")
    with draft.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content)
    draft.rename(path)


class SourceSidecar:
    def __init__(self, inbox, exe, mode, run_id, temp, source_limit):
        self.inbox = inbox
        self.exe = exe
        self.mode = mode
        self.run_id = run_id
        self.temp = temp
        self.source_limit = source_limit
        self.pool = None
        self.future = None
        self.process = None
        self.receipt = None
        self.terminal = False
        self.protocol_errors = []

    def poll(self):
        if self.terminal:
            return
        if self.future is None:
            ready = self.inbox / "ready.txt"
            if not ready.is_file():
                return
            try:
                reported = read_text(ready)
            except (UnicodeError, PermissionError):
                return
            # The UTF-16 write is synchronous in KRKR, but an outside poll can
            # see an incomplete string until the stream closes.
            if reported != self.run_id:
                if not self.run_id.startswith(reported):
                    raise ValueError("NP source ready run ID mismatch")
                return
            self.start()
        if self.future.done():
            self.collect()
            state, reason, position = self.terminal_disposition()
            publish(self.inbox / "terminal.tjs",
                    "global.NPWindowTerminal = " + json.dumps([state, reason, position], ensure_ascii=False) + ";")
            self.terminal = True

    def start(self):
        spec = importlib.util.spec_from_file_location("np_story_private", PRIVATE)
        private = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(private)
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        env = {"TEMP": str(self.temp), "TMP": str(self.temp), "PYTHONDONTWRITEBYTECODE": "1"}
        self.future = self.pool.submit(
            private.run_private,
            [str(self.exe), str(self.inbox / "source.json"), self.mode], WORKSPACE, env, self.source_limit,
        )

    def collect(self):
        if self.process is not None:
            return
        self.process = self.future.result()
        path = self.inbox / "source.json"
        if not self.process.get("cleanup_ok") or self.process.get("returncode") != 0:
            self.protocol_errors.append("source runner exit or cleanup failed")
        if not path.is_file():
            self.protocol_errors.append("source receipt missing")
            return
        self.receipt = json.loads(path.read_bytes())

    def terminal_disposition(self):
        if self.protocol_errors or self.receipt is None:
            return "failed", "NP_STORY_SOURCE_PROCESS_FAILED", "source"
        row = self.receipt
        branch = row.get("branch") or {}
        if (row.get("result") == "reached_branch" and self.mode == "seen"
                and (branch.get("module"), branch.get("code")) == ("start_oretuba", 0x234)):
            return "completed", "NP_STORY_SKIP_RETURNED", "start_oretuba@0x234"
        page = row.get("story", {}).get("active_page") or {}
        if (row.get("result") == "opening_next_wait" and row["story"]["finished_pages"] >= 2
                and page.get("source_phase") == "waiting"):
            return "completed", "NP_STORY_OPENING_NEXT_WAIT", f"{page['scene']}@{page['code']:#x}"
        if row.get("result") == "opening_pages_returned" and row["story"]["finished_pages"] == 2:
            last = row["last"]
            return "completed", "NP_STORY_OPENING_PAGES_RETURNED", f"{last[0]}@{last[1]:#x}"
        if row.get("result") == "host_cancelled":
            return "stopped", "NP_STORY_SOURCE_CANCELLED", "source"
        return "blocked", row.get("end") or row["result"], f"{row['module']}@{row['pc']:#x}"

    def finish_after_source(self, grace_seconds=8):
        if self.future is None:
            return
        try:
            if not self.future.done():
                cancel = self.inbox / "cancel.txt"
                if not cancel.exists():
                    publish(cancel, "cancel|end")
                try:
                    self.future.result(timeout=grace_seconds)
                except concurrent.futures.TimeoutError:
                    self.protocol_errors.append("source ignored cancel within grace period")
            self.collect()
        finally:
            self.pool.shutdown(wait=True)

    def summary(self):
        return {
            "process": self.process, "protocol_errors": self.protocol_errors,
            "started": self.future is not None, "mode": self.mode,
            "result": self.receipt.get("result") if self.receipt else None,
            "source_receipt": str(self.inbox / "source.json") if self.receipt else None,
            "cleanup_ok": bool(self.future is None or self.process and self.process["cleanup_ok"] and not self.protocol_errors),
        }


def prepare(runtime, request):
    mode = request.get("mode", "new")
    expected = request["backendSha256"]
    exe = Path(request["backendExe"]).resolve(strict=True)
    if mode not in ("new", "seen"):
        raise ValueError("NP story source mode must be new or seen")
    exe.relative_to((BORROW / "np-20261121-story").resolve())
    if not re.fullmatch(r"[0-9a-f]{64}", expected) or hashlib.sha256(exe.read_bytes()).hexdigest() != expected:
        raise ValueError("NP story source binary pin mismatch")
    runtime = Path(runtime).resolve()
    run_id = request.get("runId", runtime.name)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", run_id):
        raise ValueError("NP story run ID invalid")
    inbox = runtime / "exchange"
    inbox.mkdir(exist_ok=False)
    sidecar = SourceSidecar(inbox, exe, mode, run_id, runtime / "tmp", 95)
    normalized = {"runId": run_id, "inbox": storage(inbox, directory=True),
                  "audit": request.get("audit", False) is True}
    normalized.update({key: storage(value) for key, value in DEPS.items()})
    return {"request": normalized, "resourceRoots": {"npAudioAssets": storage(ASSETS, directory=True)},
            "width": 1280, "height": 720, "sidecar": sidecar}


def sidecar_result(sidecar):
    return sidecar.summary()
