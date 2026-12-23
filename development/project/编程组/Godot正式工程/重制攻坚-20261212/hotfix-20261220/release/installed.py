"""Installed-only hotfix smoke. Default is a read-only inspection. Only the scheduled operator may use --seat."""
import argparse
from pathlib import Path
from hashlib import sha256
import json,os,re,sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
OLD=HERE.parents[1]/"motion-20261220/release"
if not __debug__ or not sys.flags.isolated or HERE.drive.upper()!="X:":
    raise SystemExit("Use python -B -I -X utf8 in the X workspace")
CODE={
    HERE/"hotfix.py":"85053d46823b0ba3bbd91f3e3d89d74fd4ee8a143acecdbad3ea86d22bd75105",
    OLD/"installed09.py":"8e50b1bdde8b99656d2cb1259af0819f180bce1cb089a70dfc129567f11634ca",
}
for path,pin in CODE.items():
    if path.resolve(strict=True)!=path or sha256(path.read_bytes()).hexdigest()!=pin:
        raise SystemExit("changed verifier "+path.name)
sys.path.insert(0,str(HERE))
import hotfix as h
import installed09 as old
from hotfix import ROOT,OUT,GAME,PACK,BASELINE,require,digest,plain,pinned,canonical,sha
require(h.R==OLD and Path(old.__file__)==OLD/"installed09.py" and h.f is old.f
        and h.GAME==old.GAME and h.PIN==old.PCK,"unexpected base runner")
PINNED=old.PINS|CODE|{
    HERE/"base.json":h.BASE,
    HERE/"fast.json":"97849429773ea6892199b0aeddedae285ec1cc2b42886c09312bd4e09115fc1d",
    HERE/"installed.py":digest(HERE/"installed.py"),
    h.U/"pck40.py":"398bdb9f9579b18543d70cc0665560bf6f5d0fd3fbc840b9bbc58c3bb5ac74b7",
}


def bind(args):
    label=args.label
    require(re.fullmatch(r"hotfix[0-9]{2}",label) and all(
        re.fullmatch(r"[a-f0-9]{64}",s) for s in (args.plan,args.delta,args.pck))
        and args.pck!=h.PIN,"invalid hotfix label or digest")
    case=args.case or "installed-"+label
    def case_dir(name):
        require(re.fullmatch("installed-"+label+r"(?:-[0-9]{2})?",name),"invalid case")
        return plain(OUT,directory=True)/name

    def inspect(name,*,require_live=True):
        case_dir(name)
        require(not (ROOT/".codex/agents/run-editor-easy.py").exists(),"runner bridge changed")
        for path,pin in PINNED.items():
            require(digest(path)==pin,"runner dependency drift: "+path.name)
        # Reuse the generic reader with the archived plan and installed PCK fixed by the same three digests.
        folder=OUT/label
        delta=pinned(folder/"delta.json",args.delta)
        meta=json.loads(delta)
        require(meta["label"]==label and meta["pck"]==args.pck and meta["plan_sha256"]==args.plan
                and meta["base"]==h.PIN and meta["builder"]==h.BUILDER and meta["root"]==h.BASE
                and meta["format"]=="wingless-hotfix-candidate/1","mismatched candidate")
        require(digest(folder/PACK)==args.pck,"candidate PCK drift")
        require(h.f.DATA==digest(h.f.BASE/"data.json") and old.baseline.original()["override.cfg"]==BASELINE["override.cfg"],
                "registered data or override changed")
        target=BASELINE|{PACK:{"sha256":args.pck,"bytes":meta["bytes"]}}
        require(len(target)==15 and set(BASELINE)==set(target),"unexpected root layout")
        if digest(GAME/PACK)==h.PIN and not require_live:
            h.inventory(BASELINE)
            return None,"baseline-only"
        h.inventory(target)
        for item in (PACK,h.EXE,old.DOC,old.ASSET):
            plain(GAME/item,single=True)
        require(h.archived(args)==meta and pinned(h.PRE/label/"delta.json",args.delta)==delta,
                "archive or installed data mismatch")
        return {"format":"wingless-hotfix-live-smoke/1","label":label,"case":name,
            "delta":args.delta,"plan":args.plan,"pck":args.pck,"base":h.PIN,"root":h.BASE,
            "target":target,"data":h.f.DATA,"runner":PINNED[HERE/"installed.py"],
            "dependencies":{p.relative_to(ROOT).as_posix():v for p,v in PINNED.items()},
            "actions":old.ACTIONS,"profile":old.PROFILE.as_posix(),"args":[str(GAME/h.EXE)],"probe":None},"installed"

    # Bind only this process. Reuse the unmodified seat, desktop, mute, input and receipt functions.
    old.LABEL,old.PCK,old.DELTA,old.PLAN=label,args.pck,args.delta,args.plan
    old.RUNS,old.CANDIDATE=OUT,OUT/label
    old.case_dir,old.inspect=case_dir,inspect
    return case


def main():
    cli=argparse.ArgumentParser(allow_abbrev=False,description=__doc__)
    cli.add_argument("label")
    for arg in ("plan","delta","pck"):
        cli.add_argument("--"+arg,required=True)
    cli.add_argument("--case")
    mode=cli.add_mutually_exclusive_group()
    mode.add_argument("--seat")
    mode.add_argument("--replay")
    mode.add_argument("--require-installed",action="store_true")
    a=cli.parse_args()
    case=bind(a)
    proof,view=old.inspect(case,require_live=a.require_installed or a.seat is not None or a.replay is not None)
    if view!="installed":
        print("baseline-only. NOT RUN. No ticket until installed.")
        return
    out=old.case_dir(case)
    if a.replay is not None:
        require(pinned(out/"verdict.json",a.replay)==old.receipt(out,proof),"verdict mismatch")
        print("verified replay",a.replay)
    elif a.seat is not None:
        old.execute(proof,a.seat)
    else:
        pin=sha(canonical(proof))
        old.approved(proof,pin)
        print("installed",case,"seat-ticket",pin)


if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError) as e:
        raise SystemExit(str(e)) from e
