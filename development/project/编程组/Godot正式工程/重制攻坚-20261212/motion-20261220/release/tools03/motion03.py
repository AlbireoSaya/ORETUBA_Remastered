"""Candidate authority and offline checks. No installation command."""
import argparse
import sys
sys.dont_write_bytecode=True
from policy03 import f,seal_command,candidate_scope


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest="action",required=True)
    for op in ("seal","verify"):
        c=sub.add_parser(op)
        c.add_argument("module",choices=f.MODULES)
        c.add_argument("label")
        if op=="seal":
            for key in ("file","list","sidecar","sidecars"):
                c.add_argument("--"+key,action="append",default=[])
        else:
            c.add_argument("--sha256")
        c.set_defaults(run=seal_command)
    from gates03 import matrix_cli
    c=sub.add_parser("matrix")
    c.add_argument("--record")
    c.set_defaults(run=matrix_cli)
    from assemble03 import candidate
    for op in ("build","check"):
        c=sub.add_parser(op)
        c.add_argument("label")
        c.add_argument("--plan-sha256",required=True)
        if op=="check":
            c.add_argument("--sha256",required=True)
            c.add_argument("--archived",action="store_true")
        c.set_defaults(run=candidate)
    args=cli.parse_args()
    with candidate_scope():
        args.run(args)


if __name__=="__main__":
    main()
