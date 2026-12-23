"""Run only the reviewed tools06 preflight/install under its scoped source ownership."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
TOOLS=HERE.parent/"tools06"
ROOT=next(p for p in HERE.parents if (p/"Galgame.md").is_file())
ARCHIVE=ROOT/"临时/Wingless-FullMotion-20261219/formal/release/tools06.zip"
PIN="83ea10341f887e97015466798683ff67d54c2e67d49cf97a2523efa9af1bbf94"
if not __debug__ or ROOT.drive.upper()!="X:" or hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()!=PIN:
    raise SystemExit("tools06 archive or environment changed")
with zipfile.ZipFile(ARCHIVE) as archive:
    for key,expected in json.loads(archive.read("manifest.json"))["files"].items():
        if "/" not in key and hashlib.sha256((TOOLS/key).read_bytes()).hexdigest()!=expected:
            raise SystemExit("tools06 input drift: "+key)
sys.path.insert(0,str(TOOLS))
import motion06
from context06 import f,a,policy,route04,require
import publication
require(Path(motion06.__file__).resolve().parent==TOOLS and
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
    motion06.candidate(argparse.Namespace(action="check",label=label,plan_sha256=args.plan_sha256,
                                          sha256=args.sha256,archived=False))
    # The unmodified publisher audits the live sources again. Use the same
    # extension for that read as for tools06, including automatic scope cleanup.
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
