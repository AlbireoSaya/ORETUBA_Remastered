#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OT H657 real-audio host probe (thread 199).

Runs the *production* adapter file in the target 32-bit TVP with a real
Window and two real WaveSoundBuffer objects.  It exercises:

  * the real OTK10SourceController657AdapterBindSoundBuffers host,
  * the production OTK10SourceController657Bind/Tick/Close native path,
  * one logical child = source A then source B (B opened on the same
    WaveSoundBuffer, never a second WaveSoundBuffer),
  * real format/length read from WaveSoundBuffer frequency/channels/bits/
    totalTime for both BGM01 cache files,
  * A -> B switching, B loop, B non-loop end, stop.

The probe is deliberately a separate, new, empty output directory.  It never
starts the game, a scene, or an input loop.  It launches TVP on a private
desktop through the existing r_private_desktop_process helper and enforces a
hard timeout.  The caller (node 193) owns the actual window grant.

The probe does NOT replace the production adapter with a parallel player: it
copies the real adapter/native bytes into the probe game folder and loads
them with Scripts.execStorage.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import shutil
import sys
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
WORKSPACE = Path(r"E:\ZCode Workspace\Galgame")
ISSUE_ROOT = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02")
H_ROOT = ISSUE_ROOT / "dispatch-20261104-thread199-ot-audio-host-backend"
OT_DIR = WORKSPACE / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "原作忠实层" / "OT"
DEFAULT_ADAPTER = OT_DIR / "ot_source_controller657_adapter.tjs"
DEFAULT_NATIVE = OT_DIR / "ot_source_controller657_native.tjs"
DEFAULT_RUNTIME = Path(
    r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59"
    r"\candidate\ot\runtime\tvpwin32.exe"
)
CACHE_ROOT = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261103-thread153-runner-repair"
    r"\ot-controller657-secondary-chain-153-20261104-r5\audio-cache"
)
CACHE_A = CACHE_ROOT / "bgm01a.ogg"
CACHE_B = CACHE_ROOT / "bgm01b.ogg"
BASELINE_4FCF = H_ROOT / "baseline-4fcf" / "ot_source_controller657_adapter.tjs"
MAX_SEC = 60
DEFAULT_SEC = 45

