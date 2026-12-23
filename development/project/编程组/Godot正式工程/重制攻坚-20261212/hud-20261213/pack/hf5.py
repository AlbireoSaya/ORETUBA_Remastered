"""Build a G7 script-only HUD preview against the frozen HF4 PCK."""
from check_ui import HERE, WORK, OVERLAY, PIN, PCK, NOTE, revision, require, digest, read, walk, hf4
from hf4 import pack, write_pack, save, sha
from hf2 import write, ENTRIES
import argparse

PLAN="7cc1fb770ec574f7eaad30554f183911b3cc4e82a6cc2b5c2e1bff1f35a94113"
PATHS={"dialogue/dialogue_controls.gd","flowchart/flow_ui.gd","flowchart/flow_screen.gd",
       "system/system_ui.gd","formal/ui/ending/paper.gd"}
def parent():
    require(digest(hf4.JOB/"install-plan.json")==PLAN,"HF4 plan changed")
    data=pack.recipe()[4].bundle(hf4.JOB/PCK,PIN)
    require(len(data)==854 and data[NOTE]==(hf4.SOURCE/NOTE).read_bytes()
            and sha(data[NOTE])=="384b5522d756c981ec477cacbb1610da87c3b4ca371ef185b370c956b2c8431d"
            and b"Wingless/Candidate-20261212-RC02" in data["project.binary"],"Wrong HF4 package")
    return data

def scripts(root):
    delta={n:(root/n).read_bytes() for n,_ in walk(root)}
    require(delta.keys()==PATHS,"Unexpected G7 source inventory "+str(delta.keys()^PATHS))
    for n,b in delta.items():
        require(b and b"\0" not in b,"Invalid source "+n)
        b.decode("utf-8")
    return delta

def check(job,base,delta):
    stamp=digest(job/PCK)
    data=pack.recipe()[4].bundle(job/PCK,stamp)
    require(data=={**base,**delta} and data.keys()==base.keys(),"Unexpected resource changes")
    changed=sorted(n for n in data if base[n]!=data[n])
    require(set(changed)==PATHS,"Incomplete G7 update "+str(PATHS-set(changed)))
    return {"pck":stamp,"base":PIN,"plan":PLAN,"items":len(data),"changed":changed,
            "before":{n:sha(base[n]) for n in changed},"after":{n:sha(data[n]) for n in changed},
            "entries":{n:sha(data[n]) for n in [*ENTRIES,NOTE]},
            "tools":{p.name:digest(p) for p in [HERE/"hf5.py",HERE/"check_ui.py"]}}

def build(job):
    base=parent()
    delta=scripts(OVERLAY)
    require(all(base[n]!=b for n,b in delta.items()),"Unchanged working files")
    job.mkdir(parents=True)
    write(job/"frozen",delta)
    write_pack(hf4.JOB/PCK,{**base,**delta},job/PCK)
    report=check(job,base,delta)
    require(scripts(job/"frozen")==delta==scripts(OVERLAY),"Sources moved")
    save(job/"delta.json",report)
    print(job,report["pck"],report["after"])

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    build(revision(parser.parse_args().revision))
