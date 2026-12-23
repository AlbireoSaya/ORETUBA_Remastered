"""One Windows game on the shared private seat. Caller owns an isolated export host."""
from pathlib import Path
import json
import os
import runpy
import time

import psutil

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
I = ROOT / "临时/Wingless-FullMotion-20261219/formal"
RUNNER = ROOT / "临时/翼重制攻坚-20261212/display1440-r02/verify_private.py"
GUARD = HERE.parents[3] / "统一运行底座/tools/vendor/private_runner_guard_r02.py"


def require(ok, reason):
    if not ok:
        raise RuntimeError(str(reason))


def write(path, data):
    with path.open('x', encoding='utf8', newline='\n') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
        f.write('\n')


def confined(path, base=I):
    path = Path(path)
    require(path.is_absolute() and path.drive.upper() == "X:" and path.resolve(strict=True) == path
            and path.is_relative_to(base) and path.is_dir(), f"Expected an unlinked X directory in {base}")
    return path


def resources():
    guard = runpy.run_path(str(GUARD))
    measure = guard["_system_memory_mib"]
    decision = guard["_preflight_decision"]
    return measure, decision


def run(cmd, host, env, output, timeout=90, low=False, plain=False):
    """Require the caller's explicit schedule handoff. No visible or headless fallback."""
    output, host = confined(output), confined(host)
    require(host != output and output != I and host != I, "Separate host, output and formal roots")
    require(not (output/"seat.json").exists(), "Fresh output required")
    require(0 < timeout <= 900, "Bounded private run required")
    cmd = list(map(str, cmd))
    require(len(cmd) == 5 and Path(cmd[0]) == host/"Wingless.exe" and
            cmd[1:4] == ["--audio-driver", "Dummy", "--log-file"] and
            Path(cmd[4]).parent == output and not os.path.lexists(cmd[4]), "Unexpected game invocation")
    for name in ["Wingless.exe", "Wingless.pck", "override.cfg"]:
        path = host/name
        require(path.resolve(strict=True) == path and path.is_file(), f"Unexpected {name}")
    env = dict(env)
    for k in ["APPDATA", "LOCALAPPDATA", "TEMP", "TMP", "USERPROFILE"]:
        confined(Path(env[k]), output)
    require("WINGLESS_FORMAL_TEST_PROFILE" not in env and
            "WINGLESS_FORMAL_TEST_PROFILE" not in os.environ, "Refuse inherited profile")
    env.update(HOME=env["USERPROFILE"], XDG_CACHE_HOME=env["LOCALAPPDATA"], PYTHONDONTWRITEBYTECODE="1",
               CUDA_CACHE_PATH=env["LOCALAPPDATA"], __GL_SHADER_DISK_CACHE_PATH=env["LOCALAPPDATA"])
    require(all(Path(os.environ[k]).resolve().drive.upper() == "X:" for k in ["TEMP", "TMP"]), "Set parent TEMP & TMP on X first")
    seat = runpy.run_path(str(RUNNER))
    base = seat["BASE"]
    launch = base["LAUNCH"]
    _, user = launch["_win_dlls"]()
    measure, decision = resources()
    rows, faults, windows, affinity = [], [], [], []
    controls = []
    pid = None
    prevcheck = -1.
    checked_log = 0
    def observe(s):
        nonlocal pid, prevcheck, checked_log
        now = time.time_ns()
        sec = (now/100 - (s["creation_time"]-116444736000000000))/1e7
        name = s["desktop_name"]
        require(s["desktop_mode"] == 'private' and name.startswith("d77_private_"), "Incorrect seat")
        active = user.OpenInputDesktop(0, False, launch["DESKTOP_READOBJECTS"])
        try:
            require(active and launch["_object_name"](user, active, "input") != name, "Unexpected input desktop")
        finally:
            if active:
                user.CloseDesktop(active)
        try:
            proc = psutil.Process(s["pid"])
            if pid is None:
                require(Path(proc.exe()) == host/"Wingless.exe" and
                        abs(proc.create_time() - (s["creation_time"]/1e7-11644473600)) < .01,
                        "Child environment identity")
                pid = proc.pid
                orig = proc.cpu_affinity()
                if low:
                    require(len(orig) >= 2, "Two logical CPUs unavailable")
                    proc.cpu_affinity([orig[0], orig[len(orig)//2]])
                affinity.append(dict(t=sec, original=orig, effective=proc.cpu_affinity()))
                require(not low or len(affinity[0]["effective"]) == 2, "Cannot restrict to two CPUs")
            require(pid == proc.pid, "Unexpected observer PID")
            if sec-prevcheck >= .20:
                log = Path(cmd[4])
                if log.is_file() and log.stat().st_size>checked_log:
                    try:
                        with log.open('rb') as fp:
                            fp.seek(checked_log)
                            block = fp.read(65536)
                            checked_log += len(block)
                        if b'SCRIPT ERROR:' in block and not faults:
                            faults.append([sec, 'script_error'])
                    except PermissionError:
                        pass
                sys_mem = measure()
                reason = decision(sys_mem)
                if reason and not faults:
                    faults.append([sec, reason])
                prevcheck = sec
            mem = proc.memory_info()
            cpu = proc.cpu_times()
            rows.append([round(sec,6),mem.rss,mem.private,round(cpu.user+cpu.system,6),mem.peak_wset])
            # A failed script can leave Godot idle. Stop only our identified child on a real guard fault.
            if faults and sec-faults[0][0]>2.0 and proc.is_running() and abs(proc.create_time()-(s['creation_time']/1e7-11644473600))<.01:
                proc.terminate()
                return
        except psutil.NoSuchProcess:
            return
        if not windows or plain or faults:
            for w in base["owned_windows"](s["desktop_handle"], pid):
                if not w["visible"] or w["title"] != seat["TITLE"]:
                    continue
                if not windows or w["client"] != windows[-1]["client"]:
                    windows.append(dict(t=sec, client=w["client"]))
                if (faults or plain and sec-windows[0]["t"] >= 21.) and not controls:
                    controls.append(dict(t=sec,posted=bool(base['post'](w['hwnd'],16,0,0))))
                break
    with base['SLOT']['heavy_slot']() as ticket:
        require(ticket, "Shared heavy_slot busy")
        preflight = measure()
        require(not decision(preflight), decision(preflight))
        require(not any((p.info['name'] or '').lower() in ('wingless.exe', 'tvp.exe', 'krkrz.exe')
                        for p in psutil.process_iter(["name"])), "Existing game process")
        terminal = launch['run_private_observed'](cmd,host,env,timeout=timeout,observer=observe,poll_interval=.05)
    write(output/"seat.json",dict(terminal=terminal, preflight=preflight, faults=faults,
          windows=windows, affinity=affinity, controls=controls,
          fields=["seconds_since_created","rss_B","private_B","process_cpu_s","peak_rss_B"], samples=rows))
    require(terminal["desktop_mode"] == "private" and terminal["desktop_name"].startswith("d77_private_") and
            all(terminal[k] for k in ["desktop_owned","desktop_closed","desktop_handle_closed","cleanup_ok"])
            and not any(terminal[k] for k in ["observer_errors","launch_error","timed_out"])
            and not faults and rows and (not plain or controls and controls[0]['posted']), "See seat.json for control failure")
    return terminal
