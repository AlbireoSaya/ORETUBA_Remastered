"""Run only the reviewed tools09 preflight/install under its scoped source ownership."""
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
PINS={
    "context09.py": "8ebc1c8ac89d25264a061ce94cc6324f00414bc607c9ba5a6a1721a22561cd18",
    "motion09.py": "4b6f8014f0fbc390c2237601ae6382ac380c0ec7a5c3668011c8b8bca825c48f",
    "pair09.py": "21fbc58d4ddae0897d928898ac4a2ea9e74b41c2ca0f74ee794272c59ecc0ef6",
    "domain09.py": "e47eb854eea7de0221bf2923082274cfe1848b04b9aa150eb0cfb54ebbf5f194",
    "bind09.py": "cc57dba66869d6308c6422ecbede568b3dd9d74b777a7b4d24c1b477eec37514",
    "lock09.py": "271121e6e3de560bf06e6514310df83d2eb0f046f0f7343bb5abe755bba898c7",
    "calibration09.json": "92d41e0e2727a0713551fd05d63e0c292d78cc7089b0d1e66cbc50d48474dd79"
}
PIN="947f99a8431d366033678eb7eea07ee48c68955c08683fce935530c832717629"
PRIOR=ROOT/"临时/Wingless-FullMotion-20261219/formal/release/cutover08.zip"
if not __debug__ or ROOT.drive.upper()!="X:" or hashlib.sha256(PRIOR.read_bytes()).hexdigest()!=PIN:
    raise SystemExit("previous adapter or environment drift")
for key,expected in PINS.items():
    if hashlib.sha256((HERE/key).read_bytes()).hexdigest()!=expected:
        raise SystemExit("tools09 source drift: "+key)
sys.path.insert(0,str(TOOLS))
import motion09
from context09 import f,a,policy,require
from context09 import route04
import publication
require(Path(motion09.__file__).resolve().parent==TOOLS and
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
    motion09.candidate(argparse.Namespace(action="check",label=label,plan_sha256=args.plan_sha256,
                                          sha256=args.sha256,archived=False))
    # The unmodified publisher audits the live sources again. Use the same
    # extension for that read as for tools09, including automatic scope cleanup.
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
