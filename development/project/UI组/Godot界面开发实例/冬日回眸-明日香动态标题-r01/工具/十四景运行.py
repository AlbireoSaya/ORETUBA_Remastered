"""Godot 4.7.2 / WINGS14 十五景 only. Runs cannot target an arbitrary game or desktop."""
from pathlib import Path
import argparse
import ctypes as C
import hashlib
import json
import os
import re
import runpy
import shutil
import sys
import time

import psutil

sys.dont_write_bytecode = True
TOOLS = Path(__file__).resolve().parent
STUDY = TOOLS.parent
EVIDENCE_ROOT = STUDY / "证据/十四景"
ROOT = STUDY.parents[4]
PROJECT = STUDY / "project"
TEMP = ROOT / "临时/Wingless-14/release"
GODOT = ROOT / "工具/Godot便携/4.7.2-stable"
HOST = TEMP / "sdk"
ENGINE = "Godot_v4.7.2-stable_win64.exe"
TEMPLATE = "editor_data/export_templates/4.7.2.stable/windows_release_x86_64.exe"
PINS = {ENGINE: "ab1824f85bfd8e0e4128182c000c4003a3e042245b2967848d089b2a04b22424",
        TEMPLATE: "d34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562"}
PACKAGE = STUDY / "Windows"
GAME = "AsukaMotion"
SEAT = runpy.run_path(str(ROOT / "临时/翼重制攻坚-20261212/display1440-r02/verify_private.py"))
BASE = SEAT["BASE"]
LAUNCH = BASE["LAUNCH"]
MIB = 1024 ** 2


def check(ok, reason):
    if not ok:
        raise RuntimeError(str(reason))


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", "utf-8")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def source():
    files = {}
    for path in sorted(PROJECT.rglob("*")):
        if path.is_file() and ".godot" not in path.parts and path.name != "export_credentials.cfg":
            check(path.resolve() == path, path.name)
            files[path.relative_to(PROJECT).as_posix()] = digest(path)
    return files


def local_sdk():
    # Read-only hard links; portable editor data lives in a task-only directory.
    for rel, pin in PINS.items():
        src, dst = GODOT / rel, HOST / rel
        dst.parent.mkdir(exist_ok=True, parents=True)
        check(src.resolve() == src and dst.resolve() == dst, rel)
        if not dst.exists():
            os.link(src, dst)
        check(dst.samefile(src) and digest(dst) == pin, rel)
    (HOST / "_sc_").touch(exist_ok=True)
    return HOST / ENGINE


def environment(out):
    env = {"ASUKA_OUTPUT": str(out)}
    for k, leaf in [("USERPROFILE", "home"), ("APPDATA", "roaming"), ("LOCALAPPDATA", "local"),
                    ("TEMP", "temp"), ("TMP", "temp")]:
        d = out / leaf
        d.mkdir(exist_ok=True)
        env[k] = str(d)
    return env


def memory(pid=None):
    class Perf(C.Structure):
        _fields_ = [("cb", C.c_uint32), ("pages", C.c_size_t * 10), ("counts", C.c_uint32 * 3)]
    p = Perf()
    p.cb = C.sizeof(p)
    check(C.windll.psapi.GetPerformanceInfo(C.byref(p), p.cb), "GetPerformanceInfo")
    a = p.pages
    sample = {"free_ram": a[4] * a[9], "free_commit": (a[1] - a[0]) * a[9]}
    if pid:
        try:
            root = psutil.Process(pid)
            infos = [proc.memory_info() for proc in [root] + root.children(recursive=True)]
            sample.update(rss=sum(x.rss for x in infos), private=sum(x.private for x in infos),
                          processes=len(infos))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    return sample


def app_idle():
    return not any((p.info["name"] or "").lower() == "asukamotion.exe" for p in psutil.process_iter(["name"]))


