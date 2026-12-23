"""Offline only. Distinguish a valid process receipt from program assertions and nested observations."""
import argparse
import json
from pathlib import Path
import readback
import rewind
import vita
import cross
from regress import WORK,emit,need,read,leaf,sha,terminal_ok,exact


def analyze(label):
    folder=exact(WORK/label,WORK)
    run=read(folder/"run.json")
    tag=run["case"]
    d=exact(folder/tag,folder)
    status={"case":tag,"pack":run["pck"],"version":run["version"],"process_ok":False,
            "assertions_ok":False,"observations_ok":False,"failed":[],"not_observed":[]}
    if not (d/"seat.json").is_file():
        status["not_observed"].append("seat")
        return status
    seat=read(d/"seat.json")
    status["exit"]=seat["terminal"]["returncode"]
    if status["exit"]==0:
        terminal_ok(seat)
        status["process_ok"]=True
    if not (folder/"complete.json").is_file():
        status["not_observed"].append("complete.json")
        if (d/"result.json").is_file():
            data=read(d/"result.json")
            status["failed"].extend(data.get("errors",[]))
            status["partial_cases"]=sorted(data.get("frozen",data.get("takes",{})))
        if (d/"assertions.json").is_file():
            status["failed"]+=[k for k,v in read(d/"assertions.json").get("checks",{}).items() if v is not True]
        return status
    job,body,summary,pin=readback.sealed(label,tag)
    need(job==d and status["process_ok"],"process")
    need(sha(folder/"probe.gd")==run["probe"]==run["checks"]["trial"]["generated"],"probe")
    status["receipt"]=pin
    assert_list=body["checks"].copy()
    observations={}
    if tag in ("restores","journey","talk"):
        need(set(summary)==set(body["frozen"]) and summary,"group membership")
        for case,member in summary.items():
            path=exact(d/(case+".json"),d)
            need(sha(path)==member["sha256"]==body["frozen"][case],"group receipt")
            raw=read(path)
            need(raw["pin"]==run["pck"] and raw["all_ages"] and raw["ok"] and not raw["errors"]
                 and raw["checks"] and raw["cards"][-1]["tag"]=="home","member identity")
            assert_list.update({case+"."+k:v for k,v in raw["checks"].items()})
            assessment=member["analysis"]
            if case in ("ban","bok"):
                for mode,s in assessment["tests"].items():
                    observations.update({case+"."+mode+"."+k:v for k,v in s["verdict"].items()})
                pictures=assessment["pictures"]
                need(all(sha(exact(d/n,d))==p for n,p in pictures.items()),"picture digest")
                observations[case+".all_observed"]=assessment["all_observed"]
                observations[case+".distinct_crop_hashes"]=len(set(pictures.values()))>1
            elif case=="vita":
                need(vita.inspect(raw)==assessment,"OTV extraction")
                observations.update({"vita."+k:v for k,v in assessment["observations"].items()})
            elif case=="choices":
                observations["choices.confirmed"]=rewind.assess(case,raw)==assessment
                status["choice_scope"]=assessment["not_exercised"]
            else:
                observations[case+".assertions"]=bool(assessment.get("checks")) and all(assessment["checks"].values())
    elif tag=="rewind":
        observations["rewind.confirmed"]=rewind.assess(tag,body)==summary
        phases={"continue","quick","checkpoint","live"}
        active=[q for q in body["signals"] if q["phase"] in phases]
        expected=["Prelude","02_01a.sob","pc:940"]
        observations["rewind.signal_identity"]=len(active)==len({q["stage"] for q in active})==4 and all(
            q["live"] and q["domain"]=="cleared" and not q["snapshot"]["paused"] and not q["snapshot"]["recovery_blocked"]
            and q["where"]==expected and q["stock"].get("step")==expected[2] for q in active)
        observations["rewind.pending"]=all(q["snapshot"]["paused"] and not q["live"] and not q["stock"]
            and not q["tracked"] and q["owner"]==q["pending"] for q in body["pending"])
        observations["rewind.cancel_resume"]=[(q["status"],q["state"]["phase"]) for q in body["endings"]]==[
            ("failed","cancel"),("loaded","continue")] and all(not q["state"]["snapshot"]["paused"] for q in body["endings"])
        status["stage_scope"]={"waits":summary["waiting"],"cursor":summary["cursor"],"distinct_stages":len(active)}
    elif tag in ("side","full","edge"):
        need(json.loads(json.dumps(cross.inspect(body)))==summary,"case extract")
        for key,case in summary["cases"].items():
            if "native" in case:
                observations[key+".native"]=case["native"]
                observations[key+".no_delay"]=not case["tail_delays"]
            else:
                for k in ("correct_sides","dual_consistency","both_sides","settled"):
                    if k=="dual_consistency" and not case["expected"]:continue
                    observations[key+"."+k]=case[k]
    elif tag=="handoff" and "assertions_pass" in summary:
        observations.update(summary["checks"])
        observations["all"]=summary["assertions_pass"]
        for k,group in summary["takes"].items():
            need(sha(d/(k+".json"))==group["take_sha256"]==body["takes"][k]["sha256"],"take")
            need(all(sha(exact(d/n,d))==p for n,p in group["images"].items()),"evidence")
            for name,e in group["slots"].items():
                observations[k+"."+name+".restored"]=e["restored"]
                if not e["equivalent"]:
                    status["not_observed"].append(k+"."+name+".same_transition_snapshot")
    else:
        raise ValueError("use the original assessment for "+tag)
    status["failed"]=[k for k,v in {**assert_list,**observations}.items() if v is not True]
    status["assertion_count"]=len(assert_list)
    status["observation_count"]=len(observations)
    status["assertions_ok"]=bool(assert_list) and all(x is True for x in assert_list.values())
    status["observations_ok"]=bool(observations) and all(x is True for x in observations.values()) and not status["not_observed"]
    return status


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("labels",nargs="+",type=leaf)
    cli.add_argument("--out",type=leaf)
    opt=cli.parse_args()
    result={"tool":sha(Path(__file__)),"trials":{key:analyze(key) for key in opt.labels}}
    for key,r in result["trials"].items():
        print(key,r["process_ok"],r["assertions_ok"],r["observations_ok"],r["failed"],r["not_observed"])
    if opt.out:
        p=WORK/(opt.out+".json")
        if not p.exists():emit(p,result)
        need(read(p)==result,"output differs")
        print(sha(p))
    if not all(all(v[k] for k in ("process_ok","assertions_ok","observations_ok")) for v in result["trials"].values()):
        raise SystemExit(1)


if __name__=="__main__":
    main()
