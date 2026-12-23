"""Read only the approved interface archives. Validate UI evidence independently of the game verdict."""
import argparse
from pathlib import Path
import re
import sys

if not sys.dont_write_bytecode or not __debug__:
    raise SystemExit("Use python -B without -O")

from matrix import ALL
from matrix import CASES, LABELS, SETS, SINGLES, plan
from run import BASE, OUT, PROBE, RULES, DIAGNOSTICS, UI01_ASSETS, UI02_ASSETS, I, digest, ident, plain, read, relative, require, verify

ADAPTER = ["0105888b13d99414c9b06e4974a35549f051636d9c6d6be870bf1df6e21eb327",
           "69d07466141f046ef151f5c9931a9ad5d5dc567f4efafc36497bbc070d31cd88"]


def validate_labels(row, wanted):
    ids = ["auto", *wanted]
    require(row["ids"] == ids and row["selected"] in ids, "unapproved choices")
    copies = row["texts"]
    require(len(copies) == len(ids), "choice count")
    for expected,(key,shown,accessible,active) in zip(ids, copies, strict=True):
        require(key == expected and LABELS[key] == shown and bool(active) == (key == row["selected"])
                and accessible == (("已选　" if active else "") + shown), f"label, permission or initial focus {expected}")


def validate_state(state, wanted):
    expected = "" if wanted == "auto" else wanted
    require(not state["story"] and not state["overlay"] and state["art_visible"] and state["painting"] == expected,
            "not on the requested title")
    if "bridge" in state:
        require(state["bridge"]["title_id"] == expected, "bridge/display disagreement")
    if expected:
        bridge, resources = state["bridge"], state["resources"]
        before, after = state["title"], state["clock_after"]
        require(bridge["scope"]=="title" and bridge["active"]["title"]==1 and not bridge["paused"]
                and {"title","resources"} <= set(bridge["modules"]) and resources["decoded"]>0
                and resources["rejected"]==resources["worker_count"]==resources["pending"]==0
                and before["hz"]==bridge["ambient_hz"]=={"low":12,"standard":24,"high":30}.get(bridge["mode"]),
                "missing live renderer or asset decoding")
        require(before["title_id"] == after["title_id"] == expected and not before["pending"]
                and not after["paused"] and after["clock"] > before["clock"], "no running committed page")


def domain_signals(events, switches=4):
    require(isinstance(events,list), "expected the actual event stream")
    rows = [e for e in events if e[1] == "progress_signal"]
    require(len(rows) == switches*2, "switch events")
    for i in range(switches):
        requested, committed = rows[i * 2 : i * 2 + 2]
        old, new = ("personal", "cleared") if i % 2 == 0 else ("cleared", "personal")
        require(requested[2:5] == [old, True, ""] and requested[-1] == 0
                and requested[5]["title_id"] == "" and committed[2:4] == [new, False], "domain transition")


def denied_signals(report):
    events=report["events"]
    domain_signals(events,2)
    rows=[e for e in events if e[1]=="progress_signal"]
    require(all(a[0]<b[0] for a,b in zip(rows,rows[1:])) and
            [e[-1] for e in rows]==[0,len(ALL),0,0] and
            all(e[4]==e[5]["title_id"]=="" and e[5]["active"]["title"]==0 for e in rows),
            "denied profile signal order, permissions, or stale title")


def flow_trace(report, full):
    rows = report["flow_trace"]
    require(len(rows)>10 and all(r["frame"]<=report["frames"] for r in rows), "flow capture")
    phases = (["direct_flow","delayed_flow","before_revoke"] if full else
              ["direct_flow","slots","flow_settings","flow_confirm"])
    if full and report["case"]=="misaki-denied":
        phases+=["slots","flow_settings","flow_confirm"]
    for phase in phases:
        held=[r for r in rows if r["phase"]==phase]
        stable=held[-5:]
        require(len(stable)==5 and all(r["blocked"] and r["paused"] and r["active"]==0
                and r["scope"]=="title" and r["generation"]==stable[0]["generation"]
                and r["clock"]==stable[0]["clock"] for r in stable), "unfrozen "+phase)
        if phase in ("direct_flow","delayed_flow","before_revoke"):
            require(all(r["flow"] and not r["story"] for r in stable), "flow not visible")
    if full:
        require(report["flow_start"]["node_id"]=="OT:s01_01a.sob" and
                report["flow_reference"][:2]==["OT","s01_01a.sob"] and
                any(r["signal_title"] and r["flow"] for r in rows if r["phase"]=="delayed_flow") and
                any(r["busy"] for r in rows if r["phase"]=="revoking") and
                any(r["flow"] and r["profile"]=="personal" and not r["busy"] for r in rows) and
                not any(r["active"] or r["id"] or r["title_id"] for r in rows if r["busy"] or r["profile"]=="personal"),
                "deferred return or revocation not covered")