def run(args):
    check(re.fullmatch(r"[a-z0-9][-a-z0-9_]{0,48}", args.label), "Use a fresh run label")
    check(STUDY.name == "冬日回眸-明日香动态标题-r01" and PROJECT.resolve() == PROJECT, STUDY)
    check(TEMP.resolve() == TEMP and PACKAGE.resolve() == PACKAGE, "Invalid root")
    check((PROJECT / "project.godot").is_file(), "Missing project")
    check(not any((p / "override.cfg").exists() for p in (PROJECT, PACKAGE)), "Unexpected override")
    out = TEMP / args.label
    mode = args.mode
    build = PACKAGE
    exe = build / (GAME + ".exe")
    validate_base(mode)
    with BASE["SLOT"]["heavy_slot"]() as ticket:
        check(ticket, "Shared Windows seat busy")
        out.mkdir(parents=True)
        env = environment(out)
        env["ASUKA_CASE"] = mode
        env["ASUKA_FRAMES"] = str(args.frames)
        env["W14_SCENES"] = args.scenes
        env["W14_CASES"] = args.cases
        env["W14_COORDS"] = str(EVIDENCE_ROOT/"身体抽样点.json")
        log = out / "godot.log"
        flags = ["--audio-driver", "Dummy", "--log-file", str(log)]
        cwd = PROJECT
        if mode == "native":
            cwd = build
            check(exe.is_file() and exe.with_suffix(".pck").is_file(), "Missing build")
            check(exe.resolve() == exe and digest(exe) == PINS[TEMPLATE], "Unrecognized executable")
            cmd = [str(exe), *flags]
            if args.capture:
                cmd += ["--write-movie", str(out / "native.avi"), "--fixed-fps", "30", "--max-fps", "30"]
        else:
            cmd = [str(local_sdk()), "--path", str(PROJECT), *flags]
            if mode == "import":
                cmd += ["--headless", "--import"]
            elif mode in ("numeric", "syntax"):
                script = (TEMP.parent / args.script).resolve(strict=True)
                check(script.is_relative_to(TEMP.parent) and script.suffix == ".gd", "Task numeric scripts only")
                cmd += ["--headless", "--script", str(script)]
                if mode == "syntax":
                    cmd += ["--check-only"]
                elif script.name=="pose_numbers.gd":
                    cmd += ["--",str(out/"measurements.json")]
            elif mode == "export":
                check(exe.resolve() == exe and digest(exe) == PINS[TEMPLATE], "Not the stable EXE")
                check(app_idle(), "Close the test player first")
                staging = PACKAGE / (".pending-" + args.label + ".pck")
                current = exe.with_suffix(".pck")
                check(not staging.exists() and current.stat().st_nlink == 1, "Staging overlap or linked PCK")
                check(current.resolve() == current, current)
                old_pin = digest(current)
                check(old_pin == BASELINE["Windows/AsukaMotion.pck"], "Unexpected existing package")
                cmd += ["--headless", "--export-pack", "Windows Desktop", str(staging)]
            else:
                # External SceneTree script never enters the PCK.
                cmd += ["--borderless", "--resolution", "1440x1080", "--position", "0,0",
                        "--script", str(TOOLS / "十四景采样.gd")]
                if mode == "movie":
                    (out / "frames").mkdir()
                if mode != "perf":
                    cmd += ["--fixed-fps", "60", "--disable-vsync"]
                cmd += ["--", "--sample-size"]
        before = source()
        if mode == "export":
            check(before == json.loads((TEMP / args.verified / "result.json").read_bytes())["after"], "Source differs from tested copy")
        start_memory = memory()
        write(out / "launch.json", dict(cmd=cmd, cwd=str(cwd), sdk=PINS, mode=mode, profile=env,
                                        runner=digest(Path(__file__)), probe=digest(TOOLS / "十四景采样.gd"),
                                        before=before, memory=start_memory))
        samples, windows, events = [], [], []
        plan = []
        for action in args.actions:
            dt, op = action.split(":", 1)
            plan.append((float(dt), op))
        check((mode == "native") == bool(plan), "native requires an action plan")
        last = None
        _, user = LAUNCH["_win_dlls"]()

        def observe(s):
            nonlocal last
            name = s["desktop_name"]
            check(s["desktop_mode"] == "private" and name.startswith("d77_private_"), "Invalid seat")
            active = user.OpenInputDesktop(0, False, LAUNCH["DESKTOP_READOBJECTS"])
            try:
                check(active and LAUNCH["_object_name"](user, active, "input") != name, "Private seat became active")
            finally:
                if active:
                    user.CloseDesktop(active)
            samples.append(dict(t=round(s["elapsed_seconds"], 3), **memory(s["pid"])))
            ws = [w for w in BASE["owned_windows"](s["desktop_handle"], s["pid"])
                  if w["client"][0] >= 320 and w["client"][1] >= 200]
            if not ws:
                return
            if ws != windows[-1:]:
                for w in ws:
                    if w not in windows:
                        windows.append(w)
            if not plan or len(events) == len(plan):
                return
            owned = [w for w in ws if w["class"] == "Engine" and "我们没有翅膀 · 十五景" in w["title"]]
            if len(owned) != 1:
                return
            window = owned[0]
            if not window["visible"]:
                # STARTUPINFO requests SW_HIDE. Expose only our private HWND without activating it.
                BASE["show"](window["hwnd"], 4)
                return
            now = time.monotonic()
            if last is None:
                last = now
            dt, op = plan[len(events)]
            if now - last < dt:
                return
            last = now
            record = dict(t=round(s["elapsed_seconds"], 3), action=op, window=window)
            if args.capture:
                info = re.search(r"MovieWriter: Frame (\d+)", window["title"])
                if info:
                    record["movie_frame"] = int(info.group(1))
            hwnd = window["hwnd"]
            if op == "close":
                check(BASE["post"](hwnd, 16, 0, 0), op)
            elif op == "mark":
                pass
            elif op.startswith("key="):
                SEAT["key"](hwnd, int(op[4:], 0))
            elif op.startswith("snap="):
                check(re.fullmatch("[a-z0-9_-]+", op[5:]), op)
                frame = {"method": None, "attempts": []}
                record["frame"] = frame
                for method in ("printwindow", "bitblt"):
                    im = BASE["capture"](window, method)
                    if im is None:
                        continue
                    ranges = im.getextrema()
                    frame["attempts"].append([method, ranges])
                    if sum(hi-lo for lo,hi in ranges) < 200:
                        continue
                    frame.update(method=method, size=list(im.size))
                    im.save(out / (op[5:] + ".png"))
                    break
            else:
                how, xy = op.split("=")
                x, y = [int(v) for v in xy.split(",")]
                w, h = window["client"]
                k = min(w / 1440, h / 1080)
                px, py = round((w - k*1440)/2 + k*x), round((h - k*1080)/2 + k*y)
                if how == "click":
                    SEAT["click"](hwnd, px, py)
                elif how in ("move", "down", "up"):
                    check(BASE["post"](hwnd, {"move": 512, "down": 513, "up": 514}[how],
                                       int(how == "down"), px | py << 16), op)
                else:
                    raise ValueError(op)
            events.append(record)

        terminal = LAUNCH["run_private_observed"](cmd, cwd, env, timeout=args.timeout,
                                                   observer=observe, poll_interval=.15)
        after = source()
        lines = log.read_text("utf-8", errors="replace").splitlines() if log.exists() else ["ERROR: no log"]
        errors = [line for line in lines if "ERROR" in line or "Parse Error:" in line]
        metrics = {k: choice(s[k] for s in samples if k in s) for k, choice in
                   [("rss", max), ("private", max), ("processes", max), ("free_ram", min), ("free_commit", min)]
                   if any(k in s for s in samples)}
        write(out / "samples.json", samples)
        result = dict(terminal=terminal, windows=windows, events=events, errors=errors, after=after,
                      source_unchanged=before == after, samples=len(samples), metrics=metrics)
        if mode == "export":
            check(terminal["desktop_owned"] and terminal["desktop_closed"] and terminal["desktop_handle_closed"]
                  and terminal["desktop_mode"] == "private" and terminal["cleanup_ok"]
                  and not terminal["observer_errors"] and not terminal["launch_error"]
                  and terminal["returncode"] == 0 and not terminal["timed_out"], terminal)
            check(before == after and not errors, "Input changed or export failed")
            check(staging.is_file() and staging.resolve() == staging and staging.stat().st_size > 1_000_000, staging)
            with staging.open("rb") as f:
                check(f.read(4) == b"GDPC", "Not a PCK")
            check(digest(current) == old_pin and digest(exe) == PINS[TEMPLATE], "Another writer changed the target")
            verify_pack(staging, before)
            new_pin = digest(staging)
            check(app_idle(), "Close the test player before replacing the PCK")
            os.replace(staging, current)
            check(digest(current) == new_pin, "PCK verification")
            result["deployment"] = dict(previous=old_pin, current=new_pin, exe_unchanged=True)
        if mode in ("export", "native"):
            result["package"] = {f.name: digest(f) for f in build.iterdir() if f.is_file()}
        write(out / "result.json", result)
        print(out, terminal["returncode"], metrics, len(events), windows[:2], errors[:4], flush=True)
        check(terminal["desktop_owned"] and terminal["desktop_closed"] and terminal["desktop_handle_closed"]
              and terminal["desktop_mode"] == "private" and terminal["cleanup_ok"]
              and not terminal["observer_errors"] and not terminal["launch_error"]
              and terminal["returncode"] == 0 and not terminal["timed_out"], terminal)
        check(not errors and len(events) == len(plan), "Run incomplete or errors in log")
        if mode == "native":
            check(all(e["frame"]["method"] for e in events if "frame" in e), "Missing native frame")
            if args.capture:
                check((out / "native.avi").is_file(), "Godot did not save native movie")
        elif mode not in ("import", "export", "numeric", "syntax"):
            check(windows and (out / "probe.json").is_file(), "Missing private run data")


