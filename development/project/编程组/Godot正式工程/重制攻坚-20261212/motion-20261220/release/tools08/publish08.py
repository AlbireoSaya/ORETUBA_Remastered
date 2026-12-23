"""Run only the reviewed tools08 preflight/install under its scoped source ownership."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
TOOLS=HERE
ROOT=next(p for p in HERE.parents if (p/"Galgame.md").is_file())
PINS={"context08.py":"06d617536a2e29748c5f5570b40809ff3b3ba69fe8d3e0c2cb4bc2aa1662137f",
      "motion08.py":"22f3469694ba8e239e29dcab1c1b33ee0cf5194d8ce221f653670dfb2011d46c",
      "pair08.py":"ded328ff6f2a646ca3b2605e79362ea0c68b179eee10a125a2e3c8394b8932c1"}
PIN="6bd786274c6443c8a3ec0c419af16c015cdd101dd7efc8468d5337979d57d1d1"
PRIOR=ROOT/"临时/Wingless-FullMotion-20261219/formal/release/cutover07.zip"
if not __debug__ or ROOT.drive.upper()!="X:" or hashlib.sha256(PRIOR.read_bytes()).hexdigest()!=PIN:
    raise SystemExit("previous adapter or environment drift")
for key,expected in PINS.items():
    if hashlib.sha256((HERE/key).read_bytes()).hexdigest()!=expected:
        raise SystemExit("tools08 source drift: "+key)
sys.path.insert(0,str(TOOLS))
import motion08
from context08 import f,a,policy,require
from context07 import route04
import publication
require(Path(motion08.__file__).resolve().parent==TOOLS and
        Path(publication.__file__).resolve()==HERE.parent/"publication.py" and
        publication.audit is a.audit and a.verify is f.verify,"wrong frozen imports")


def execute(args):
    require(args.action in ("preflight","install"),"not a forward operation")
    label=f.version(args.label)
    for name in ("sha256","pck","plan_sha256"):
        require(re.fullmatch(r"[0-9a-f]{64}",getattr(args,name)) is not None,"bad pin "+name)
    if args.action=="install":
        require(args.confirm=="install-"+label,"explicit install confirmation required")
    publication.release_spec(label,args.sha256,args.pck)
    # Recompute all ten ordinary seals, their exact source bytes and the existing
    # candidate proof from the approved plan. No archived-only verification here.
    motion08.candidate(argparse.Namespace(action="check",label=label,plan_sha256=args.plan_sha256,
                                          sha256=args.sha256,archived=False))
    # The unmodified publisher audits the live sources again. Use the same
    # extension for that read as for tools08, including automatic scope cleanup.
    with route04.extension():
        publication.publish(args)


def main():
    cli=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    sub=cli.add_subparsers(dest="action",required=True)
    for action in ("preflight","install"):
        op=sub.add_parser(action,allow_abbrev=False)
        op.add_argument("label")
        for key in ("plan-sha256","sha256","pck"):
            op.add_argument("--"+key,required=True)
        if action=="install":
            op.add_argument("--confirm",required=True)
    execute(cli.parse_args())


if __name__=="__main__":
    main()
