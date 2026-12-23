"""Verify each sampled process against the exact PCK and independently observed client area."""
from pathlib import Path
from common import STAGE,HERE,PROFILE,digest,save,require
import sys,json,struct
def record(job,case):
    run=STAGE/case
    receipt=json.loads((run/"receipt.json").read_bytes())
    outcome=json.loads((run/"result.json").read_bytes())
    stats=json.loads((STAGE/job/"verified.json").read_bytes())
    require(receipt["pck"]==stats["sha256"] and receipt["profile"]==PROFILE and receipt["ok"],f"Wrong package or run failure {case}")
    require(receipt["cleanup_ok"] and receipt["desktop_mode"]=="private" and receipt["desktop_closed"],f"Desktop cleanup {case}")
    require(all(v is True for v in outcome["checks"].values()) and outcome==receipt["report"],f"Assertion failure {case}")
    width,height=map(int,run.name.split("-")[-1].split("x"))
    require(outcome["size"]==[width,height],f"Size drift {case}")
    actual=receipt["window_events"][-1][1][0]
    require(actual["client"]==[width,height] and "来自个人汉化者AlbireoSaya 模型&工具:Deepseek v4.1 flash+ZCode" in actual["title"],f"Wrong OS client or credit {case}")
    require((run/"roaming"/PROFILE).is_dir(),"Test profile missing")
    exports={}
    frames={}
    for path in run.glob("*.png"):
        with path.open("rb") as f:
            header=f.read(24)
        require(header.startswith(b"\x89PNG"),f"Bad PNG {path.name}")
        dims=struct.unpack_from(">II",header,16)
        if path.name.startswith("我们没有翅膀-") and receipt["probe"]=="system":
            require(outcome["checks"].get("actual_png") or outcome["checks"].get("png"),"Unverified styled picture")
            exports[path.name]={"sha256":digest(path),"size":dims}
            continue
        require(dims==(width,height),f"Unexpected capture size {path.name} {dims}")
        frames[path.name]=digest(path)
    logs=(run/"game.log").read_text("utf-8",errors="replace")
    issues=[line for line in logs.splitlines() if "ERROR:" in line or "WARNING:" in line]
    require(not issues, f"Engine messages {case} {issues[:4]}")
    data={name:digest(run/name) for name in ("receipt.json","result.json","game.log")}
    if (run/"executed.gd").exists():
        data["executed.gd"]=digest(run/"executed.gd")
        require(data["executed.gd"]==receipt["temporary_files"]["a1_probe.gd"],"Probe drift")
    return {"job":job,"package":stats["sha256"],"probe":receipt["temporary_files"]["a1_probe.gd"],
            "size":[width,height],"checks":len(outcome["checks"]),"files":data,"frames":frames,"styled_exports":exports,
            "memory_peak":max(s[1] for s in receipt["observations"]),"available_min":min(s[3] for s in receipt["observations"])}
if __name__=="__main__":
    cases={}
    for arg in sys.argv[2:]:
        job,case=arg.split(":",1)
        cases[case]=record(job,case)
    save(STAGE/sys.argv[1],cases)
    print(len(cases),digest(STAGE/sys.argv[1]))