SEED = STUDY / "证据/夏日飞叶/冻结清单.sha256"
check(digest(SEED) == "3a0fa73beabb554d6000173257e7514ce64f5aa52b984ce01818945b5d379cb8", "Unexpected leaf baseline")
BASELINE = {k:v for v,k in (line.split("  ",1) for line in SEED.read_text("utf8").splitlines())}
IDS = "asu21 asu20 miy01 miy05 hiy10a hiy09 nar25 nar13 ai_36a ai_38 kob28a kob27 mis76 mis74a tl2_bg1".split()
MUTABLE = {"main.gd", "stage.gd", "project.godot", "menu/menu.gd", "overlay.gd", "export_presets.cfg",
           "art/studio.otf", "art/studio.otf.import"}


def validate_base(mode):
    check(sys.flags.optimize == 0, "Normal Python required")
    src = source()
    for k,v in BASELINE.items():
        if k.startswith("project/"):
            rel = k[8:]
            check(rel in src and (rel in MUTABLE or src[rel]==v), "Unexpected source change: " + rel)
        elif k != "Windows/AsukaMotion.pck":
            check(digest(STUDY/k)==v, "Unexpected package change: " + k)
    for k in src:
        check("project/"+k in BASELINE or k.startswith(("art/routes/","routes/")) or k in ("menu/layout.gd","menu/layout.gd.uid"), "Unknown input: "+k)
    if mode == "export":
        for k in ("routes/"+name+".gd" for name in "body eyes locks light group group_body group_air".split()):
            check(k in src and k+".uid" in src,k)
        for k in IDS[2:]:
            check("art/routes/"+k+".png.import" in src,k)


