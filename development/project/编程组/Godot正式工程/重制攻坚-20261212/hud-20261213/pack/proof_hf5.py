"""Rebuild the pinned preview, recover the minimal source tree and validate program inputs."""
from hf5 import *
from hf2 import pins, project_files, CONFIG, PERF, heavy, stream_copy, verify
from prepare_hf3 import DONOR, parent_plan
from pathlib import Path
import subprocess, sys, tempfile

DATA=DONOR/"formal_data"
def inventory():
    files=read(hf4.JOB/"install-plan.json")["sha256"]
    require(digest(hf4.JOB/"install-plan.json")==PLAN and
            files=={**parent_plan(),PCK:PIN,hf4.DOC:digest(hf4.HERE/hf4.DOC)},"HF4 sidecar drift")
    return files

def checked(job):
    base=parent()
    delta=scripts(job/"frozen")
    report=check(job,base,delta)
    require(report==read(job/"delta.json"),"Build receipt mismatch")
    sources=project_files({**base,**delta})
    expected={n:sha(b) for n,b in sources.items()}
    expected["project.godot"]=CONFIG
    return report,sources,expected

def rebuild(job):
    report,sources,expected=checked(job)
    data,seven=hf4.inputs()
    require({**data,NOTE:seven}==parent(),"HF4 delta mismatch")
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        trial=Path(folder)/PCK
        write_pack(hf4.BASE/PCK,{**data,NOTE:seven,**scripts(job/"frozen")},trial)
        require(digest(trial)==report["pck"],"Reconstruction drift")
    project=job/"project"
    write(project,sources)
    require(stream_copy(hf4.BASE/"project/project.godot",project/"project.godot")==CONFIG,"Project drift")
    verify(project,expected)
    proof=pins(project)
    require(proof==pins(hf4.BASE/"project") and all(p["actual"]==p["expected"] for p in proof.values()),
            "Validator change")
    save(job/"rebuild.json",{"pck":report["pck"],"bytes":(job/PCK).stat().st_size,"delta":digest(job/"delta.json")})
    print("Independent rebuild",report["pck"])

def qualify(job):
    report,_,expected=checked(job)
    project=job/"project"
    verify(project,expected)
    require(read(job/"rebuild.json")["pck"]==report["pck"] and not (job/"qualification").exists(),"Rebuild first")
    inventory()
    with heavy():
        subprocess.run([sys.executable,"-B","-X","utf8",str(PERF/"qualify.py"),"--project",str(project),
                        "--data",str(DATA),"--evidence",str(job/"qualification")],check=True,
                        creationflags=subprocess.CREATE_NO_WINDOW,timeout=330)
    verify(project,expected)
    proof,=(job/"qualification").glob("*/accepted.json")
    require(read(proof)["qualified"] and not read(proof)["overlays"],"Missing full proof")
    save(job/"qualified.json",{"proof":str(proof),"sha256":digest(proof),"delta":digest(job/"delta.json")})

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["rebuild","qualify"])
    parser.add_argument("revision")
    args=parser.parse_args()
    {"rebuild":rebuild,"qualify":qualify}[args.action](revision(args.revision))
