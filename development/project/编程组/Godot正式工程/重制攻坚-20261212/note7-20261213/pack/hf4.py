"""Prepare a one-byte GDScript update against the frozen HF3 PCK."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
E5 = HERE.parents[1]/"gallery-20261213/pack"
sys.path.insert(0,str(E5))
from prepare_hf3 import (T, DONOR, EXE, PCK, DOC, CMD, digest, read, require, save, pack,
                         verify, sha, plain, stream_copy, parent_plan as hf2_plan)
from pck import write_pack
from prepare import walk

BASE = T/"E5/pack/r08"
WORK = T/"F6/pack"
JOB = WORK/"r01"
PIN = "15f0680b551b0b491f15073ee27d95c77cb470bbdc53fd76ab63e50c9fa5a23d"
PLAN = "cd21f1ed22e13168db63bd2dba3f4d004945c44990a1a9a7f538d28d9438b266"
NOTE = "formal/ui/h12_reading_note.gd"
SOURCE = HERE.parent/"project"
OLD = b"const LIFETIME := 3000"
NEW = b"const LIFETIME := 7000"

def plan():
    require(digest(BASE/"install-plan.json")==PLAN,"Wrong HF3 plan")
    data=read(BASE/"install-plan.json")["sha256"]
    require(data[PCK]==PIN and data[DOC]==digest(E5/DOC),"Wrong HF3 payload")
    require(data=={**hf2_plan(),PCK:PIN,DOC:data[DOC]},"Changed HF3 sidecars")
    return data

def inputs():
    plan()
    data=pack.recipe()[4].bundle(BASE/PCK,PIN)
    raw=data[NOTE]
    require(len(data)==854 and raw==(BASE/"frozen"/NOTE).read_bytes() and raw.count(OLD)==1
            and b"const FADE_IN := 160" in raw and b"const FADE_OUT := 320" in raw,"Wrong HF3 note")
    delta=(SOURCE/NOTE).read_bytes()
    require([n for n,_ in walk(SOURCE)]==[NOTE] and delta==raw.replace(OLD,NEW),"Only lifetime may change")
    return data,delta

def check(file,data,delta):
    stamp=digest(file)
    result=pack.recipe()[4].bundle(file,stamp)
    require(result=={**data,NOTE:delta},"Unexpected resources changed")
    return {"base":PIN,"plan":PLAN,"pck":stamp,"items":len(data),"changed":[NOTE],
            "before":sha(data[NOTE]),"after":sha(delta),"script":digest(HERE/"hf4.py"),
            "config":sha(result["project.binary"]),"bytes":file.stat().st_size}

if __name__=="__main__":
    data,delta=inputs()
    JOB.mkdir(parents=True)
    write_pack(BASE/PCK,{**data,NOTE:delta},JOB/PCK)
    proof=check(JOB/PCK,data,delta)
    save(JOB/"delta.json",proof)
    print(proof)
