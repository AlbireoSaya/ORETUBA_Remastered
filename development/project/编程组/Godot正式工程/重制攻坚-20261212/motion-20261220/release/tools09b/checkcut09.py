"""In-memory publication dispatch checks. No executable, source pack, game root or transfer."""
import argparse
from contextlib import nullcontext
from pathlib import Path
import json,sys
from unittest.mock import patch,MagicMock
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import publish09 as runner
from context06 import f,a,require,route04,policy,RULE
import publication as p

LABEL="tools03-motion09"
PLAN="1"*64
PK="2"*64
BAD="b"*64
SIDE="WinglessMotion.assets"
ORIGINAL={p.EXE:{"bytes":3,"sha256":"4"*64},p.PACK:{"bytes":1,"sha256":f.PIN},p.DOC:{"bytes":1,"sha256":"5"*64}}
# Synthetic values are used only for the native publisher's dispatch. No seal,
# signed plan, production delta or package is generated or written.
FIELDS={"base":f.PIN,"index":f.INDEX,"label":LABEL,"format":a.FORMAT,"checkpoint":a.CHECKSUM,
        "modules":sorted([v for k,v in RULE["modules"].items() if k!="bridge"]+[runner.motion09.pair09.approved()["actors"],runner.motion09.pair09.BR13]),
        "guide":RULE["guide"],"pck":PK,"bytes":2,"sidecars":RULE["sidecars"],
        "controls":{p.PACK:{"bytes":2,"sha256":PK},p.DOC:{"bytes":2,"sha256":"6"*64}}}


