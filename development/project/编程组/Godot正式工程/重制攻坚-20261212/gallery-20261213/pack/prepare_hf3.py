"""Stage the physical HF3 sidecars from the pinned HF2 deployment, without launching it."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys, shutil

HERE = Path(__file__).resolve().parent
D4 = HERE.parents[1]/"feather-20261213/pack"
sys.path.insert(0,str(D4))
from prepare_hf2 import (BASE, T, HF1, PCK, EXE, CMD, DOC, RELEASE, FINAL as DONOR,
                         save, require, verify, plain, stream_copy, digest)
from hf2 import read, sha, CONFIG, pack
from prepare import walk

PARENT = T/"D4/pack/r05"
WORK = T/"E5/pack"
STAGE = Path("E:/Wingless-20261213-HF3-stage")
FINAL = Path("E:/Wingless-20261213-HF3")
PIN = "579822814241dbb279c0bbdf2e6f21e47c6a9d400c735dd6cd5c15cf9952f139"
PLAN = "b5b416b4f3152448bd7a5bbd703ce50bd9d0766bdbce5885792502c2456927ee"
DELTA = "ba8a2293926a49f50c0eb174804f3f2cb9dc172fad794b38b53a7908053947de"

def parent_plan():
    path = PARENT/"install-plan.json"
    require(digest(path)==PLAN, "HF2 installation plan drift")
    data=read(path)
    files=data["sha256"]
    require(len(files)==48348 and files[PCK]==PIN and data["target"]==str(DONOR),"Wrong HF2 plan")
    return files

def initial():
    return {n:h for n,h in parent_plan().items() if n not in (PCK,EXE,DOC,CMD)}

def baseline():
    require(digest(PARENT/"delta.json")==DELTA,"Wrong r05 delta")
    data=pack.recipe()[4].bundle(PARENT/PCK,PIN)
    require(len(data)==852 and b"Wingless/Candidate-20261212-RC02" in data["project.binary"],"Wrong profile")
    require(digest(BASE/"project/project.godot")==CONFIG,"Wrong source project")
    originals={n:b for n,b in data.items() if n.endswith(".gd")}
    keys={n for n,_ in walk(PARENT/"project") if n.endswith(".gd")}
    require(len(originals)==485 and keys==originals.keys(),"HF2 script inventory drift")
    for n,b in originals.items():
        require((PARENT/"project"/n).read_bytes()==b,"Assembled script mismatch "+n)
    delta=read(PARENT/"delta.json")["after"]
    require({k for k,_ in walk(PARENT/"frozen")}==delta.keys(),"HF2 frozen inventory drift")
    require(all((PARENT/"frozen"/n).read_bytes()==data[n] and sha(data[n])==h for n,h in delta.items()),
            "HF2 frozen script mismatch")
    return data

def stage():
    require(not FINAL.exists() and not STAGE.exists() and not (WORK/"staged.json").exists(),"Fresh stage required")
    require(shutil.disk_usage(STAGE.parent).free > 14_000_000_000, "Need 14 GB")
    plan=parent_plan()
    for n in (PCK,EXE,CMD,DOC):
        plain(DONOR/n)
        require((DONOR/n).resolve()==DONOR/n and digest(DONOR/n)==plan[n],"HF2 item changed: "+n)
    baseline()
    files=initial()
    STAGE.mkdir()
    plain(STAGE,True)
    def copy_one(n):
        src=DONOR/n
        plain(src)
        require(src.resolve()==src and stream_copy(src,STAGE/n)==files[n],"HF2 source drift "+n)
        plain(STAGE/n,unique=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for _ in pool.map(copy_one,files,buffersize=20):
            pass
    inventory=verify(STAGE,files)
    save(WORK/"staged.json",{"source":PLAN,"inventory":inventory,"script":digest(HERE/"prepare_hf3.py")})
    print(inventory)

if __name__=="__main__":
    stage()