TJS_TEMPLATE = r'''// ot657 production audio host probe (thread 199).
// Real Window + real WaveSoundBuffer + real production adapter/native.
// No game, no scene, no input.  One logical child = A then B.

var OTK10NativeHandlers = %[];
var OTK10Log = function (code, message)
{
    try { Debug.message("[OTK10] " + code + " " + message); } catch (eLog) { }
};
var OTK10Missing = function (value)
{
    var t = typeof value;
    return (t == "void" || t == "undefined" || t == "Undefined" ||
            value === null);
};
var OTK10IsFunction = function (value)
{
    if (OTK10Missing(value)) return 0;
    try { return (value instanceof "Function") ? 1 : 0; }
    catch (eFn) { return 0; }
};

function OTK10ProbeLog(tag, message)
{
    try { Debug.message("[OT657PROBE] " + tag + " " + message); }
    catch (eProbeLog) { }
}

function OTK10ProbeStatus(buffer)
{
    try { return "" + buffer.status; } catch (eStatus) { return "?"; }
}

function OTK10ProbePosition(buffer)
{
    try { return 0 + buffer.position; } catch (ePos) { return -1; }
}

function OTK10ProbeLength(buffer)
{
    try { return 0 + buffer.totalTime; } catch (eLen) { return -1; }
}

function OTK10ProbeLooping(buffer)
{
    try { return buffer.looping ? 1 : 0; } catch (eLoop) { return -1; }
}

function OTK10ProbeFail(reason)
{
    OTK10ProbeLog("CHECK_FAIL", reason);
    return 1;
}

var OTK10ProbeTimer = void;
var OTK10ProbeStage = "";
var OTK10ProbeDeadline = 0;
var OTK10ProbeFinished = 0;

function OTK10ProbeSchedule(stage, delayMs)
{
    OTK10ProbeStage = stage;
    OTK10ProbeDeadline = 0 + System.getTickCount() + delayMs;
}

function OTK10ProbeFinish()
{
    if (OTK10ProbeFinished == 1) return;
    OTK10ProbeFinished = 1;
    try
    {
        if (!OTK10Missing(OTK10ProbeTimer))
            OTK10ProbeTimer.enabled = false;
    }
    catch (eDisableTimer) { }
    if (fail == 0) OTK10ProbeLog("RESULT", "PASS");
    else
    {
        OTK10ProbeLog("RESULT", "FAIL:" + fail);
        if (!OTK10Missing(host))
        {
            try { host.stop(0); } catch (eStop0) { }
            try { host.stop(1); } catch (eStop1) { }
        }
    }
    try { System.exit(); } catch (eExit) { }
}

function OTK10ProbeSeek(buffer, target, tag, length)
{
    buffer.position = target;
    var actual = OTK10ProbePosition(buffer);
    OTK10ProbeLog(tag, "target=" + target + " actual=" + actual +
        " length=" + length);
    if (actual < target - 1000 || actual > target + 1000)
        return 0;
    return 1;
}

function OTK10ProbeOnTimer()
{
    if (OTK10ProbeFinished == 1) return;
    var now = 0 + System.getTickCount();
    try { OTK10SourceController657AdapterTick(now); }
    catch (eTick) 
    {
        OTK10ProbeLog("TICK_ERROR", eTick.message);
        fail = 1;
        OTK10ProbeFinish();
        return;
    }
    if (now < OTK10ProbeDeadline) return;

    var s0 = void;
    var s1 = void;
    var target = 0;
    var position = -1;
    var status = "";
    if (OTK10ProbeStage == "wait-close")
    {
        s1 = host.getStream(1);
        OTK10ProbeLog("AFTER_CLOSE",
            "active=" + host.getActiveIndex() +
            " s1_status=" + OTK10ProbeStatus(s1.buffer) +
            " s1_phase=" + s1.segment_phase +
            " s1_volume=" + s1.volume100 +
            " s1_a_ms=" + s1.a_length_ms +
            " s1_b_ms=" + s1.b_length_ms +
            " s1_logical_ms=" + s1.logical_length_ms);
        if (s1.a_length_ms <= 1000 || s1.b_length_ms <= 0)
        {
            fail = OTK10ProbeFail("length");
            OTK10ProbeFinish();
            return;
        }
        target = s1.a_length_ms - 2000;
        if (OTK10ProbeSeek(s1.buffer, target, "SEEK_A", s1.a_length_ms) == 0)
        {
            fail = OTK10ProbeFail("seek-a-not-applied");
            OTK10ProbeFinish();
            return;
        }
        OTK10ProbeSchedule("wait-switch", 3000);
        return;
    }
    if (OTK10ProbeStage == "wait-switch")
    {
        s1 = host.getStream(1);
        OTK10ProbeLog("AFTER_SWITCH",
            "phase=" + s1.segment_phase +
            " status=" + OTK10ProbeStatus(s1.buffer) +
            " pos=" + OTK10ProbePosition(s1.buffer) +
            " loop=" + OTK10ProbeLooping(s1.buffer) +
            " b_ms=" + s1.b_length_ms);
        if (s1.segment_phase != 2)
        {
            fail = OTK10ProbeFail("secondary-not-started");
            OTK10ProbeFinish();
            return;
        }
        if (OTK10ProbeLooping(s1.buffer) != 1)
        {
            fail = OTK10ProbeFail("loop-not-set");
            OTK10ProbeFinish();
            return;
        }
        target = s1.b_length_ms - 2000;
        if (OTK10ProbeSeek(s1.buffer, target, "SEEK_B", s1.b_length_ms) == 0)
        {
            fail = OTK10ProbeFail("seek-b-not-applied");
            OTK10ProbeFinish();
            return;
        }
        OTK10ProbeSchedule("wait-loop", 3000);
        return;
    }
    if (OTK10ProbeStage == "wait-loop")
    {
        s1 = host.getStream(1);
        OTK10ProbeLog("LOOP_CHECK",
            "phase=" + s1.segment_phase +
            " status=" + OTK10ProbeStatus(s1.buffer) +
            " looping=" + OTK10ProbeLooping(s1.buffer) +
            " pos=" + OTK10ProbePosition(s1.buffer) +
            " b_ms=" + s1.b_length_ms);
        if (s1.segment_phase != 2 ||
            OTK10ProbeStatus(s1.buffer) != "play" ||
            OTK10ProbeLooping(s1.buffer) != 1)
        {
            fail = OTK10ProbeFail("loop-b-not-playing");
            OTK10ProbeFinish();
            return;
        }
        host.stop(1);
        s1 = host.getStream(1);
        status = OTK10ProbeStatus(s1.buffer);
        OTK10ProbeLog("STOP_CHECK",
            "status=" + status + " phase=" + s1.segment_phase);
        if (status != "stop" || s1.segment_phase != 0)
        {
            fail = OTK10ProbeFail("stop");
            OTK10ProbeFinish();
            return;
        }
        var record2 = OTK10SourceController657Create(host, manager);
        var bind2 = -99;
        try
        {
            bind2 = OTK10SourceController657Bind(record2, 500,
                "BGM\\BGM01A.OGG", 0, "BGM\\BGM01B.OGG", 0xFFFF, 100);
        }
        catch (eBind2)
        {
            OTK10ProbeLog("BIND2_EXCEPTION", eBind2.message);
            fail = 1;
        }
        OTK10ProbeLog("BIND2", "status=" + bind2);
        if (bind2 != 0)
        {
            fail = 1;
            OTK10ProbeFinish();
            return;
        }
        OTK10ProbeSchedule("wait-b2-close", 900);
        return;
    }
    if (OTK10ProbeStage == "wait-b2-close")
    {
        s0 = host.getStream(0);
        OTK10ProbeLog("B2_AFTER_CLOSE",
            "active=" + host.getActiveIndex() +
            " s0_status=" + OTK10ProbeStatus(s0.buffer) +
            " s0_phase=" + s0.segment_phase +
            " s0_a_ms=" + s0.a_length_ms +
            " s0_b_ms=" + s0.b_length_ms);
        if (s0.a_length_ms <= 1000 || s0.b_length_ms <= 0)
        {
            fail = OTK10ProbeFail("length2");
            OTK10ProbeFinish();
            return;
        }
        target = s0.a_length_ms - 2000;
        if (OTK10ProbeSeek(s0.buffer, target, "SEEK_A2", s0.a_length_ms) == 0)
        {
            fail = OTK10ProbeFail("seek-a2-not-applied");
            OTK10ProbeFinish();
            return;
        }
        OTK10ProbeSchedule("wait-b2-switch", 3000);
        return;
    }
    if (OTK10ProbeStage == "wait-b2-switch")
    {
        s0 = host.getStream(0);
        status = OTK10ProbeStatus(s0.buffer);
        position = OTK10ProbePosition(s0.buffer);
        OTK10ProbeLog("B2_SWITCH",
            "phase=" + s0.segment_phase +
            " status=" + status +
            " looping=" + OTK10ProbeLooping(s0.buffer) +
            " pos=" + position + " b_ms=" + s0.b_length_ms);
        if (s0.segment_phase != 2 || OTK10ProbeLooping(s0.buffer) != 0)
        {
            fail = OTK10ProbeFail("b2-secondary");
            OTK10ProbeFinish();
            return;
        }
        target = s0.b_length_ms - 2000;
        if (OTK10ProbeSeek(s0.buffer, target, "SEEK_B2", s0.b_length_ms) == 0)
        {
            fail = OTK10ProbeFail("seek-b2-not-applied");
            OTK10ProbeFinish();
            return;
        }
        OTK10ProbeSchedule("wait-b2-end", 3000);
        return;
    }
    if (OTK10ProbeStage == "wait-b2-end")
    {
        s0 = host.getStream(0);
        status = OTK10ProbeStatus(s0.buffer);
        position = OTK10ProbePosition(s0.buffer);
        OTK10ProbeLog("B2_END",
            "phase=" + s0.segment_phase +
            " status=" + status +
            " looping=" + OTK10ProbeLooping(s0.buffer) +
            " pos=" + position + " b_ms=" + s0.b_length_ms);
        if (s0.segment_phase != 0 || status != "stop")
        {
            if (status == "play" && s0.b_length_ms > 0 &&
                position >= s0.b_length_ms - 200)
                fail = OTK10ProbeFail("b2-terminal-state-not-closed");
            else
                fail = OTK10ProbeFail("b2-playback-not-at-end");
            OTK10ProbeFinish();
            return;
        }
        host.stop(0);
        OTK10ProbeLog("B2_STOP",
            "status=" + OTK10ProbeStatus(host.getStream(0).buffer));
        OTK10ProbeFinish();
        return;
    }
    OTK10ProbeLog("TIMER_STATE_UNKNOWN", OTK10ProbeStage);
    fail = 1;
    OTK10ProbeFinish();
}

function OTK10ProbeStartAsync()
{
    try
    {
        OTK10ProbeTimer = new Timer(OTK10ProbeOnTimer, '');
        OTK10ProbeTimer.interval = 16;
        OTK10ProbeSchedule("wait-close", 1600);
        OTK10ProbeLog("TIMER_START", "interval_ms=16 close_wait_ms=1600");
        OTK10ProbeTimer.enabled = true;
    }
    catch (eTimer)
    {
        OTK10ProbeLog("TIMER_FAIL", eTimer.message);
        fail = 1;
        OTK10ProbeFinish();
    }
}

var fail = 0;
try
{
    Scripts.execStorage("ot_source_controller657_native.tjs");
    OTK10ProbeLog("NATIVE_LOAD_OK", "");
}
catch (eNative)
{
    OTK10ProbeLog("NATIVE_LOAD_FAIL", eNative.message);
    fail = 1;
}
try
{
    Scripts.execStorage("ot_source_controller657_adapter.tjs");
    OTK10ProbeLog("ADAPTER_LOAD_OK", "");
}
catch (eAdapter)
{
    OTK10ProbeLog("ADAPTER_LOAD_FAIL", eAdapter.message);
    fail = 1;
}
if (fail == 1)
{
    OTK10ProbeLog("RESULT", "FAIL:load");
    System.exit();
}
try
{
    OTK10ProbeLog("INSTALL", "" + OTK10SourceController657AdapterInstall());
}
catch (eInstall)
{
    OTK10ProbeLog("INSTALL_FAIL", eInstall.message);
    fail = 1;
}
try
{
    Plugins.link("wuvorbis.dll");
    OTK10ProbeLog("PLUGIN_OK", "wuvorbis");
}
catch (ePlugin)
{
    OTK10ProbeLog("PLUGIN_FAIL", ePlugin.message);
}

var win = void;
var bufA = void;
var bufB = void;
var bufC = void;
if (fail == 0)
{
    try
    {
        win = new Window();
        win.visible = false;
        OTK10ProbeLog("WINDOW_OK", "visible=0");
    }
    catch (eWindow)
    {
        OTK10ProbeLog("WINDOW_FAIL", eWindow.message);
        fail = 1;
    }
}
if (fail == 0)
{
    try
    {
        bufA = new WaveSoundBuffer(win);
        OTK10ProbeLog("BUFFER_A_OK", "status=" + OTK10ProbeStatus(bufA));
    }
    catch (eBufA)
    {
        OTK10ProbeLog("BUFFER_A_FAIL", eBufA.message);
        fail = 1;
    }
}
if (fail == 0)
{
    try
    {
        bufB = new WaveSoundBuffer(win);
        OTK10ProbeLog("BUFFER_B_OK", "status=" + OTK10ProbeStatus(bufB));
    }
    catch (eBufB)
    {
        OTK10ProbeLog("BUFFER_B_FAIL", eBufB.message);
        fail = 1;
    }
}
if (fail == 0)
{
    try
    {
        bufC = new WaveSoundBuffer(win);
        OTK10ProbeLog("BUFFER_C_OK", "status=" + OTK10ProbeStatus(bufC));
    }
    catch (eBufC)
    {
        OTK10ProbeLog("BUFFER_C_FAIL", eBufC.message);
        fail = 1;
    }
}
if (fail == 1)
{
    OTK10ProbeLog("RESULT", "FAIL:buffers");
    System.exit();
}

var host = void;
try
{
    host = OTK10SourceController657AdapterBindSoundBuffers(
        [bufA, bufB, bufC],
        function () { return 0 + System.getTickCount(); },
        "ot657-audio-host-probe");
    host.window = win;
    OTK10ProbeLog("HOST_BIND_OK",
        "kind=" + host.kind + " active=" + host.getActiveIndex() +
        " pair_ready=" + host.pair_ready);
}
catch (eHost)
{
    OTK10ProbeLog("HOST_BIND_FAIL", eHost.message);
    fail = 1;
}
if (fail == 1)
{
    OTK10ProbeLog("RESULT", "FAIL:host");
    System.exit();
}

var manager = %[kind: "ot657-probe-manager/1"];
var record = void;
try
{
    record = OTK10SourceController657Create(host, manager);
}
catch (eCreate)
{
    OTK10ProbeLog("CREATE_FAIL", eCreate.message);
    fail = 1;
}
var bindStatus = -99;
if (fail == 0)
{
    OTK10ProbeLog("BIND_ENTER", "record_ready=1");
    try
    {
        bindStatus = OTK10SourceController657Bind(record, 1000,
            "BGM\\BGM01A.OGG", 1, "BGM\\BGM01B.OGG", 0xFFFF, 100);
    }
    catch (eBind)
    {
        OTK10ProbeLog("BIND_EXCEPTION", eBind.message);
        fail = 1;
    }
    OTK10ProbeLog("BIND_RETURN", "status=" + bindStatus);
}
OTK10ProbeLog("BIND", "status=" + bindStatus);
if (bindStatus != 0) fail = 1;

if (fail == 0) OTK10ProbeStartAsync();
else OTK10ProbeFinish();
'''