def evidence(folder):
    item = verify(folder)
    require(item["ok"] and item == read(folder / "verification.json"), folder.name)
    report = read(folder / "result.json")
    launch = read(folder / "launch.json")
    merged=launch["revision"] in ("combined07","combined08") or launch.get("merge_ui",False)
    spec = plan(folder.name)
    require(launch["command"][1:] == ["--audio-driver","Dummy","--log-file",str(folder / "game.log")]
            and "WINGLESS_FORMAL_TEST_PROFILE" not in launch["env"], "display override disabled")
    for name in ("APPDATA","LOCALAPPDATA","TEMP","TMP","USERPROFILE"):
        require(plain(Path(launch["env"][name]), True).parent == folder, "profile not isolated")
    host = folder.parent / "host"
    snapshots = folder.parent / "scripts"
    if not snapshots.exists():
        snapshots = OUT / "archived-scripts" / folder.parent.name
    for path,pin in launch["tools"].items():
        require(digest(snapshots/Path(path).name)==pin,"archived script drift")
    if merged:
        from run import COMPACT,LOAD07,fixed,resource_input,ASSET_INPUTS
        from mechanisms import mutation_test
        require((launch["revision"]!="combined07" or launch["preload"]==LOAD07) and
                read(folder/"scenario.json")["merged"] is True and
                digest(host/"combined_probe.gd")==launch["tools"][relative(COMPACT)] and not item["screens"],
                "wrong merged input")
        if launch["revision"]=="combined08" or launch.get("merge_ui"):
            delta=read(fixed(I/"release"/ident(launch["revision"])/"delta.json",launch["delta"]))
            _,src_sha=resource_input(delta)
            seal=next(x for x in delta["modules"] if x in ASSET_INPUTS)
            require(delta["pck"]==launch["pck"] and report["asset_sha256"]==src_sha and
                    report["runtime"]["motion/resources/index.json"]==ASSET_INPUTS[seal][3] and
                    (src_sha!=UI02_ASSETS or report["runtime"]["motion/resources/contract.gd"]==ASSET_INPUTS[seal][4]),
                    "wrong resource archive or index")
        mutation_test(report)
    require(digest(host/"r40_probe.gd") == launch["tools"][relative(PROBE)]
            and digest(host/"endings_probe.gd") == launch["tools"][relative(RULES)], "probe drift")
    require(report["display_adapter"] == ADAPTER and not report["leaks"], "display or visual leak")
    states = {r["tag"]:r for r in report["states"]}
    for state in report["states"]:
        require(state["all_ages"] and state["mode"] in ("cleared", "personal"), "access control")
        if state["mode"] == "personal":
            require(not state["painting"] or state["painting"] in spec["expected"], "unauthorised personal scene")
        if state["story"]:
            require(not state["painting"], "story/title overlap")
    for when, frame, old, shown in report["title_changes"]:
        require(frame <= report["frames"] and when <= report["elapsed_ms"] and old != shown, "unbound change")
        if folder.name not in ("domain","domain-empty","flow-return") and not (
                merged and folder.name in ("misaki-old","misaki-denied")):
            require(not shown or shown in spec["expected"], "ungranted frame")
    case = folder.name
    require(states["boot"]["mode"] == spec["domain"], "startup selector")
    validate_state(states["boot"], spec["startup"])
    require(not any(m.get("issues") or m.get("errors") for m in report["layout"]), "layout")
    require(merged or ("boot.png" in item["screens"] and "display.png" in item["screens"]), "initial evidence")
    for file in item["screens"]:
        require(re.fullmatch("[a-z0-9_-]+[.]png", file), "unexpected screenshot name")
        with plain(folder / file).open("rb") as stream:
            header = stream.read(24)
        require(header[:8] == b"\x89PNG\r\n\x1a\n" and int.from_bytes(header[16:20],"big") >= 640
                and int.from_bytes(header[20:24],"big") >= 480, "invalid screenshot header")
    if case == "baseline":
        require(launch["pck"] == BASE and not report["labels"], "baseline content")
    else:
        require(launch["pck"] != BASE and sum(r["tag"] == "first" for r in report["labels"]) == 1, "missing first picker")
        require(report["runtime"]==launch["runtime"] and len(report["runtime"])>=7 and
                report["asset_sha256"]==launch["package"]["WinglessMotion.assets"] and
                report["diagnostic"] is launch["diagnostic"] and "res://system/settings.gd" in report["preference_chain"],"resource identity")
        if launch["diagnostic"]:
            from run import load08
            newer=launch["revision"]=="combined08"
            expected=load08(launch["pck"],launch["delta"],launch["preload"]) if newer else DIAGNOSTICS[launch["revision"]]
            require((launch["pck"],launch["delta"],report["asset_sha256"]) ==
                    (*expected[:2],UI02_ASSETS if newer else UI01_ASSETS),"unidentified QA package")
        if case == "early" and report["early"]["accessible"]:
            require(report["early"]["after_text"] == LABELS["tl2_bg1"] and
                    not report["early"]["after_disabled"],"stale title row at boot")
        for row in report["labels"]:
            validate_labels(row, ALL if row["domain"] == "cleared" else spec["expected"])
    if case == "gallery":
        for key in ALL + ["auto"]:
            validate_state(states["scene_" + key], key)
            require(f"scene_{key}.png" in item["screens"], "missing committed frame")
    elif case=="gallery-help":
        from run import HELP
        from help_model import audit,SEED
        require(digest(host/"help_probe.gd")==launch["tools"][relative(HELP)],"help probe drift")
        require(read(folder/"scenario.json")["seed"]==SEED and "gallery/viewer.gd" in report["runtime"]
                and (merged or {"ai07_open.png","ai07_help.png","ai07_after.png"}<=item["screens"].keys()),"F1 evidence")
        if merged:
            gallery=[states[name]["bridge"] for name in ("gallery_cover","gallery_help","gallery_after_help")]
            require(all(b["scope"]=="gallery" and b["active"]["title"]==b["active"]["events"]==0 and
                    b["title_id"]=="" for b in gallery) and len({b["generation"] for b in gallery})==1 and
                    [b["paused"] for b in gallery]==[False,True,False],"album-home F1")
        f1 = report["help"]["f1"]
        require(report["help"]["key_name"]=="F1" and [e[2] for e in report["events"]
                if e[1]=="key" and e[-1] in ["help_escape","help_click"]]==
                [f1,4194305,f1] and any(e[1]=="control" and e[2].endswith("/Close") and
                e[-1]=="help_click" for e in report["events"]),"native F1/Esc and pointer inputs")
        audit(report["help"])
        validate_state(states["help_return"],"auto")
    elif case in SINGLES or case=="misaki-old":
        validate_state(states[case + "_repeat"], spec["expected"][-1])
    if case in ("misaki-old", "misaki-denied"):
        import json
        migrated = report["old_profile"]
        key = json.loads(migrated["key"])
        require(len(key) == 4 and key[2:] == ["OTV:M09_02","line-20"] and
                migrated["movie_returned"] is (case=="misaki-old") and
                migrated["restored_claim"] is (case=="misaki-old"), "legacy profile")
    if case in ("domain","domain-empty") or (merged and case=="misaki-old"):
        domain_signals(report["events"])
        validate_state(states["cleared_restored"], "tl2_bg1")
        validate_state(states["last_personal"], spec["startup"])
    if merged and case=="misaki-denied":
        from run import FLOW
        require(digest(host/"flow_probe.gd")==launch["tools"][relative(FLOW)], "flow script drift")
        denied_signals(report)
        flow_trace(report,True)
        for label in ("before_flow","resume_direct_flow","resume_slots","resume_flow_settings","resume_flow_confirm","flow_return_resumed"):
            validate_state(states[label],"asu21")
        validate_state(states["native_granted"],"hiy09")
        validate_state(states["revoked_title"],"auto")
        require(report["domain_observed"]["busy_signals"]==2 and report["domain_observed"]["busy_frames"]>0 and
                report["labels"][-1]["ids"]==["auto"] and report["labels"][-1]["domain"]=="personal",
                "revoked personal list")
    if case in ("flow-direct","flow-return"):
        from run import FLOW
        require(digest(host/"flow_probe.gd")==launch["tools"][relative(FLOW)], "flow probe drift")
        flow_trace(report,case=="flow-return")
        validate_state(states["before_flow"],spec["startup"])
        validate_state(states["resume_direct_flow"],spec["startup"])
        if case=="flow-return":
            validate_state(states["flow_return_resumed"],spec["startup"])
            validate_state(states["revoked_title"],"auto")
        else:
            for key in ("slots","flow_settings","flow_confirm"):
                validate_state(states["resume_"+key],spec["startup"])
            if not launch["diagnostic"] or launch["revision"]!="combined01":
                gallery = [states[page]["bridge"] for page in ("gallery_cover","gallery_help","gallery_after_help")]
                require(all(b["scope"]=="gallery" and b["active"]["title"]==0 and not b["title_id"] for b in gallery)
                        and len({b["generation"] for b in gallery})==1 and [b["paused"] for b in gallery]==[False,True,False],
                        "gallery F1 without a viewer")
            validate_state(states["gallery_rebuilt"],spec["startup"])
    if case == "story":
        for n in (1,2):
            require(states[f"body_{n}"]["story"], "missing body")
            validate_state(states[f"return_{n}"], "kob27")
    if case == "prelude" or (merged and case=="misaki-old"):
        require(states["prelude_chapters"]["product"] == "prelude-intake" and states["prelude_chapters"]["story"], "prelude")
    if case == "sizes" or (merged and case=="misaki-denied"):
        for width in (800,960,1080):
            require(states[f"win{width}"]["viewport"] == f"({width}, {width*3//4})", "size drift")
        for value, page in {"off":"auto","low":"hiy09","auto":"mis74a","high":"mis74a",
                            "reduce_static":"auto","restore_motion":"asu21"}.items():
            validate_state(states[value],page)
    return launch["pck"], len(report["screens"]), len(report["checks"])