def run():
    runner.motion09.modules(FIELDS["modules"])
    old=f.index()
    affected=sorted(k for k,v in RULE["owners"].items() if k in old and k not in f.OWNERS.get(v,[]))
    require(set(affected)==set(policy.CANDIDATES)|{"formal/chapter01_visual.gd",
            "formal/ot_approx_transition_adapter.gd","formal/otr_visual_live_presentation.gd"},"scope changed")
    denied={}
    passed={}
    def reject(key,call,expected):
        try:
            call()
        except ValueError as error:
            require(key not in denied and expected in str(error),"unexpected error "+str(error))
            denied[key]=str(error)
            require(f.OWNERS==policy.ORIGINAL,"leaked authority")
            return
        raise ValueError("unexpected acceptance "+key)
    # Exercise the actual member permission check with no live file read.
    def source_check(k):
        with patch.object(f,"plain") as path:
            path.return_value.read_bytes.return_value=b"extends RefCounted\n"
            require(f.member(RULE["owners"][k],k,old)==b"extends RefCounted\n","unread member")
    for key in affected:
        reject("old/"+key,lambda:source_check(key),"cannot replace")
    with route04.extension():
        for k in affected:
            source_check(k)
        require(not any(k in f.OWNERS["actors"] for k in policy.CANDIDATES.values()),"old parents exposed")
    passed["additional_owner_paths"]=len(affected)
    def invoke(operation,*,fields=FIELDS,raw_pin=None,pck=PK,plan=PLAN,confirm=None,plain_old=False,
               drift=False,interrupt=False,failed_audit=False):
        raw=f.canonical(fields)
        delta=f.sha(raw)
        args=argparse.Namespace(action=operation,label=LABEL,sha256=raw_pin or delta,pck=pck,
             plan_sha256=plan,confirm=operation+"-"+LABEL if confirm is None else confirm)
        observed=[]
        target=p.desired(FIELDS,ORIGINAL)
        recovery=operation in ("rollback","recover")
        current=(target if operation=="rollback" else (ORIGINAL|{SIDE:target[SIDE]}) if operation=="recover" else ORIGINAL)
        if drift:
            current=current|{p.PACK:{"bytes":4,"sha256":BAD}}
        def read(path,expected):
            require(expected==delta,"pin mismatch")
            return raw
        def verify(args):
            require(args.action=="check" and args.archived is False and args.label==LABEL and
                    args.sha256==delta and args.plan_sha256==PLAN,"wrong plan or source mode")
            observed.append("tools09")
        def source_audit(label,pin,*,sources):
            require(sources is True and label==LABEL and pin==delta,"invalid second audit")
            for key in affected:
                source_check(key)
            require(not failed_audit,"changed working source")
            observed.append("source")
        def backups(*,reserve_only):
            require(reserve_only==recovery,"backup dependency")
            return ORIGINAL
        def transfer(game,actual,want,sources,order,tx,exe):
            require(not interrupt,"controlled interruption")
            if recovery:
                require(want==ORIGINAL and order==[p.PACK,p.DOC,SIDE] and
                        sources=={k:p.BASE/"reserve"/k for k in (p.PACK,p.DOC)},"restore source changed")
                observed.append("reserve")
            else:
                require(operation=="install" and want==target and order==[SIDE,p.DOC,p.PACK] and
                        sources[SIDE]==f.I/"resources/r02"/SIDE,"unexpected install order")
                observed.append("forward")
        ghost=f.RUNS/"cutover09"/"not-a-real-tree"
        require(not ghost.exists(),"fixture path unexpectedly occupied")
        # Transfers, locks, processes, app files and signature reads are intercepted. Only the real staging volume is queried.
        # Real release_spec, publish, assert_state and owner routing remain under test.
        with patch.multiple(p,GAME=f.RUNS,BASE=ghost/"backup",pinned=read,backups=backups,
             audit=source_audit,inventory=lambda game,exe:current,locked=lambda *a,**k:nullcontext(ORIGINAL[p.EXE]),
             stopped=MagicMock(),exclusive_or_absent=MagicMock(),capacity=MagicMock(),
             subdirectory=MagicMock(),transition=transfer,plain=MagicMock(side_effect=lambda *a,**k:f.RUNS)),\
             patch.object(runner.motion09,"candidate",side_effect=verify),patch("builtins.print"):
            if plain_old:
                p.publish(args)
            else:
                runner.execute(args)
        require(f.OWNERS==policy.ORIGINAL,"leaked authority")
        return observed
    for action in ("preflight","install"):
        reject(action+"/old",lambda:invoke(action,plain_old=True),"cannot replace")
        for key,opts,message in [
            ("wrong descriptor",{"raw_pin":BAD},"pin mismatch"),
            ("wrong PCK",{"pck":BAD},"release identity"),
            ("stale base",{"fields":FIELDS|{"base":BAD}},"release identity"),
            ("wrong index",{"fields":FIELDS|{"index":BAD}},"release identity"),
            ("wrong checkpoint",{"fields":FIELDS|{"checkpoint":BAD}},"release identity"),
            ("QA format",{"fields":FIELDS|{"format":"wingless-motion-combined-diagnostic/1"}},"release identity"),
            ("wrong plan",{"plan":BAD},"wrong plan"),
            ("source changed",{"failed_audit":True},"changed working source"),
            ("baseline changed",{"drift":True},"root file drift")]:
            reject(action+"/"+key,lambda:invoke(action,**opts),message)
        sequence=invoke(action)
        require(sequence==["tools09","source"]+(["forward"] if action=="install" else []),"incorrect operation sequence")
        passed[action]=sequence
    reject("install/no confirmation",lambda:invoke("install",confirm=""),"explicit install confirmation")
    reject("install/exception",lambda:invoke("install",interrupt=True),"controlled interruption")
    for action in ("rollback","recover"):
        reject(action+"/adapter",lambda:invoke(action),"not a forward operation")
        reject(action+"/wrong PCK",lambda:invoke(action,plain_old=True,pck=BAD),"release identity")
        reject(action+"/foreign",lambda:invoke(action,plain_old=True,drift=True),"drift")
        observed=invoke(action,plain_old=True)
        require(observed==["reserve"],"restore must not require source audit or sidecar donor")
        passed[action]=observed
    return {"adapter09":runner.PIN,"tools09b":runner.PINS,"passed":passed,"rejected":denied,
            "scope":"In-memory dispatch and negative cases only. Physical operations and candidate inputs simulated."}


if __name__=="__main__":
    print(f.canonical(run()).decode("utf-8"),end="")
