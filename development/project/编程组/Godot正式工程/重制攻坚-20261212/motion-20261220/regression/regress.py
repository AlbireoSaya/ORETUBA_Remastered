"""Story-only private release tests. No engine process for audit/compare/selftest."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent
F = HERE.parent
OLD = F.parent
ROOT = next(p for p in F.parents if (p / "Galgame.md").is_file())
I = ROOT / "临时/Wingless-FullMotion-20261219/formal"
WORK = I / "regression"
APP = ROOT / "成品/我们没有翅膀 重制版"
DATA = APP / "formal_data"
SHARED = ROOT / "临时/r40native/release"
USER = Path("Wingless/Candidate-20261212-RC02")
DONOR = SHARED / "last8-save/roaming" / USER
PAST = ROOT / "临时/翼重制后端-20261216/exec"
ARCHIVE = {"solo889":PAST/"a07/j1Jump.json","solo895":PAST/"a07/j1Resume.json",
           "two938":PAST/"r10-extra-personal-quick/pose938Before.json",
           "restored938":PAST/"r10-extra-personal-quick/pose938Load.json",
           "change942":PAST/"r10-extra-personal-quick/pose942.json"}
J1 = ROOT / "临时/翼重制攻坚-20261212/J1/production/takes/common-003-e4d342b8c1/roaming" / USER / "formal-saves/quick-02.a.save"
BASE_SHA = "ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0"
ASSET = "WinglessMotion.assets"
PACK = "Wingless.pck"
SEAT = F / "metrics/seat.py"
BATCHES = {
    "opening": ("front",),
    "story": ("anchors", "duet"),
    "prelude": ("prelude",),
    "routes": ("branch", "sources", "poses"),
    "fallback": ("duet", "poses"),
}
CASES = {
    "front": ["opening", "automatic", "multipage", "page-voice", "quick", "skip", "favorite", "home", "age-recall"],
    "anchors": ["anchor14", "anchor83", "quick-return", "anchor95", "log-return", "reread", "home"],
    "duet": ["legacy", "log889", "spoken889", "solo895", "two938", "change942", "restored938", "again942", "pause-resume", "silence", "home"],
    "prelude": ["chapter", "first-pre", "unread", "replay", "auto-voice", "prelude-save", "prelude-load", "stop-unread", "home"],
    "branch": ["menu", "branch0", "back-key", "branch1", "home"],
    "sources": ["OTV", "OTR", "OTA", "NP", "home"],
    "poses": ["kur", "kur279", "asu", "home"],
}
SCENES = ["OT:s01_01a.sob", "OT:s01_02a.sob", "OT:s01_02c.sob", "OT:s01_02d1.sob",
          "OT:s01_02d2.sob", "OT:s01_04c.sob", "OT:s01_04d.sob", "OTA:11_1a", "OTV:M01_01",
          "OTR:s03c_06a.tob", "NP:np-v101-bgi1539:data01100.arc:a01_a0"]
PINS = {
    I / "base/root.json": "bc971e010e0ae0ec8933e403cb8a5ba4c0586d627015e99db687ea7756e62fe5",
    DATA / "age-rating-r01.json": "550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf",
    DATA / "流程图/chapter-directory-r01.json": "e242a19207434d7c1301edac433d6e765d7dffb6824b372c6a4763aece8942f3",
    DATA / "执行稿/r07/manifest.json": "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69",
    DONOR / "content-rating.cfg": "f33d6eb30fdfcbaf0b592b707981385d55ce75885814e29ffc624d6f944b3cd2",
    DONOR / "formal-save-mode/active.a.dat": "720663c4fedc9d70c4ce5721077ba572d07d720108815c6c07b74056c109c523",
    J1: "8554210f2c1599cb6422a254cb5ef90e3c799e1eb1dbf7774ce8f1553eba1aeb",
    ARCHIVE["solo889"]: "60c2b0f82d2c530dd5bb98ec2d2024bbf4481d38ee6d68f756a2b02ac7a91296",
    ARCHIVE["solo895"]: "ccf563de9ae90d739e6fc18ceab2cc7f96016d20aeb6146e46b3bd96a035286f",
    ARCHIVE["two938"]: "7075f40cd56f9f5729d672ab5b3df94a967218f61497561887f37f444a888658",
    ARCHIVE["restored938"]: "727863697fcd3d5e6726de3be84d7196efe68dd0c1572cdd16509289ba53ea1d",
    ARCHIVE["change942"]: "e697b2ec269dee6e4501b26e475c76e56402e4e9c3344a0c66734847255ba733",
    PAST/"r10-extra-personal-quick/events.jsonl": "854d4bc210a374a4e04be6ad09acf1fb9f0d91bf8dc5a3f66861e2b37f7d6df3",
}
STOCK = I / "base/backup" / PACK
CHECKS = OLD / "agent-checks"
PROBE = HERE / "regression.gd"
ACTORS_QA = F / "actors/tests/runner.gd"


def need(ok, reason):
    if not ok:
        raise RuntimeError(str(reason))


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def emit(path, obj):
    with path.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(obj, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def leaf(label):
    need(re.fullmatch(r"[a-z][a-z0-9_-]{0,37}", label) and
         not re.fullmatch(r"aux|con|nul|prn|com[1-9]|lpt[1-9]",label), "bad label")
    return label


def exact(p, base=ROOT):
    need(p.drive.upper() == "X:" and p.is_absolute() and p.is_relative_to(base) and
         ".." not in p.parts and p.resolve(strict=True)==p, f"linked/outside: {p}")
    return p


def copy(src, dest, expected):
    exact(src)
    need(sha(src)==expected and exact(dest.parent, WORK) and not os.path.lexists(dest), dest)
    with src.open("rb") as a, dest.open("xb") as b:
        shutil.copyfileobj(a,b)
    need(sha(dest)==expected, dest)


def audit():
    need(ROOT.drive.upper()=="X:" and sys.dont_write_bytecode and __debug__, "Run on X with python -B, no -O")
    exact(WORK)
    for p, pin in PINS.items():
        need(sha(exact(p))==pin, p)
    need(sha(exact(STOCK))==BASE_SHA,"base pack")
    age=read(DATA/"age-rating-r01.json")
    need(age["all_ages_recall_entries"]==[] and age["recall_entries"], "recheck recall permission")
    cd=read(DATA/"流程图/chapter-directory-r01.json")["chapters"]
    ms=DATA/"执行稿/r07"
    docs={s["source"]+":"+s["scene"]:s for s in read(ms/"manifest.json")["scenes"]}
    refs={}
    for key in SCENES:
        need(key in cd and key not in age["chapter_ids"] and key not in age["scenes"],key)
        rec=docs[key]
        raw=exact(ms/rec["file"],ms)
        need(sha(raw)==rec["sha256"],key)
        scene=read(raw)
        need(scene["source"]+":"+scene["scene"]==key,"script identity")
        steps=scene["steps"]
        lines=[s["id"] for s in steps if s["kind"]=="line"]
        refs[key]=dict(first=lines[0],script=rec["sha256"],directory=cd[key]["entry_step"])
        if key=="OT:s01_02c.sob":
            final=steps[-1]
            need(final["id"]=="native-choice-15612" and final["resolver"]=="ot.plan_choice",key)
            edges={k["condition"]["accepted_row"]:k["to"] for k in final["args"]["cases"]}
            need(edges=={0:SCENES[3],1:SCENES[4]} and
                 [r["id"] for r in final["args"]["options"]]==["row-0","row-1"], "changed branch")
        for target,points in {"OT:s01_02a.sob":[14,83,95,889,895,938,942,1181],
                              "OT:s01_04c.sob":[239,279],"OT:s01_04d.sob":[42]}.items():
            if key==target:
                need(all(f"line-{n}" in lines for n in points), key)
    need(read(SHARED/"last8-save/result.json")["frames"]["body"]["line"]==["s01_01a.sob","line-13"],"fixture")
    need(read(SHARED/"post1-prelude/result.json")["first_status"]==["pc:388","line",0,0,1,False],"prelude")
    need(read(SHARED/"post1-gallery/result.json")["filtered_recalls"]==0,"recall fixture")
    probe=PROBE.read_text("utf8")
    for case in CASES:
        need(f'"{case}"' in probe and all(f'"{key}"' in probe for key in CASES[case]),case)
    need(not any(term in probe for term in ("request_age_mode(", "save_png(", "save_jpg(", "load_resource_pack(")),
         "unexpected override or readback")
    old=[json.loads(x) for x in (PAST/"r10-extra-personal-quick/events.jsonl").read_bytes().splitlines()]
    for n in (889,942):
        tracks=[r["tracks"]["voice"] for r in old if r["event"]=="tracks" and r["at"]==f"s01_02a.sob/line-{n}"]
        need(len(tracks)==1 and tracks[0][0] in probe and tracks[0][1:]==[True,False,"FormalVoice"],"old voice")
    need('const CODA := "s03_24.sob"' in (I/"base/project/formal/gallery_catalog.gd").read_text("utf8"),"recall id")
    return dict(schema="story-regression/1",checked=refs,isolated=True,allowed_recalls=0,
                scripts={p.name:sha(exact(p)) for p in (PROBE,Path(__file__).resolve(),SEAT,
                     CHECKS/"desktop.py",OLD/"backend-20261218/full_path.gd",
                     OLD/"ui-r40/tests/reading/actions_probe.gd",OLD/"ui-r40/tests/reading/prelude_probe.gd")},
                pins={str(k.relative_to(ROOT)):v for k,v in PINS.items()})


def candidate(version,pin,mode):
    if mode=="base":
        need(version=="settings02" and pin==BASE_SHA, "base pin")
        return STOCK,{}
    folder=exact(I/"release"/leaf(version),I/"release")
    pack=exact(folder/PACK,folder)
    delta=read(exact(folder/"delta.json",folder))
    need(sha(pack)==pin==delta["pck"] and delta["bytes"]==pack.stat().st_size
         and not delta.get("diagnostic") and pin!=BASE_SHA,"unverified candidate")
    side={}
    for name,d in delta["sidecars"].items():
        need(name==ASSET, "unexpected sidecar target")
        p=exact(ROOT/d["source"],I/"resources")
        need(sha(p)==d["sha256"] and p.stat().st_size==d["bytes"],name)
        side[name]=p
    need(ASSET in side, "motion data missing from full candidate")
    if mode=="missing":
        side.pop(ASSET)
    return pack,side


def provision(output,pack,side,extra=None):
    """Only read-only runtime binaries and data are shared. No writes through media links."""
    import _winapi
    host=output/"host"
    host.mkdir()
    exact(host,WORK)
    baseline=read(I/"base/root.json")
    for name,rec in baseline.items():
        if name.endswith((".exe",".dll",".gd",".pck")) and name!=PACK:
            src=SHARED/"host"/name
            if src.is_file() and exact(src).is_file() and sha(src)==rec["sha256"] and not src.samefile(APP/name):
                os.link(src, host/name)
            else:
                copy(APP/name,host/name,rec["sha256"])
    original=exact(I/"base/backup/override.cfg")
    need(sha(original)==baseline["override.cfg"]["sha256"] and original.read_bytes().startswith(b"[autoload]"),
         "unexpected autoload")
    with (host/"override.cfg").open("xb") as f:
        f.write(original.read_bytes()+b'\nStoryRegression="*res://story_regression.gd"\n')
    copy(PROBE,host/"story_regression.gd",sha(PROBE))
    if extra:
        copy(ACTORS_QA, host/"actors_qa.gd",extra)
    for name,src in {PACK:pack,**side}.items():
        os.link(exact(src),host/name)
        need((host/name).samefile(src),name)
    # No overrides inside formal_data or the chapter packs.
    for key in ("formal_data","prelude-source","np-media"):
        src=exact(APP/key,APP)
        need(src.is_dir(),key)
        _winapi.CreateJunction(str(src),str(host/key))
        need((host/key).resolve(strict=True)==src,key)
    return host


def seed(output,case,mode,pin):
    env={"STORY_OUT":str(output),"STORY_CASE":case,"STORY_MODE":mode,"STORY_PIN":pin}
    for name,sub in (("APPDATA","roaming"),("LOCALAPPDATA","local"),("TEMP","temp"),
                     ("USERPROFILE","home")):
        folder=output/sub
        folder.mkdir()
        env[name]=str(exact(folder,WORK))
    env["TMPDIR"]=env["TMP"]=env["TEMP"]
    user=output/"roaming"/USER
    user.mkdir(parents=True)
    rating=DONOR/"content-rating.cfg"
    copy(rating,user/rating.name,PINS[rating])
    if case=="duet":
        # Real pre-change quick save. Only this known file from J1, never a real user folder.
        (user/"formal-saves").mkdir()
        copy(J1,user/"formal-saves"/J1.name,PINS[J1])
    else:
        selector=DONOR/"formal-save-mode/active.a.dat"
        (user/"formal-save-mode").mkdir()
        (user/"formal-saves-cleared").mkdir()
        copy(selector,user/"formal-save-mode"/selector.name,PINS[selector])
    emit(output/"seed.json",{str(f.relative_to(user)):sha(f) for f in user.rglob("*") if f.is_file()})
    return env


def verify_motion(card,amount):
    tag=card["tag"]
    need(card["live_nodes"]>=amount and card["actor_count"]>=amount and
         card["active_mesh"]>=amount and card["pixels_changed"] and card["moving"]>=amount,
         f"visible portrait motion not established: {tag}")
    need(card["policy"]["scope"]=="story" and not card["policy"]["paused"] and not card["policy"]["seeking"],tag)
    seq=card["samples"]
    need(len(seq)==(15 if tag=="kur279" else 4) and len(set(s["hash"] for s in seq))>1 and
         len(set(s["frame"] for s in seq))==len(seq),f"distinct rendered frames: {tag}")
    wanted={"kur":{"kur"},"kur279":{"kur"},"asu":{"asu"}}.get(tag,{"asu","kaz"})
    seen={x["character_id"] for x in card["actors"] if x["ready"] and x["mode"]=="dynamic" and x["vertices"]>0}
    need(wanted<=seen and card["bindings"],f"wrong on-stage cast: {tag}")
    need(all(a["id"]==a["target"] and not a.get("pose_pending",False) for a in card["actors"]),
         f"stale pose: {tag}")
    if tag=="asu":
        need(all(abs(s["mouths"]["asu"])<=.01 and s["motion_voice"].get("character_id")!="asu" for s in seq),
             "off-screen speaker drives ASU")
    if tag in ("kur279","change942","again942"):
        speaker="kur" if tag=="kur279" else "kaz"
        need(all(s["voice"].get("playing") and not s["voice"].get("paused") and s["voice"]["bus"]=="FormalVoice"
                 and s["voice"]["stream"]==card["voice"]["stream"] and
                 s["voice"]["start"]==card["voice"]["start"] for s in seq),f"original voice restart: {tag}")
        need(any(s["motion_voice"].get("character_id")==speaker and s["motion_voice"].get("active")
                 and s["motion_voice"].get("level",0)>.05 for s in seq) and
             max(s["mouths"][speaker] for s in seq)>.01,"speaker never moved: "+tag)
        need(all(not s["motion_voice"].get("active") or s["motion_voice"].get("character_id")==speaker
                 for s in seq),"wrong speaker: "+tag)
        need(all(abs(value)<=.01 for s in seq for who,value in s["mouths"].items() if who!=speaker),
             "listener speaks: "+tag)


def verify_case(r,case,mode,pin):
    need(r["ok"] is True and not r["errors"] and r["case"]==case and r["mode"]==mode and
         r["pin"]==pin and r["all_ages"] is True and r["profile"]==("personal" if case=="duet" else "cleared"),
         f"{case}: identity or checks")
    need(set(CASES[case])<=r["checks"].keys() and all(x is True for x in r["checks"].values()),case)
    cards=r["cards"]
    need(cards and cards[-1]["tag"]=="home" and not cards[-1]["live_nodes"] and
         not cards[-1]["voice"].get("playing") and cards[-1]["actor_count"]==0, "live remnants")
    active=cards[-1]["policy"].get("active",{})
    need(all(active.get(k,0)==0 for k in ("actors","voice","events")), "unreleased story service")
    for c in cards:
        need(c["age_ok"] and c["motion_audio"]==0 and c["tag"],"age or duplicated audio")
        if mode!="base":
            need(c["bridge_mode"]!="absent","missing bridge")
        if mode in ("off","live"):
            need(c["policy"]["cache_bytes"]<=(0 if mode=="off" else 48*1024*1024),"cache budget")
        if mode in ("base","off","missing"):
            need(c["live_nodes"]==0 and c["actor_count"]==0,"static expected")
        if mode=="off":
            need(c["bridge_mode"]=="static", "off did not select static")
        if mode=="base":
            need(c["bridge_mode"]=="absent","unexpected bridge")
    tags={c["tag"]:c for c in cards}
    need(len(tags)==len(cards), "duplicate observations")
    if case=="duet":
        for name,file in ARCHIVE.items():
            rows=read(file)["layers"]
            observed=tags[name]["layers"]
            need(len(observed)==len(rows) and tags[name]["order"]==sorted(rows,key=lambda k:rows[k]["z"]),name)
            for ix,slot in enumerate(sorted(rows)):
                a=observed[ix]
                old=rows[slot]
                need(a["slot"]==slot and a["key"]==old["asset"]["asset_key"]
                     and abs(a["alpha"]-old["opacity"])<.01 and a["z"]==old["z"]
                     and len(a["rect"])==4 and max(abs(u-v) for u,v in zip(a["rect"],old["rect"]))<.15,
                     [name,slot,"original framing"])
        for a,b in [("two938","restored938"),("change942","again942")]:
            need(contract(tags[a])==contract(tags[b]),"save/load mismatch "+a)
        need(tags["solo889"]["voice"]["playing"] and tags["change942"]["voice"]["playing"],"native voice")
    if mode=="live" and case in ("duet","poses"):
        for tag,amount in ({"two938":2,"change942":2,"restored938":2,"again942":2} if case=="duet"
                           else {"kur":1,"kur279":1,"asu":1}).items():
            verify_motion(tags[tag],amount)
    return tags


def contract(c):
    return {k:c[k] for k in ("position","body","kind","background","layers","cursor","order")}


def terminal_ok(receipt):
    t=receipt["terminal"]
    need(t["desktop_mode"]=="private" and t["desktop_name"].startswith("d77_private_") and
         all(t[k] for k in ("desktop_owned","desktop_closed","desktop_handle_closed","cleanup_ok")) and
         not any(t[k] for k in ("observer_errors","launch_error","timed_out")) and not receipt["faults"] and
         t["returncode"]==0 and receipt["windows"] and receipt["samples"],"bad private run")


def verify(output,case,mode,pin,extra=None):
    terminal_ok(read(exact(output/"seat.json",WORK)))
    log=exact(output/"game.log",WORK).read_text("utf8",errors="replace")
    need(log and not re.search(r"SCRIPT ERROR|ERROR:|adaptation|正式剧情停止在|Parse Error",log), "see isolated game.log")
    result=read(exact(output/"result.json",WORK))
    tags=verify_case(result,case,mode,pin)
    evidence=["seed.json","seat.json","result.json","game.log","launch.json"]
    if extra:
        qa=read(exact(output/"actors-qa.json",WORK))
        need(case=="poses" and mode=="live" and qa["script"]==extra and qa["all_ages"] is True
             and qa["test"]["ok"] is True and qa["prior"]==sha(output/"result.json"),"secondary trial")
        evidence.append("actors-qa.json")
    return dict(case=case, mode=mode, pck=pin, marks=list(tags),
                hashes={name:sha(exact(output/name,WORK)) for name in evidence})


def assert_pair(a,b):
    need(a["case"]==b["case"],"case mismatch")
    left={c["tag"]:c for c in a["cards"]}
    right={c["tag"]:c for c in b["cards"]}
    need(left.keys()==right.keys(),"different checkpoints")
    covered=[]
    for name,old in left.items():
        new=right[name]
        need(contract(old)==contract(new),f"branch, cursor, order, framing or text mismatch: {name}")
        need(old["audio_keys"]==new["audio_keys"],f"wrong audio source: {name}")
        if name in ("two938","change942","restored938","again942","kur","kur279","asu"):
            need(old["frame_hash"] and new["frame_hash"],name)
            if a["mode"]=="off" and b["mode"]=="missing":
                need(old["frame_hash"]==new["frame_hash"],f"fallback differs: {name}")
            if b["mode"]=="live":
                need(new["pixels_changed"] and new["frame_hash"]!=old["frame_hash"],f"unchanged: {name}")
            covered.append(name)
    return covered


def run(args):
    need(args.scheduled and os.name=="nt", "Only the scheduled private runner may use run")
    checks=audit()
    cases=BATCHES[args.batch] if not args.case else (args.case,)
    need(all(x in BATCHES[args.batch] for x in cases), "wrong batch")
    need(args.mode!="missing" or args.batch=="fallback","missing only for isolated fallback")
    if args.actors_qa is not None:
        need(args.mode=="live" and args.batch=="routes" and args.case=="poses" and
             sha(exact(ACTORS_QA,F/"actors/tests"))==args.actors_qa, "unexpected secondary trial")
    pack,side=candidate(args.version,args.sha,args.mode)
    output=WORK/leaf(args.label)
    output.mkdir()
    exact(output,WORK)
    host=provision(output,pack,side,args.actors_qa)
    body=dict(label=args.label,batch=args.batch,mode=args.mode,version=args.version,
              pck=args.sha,sidecars={n:sha(p) for n,p in side.items()},cases=cases,checks=checks,
              actors_qa=args.actors_qa,host_files={p.name:sha(p) for p in host.iterdir() if p.is_file()})
    emit(output/"run.json",body)
    spec=importlib.util.spec_from_file_location("story_seat",SEAT)
    seat=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seat)
    for case in cases:
        need(not (output/"stop").exists(), "stopped at batch boundary")
        out=output/case
        out.mkdir()
        env=seed(out,case,args.mode,args.sha)
        env["STORY_ACTORS_QA"]=args.actors_qa or ""
        cmd=[host/"Wingless.exe","--audio-driver","Dummy","--log-file",out/"game.log"]
        emit(out/"launch.json",dict(case=case,profile=str(out/"roaming"/USER),pck=args.sha,mode=args.mode,
                                    run=sha(output/"run.json"),probe=sha(host/"story_regression.gd")))
        need(sha(SEAT)==checks["scripts"]["seat.py"] and sha(host/PACK)==args.sha,"drift")
        seat.run(cmd,host,env,out,timeout=360)
        need(sha(host/PACK)==sha(pack)==args.sha and
             all(sha(host/k)==v for k,v in body["host_files"].items()),"host changed")
        emit(out/"verified.json",verify(out,case,args.mode,args.sha,args.actors_qa))
        print("PASS",args.label,case,flush=True)
    emit(output/"complete.json",dict(run=sha(output/"run.json"),
            cases={c:sha(output/c/"verified.json") for c in cases}))


def load_verified(label):
    folder=exact(WORK/leaf(label),WORK)
    run=read(folder/"run.json")
    done=read(folder/"complete.json")
    need(run["label"]==label and done["run"]==sha(folder/"run.json"),label)
    need(run["cases"] and set(done["cases"])==set(run["cases"]),label)
    results={}
    for case in run["cases"]:
        need(case in BATCHES[run["batch"]],case)
        out=exact(folder/case,folder)
        need(done["cases"][case]==sha(out/"verified.json") and
             read(out/"verified.json")==verify(out,case,run["mode"],run["pck"],run.get("actors_qa")),case)
        launch=read(out/"launch.json")
        need(launch["run"]==done["run"] and launch["probe"]==run["checks"]["scripts"]["regression.gd"], "probe pin")
        results[case]=read(out/"result.json")
    return run,results


def compare(a,b):
    old,x=load_verified(a)
    new,y=load_verified(b)
    need(old["mode"] in ("base","off") and new["mode"] in ("live","off","missing"), "pair modes")
    need(old["mode"]=="base" or old["pck"]==new["pck"],"different candidate builds")
    need(x.keys()==y.keys() and old["checks"]["scripts"]["regression.gd"]==
         new["checks"]["scripts"]["regression.gd"],"different probes")
    for case in x:
        need(sha(WORK/a/case/"seed.json")==sha(WORK/b/case/"seed.json"),"different fixture "+case)
    return {"left":a,"right":b,"same_paths":list(x),
            "visual_pairs":{k:assert_pair(x[k],y[k]) for k in x}}


def selftest():
    checked=audit()
    def reject(fn):
        try:
            fn()
        except (RuntimeError, FileNotFoundError):
            return
        raise RuntimeError("Negative control accepted")
    for s in ("..", "nul","r/1","run..","x:","a\\d"):
        reject(lambda: leaf(s))
    reject(lambda:candidate("settings02","0"*64,"base"))
    reject(lambda:exact(ROOT/"Galgame.md",WORK))
    card=dict(tag="asu",position=["OT","s01_04d.sob","line-42"],kind="line",body="anchor",background="original",
              cursor=0,order=[0,1],layers=[dict(key="asu",rect=[1,2,3,4])],audio_keys={"voice":"source"},
              frame_hash="original",pixels_changed=False)
    old=dict(cards=[card],case="poses",mode="off")
    new=dict(cards=[card|dict(frame_hash="frame2",pixels_changed=True)],case="poses",mode="live")
    need(assert_pair(old,new)==["asu"],"comparator")
    for key,bad in (("position",["OT","s01_04d.sob","line-44"]),("audio_keys",{}),("order",[1,0]),
                    ("layers",[]),("body","wrong"),("cursor",1),("frame_hash","original"),("pixels_changed",False)):
        reject(lambda:assert_pair(old,new|dict(cards=[new["cards"][0]|{key:bad}])))
    reject(lambda:assert_pair(old,new|dict(mode="missing")))
    need(assert_pair(old,old|dict(mode="missing"))==["asu"],"static match")
    print(json.dumps({"offline_only":True,"scenes":len(checked["checked"]),
                      "negative_controls":17,"cases":list(CASES),"scripts":checked["scripts"]},ensure_ascii=False))


def main():
    need(sys.dont_write_bytecode and __debug__,"use python -B without -O")
    exact(WORK)
    for key in ("TEMP","TMP","TMPDIR"):
        os.environ[key]=str(exact(WORK/"temp",WORK))
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest="operation",required=True)
    sub.add_parser("audit")
    sub.add_parser("selftest")
    cmp=sub.add_parser("compare")
    cmp.add_argument("left")
    cmp.add_argument("right")
    job=sub.add_parser("run")
    job.add_argument("label",type=leaf)
    job.add_argument("version",type=leaf)
    job.add_argument("sha")
    job.add_argument("mode",choices=["base","off","live","missing"])
    job.add_argument("batch",choices=BATCHES)
    job.add_argument("--case",choices=CASES)
    job.add_argument("--actors-qa",metavar="SHA256",help="Isolated actors test only after live routes --case poses")
    job.add_argument("--scheduled",action="store_true",help="Only for the owner of the assigned Windows slot")
    args=cli.parse_args()
    if args.operation=="run":
        run(args)
    elif args.operation=="selftest":
        selftest()
    else:
        obj=compare(args.left,args.right) if args.operation=="compare" else audit()
        print(json.dumps(obj,indent=2,ensure_ascii=False))


if __name__=="__main__":
    main()