def selftest():
    def reject(fn,*args):
        try:
            fn(*args)
        except RuntimeError:
            return
        raise AssertionError("A negative archive passed")
    for subset in ([], *SINGLES.values(), ALL):
        row = {"ids":["auto",*subset],"selected":"auto",
               "texts":[[k,LABELS[k], ("已选　" if k=="auto" else "")+LABELS[k],k=="auto"] for k in ["auto",*subset]]}
        validate_labels(row,subset)
        reject(validate_labels,row,[] if subset else ALL)
        row["texts"][0][1]=""
        reject(validate_labels,row,subset)
    s = {"story":False,"overlay":"","art_visible":True,"painting":"asu21",
         "bridge":{"title_id":"asu21","ambient_hz":24,"active":{"title":1},"mode":"standard","scope":"title",
                   "paused":False,"modules":["title","resources"]},
         "resources":{"decoded":2,"rejected":0,"worker_count":0,"pending":0},
         "title":{"title_id":"asu21","clock":.1,"pending":False,"hz":24},"clock_after":{"title_id":"asu21","clock":.2,"paused":False}}
    validate_state(s,"asu21")
    reject(validate_state,s,"auto")
    s["resources"]["decoded"]=0
    reject(validate_state,s,"asu21")
    s["resources"]["decoded"]=2
    s["clock_after"]["clock"]=.1
    reject(validate_state,s,"asu21")
    signals=[]
    for before, after in [("personal","cleared"),("cleared","personal")]*2:
        signals.extend([[0,"progress_signal",before,True,"",{"title_id":""},0],
                        [1,"progress_signal",after,False,"",{"title_id":""},15]])
    domain_signals(signals)
    reject(domain_signals,{"events":signals},4)
    denied=[[n,*e[1:5],{"title_id":"","active":{"title":0}},15 if n==1 else 0]
            for n,e in enumerate(signals[:4])]
    denied_signals({"events":denied})
    reject(denied_signals,{"events":denied[:-1]})
    reject(denied_signals,{"events":denied[::-1]})
    denied[-1][-1]=1
    reject(denied_signals,{"events":denied})
    denied[-1][-1]=0
    denied[2][5]["active"]["title"]=1
    reject(denied_signals,{"events":denied})
    signals[0][-1]=15
    reject(domain_signals,signals)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch",nargs="*",help="batch, or batch/case to inspect a single successful independent case")
    ap.add_argument("--complete",action="store_true")
    args=ap.parse_args()
    selftest()
    seen=set()
    pictures=tests=0
    candidates=set()
    for arg in args.batch:
        batch,sep,only=arg.partition("/")
        require(not sep or only in CASES,"invalid case")
        folder=plain(OUT / ident(batch),True)
        result=read(folder/"summary.json")
        require(result["cleanup"] and result["intact"],"unconfirmed cleanup or package drift")
        if not sep:
            require(result["complete"] and result["ok"],"incomplete batch")
        selected=[entry for entry in result["cases"] if not sep or entry["case"]==only]
        require(selected and (not sep or len(selected)==1),"missing independent case")
        for item in selected:
            name=item["case"]
            require(name in CASES and name not in seen,"duplicate case")
            seen.add(name)
            child=plain(folder/name,True)
            if name in ("restart","reset-restart"):
                from matrix import RESUME
                parent=RESUME[name]
                require(any(c["case"]==parent and c["ok"] and verify(folder/parent)==c
                            for c in result["cases"]),"missing successful source for restart")
            if args.complete:
                require(not read(child/"launch.json").get("diagnostic"),"diagnostic cannot establish production acceptance")
            require(read(child/"verification.json") == item,"summary drift")
            pack,pics,checks=evidence(child)
            if name!="baseline":candidates.add(pack)
            pictures+=pics
            tests+=checks
    require(len(candidates)<=1,"mixed release evidence")
    if args.complete:require(set(SETS["all"])<=seen, "missing " + ",".join(sorted(set(SETS["all"])-seen)))
    print("audit selftest ok",len(seen),"cases",pictures,"captures",tests,"checks",*candidates)
    if any("/" in a for a in args.batch):
        print("exact cases",",".join(sorted(seen)))
