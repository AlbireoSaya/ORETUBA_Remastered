"""Candidate and diagnostic extensions. Does not launch, install or restore a game."""
import argparse
import sys
sys.dont_write_bytecode=True
import latency04
import route04

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    sub=cli.add_subparsers(dest="action",required=True)
    for op in ("events-seal","events-verify"):
        parser=sub.add_parser(op)
        parser.add_argument("label")
        if op=="events-seal":
            parser.add_argument("--list",required=True)
        else:
            parser.add_argument("--sha256",required=True)
        parser.set_defaults(run=latency04.command)
    for op in ("seal","verify"):
        parser=sub.add_parser(op)
        parser.add_argument("module",choices=["actors"])
        parser.add_argument("label")
        if op=="seal":
            parser.add_argument("--list",action="append",default=[])
            parser.add_argument("--file",action="append",default=[])
        else:
            parser.add_argument("--sha256")
        parser.set_defaults(run=route04.seal)
    for op in ("build","check"):
        parser=sub.add_parser(op)
        parser.add_argument("label")
        parser.add_argument("--plan-sha256",required=True)
        if op=="check":
            parser.add_argument("--sha256",required=True)
            parser.add_argument("--archived",action="store_true")
        parser.set_defaults(run=route04.candidate)
    args=cli.parse_args()
    with route04.extension():
        args.run(args)

if __name__=="__main__":
    main()
