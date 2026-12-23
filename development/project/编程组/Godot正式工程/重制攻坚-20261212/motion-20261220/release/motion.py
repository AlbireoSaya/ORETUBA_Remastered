"""Release owner entry point. Nothing is installed by the build or verify commands."""
import argparse
import sys
sys.dont_write_bytecode = True
from foundation import MODULES, seal_cli


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    actions = cli.add_subparsers(dest="action", required=True)
    for op in ("seal", "verify"):
        child = actions.add_parser(op)
        child.add_argument("module", choices=MODULES)
        child.add_argument("label")
        if op == "seal":
            for name in ("file", "list", "sidecar", "sidecars"):
                child.add_argument("--"+name, action="append", default=[])
        else:
            child.add_argument("--sha256")
        child.set_defaults(run=seal_cli)
    child = actions.add_parser("baseline")
    child.add_argument("--live",action="store_true")
    child.add_argument("--record",action="store_true",help=argparse.SUPPRESS)
    for op in ("build", "check"):
        child = actions.add_parser(op)
        child.add_argument("label")
        if op == "build":
            child.add_argument("seals",nargs="+")
            child.add_argument("--guide",metavar="VERSION:SHA256")
        else:
            child.add_argument("--sha256",required=True)
            child.add_argument("--archived",action="store_true")
    for op in ("preflight","installed","install","rollback","recover"):
        child = actions.add_parser(op)
        child.add_argument("label")
        child.add_argument("--sha256",required=True)
        child.add_argument("--pck",required=True)
        if op not in ("preflight","installed"):
            child.add_argument("--confirm",required=True)
    args = cli.parse_args()
    if args.action in ("build","check"):
        from assembly import assembly_cli
        args.run = assembly_cli
    elif args.action == "baseline":
        from baseline import baseline_cli
        args.run = baseline_cli
    elif args.action not in ("seal","verify"):
        from publication import publish
        args.run = publish
    args.run(args)


if __name__ == "__main__":
    main()
