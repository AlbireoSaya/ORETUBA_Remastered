"""Offline identity check by default. Only the appointed private-seat operator may pass --seat."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"tools04"))
from context04 import f,m,policy,require
SEAT=f.F/"metrics/seat.py"
SEAT_SHA="38af6836a85d95f4fe63be8756d1265444a0aed0d1c646bbce2a08360a2829ae"
BIN=f.ROOT/"临时/Wingless-Settings-20261220/qa/host"
PRE="res://"
SCENE=b'[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://check_load.gd" id="1"]\n[node name="LoadOnly" type="Node"]\nscript = ExtResource("1")\n'
CFG=b'[application]\nrun/main_scene="res://check_load.tscn"\n'
PROBE='''extends Node

func _ready() -> void:
	call_deferred("_load_all")

func _load_all() -> void:
	var scripts: Array = __MEMBERS__
	var results: Array = []
	var failed := false
	for name: String in scripts:
		var path := "res://" + name
		var value := ResourceLoader.load(path, "GDScript", ResourceLoader.CACHE_MODE_IGNORE)
		var script := value as GDScript
		var valid := script != null and script.can_instantiate()
		var parent := ""
		if valid and script.get_base_script() != null:
			parent = script.get_base_script().resource_path
		var digest := FileAccess.get_sha256(path)
		results.append([name, digest, valid, parent])
		if not valid:
			failed = true
	var output := FileAccess.open(OS.get_environment("QA_OUT") + "/loads.json",FileAccess.WRITE)
	if output == null:
		get_tree().quit(2)
		return
	output.store_string(JSON.stringify({"pid":OS.get_process_id(),"results":results,"engine":Engine.get_version_info()}))
	output.close()
	get_tree().quit(1 if failed else 0)
'''


def identity(label,pin,pck):
    require(f.digest(SEAT)==SEAT_SHA,"seat drift")
    where=f.RUNS/f.version(label)
    meta=json.loads(f.pinned(where/"delta.json",pin))
    require(meta["base"]==f.PIN and meta["label"]==label and meta["pck"]==pck,"unexpected candidate")
    pack=m.pk.parse(f.pinned(where/f.PACK,pck,shared=True))
    _,base=m.snapshot()
    keys={k for k,b in pack.items() if base.get(k)!=b}
    require(base.keys()<=pack.keys() and keys-{m.MARKER}==meta["overlay"].keys(),"incomplete overlay")
    if m.MARKER in keys:
        require(meta["diagnostic"] is True and meta["publishable"] is False and
                meta["qa_marker_sha256"]==f.sha(pack[m.MARKER]),"unmarked QA")
    for k,r in meta["overlay"].items():
        require(f.sha(pack[k])==r["sha256"] and len(pack[k])==r["bytes"],k)
    scripts={k:f.sha(pack[k]) for k in sorted(keys) if k.endswith(".gd")}
    prelude=policy.CANDIDATES
    require(prelude.keys()<=scripts.keys(),"require ten concrete Prelude adapters")
    ordered=sorted(prelude)+sorted(scripts.keys()-prelude.keys())
    generated=PROBE.replace("__MEMBERS__",json.dumps(ordered,ensure_ascii=False,separators=(",",":"))).encode("utf8")
    extra={"check_load.gd":generated,"check_load.tscn":SCENE,"override.cfg":CFG}
    require(not set(extra)&pack.keys(),"probe would shadow a member")
    index=json.loads(f.pinned(f.BASE/"root.json",f.ORIGINAL))
    bins={k:r["sha256"] for k,r in index.items() if k.endswith((".dll",".exe"))}
    require("Wingless.exe" in bins and all(f.digest(BIN/k)==h for k,h in bins.items()),"native template drift")
    host=bins|{f.PACK:pck}|{k:f.sha(b) for k,b in extra.items()}
    proof={"label":label,"delta":pin,"pck":pck,"inputs":host,"runner":f.digest(Path(__file__)),
           "seat":SEAT_SHA,"scripts":scripts,"order":ordered,"parents":prelude,"markers":m.MARKER in keys}
    return proof,extra,bins,where


def audit(path,proof):
    require(f.plain(path/"expected.json").read_bytes()==f.canonical(proof),"input record")
    host=path/"host"
    require({p.name:f.digest(p) for p in host.iterdir()}==proof["inputs"],"host drift")
    state=json.loads(f.plain(path/"seat.json").read_bytes())
    term=state["terminal"]
    report=json.loads(f.plain(path/"loads.json").read_bytes())
    require(term["returncode"]==0 and term["pid"]==report["pid"] and term["cleanup_ok"] and
            term["desktop_mode"]=="private" and not state["faults"] and not term["observer_errors"] and
            all(term[k] for k in ("desktop_owned","desktop_closed","desktop_handle_closed"))
            and not term["timed_out"] and not term["launch_error"] and state["samples"],"template seat failure")
    log=f.plain(path/"game.log").read_bytes()
    require(log and b"ERROR" not in log and b"Failed to load" not in log,"inspect game.log")
    require([x[0] for x in report["results"]]==proof["order"],"incomplete or reordered script evidence")
    for name,h,ok,parent in report["results"]:
        require(h==proof["scripts"][name] and ok is True,"cannot instantiate "+name)
        if name in proof["parents"]:
            require(parent==PRE+proof["parents"][name],"unexpected Prelude parent "+name)
    return {"ok":True,"scripts":len(proof["scripts"]),"prelude":len(proof["parents"]),"label":proof["label"],
            "pck":proof["pck"],"delta":proof["delta"],"engine":report["engine"], "pid":term["pid"],
            "bindings":{k:f.digest(path/k) for k in ("seat.json","loads.json","game.log","expected.json")}}


def main():
    p=argparse.ArgumentParser()
    for key in ("label","delta","pck","case"):
        p.add_argument(key)
    action=p.add_mutually_exclusive_group()
    action.add_argument("--seat",metavar="EXPECTED_SHA256")
    action.add_argument("--replay",metavar="VERDICT_SHA256")
    args=p.parse_args()
    require(args.case.startswith("load-"),"isolated case required")
    out=f.RUNS/f.version(args.case)
    proof,extra,bins,source=identity(args.label,args.delta,args.pck)
    body=f.canonical(proof)
    print("plan",f.sha(body),"runner",proof["runner"],"probe",proof["inputs"]["check_load.gd"],len(proof["scripts"]))
    if args.replay:
        checked=f.canonical(audit(out,proof))
        require(f.pinned(out/"verdict.json",args.replay)==checked,"verdict drift")
        print("replay",f.sha(checked))
        return
    require(not out.exists(),"fresh QA case required")
    if not args.seat:
        return
    require(args.seat==f.sha(body),"preflight changed")
    sys.path.insert(0,str(SEAT.parent))
    import seat
    require(Path(seat.__file__).resolve()==SEAT and f.digest(SEAT)==SEAT_SHA,"seat import")
    out.mkdir()
    seat.confined(out,f.RUNS)
    host=f.subdirectory(out,"host")
    env={"QA_OUT":str(out)}
    for key,leaf in {"APPDATA":"roaming","LOCALAPPDATA":"local","TEMP":"temp","TMP":"temp",
                     "TMPDIR":"temp","USERPROFILE":"home"}.items():
        env[key]=str(f.subdirectory(out,leaf))
    for k in bins:
        os.link(BIN/k,host/k)
    os.link(source/f.PACK,host/f.PACK)
    for k,b in extra.items():
        f.emit(host/k,b)
    require({p.name:f.digest(p) for p in host.iterdir()}==proof["inputs"],"host drift")
    f.emit(out/"expected.json",body)
    seat.run([str(host/"Wingless.exe"),"--audio-driver","Dummy","--log-file",str(out/"game.log")],host,env,out,60)
    verdict=f.canonical(audit(out,proof))
    f.emit(out/"verdict.json",verdict)
    print("passed",len(proof["scripts"]),f.sha(verdict))


if __name__=="__main__":
    main()