def now_local() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="milliseconds")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def exact_filetime(pid: int):
    import ctypes
    import ctypes.wintypes as wintypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.OpenProcess.restype = wintypes.HANDLE
    k.GetProcessTimes.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
    ]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = k.OpenProcess(0x1000, False, int(pid))
    if not handle:
        return None
    try:
        c = wintypes.FILETIME()
        x = wintypes.FILETIME()
        a = wintypes.FILETIME()
        b = wintypes.FILETIME()
        if not k.GetProcessTimes(
            handle, ctypes.byref(c), ctypes.byref(x),
            ctypes.byref(a), ctypes.byref(b)
        ):
            return None
        return (int(c.dwHighDateTime) << 32) | int(c.dwLowDateTime)
    finally:
        k.CloseHandle(handle)


def tvp_peers():
    try:
        import psutil
    except ImportError:
        return None
    rows = []
    for p in psutil.process_iter(["pid", "name", "exe", "cmdline"]):
        try:
            if (p.info.get("name") or "").casefold() != "tvpwin32.exe":
                continue
            pid = int(p.info["pid"])
            rows.append({
                "pid": pid,
                "exe": p.info.get("exe"),
                "cmdline": p.info.get("cmdline"),
                "creation_filetime_raw": exact_filetime(pid),
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return rows


def read_log(logs: Path, data: Path):
    for p in (logs / "krkr.console.log", data / "krkr.console.log"):
        if p.is_file():
            raw = p.read_bytes()
            try:
                return str(p), raw.decode("utf-16")
            except UnicodeError:
                return str(p), raw.decode("utf-16-le", errors="replace")
    return "", ""


def write_json(path: Path, value) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def parse_markers(text: str):
    lines = text.splitlines()
    probe = [ln for ln in lines if "[OT657PROBE]" in ln]
    adapter = [ln for ln in lines if "[OTK10] H657_" in ln]
    joined = "\n".join(probe)

    def has(needle: str) -> bool:
        return needle in joined

    def regex(pattern: str):
        m = re.search(pattern, joined)
        return m.group(1) if m else None

    markers = {
        "native_load_ok": has("NATIVE_LOAD_OK"),
        "adapter_load_ok": has("ADAPTER_LOAD_OK"),
        "install_ok": has("INSTALL 1"),
        "window_ok": has("WINDOW_OK"),
        "buffer_a_ok": has("BUFFER_A_OK"),
        "buffer_b_ok": has("BUFFER_B_OK"),
        "buffer_c_ok": has("BUFFER_C_OK"),
        "host_bind_ok": has("HOST_BIND_OK"),
        "bind_status_0": regex(r"\[OT657PROBE\] BIND status=(-?\d+)") == "0",
        "segments_open": any("H657_SEGMENTS_OPEN" in ln for ln in adapter),
        "after_close": has("AFTER_CLOSE"),
        "secondary_started": regex(
            r"\[OT657PROBE\] AFTER_SWITCH phase=(\d+)"
        ) == "2",
        "loop_b_playing": bool(re.search(
            r"\[OT657PROBE\] LOOP_CHECK phase=2 status=play looping=1\b",
            joined,
        )),
        "stop_ok": (
            regex(r"\[OT657PROBE\] STOP_CHECK status=(\w+)") == "stop"
        ),
        "bind2_status_0": regex(r"\[OT657PROBE\] BIND2 status=(-?\d+)") == "0",
        "b2_secondary": regex(
            r"\[OT657PROBE\] B2_SWITCH phase=(\d+)"
        ) == "2",
        "b2_end": bool(re.search(
            r"\[OT657PROBE\] B2_END phase=0 status=stop\b",
            joined,
        )),
        "result_pass": has("RESULT PASS"),
        "syntax_error": ("语法有误" in text or "syntax error" in text.lower()),
    }
    return markers, probe[-80:], adapter[-120:]


def check_layout(output: Path, adapter: Path, native: Path, runtime: Path):
    problems = []
    try:
        output.resolve().relative_to(H_ROOT.resolve())
    except ValueError:
        problems.append("output-outside-H")
    if output.exists() and any(output.iterdir()):
        problems.append("output-not-empty")
    for label, path in (
        ("adapter", adapter),
        ("native", native),
        ("runtime", runtime),
        ("cache-a", CACHE_A),
        ("cache-b", CACHE_B),
        ("baseline-4fcf", BASELINE_4FCF),
    ):
        if not path.is_file():
            problems.append(f"missing:{label}:{path}")
    return problems


def available_mib():
    try:
        import psutil
    except ImportError:
        return None
    try:
        return round(psutil.virtual_memory().available / 1048576.0, 1)
    except Exception:
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    ap.add_argument("--timeout", type=int, default=DEFAULT_SEC)
    ap.add_argument("--runtime", default=str(DEFAULT_RUNTIME))
    ap.add_argument("--source-adapter", default=str(DEFAULT_ADAPTER))
    ap.add_argument("--source-native", default=str(DEFAULT_NATIVE))
    ap.add_argument("--max-peers", type=int, default=0,
                    help="existing tvpwin32 peers allowed; default 0 is the "
                         "original exclusive-slot behavior")
    ap.add_argument("--ram-floor-mib", type=int, default=0,
                    help="required available physical RAM in MiB; 0 disables")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    output = Path(args.output).resolve()
    adapter = Path(args.source_adapter).resolve()
    native = Path(args.source_native).resolve()
    runtime = Path(args.runtime).resolve()
    max_peers = max(0, int(args.max_peers))
    ram_floor_mib = max(0, int(args.ram_floor_mib))
    peer_policy = {
        "max_peers": max_peers,
        "global_tvp_max": max_peers + 1,
        "owner_tvp_max": 1,
        "ram_floor_mib": ram_floor_mib,
        "allow_peer": max_peers >= 1,
    }
    problems = check_layout(output, adapter, native, runtime)
    peers = tvp_peers()
    available = available_mib()
    if peers is None:
        problems.append("psutil-missing")
    elif len(peers) > max_peers:
        problems.append(f"tvp-peer-limit:{len(peers)}>{max_peers}")
    if ram_floor_mib > 0:
        if available is None:
            problems.append("ram-unknown")
        elif available < ram_floor_mib:
            problems.append(f"ram-floor:{available:.1f}<{ram_floor_mib}")
    if problems:
        print(json.dumps({
            "schema": "apeiria.ot199.audio-host-probe/1",
            "status": "blocked" if any(
                p.startswith("tvp-peer") or p in (
                    "psutil-missing", "ram-unknown"
                ) or p.startswith("ram-floor")
                for p in problems
            ) else "refused",
            "problems": problems,
            "peers": peers,
            "available_mib": available,
            "peer_policy": peer_policy,
            "output": str(output),
            "launched": False,
        }, ensure_ascii=False))
        return 2

    timeout = max(5, min(int(args.timeout), MAX_SEC))
    source = {
        "adapter": {
            "path": str(adapter),
            "sha256": sha256(adapter),
            "bytes": adapter.stat().st_size,
        },
        "native": {
            "path": str(native),
            "sha256": sha256(native),
            "bytes": native.stat().st_size,
        },
        "baseline_4fcf": {
            "path": str(BASELINE_4FCF),
            "sha256": sha256(BASELINE_4FCF),
            "bytes": BASELINE_4FCF.stat().st_size,
        },
        "cache": {
            "root": str(CACHE_ROOT),
            "a": {"path": str(CACHE_A), "bytes": CACHE_A.stat().st_size},
            "b": {"path": str(CACHE_B), "bytes": CACHE_B.stat().st_size},
        },
        "runtime": {"path": str(runtime), "bytes": runtime.stat().st_size},
    }
    if args.check:
        print(json.dumps({
            "schema": "apeiria.ot199.audio-host-probe/1",
            "status": "ready",
            "check": True,
            "output": str(output),
            "timeout_s": timeout,
            "source": source,
            "peers": peers,
            "available_mib": available,
            "peer_policy": peer_policy,
            "launched": False,
        }, ensure_ascii=False))
        return 0

    output.mkdir(parents=True, exist_ok=True)
    probe = output / "probe"
    game = probe / "game"
    logs = probe / "logs"
    data = probe / "savedata"
    for p in (game, logs, data):
        p.mkdir(parents=True, exist_ok=True)
    for name, src in (
        ("ot_source_controller657_native.tjs", native),
        ("ot_source_controller657_adapter.tjs", adapter),
    ):
        shutil.copy2(src, game / name)
    (game / "startup.tjs").write_text(
        TJS_TEMPLATE, encoding="utf-8", newline="\n"
    )

    sys.path.insert(0, str(TOOLS))
    import r_private_desktop_process as private  # noqa: E402

    argv = [
        str(runtime),
        str(game),
        "-datapath=" + str(data),
        "-logdir=" + str(logs),
        "-userconf=no",
        "-forcelog=yes",
    ]
    started = now_local()
    started_clock = time.monotonic()
    run = private.run_private(argv, str(WORKSPACE), None, timeout=timeout)
    ended = now_local()
    duration = round(time.monotonic() - started_clock, 3)
    log_path, text = read_log(logs, data)
    markers, probe_lines, adapter_lines = parse_markers(text)

    required = (
        "native_load_ok",
        "adapter_load_ok",
        "install_ok",
        "window_ok",
        "buffer_a_ok",
        "buffer_b_ok",
        "buffer_c_ok",
        "host_bind_ok",
        "bind_status_0",
        "segments_open",
        "after_close",
        "secondary_started",
        "loop_b_playing",
        "stop_ok",
        "bind2_status_0",
        "b2_secondary",
        "b2_end",
        "result_pass",
    )
    ok = all(markers[k] for k in required) and not markers["syntax_error"]
    if run.get("returncode") is None:
        status = "timeout"
    elif ok:
        status = "pass"
    else:
        status = "fail"

    pid = run.get("pid")
    creation = run.get("creation_time")
    if creation is None and pid:
        creation = exact_filetime(int(pid))
    owned = {
        "schema": "apeiria.ot199.audio-host-probe-owned/1",
        "status": "terminal",
        "pid": pid,
        "creation_filetime_raw": str(creation or ""),
        "exe": str(runtime),
        "argv": argv,
        "terminal_receipt": str(output / "run-receipt.json"),
        "desktop_name": run.get("desktop_name"),
        "desktop_closed": run.get("desktop_closed"),
    }
    write_json(output / "owned_process.json", owned)

    evidence = {
        "schema": "apeiria.ot199.audio-host-probe/1",
        "status": status,
        "thread": "Apeiria thread 199",
        "issue": "ISSUE-20261011-02-original-fidelity",
        "started_local": started,
        "ended_local": ended,
        "duration_s": duration,
        "timeout_s": timeout,
        "output": str(output),
        "probe_game": str(game),
        "cwd": str(WORKSPACE),
        "argv": argv,
        "process": run,
        "pid": pid,
        "creation_filetime_raw": str(creation or ""),
        "log_path": log_path,
        "source": source,
        "peers_before": peers,
        "available_mib": available,
        "peer_policy": peer_policy,
        "markers": markers,
        "probe_lines": probe_lines,
        "adapter_h657_lines": adapter_lines,
        "claims": {
            "real_window": bool(markers["window_ok"]),
            "real_wave_sound_buffer": bool(
                markers["buffer_a_ok"] and markers["buffer_b_ok"]
            ),
            "real_format_probe_buffer": bool(markers["buffer_c_ok"]),
            "production_adapter": bool(markers["adapter_load_ok"]),
            "real_bgm01": bool(markers["segments_open"]),
            "two_segment_open": bool(markers["segments_open"]),
            "switch": bool(markers["secondary_started"]),
            "loop": bool(markers["loop_b_playing"]),
            "stop": bool(markers["stop_ok"]),
            "close": bool(markers["after_close"]),
            "nonloop_end": bool(markers["b2_end"]),
            "game_started": False,
            "scene_started": False,
            "input_started": False,
            "av_pass": False,
        },
        "limits": [
            "This probe uses a base Window, not the game OTK10Window.",
            "It exercises the production adapter/native bytes with real "
            "WaveSoundBuffer, but not a game scene or the H168 blocker.",
            "It seeks near A/B ends to shorten the run; seek is a real "
            "WaveSoundBuffer API, not a fake source flag.",
            "Pass here is a host-chain pass only; game/scene/AV remain "
            "separate evidence.",
        ],
    }
    write_json(output / "probe-result.json", evidence)

    receipt = {
        "schema": "apeiria.ot199.audio-host-probe-receipt/1",
        "status": status,
        "started_local": started,
        "ended_local": ended,
        "duration_s": duration,
        "output": str(output),
        "probe_game": str(game),
        "log_path": log_path,
        "evidence": str(output / "probe-result.json"),
        "owned_process": str(output / "owned_process.json"),
        "process": run,
        "peers_before": peers,
        "available_mib": available,
        "peer_policy": peer_policy,
        "markers": markers,
        "claims": evidence["claims"],
        "limits": evidence["limits"],
    }
    write_json(output / "run-receipt.json", receipt)
    print(json.dumps({
        "status": status,
        "pid": pid,
        "returncode": run.get("returncode"),
        "markers": markers,
        "output": str(output),
    }, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