def inventory(path):
    import struct
    contents = {}
    with path.open("rb") as stream:
        magic,fmt,major,minor,patch,flags,base,offset = struct.unpack("<4sIIIIIQQ",stream.read(40))
        check((magic,fmt,major,minor,patch,flags) == (b"GDPC",4,4,7,2,2),"PCK format")
        stream.seek(offset)
        count, = struct.unpack("<I",stream.read(4))
        for _ in range(count):
            n, = struct.unpack("<I",stream.read(4))
            key=stream.read(n).rstrip(b"\0").decode()
            pos,size,_,entry_flags=struct.unpack("<QQ16sI",stream.read(36))
            check(key not in contents and entry_flags == 0 and base+pos+size<=offset,key)
            nxt=stream.tell()
            stream.seek(base+pos)
            contents[key]=dict(size=size,sha256=hashlib.sha256(stream.read(size)).hexdigest())
            stream.seek(nxt)
    return contents


def verify_pack(path, before):
    pack=inventory(path)
    check("main.tscn.remap" in pack and "project.binary" in pack, "Missing main scene")
    for k in before:
        if k.endswith(".gd"):
            check(k+"c" in pack and k+".remap" in pack,k)
        if k.endswith((".png",".otf")):
            m=re.search('path="res://([^"]+)"',(PROJECT/(k+".import")).read_text("utf8"))
            check(m and m[1] in pack and pack[m[1]]["sha256"]==digest(PROJECT/m[1]),k)
        if k.endswith((".gdshader",".gdshaderinc")):
            check(k in pack and pack[k]["sha256"]==before[k],k)
    check(source()==before, "Input changed during PCK inspection")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices="import export native sample movie perf controls panels asu numeric syntax".split())
    parser.add_argument("label")
    parser.add_argument("actions",nargs="*")
    parser.add_argument("--scenes",default=",".join(map(str,range(2,len(IDS)))))
    parser.add_argument("--cases",default="natural")
    parser.add_argument("--script",default="")
    parser.add_argument("--verified",default="")
    parser.add_argument("--timeout",type=int,default=150,choices=range(5,1201),metavar="SECONDS")
    parser.add_argument("--capture",action="store_true")
    parser.add_argument("--frames",type=int,default=390)
    args=parser.parse_args()
    if args.mode=="export":
        check(re.fullmatch(r"[a-z0-9][-a-z0-9_]{0,48}",args.verified),"Provide tested run")
        verified=json.loads((TEMP/args.verified/"result.json").read_bytes())
        check(verified["source_unchanged"] and not verified["errors"] and verified["terminal"]["returncode"]==0,"Untested inputs")
    run(args)


