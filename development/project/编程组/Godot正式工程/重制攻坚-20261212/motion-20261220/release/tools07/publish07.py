"""Run only the reviewed tools07 preflight/install under its scoped source ownership."""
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
PINS={"context07.py":"d57a213524b0060325d53d0cfd076e6dcf08f9b30afdadf5f455bed2bb2a5463",
      "motion07.py":"caaec2419ffbda443547009fc164896b4352782c44f4c16d8a49a6b5a68c16b9",
      "pair07.py":"592705c9ae560843103b809b38ddaa48de7da4283409b20e1f03d5db1ed679b1"}
PIN="58d91dc6e72a58db4fca3185a95ea68b272e8ed13d66719130015ffba520613e"
PRIOR=ROOT/"临时/Wingless-FullMotion-20261219/formal/release/cutover06.zip"
if not __debug__ or ROOT.drive.upper()!="X:" or hashlib.sha256(PRIOR.read_bytes()).hexdigest()!=PIN:
    raise SystemExit("previous adapter or environment drift")
for key,expected in PINS.items():
    if hashlib.sha256((HERE/key).read_bytes()).hexdigest()!=expected:
        raise SystemExit("tools07 source drift: "+key)
sys.path.insert(0,str(TOOLS))
import motion07
from context07 import f,a,policy,route04,require
import publication
require(Path(motion07.__file__).resolve().parent==TOOLS and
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
    motion07.candidate(argparse.Namespace(action="check",label=label,plan_sha256=args.plan_sha256,
                                          sha256=args.sha256,archived=False))
    # The unmodified publisher audits the live sources again. Use the same
    # extension for that read as for tools07, including automatic scope cleanup.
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
