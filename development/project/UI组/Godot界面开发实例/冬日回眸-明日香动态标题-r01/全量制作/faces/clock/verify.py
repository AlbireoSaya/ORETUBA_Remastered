"""Read the six real recordings/probes, check the old UI dependencies, then replay both clocks.
Only reads project and proof files. No Godot executable, audio device, or external data is required.
"""
from pathlib import Path
import json
import subprocess
import sys
from replay import F, NEW, NEW_HASH, OLD, OLD_HASH, P, R, S, read, sha

if not __debug__:
    raise RuntimeError("Run without -O.")
base=F/"faces-r1k.sha256"
bindings=read(OLD.with_name("bindings.json"))
assert sha(base)==bindings["manifest"]=="0c87ca3d1486e66dafe3fd36dc0a2851f7d9db05b46beaabba0e838ee55966bf"
assert sha(NEW)==NEW_HASH and sha(OLD)==OLD_HASH==bindings["voice"]
changes=[]
rows=base.read_text("utf-8-sig").splitlines()
for line in rows:
    digest,relative=line.split("  ",1)
    active=P/relative
    historical=OLD if active==NEW else active
    assert sha(historical)==digest,relative
    if sha(active)!=digest: changes.append(relative)
assert changes==["project/motion/faces/voice.gd"] and len(rows)==17
audit=read(F/"faces-r1k-audit.json")
assert audit["source"]["voice.gd"]==OLD_HASH
audit["source"]["voice.gd"]=NEW_HASH
current=json.loads(subprocess.check_output([sys.executable,"-B","-X","utf8",str(F/"check_faces.py"),"--require-all"]))
assert current==audit
for label,wanted in bindings["gateway"].items():
    spec=P/"gateway"/label
    assert sha(spec)==wanted and OLD_HASH in spec.read_text("utf-8-sig")
for label,batch in bindings["frozen_proof"].items():
    root=R/label
    assert sha(root/"launch.json")==batch["launch"] and sha(root/"probe.json")==batch["probe"]
    before=read(root/"launch.json")["before"]
    assert before["motion/faces/voice.gd"]==OLD_HASH and before["motion/gateway/gallery.gd"]==batch["gallery"]

def run(name):
    script=Path(__file__).with_name(name+".py")
    data=subprocess.check_output([sys.executable,"-B","-X","utf8",str(script)])
    return json.loads(data)
report=run("replay")
controls=run("controls")
inputs={}
receipts={}
for label in ("daily04","daily05","daily06","mix01","clock01","clock02"):
    root=R/label
    actual=read(root/"actual.json")
    result=read(root/"result.json")
    assert "Dummy" in actual["cmd"] and not result["errors"]
    assert result["source_unchanged"] and not result["terminal"]["timed_out"] and result["terminal"]["returncode"]==0
    inputs[label]=read(root/"combined.json")["inputs"]
    assert inputs[label]["actor/voice_playback.gd"]==sha(S/"project/actor/voice_playback.gd")
    receipts[label]=dict(inputs=len(inputs[label]),driver="Dummy",launch=sha(root/"launch.json"),result=sha(root/"result.json"))
def differences(a,b):
    old,new=inputs[a],inputs[b]
    return sorted(k for k in old.keys() | new.keys() if old.get(k)!=new.get(k))
deltas={a+"_to_"+b:differences(a,b) for a,b in [("daily04","daily05"),("daily05","daily06"),("daily05","mix01"),("mix01","clock01"),("clock01","clock02")]}
assert deltas["daily05_to_daily06"]==deltas["clock01_to_clock02"]==[]
assert deltas["mix01_to_clock01"]==["motion/faces/voice.gd"]
assert deltas["daily05_to_mix01"]==["motion/catalog/index.json"]
policy=report.pop("policy")
simulation={}
for label,case in policy.items():
    after=[v for v in case["new"] if v["live"]]
    before=[v for v in case["old"] if v["live"]]
    assert len(after)==len(before)
    assert all(not row["seeks"] and row["play_calls"]==[0.] and row["monotone"] for row in after)
    example=next(row for row in before if row["latency_ms"]==20 and row["age"] in ("recorded","midpoint"))
    simulation[label]=dict(live_cases=len(after),
        live_latencies_ms=sorted({x["latency_ms"] for x in after}),mix_age_assumptions=sorted({x["age"] for x in after}),
        max_abs_error_dummy_mouth=max(case[k][0]["max_expected_mouth_error"] for k in ["old","new"]),
        old_seek_range=[min(v["seeks"] for v in before),max(v["seeks"] for v in before)],
        old_example=example,
        new_seeks=sum(v["seeks"] for v in after),new_starts=max(len(v["play_calls"]) for v in after),
        new_max_abs_error_mouth=max(v["max_expected_mouth_error"] for v in after))
assert sum(x["live_cases"] for x in simulation.values())==55
assert all(simulation[x]["old_example"]["source_sections_above_minus40dBFS"]>0 for x in ("daily05","mix01-plain","mix01-capture"))
v=read(P/"project/motion/voices/index.json")
assert len(v)==34
assert sha(P/"project/motion/voices/index.json")==read(F/"faces-r1k-audit.json")["voice_sha256"]
report.update(single_runtime_change=changes,old_manifest_items=len(rows),old_test_count=len(bindings["frozen_proof"]),
              old_ui=list(bindings["gateway"]),receipts=receipts,input_differences=deltas,simulation=simulation,
              clock02=controls,unchanged_classroom=sha(S/"project/actor/voice_playback.gd"))
print(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))

