"""09 installed lifecycle audit. Offline by default. Only pose_validation may use --seat."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import runpy
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p/"Galgame.md").is_file())
if not __debug__ or not sys.flags.isolated or ROOT.drive.upper()!="X:":
    raise SystemExit("Use python -B -I -X utf8 in X workspace")
sys.path.insert(0,str(HERE))
import foundation as f
import baseline
import publication as pub
from foundation import require, plain, pinned, digest, sha, canonical, RUNS, GAME, PACK, DOC

LABEL = "tools03-motion09"
PCK = "95bf49de2aab279d98bfa649040407098a46a64bc289067433157b4239b7c53b"
DELTA = "630d99604115dc08e3d752853e919a15f1e368af2c5cf9936d674466670fc412"
PLAN = "46c0838a3bccd6e1d996284163b7eca8ff9f6804e8c7b2dfaa73cc7fc876b4ab"
QUAL = "0d7a482e93e55d9026d54bb5d42d4a6ede6e4a199332b47e47f7d43be69d2168"
LOAD = "fbdb1ea21c25aced2c6364f1de3a0f7db61ff8a998709231afa4558c1b007c1a"
ASSET = "WinglessMotion.assets"
EXE = "Wingless.exe"
TITLE = "我们没有翅膀 重制版 / 测试中"
PROFILE = Path("Wingless/Candidate-20261212-RC02")
CANDIDATE = RUNS/LABEL
LAB = f.G/"ui-r40/release"
CODE = f.G.parents[1]
GUARD = CODE/"统一运行底座/tools/vendor/private_runner_guard_r02.py"
ACTIONS = [[12.0,"click=171,840"],[0.9,"key=0x1b"],[0.85,"click=171,840"],[0.85,"click=950,628"]]
PINS = {
    HERE/"foundation.py":"11c521c481c9d15fcbc33c4726c285c1ed1401b548aea6be2ce9ac83e1198d1c",
    HERE/"baseline.py":"1f0deb6e109eb90af196d4dafeca0f1791d98d030ec8cf479a29c48411bd8b09",
    HERE/"assembly.py":"942ac51ed80def6c6f0b01f2324fc69e4fe49a429644e376194da0fe5059a41b",
    HERE/"publication.py":"67b3da463d9be5046d53adf8c089266e85503638cdb47d45448f6c18a16e90f1",
    RUNS/"tools09b.zip":"cda2fe43fb45262a41237b96433d45960f63f5c6b6c2e75a1dae412de013015a",
    RUNS/"cutover09b.zip":"e77195106cb691f3cae3dff4cc9b53e7a9040f175341a3a8469840cb4bb879aa",
    LAB/"r40paths.py":"4792793c6452bc6d4a82842da2ce043fea93df4cea8bb83bcde8c51643a5768f",
    LAB/"private.py":"c6bdff87d9f78b245a90df05fe7f90a52147cc54497f4f67d9bff6c17564c0b0",
    LAB.parent/"settings-merge/qa/installed.py":"53c2a172e93a9e0d1d34169b154143bb9fac2cdfaf8ac01eddeeeb9786a36ffc",
    ROOT/"临时/r40native/baseline-files.json":"9d9b4fb451f3f640042ab340f09217bea91d6ddc93ebcf4ecbdc711fd18e04c2",
    ROOT/"临时/翼重制攻坚-20261212/display1440-r02/verify_private.py":"5e6a35137094f75dfecd60fde3e7f796fb6763d6627fda66a8c829ad868632ab",
    ROOT/"临时/Godot-Win64冷启动-20261203-win_cold_baseline/measure.py":"412cfc42b7f2d96a34221979b1032aff51515032ceedf8e295fa7d963ed9b086",
    CODE/"工具/r_private_desktop_process.py":"2083c726b4a94943d88bc41d4825225c4e7a65915b884a3e2d60baae37419426",
    CODE/"工具/r_lpk_reader_verify.py":"6e6cb0884fdc1618a2eaa083b13d560a4c9367e634304f30e4f59c6180a02320",
    f.G/"capture-20261213/take/runtime_host.py":"0c398d8fee7d65aba0af2a5f7f57a8d154f4d9f782608493e183300a84de0194",
    CODE/"统一运行底座/tools/vendor/dev_pipeline_v2.py":"f9b6a1f11c870ed358ea7794fdd4da2b7f5612eb0227b224438e7bd4367f2eae",
    GUARD:"fdb492dccfba4cdede669692352f25ba72f5108184bccffadffbc629459cfbe4",
}
def document(path, pin):
    return json.loads(pinned(path,pin))


def case_dir(case):
    require(re.fullmatch(r"installed-motion09(?:-[0-9]{2})?",case),"invalid case")
    return plain(RUNS,directory=True)/case


def evidence(case):
    """Validate immutable inputs, infer the exact installed tree without opening any user profile."""
    case_dir(case)
    require(f.ROOT==ROOT and Path(f.__file__)==HERE/"foundation.py" and
            Path(pub.__file__)==HERE/"publication.py" and not (ROOT/".codex/agents/run-editor-easy.py").exists(),
            "workspace or runner bridge changed")
    for k,v in PINS.items():
        require(digest(k)==v,"changed verification dependency: "+k.name)
    plan=document(RUNS/"tools03"/(LABEL+".plan.json"),PLAN)
    qual=document(RUNS/"tools03"/(LABEL+".qualification.json"),QUAL)
    load=document(RUNS/"load-motion09/verdict.json",LOAD)
    meta=pub.release_spec(LABEL,DELTA,PCK)
    require(meta["modules"]==plan["modules"] and len(plan["modules"])==10 and
            plan["label"]==qual["label"]==load["label"]==LABEL and qual["plan_sha256"]==PLAN and
            qual["pck"]==load["pck"]==PCK and qual["delta_sha256"]==load["delta"]==DELTA and
            qual["diagnostic"] is False and load["ok"] is True and (load["scripts"],load["prelude"])==(81,10),
            "wrong candidate, qualification or preload")
    for k,v in load["bindings"].items():
        require(digest(RUNS/"load-motion09"/k)==v,"preload evidence drift")
    for spec in plan["modules"]:
        name,rev,pin=spec.split(":")
        seal=document(CANDIDATE/"seals"/(name+".json"),pin)
        require(seal["module"]==name and seal["version"]==rev and seal["base"]==f.PIN,
                "wrong bundled module")
    before=baseline.original()
    after=pub.desired(meta,before)
    require(set(after)-set(before)=={ASSET} and len(before)==14,"wrong release tree")
    for name in (PACK,DOC):
        require(f.facts(CANDIDATE/name)==after[name],"candidate artifact drift")
    return {"format":"wingless-live-smoke/1","label":LABEL,"case":case,"delta":DELTA,"pck":PCK,
            "plan":PLAN,"qualification":QUAL,"preload":LOAD,"target":after,"data":f.DATA,
            "runner":digest(Path(__file__)),"dependencies":{k.relative_to(ROOT).as_posix():v for k,v in PINS.items()},
            "actions":ACTIONS,"profile":PROFILE.as_posix(),"args":[str(GAME/EXE)],"probe":None}


def state(proof,actual,require_live):
    if actual==proof["target"]:
        return "installed"
    require(not require_live,"target 09 is not installed or has drifted")
    baseline.compare(baseline.original(),actual)
    return "baseline-only"


def inspect(case,*,require_live=False):
    proof=evidence(case)
    current=baseline.inventory(GAME)
    result=state(proof,current,require_live)
    for k in (PACK,DOC,EXE,ASSET):
        if k in current:
            plain(GAME/k,single=True)
        else:
            require(not os.path.lexists(GAME/k),"unexpected target")
    return proof,result


def approved(proof,seat):
    require(sha(canonical(proof))==seat,"wrong seat ticket")
    require(not os.path.lexists(case_dir(proof["case"])),"smoke case already exists")


def runtime():
    """Load but never patch the r40 installation or its settings-only pin validator."""
    sys.path.insert(0,str(LAB))
    import private as v
    import r40paths
    require(Path(v.__file__)==LAB/"private.py" and Path(r40paths.__file__)==LAB/"r40paths.py"
            and v.candidate is r40paths.candidate and v.GAME==GAME==v.seat.GAME
            and v.seat.TITLE==TITLE and v.seat.PROFILE==PROFILE,"unexpected private runner")
    # Only the generic reader's root changes in this Python process. Its real PCK hash check remains intact.
    v.RUNS=r40paths.RUNS=RUNS
    require(v.candidate(LABEL)==(CANDIDATE/PACK,PCK),"generic candidate reader mismatch")
    return v

def initial(root,profile,env):
    require(profile==root/"roaming"/PROFILE and
            plain(profile/"content-rating.cfg",single=True).read_text(encoding="utf8")=="[content]\nall_ages=true\n" and
            plain(profile/"settings.cfg",single=True).read_text(encoding="utf8")=="[audio]\nmaster_volume=0\n[formal_ui]\nmaster_volume=0.0\n",
            "missing muted or all-ages initial state")
    dirs={"APPDATA":"roaming","LOCALAPPDATA":"local","USERPROFILE":"home","TEMP":"temp","TMP":"temp",
          "TMPDIR":"temp","HOME":"home","XDG_CACHE_HOME":"local","CUDA_CACHE_PATH":"local",
          "__GL_SHADER_DISK_CACHE_PATH":"local"}
    require(env=={k:str(root/v) for k,v in dirs.items()},"unsafe environment")
    for path in set(env.values()):
        require(plain(Path(path),directory=True).is_relative_to(root),"outside isolated profile")


def validate_session(out,launch,terminal,log):
    expected=out/"roaming"/PROFILE
    require(launch["profile"]==str(expected) and launch["args"]==[str(GAME/EXE)]
            and launch["revision"]==LABEL and launch["case"]=="installed" and launch["probe"] is None
            and launch["resume"] is None and launch["actions"]==ACTIONS
            and launch["runner"]==PINS[LAB/"private.py"] and
            launch["host_override"]==baseline.original()["override.cfg"]["sha256"]
            and terminal["pck"]==launch["pck"]==PCK,"unexpected profile, invocation or runner")
    require(terminal["desktop_mode"]=="private" and terminal["desktop_name"].startswith("d77_private_")
            and all(terminal[key] is True for key in ("desktop_owned","desktop_handle_opened",
                    "desktop_handle_closed","desktop_closed","cleanup_ok"))
            and terminal["returncode"]==0 and not terminal["timed_out"] and terminal["pid"]>0 and
            not terminal["launch_error"] and not terminal["observer_errors"] and
            not terminal["errors"],"private lifecycle failed")
    require(terminal["log"]==str(expected/"logs/godot.log") and log.strip()
            and "ERROR" not in log and "adaptation" not in log,"invalid engine log")
    steps=terminal["stages"]
    require([s["action"] for s in steps]==[a for _,a in ACTIONS] and
            all(s["window"]["visible"] and s["window"]["title"]==TITLE and s["window"]["hwnd"]>0 for s in steps)
            and len({s["window"]["hwnd"] for s in steps})==1,"invalid private exit sequence")


def receipt(out,proof):
    plain(out,directory=True)
    saved=out/"inputs.json"
    require(pinned(saved,sha(canonical(proof)))==canonical(proof),"changed runtime proof")
    files=[saved,out/"launch.json",out/"terminal.json",out/"roaming"/PROFILE/"logs/godot.log"]
    raw=[plain(p,single=True).read_bytes() for p in files]
    launch,terminal=json.loads(raw[1]),json.loads(raw[2])
    validate_session(out,launch,terminal,raw[3].decode("utf8"))
    receipts={name:digest(out/(name+".json")) for name in ("before","after")}
    require(all(pinned(out/(name+".json"),pin)==canonical({"phase":name,"inputs":sha(raw[0]),"root":proof["target"],
            "data":f.DATA}) for name,pin in receipts.items()),"changed boundary proof")
    return canonical({"boundaries":receipts,"format":"wingless-live-verdict/1","ok":True,"case":proof["case"],"pck":PCK,"delta":DELTA,
        "inputs":sha(canonical(proof)),"target":proof["target"],"registered":f.DATA,"app_pid":terminal["pid"],
        "bindings":{p.relative_to(out).as_posix():sha(v) for p,v in zip(files,raw)},
        "scope":"Real no-argument EXE, isolated all-ages muted launch and normal quit only."})


def execute(proof,seat):
    """Only the scheduled operator calls this path. All real input goes through the r40 owned HWND."""
    approved(proof,seat)
    v=runtime()
    import psutil
    monitor=runpy.run_path(str(GUARD))
    previous_env=v.environment
    slot=v.seat.BASE["SLOT"]
    existing=slot["heavy_slot"]
    case=proof["case"]
    out=case_dir(case)
    require('WINGLESS_FORMAL_TEST_PROFILE' not in os.environ,'unexpected profile override')
    def safe_environment(root,args):
        require(root==out and args.installed and args.personal and not args.legacy and
                args.resume is None and args.probe is None,"unsafe profile request")
        plain(out,directory=True)
        env,profile=previous_env(root,args)
        env.update(TMPDIR=env["TEMP"],HOME=env["USERPROFILE"],XDG_CACHE_HOME=env["LOCALAPPDATA"],
                   CUDA_CACHE_PATH=env["LOCALAPPDATA"],__GL_SHADER_DISK_CACHE_PATH=env["LOCALAPPDATA"])
        initial(out,profile,env)
        f.emit(out/"inputs.json",canonical(proof))
        return env,profile
    @contextmanager
    def guarded():
        with existing() as acquired:
            require(acquired,"private seat busy")
            sample=monitor["_system_memory_mib"]()
            reason=monitor["_preflight_decision"](sample)
            require(not reason,reason)
            require(not any((p.info["name"] or "").lower() in ("wingless.exe","tvp.exe","krkrz.exe")
                            for p in psutil.process_iter(["name"])),"active engine")
            def boundary(name):
                require(inspect(case,require_live=True)[0]==proof,"drift "+name)
                f.emit(out/(name+".json"),canonical({"phase":name,"inputs":seat,"root":proof["target"],"data":f.DATA}))
            boundary("before")
            try:
                yield acquired
            finally:
                boundary("after")
    v.environment=safe_environment
    slot["heavy_slot"]=guarded
    try:
        v.private(argparse.Namespace(revision=LABEL,label=case,actions=[str(t)+":"+a for t,a in ACTIONS],
                    installed=True,probe=None,case="installed",personal=True,legacy=False,resume=None,timeout=50))
    finally:
        v.environment=previous_env
        slot["heavy_slot"]=existing
    raw=receipt(out,proof)
    f.emit(out/"verdict.json",raw)
    print("verified",case,sha(raw))


def main():
    cli=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    cli.add_argument("--case",default="installed-motion09")
    choice=cli.add_mutually_exclusive_group()
    choice.add_argument("--seat",metavar="TICKET")
    choice.add_argument("--replay",metavar="VERDICT_SHA256")
    choice.add_argument("--require-installed",action="store_true")
    args=cli.parse_args()
    request=args.require_installed or args.seat is not None or args.replay is not None
    proof,view=inspect(args.case,require_live=request)
    out=case_dir(args.case)
    if args.replay is not None:
        require(pinned(out/"verdict.json",args.replay)==receipt(out,proof),"verdict mismatch")
        print("verified replay",args.replay)
    elif args.seat is not None:
        execute(proof,args.seat)
    elif view=="installed":
        approved(proof,sha(canonical(proof)))
        print(view,args.case,"seat-ticket",sha(canonical(proof)))
    else:
        print(view,"NOT RUN. Installed-state ticket unavailable.",LABEL,DELTA)


if __name__=="__main__":
    try:
        main()
    except ValueError as error:
        raise SystemExit(str(error)) from error
