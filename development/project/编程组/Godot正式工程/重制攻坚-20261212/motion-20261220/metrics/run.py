"""Prepare a throwaway metrics host or run it only during the assigned private seat."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import _winapi
import psutil
import time

from seat import ROOT, HERE, I, run, write, require, confined

DATA = ROOT / "成品/我们没有翅膀 重制版"
BIN = ROOT / "临时/Wingless-Settings-20261220/qa/host"
OUT = I / "metrics"
PIN = "ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0"
APP = "Wingless/Candidate-20261212-RC02"
Q = "临时/翼重制后端-20261216/exec/"
SEEDS = {
    "intro": ("临时/r40native/release/last8-save", "formal-saves-cleared", "slot-02.a.save", "s01_01a.sob", "line-13"),
    "page": ("临时/r40native/release/last8-restart", "formal-saves-cleared", "slot-119.a.save", "s01_01a.sob", "line-13"),
    "noise": (Q+"r10-pass1-trip", "formal-saves-cleared", "quick-02.a.save", "s01_02a.sob", "line-83"),
    "scene": (Q+"r10-pass1-trip", "formal-saves-cleared", "quick.a.save", "s01_02a.sob", "line-14"),
    "pair": (Q+"r10-extra-personal-quick", "formal-saves", "slot-01.a.save", "s01_02a.sob", "line-938"),
}
CASES = ("plain", "title", "opening", "trip", "intro", "noise", "pair", "repeat", "history", "scene", "cap", "page", "event")
def fixtures():
    pins = json.loads((HERE/"fixtures.json").read_bytes())
    event = HERE/"event.json"
    if event.exists():
        item = json.loads(event.read_bytes())
        rel = item["source"]
        require(re.fullmatch(r"[a-z0-9_/-]+",rel),"Invalid event path")
        source = confined(I/"regression"/rel,I/"regression")
        SEEDS["event"] = (str(source.relative_to(ROOT)), "formal-saves-cleared", "slot-01.a.save", "s04_13b.sob", "line-81")
        check_seal = hashlib.sha256((source/"verified.json").read_bytes()).hexdigest()
        require(check_seal==item["record"],"Event attestation changed")
        pins["event"] = item["pins"]
    return pins

FROZEN = fixtures()

def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def check(p, sha=None):
    require(p.resolve(strict=True)==p and p.is_file(), p)
    actual = digest(p)
    require(sha is None or sha==actual, f"Digest mismatch {p}")
    return actual

def seed_fingerprints(case):
    if case not in SEEDS:
        return {}
    d, domain, save, scene, line = SEEDS[case]
    profile = confined(ROOT / d / "roaming" / APP,ROOT/"临时")
    files = ["content-rating.cfg", *(f"{domain}/{x}" for x in ["profile.a.save","profile.b.save",save])]
    if case=="page":
        files.extend(f"{domain}/{slot}" for slot in ["slot-119.b.save","slot-120.a.save","slot-120.b.save"])
    if domain.endswith("-cleared"):
        files.append("formal-save-mode/active.a.dat")
    pins = {key:check(profile/key) for key in files}
    require((profile/files[0]).read_text("utf8").splitlines()==["[content]","all_ages=true"], "Expected all-ages test fixture")
    for key in files:
        if not key.endswith(".save") or key.split("/")[-1].startswith("profile."):
            continue
        with (profile/key).open('rb') as f:
            meta = f.read(800)
        require(meta[:4]==b'\x02FSW' and scene.encode() in meta and line.encode() in meta, "Unexpected test slot")
    return pins

def setup_seed(case, profile):
    pins = seed_fingerprints(case)
    if pins:
        require(pins==FROZEN[case], "Frozen seed changed")
        root = ROOT/SEEDS[case][0]/"roaming"/APP
        for key, h in pins.items():
            path = profile/key
            path.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(root/key,path)
            check(path,h)
    else:
        (profile/"content-rating.cfg").write_text("[content]\nall_ages=true\n",encoding='utf8',newline='\n')
        if case in ("trip", "history"):
            sel = profile/"formal-save-mode"
            sel.mkdir()
            body = "formal-save-mode/1\ncleared\n1"
            (sel/"active.a.dat").write_text(body+"\n"+hashlib.sha256(body.encode()).hexdigest()+"\n",encoding='utf8',newline='\n')
            (profile/"formal-saves-cleared").mkdir()
    return pins

def observer_source(variant):
    source=(HERE/"probe.gd").read_bytes()
    if not variant:
        return source
    require(hashlib.sha256(source).hexdigest()=="d56e51c606a6fca4dcdf4ac3a93f3f36c92efe0da734c4e541d1b76ebde8e4cd",
            "Recheck optional sampling after a probe revision")
    if variant in ("queue","locked"):
        file=I/("startup/queue-sampler02.gdinc" if variant=="locked" else "startup/queue-sampler.gdinc")
        check(file,"64a846f5cc6069a23aabdd6acfded56244d944153ab163e0fefdcc2f599c2adc" if variant=="locked" else "93522c01599bcb92bc495e6f846eecd834a2698121ebea163798bab2fcdfd55b")
        hook=b"func extra():\n"
        require(source.count(hook)==1,"Queue sampling point changed")
        source=source.replace(hook,hook+b"\tstartup_queue_sample()\n")+b"\n"+file.read_bytes()
        expected="fcddb3e6047a23bfd66b6409cf55f60bcb1b836a340c51a209d13755d7db0ea1" if variant=="locked" else "c0c21f4ee2a7e8298bfacd0422b59d92390491e709d66a7f21aa12df3a7ee2f9"
        require(hashlib.sha256(source).hexdigest()==expected,
                "Unverified queue sampler")
    elif variant=="crossing":
        hook=b"\tfor i in 6500:\n\t\tif at(want):\n"
        require(source.count(hook)==1,"Crossing point changed")
        tap=(b'\tfor i in 6500:\n'
             b'\t\tif not marks.has("cross_before") and at("s01_01a.sob/line-115"):\n'
             b'\t\t\tstamp("cross_before")\n\t\t\ttrace("cross_before")\n'
             b'\t\tif marks.has("cross_before") and not marks.has("cross_after") and at(CH+"10"):\n'
             b'\t\t\tstamp("cross_after")\n\t\t\ttrace("cross_after")\n'
             b'\t\tif at(want):\n')
        source=source.replace(hook,tap)
    elif variant=="pacing":
        hook=b"\tRenderingServer.frame_post_draw.connect(frame)\n"
        end=b'\t\t\t\tawait idle("event",maxi(6000,hold_ms))\n'
        require(source.count(hook)==1 and source.count(end)==1,"Presentation sample points changed")
        source=source.replace(hook,hook+b"\tattach_pacing()\n").replace(end,end+b'\t\t\tstamp("event_preload_end",check_output())\n')
        source+=b"\n"+(HERE/"display.gdinc").read_bytes()
    elif variant=="natural":
        hook=b'\t\t\tawait idle("pair_voice",4200)\n'
        require(source.count(hook)==1,"Pair sampling point changed")
        source=source.replace(hook,hook+b'\t\telif trial=="pair":\n\t\t\tphase="pose_hold"\n\t\t\tawait wait_ms(550)\n')
    else:
        raise RuntimeError("Unsupported sampling variant")
    return source

def read_health():
    return {"stamp_ns":time.time_ns(),"cpu":psutil.cpu_times()._asdict(),"free_mib":psutil.virtual_memory().available/2**20,
            "available_X_gib":shutil.disk_usage(I).free/2**30}

def inputs(args):
    require(__debug__ and sys.dont_write_bytecode and ROOT.drive.upper()=="X:", "Run with python -B on X")
    confined(I)
    OUT.mkdir(exist_ok=True)
    confined(OUT)
    require(re.fullmatch(r"[a-z0-9][-a-z0-9_]{0,42}",args.label), "Fresh ASCII label required")
    require(not os.path.lexists(OUT/args.label), "No overwrite")
    base = json.loads((I/"base/root.json").read_bytes())
    require(base["Wingless.pck"]["sha256"]==PIN, "Baseline drift")
    check(DATA/"Wingless.pck",PIN)
    for k,v in json.loads((I/"base/data.json").read_bytes()).items():
        check(DATA/k,v["sha256"])
    pck = I/"base/backup/Wingless.pck"
    pin = PIN
    if args.pack:
        pck = Path(args.pack).absolute()
        require(pck.is_relative_to(I) and pck.name == 'Wingless.pck' and args.sha256, "Isolated pack and explicit SHA-256 required")
        pin = args.sha256
    require(not pck.is_relative_to(I/"base/reserve"),"Reserve is strictly independent")
    for reserve in (I/"base/reserve").glob("Wingless.pck"):
        require(not pck.samefile(reserve),"Independent reserve may not be linked")
    check(pck,pin)
    if pck.is_relative_to(I/"release"):
        delta=pck.parent/"delta.json"
        require(args.delta_sha256 and check(delta,args.delta_sha256),"Explicit sealed release ledger required")
        j=json.loads(delta.read_bytes())
        require(j["base"]==PIN and j["pck"]==pin and j["bytes"]==pck.stat().st_size,"Release ledger mismatch")
        supplied=[v.split("|") for v in args.sidecar]
        require(len(supplied)==len(j["sidecars"]) and len({e[0] for e in supplied})==len(supplied),"Sidecar count")
        for key,path,h in supplied:
            rec=j["sidecars"][key]
            require((I/path).resolve(strict=True)==ROOT/rec["source"] and rec["sha256"]==h
                    and (I/path).stat().st_size==rec["bytes"],"Unsealed sidecar")
            check(I/path,h)
    require(not pck.samefile(DATA/"Wingless.pck"), "Production file not permitted")
    require(check(I/"base/backup/override.cfg",base["override.cfg"]["sha256"]), "Display configuration changed")
    for name, rec in base.items():
        if name.endswith((".exe",".dll")):
            check(BIN/name,rec["sha256"])
            require(not (BIN/name).samefile(DATA/name), "Donor must be isolated")
        elif name.startswith("wingless_display") or name=="override.cfg":
            check(I/"base/backup"/name,rec["sha256"])
    return pck,pin,base

def main(args):
    pck,pin,base = inputs(args)
    case = args.case
    require(not args.pair_api or case=="pair", "Direct 938 loads require pair")
    require(not args.variant or args.variant in ("pacing","crossing") or (case=="pair" and not args.pair_api and not args.sync_ui),
            "Variant not available in this test")
    require(args.variant!="pacing" or case in ["pair","intro","noise","event","scene","title"],"Unsupported pacing profile")
    require(args.variant!="crossing" or (case=="trip" and args.level=="trace"),"Requires a trace-only crossing")
    require(args.variant not in ("queue","locked") or (args.low and args.level=="full" and args.loops==1 and args.timeout==52),"Queue controls")
    require(args.variant!="locked" or pin=="c55a669f88e61a2f451132e02c52ddeea6d550171eebfa2609022852ebbf2467","Locked sample requires matching startup pack")
    require(args.variant!="natural" or (args.level=="trace" and args.loops==3),"Natural-end controls")
    observer=observer_source(args.variant) if case!="plain" else b""
    require(not args.hold_ms or case in ("pair","event"), "Extended hold only available for approved stages")
    require(not args.sync_ui or case in ("pair","event","intro","noise","scene","repeat"), "UI sync needs a return to title")
    seed = {"repeat":"intro","cap":"noise"}.get(case,case)
    require(case!="event" or "event" in FROZEN,"Await approved ordinary-event fixture")
    if args.action=="check":
        fixtures = {s:seed_fingerprints(s) for s in SEEDS}
        require(fixtures == FROZEN, "Seeds changed")
        print(json.dumps({"ok":True,"pck":pin,"cases":CASES,"probe":hashlib.sha256(observer).hexdigest() if observer else None}))
        return
    require(args.handoff == args.label, "Supply current seat handoff label after coordination")
    out = OUT/args.label
    out.mkdir()
    host = out/"host"
    host.mkdir()
    env = {"M_OUT":str(out),"M_CASE":case,"M_LEVEL":args.level,"M_UI_SYNC":args.sync_ui or "",
           "M_TTL":str(args.timeout-6),"M_LOOPS":str(args.loops),"M_PAIR_API":str(int(args.pair_api)),"M_HOLD_MS":str(args.hold_ms)}
    for key, sub in {"APPDATA":"roaming","LOCALAPPDATA":"local","USERPROFILE":"home","TEMP":"temp","TMP":"temp"}.items():
        directory = out/sub
        directory.mkdir(exist_ok=True)
        env[key] = str(directory)
    profile = out/"roaming"/APP
    profile.mkdir(parents=True)
    pins = setup_seed(seed,profile)
    warm = {}
    if args.warm_from:
        require(re.fullmatch(r"[a-z0-9][-a-z0-9_]{0,42}", args.warm_from), "Bad warm run ID")
        source = confined(OUT/args.warm_from, OUT)
        prev = json.loads((source/"launch.json").read_bytes())
        require(json.loads((source/"verdict.json").read_bytes())["ok"] and prev["sha256"]==pin and prev["case"]==case
                and prev["low"]==args.low and prev.get("sync_ui")==args.sync_ui and prev.get("motion_quality")==args.motion_quality,
                "Incompatible warm seed")
        root = confined(source/"roaming"/APP/"shader_cache",source)
        for item in root.rglob("*"):
            require(item.resolve(strict=True)==item and not item.is_junction() and not item.is_symlink(), "Unexpected cached link")
            if item.is_file():
                warm[item.relative_to(root).as_posix()]=check(item)
        require(warm and sum((root/k).stat().st_size for k in warm)<200*1024*1024, "Empty or oversized shader cache")
        for key,h in warm.items():
            dest=profile/"shader_cache"/key
            dest.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(root/key,dest)
            check(dest,h)
    if args.motion_quality:
        active = profile/"formal-saves-cleared" if (profile/"formal-save-mode").exists() else profile
        (active/"settings.cfg").write_text(f"[formal_ui]\nmotion_quality=\"{args.motion_quality}\"\n",encoding="utf8",newline="\n")
    # Never link to the production binary. Read-only assets stay on the current data root.
    for key in ("formal_data","np-media","prelude-source"):
        target = DATA/key
        require(target.resolve(strict=True)==target and target.is_dir(),key)
        _winapi.CreateJunction(str(target),str(host/key))
        require((host/key).resolve(strict=True)==target,key)
    for name, rec in base.items():
        if name.endswith((".exe",".dll")):
            os.link(BIN/name,host/name)
        elif name.startswith("wingless_display") or name=="override.cfg":
            shutil.copyfile(I/"base/backup"/name,host/name)
    os.link(pck,host/"Wingless.pck")
    if case != 'plain':
        with (host/"metrics_observe.gd").open("xb") as f:
            f.write(observer)
        with (host/"override.cfg").open("ab") as f:
            f.write(b'\nMotionMeasurement="*res://metrics_observe.gd"\n')
    for sidecar in args.sidecar:
        name, rel, h = sidecar.split('|')
        path = I/rel
        require(re.fullmatch(r'Wingless[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+',name) and path.resolve(strict=True).is_relative_to(I), "Unexpected sidecar")
        require(not path.is_relative_to(I/"base/reserve"),"Never link the reserve")
        check(path,h)
        os.link(path,host/name)
    binaries = {p.name:check(p) for p in host.iterdir() if p.is_file()}
    if case == 'plain':
        require(binaries['override.cfg']==base['override.cfg']['sha256'], "Control has probe")
    write(out/"launch.json",dict(case=case,level=args.level,low=args.low,probe=binaries.get("metrics_observe.gd"),
            sync_ui=args.sync_ui,delta=args.delta_sha256,pair_api=args.pair_api,hold_ms=args.hold_ms,variant=args.variant,
            pack=str(pck.relative_to(I)),sha256=pin,settings02=PIN,binaries=binaries,seed=pins,
            loops=args.loops,warm_from=args.warm_from,warm=warm,motion_quality=args.motion_quality,runner=digest(Path(__file__)),seat=digest(HERE/"seat.py")))
    cmd = [str(host/"Wingless.exe"),"--audio-driver","Dummy","--log-file",str(out/"game.log")]
    before = read_health()
    result = run(cmd,host,env,out,args.timeout,low=args.low,plain=case=='plain')
    write(out/"health.json",dict(before=before,after=read_health()))
    require(binaries=={p.name:check(p) for p in host.iterdir() if p.is_file()}, "Host changed")
    log=(out/"game.log").read_text(encoding="utf8",errors="replace")
    errors = [ln for ln in log.splitlines() if "ERROR" in ln or "adaptation" in ln]
    ok = result["returncode"] == 0 and not errors
    if case!='plain':
        data = json.loads((out/"timing.json").read_bytes()) if (out/"timing.json").is_file() else {}
        ok = ok and data.get("ok") and data.get("case")==case and data.get("pid")==result["pid"]
    else:
        data = {}
    write(out/"verdict.json",dict(ok=bool(ok),returncode=result["returncode"],errors=len(errors)))
    print(args.label, result["returncode"], data.get("reason"), "errors",len(errors),"samples",len(data.get("frames",[])),flush=True)
    require(ok,"Probe did not complete. Inspect the isolated receipt.")
    from summarize import reduce
    summary=reduce(out)
    write(out/"summary.json",summary)
    print(json.dumps(summary["headline"],ensure_ascii=False))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("action",choices=["check","run"])
    parser.add_argument("label")
    parser.add_argument("case",choices=CASES)
    parser.add_argument("--handoff")
    parser.add_argument("--low",action="store_true")
    parser.add_argument("--warm-from")
    parser.add_argument("--pack")
    parser.add_argument("--sha256")
    parser.add_argument("--delta-sha256")
    parser.add_argument("--sync-ui",choices=["on","off"])
    parser.add_argument("--pair-api",action="store_true")
    parser.add_argument("--variant",choices=["natural","queue","pacing","crossing","locked"])
    parser.add_argument("--hold-ms",type=int,default=0,choices=range(0,300001),metavar="MS")
    parser.add_argument("--sidecar",action="append",default=[])
    parser.add_argument("--level",choices=["light","full","trace"],default="full")
    parser.add_argument("--motion-quality",choices=["off","low","auto","high"])
    parser.add_argument("--timeout",type=int,default=110,choices=range(25,901),metavar="SEC")
    parser.add_argument("--loops",type=int,default=3,choices=range(1,101),metavar="N")
    main(parser.parse_args())
