"""Offline, read-only checks for Wingless. Run python -B agent-checks --help."""
import argparse, json
import sys
from desktop import HERE, launch

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("group", nargs="?", default="all",
                    choices=["all", "release", "story", "routes", "stage", "corpus", "selftest", "receipts", "receipt-test"])
parser.add_argument("--game", help="workspace-relative game folder (default: installed release)")
parser.add_argument("--pck", help="inspect a separate candidate pack with this game's sidecars")
parser.add_argument("--profile", help="trusted release pins in wingless-checks/1 format (default: backend-20261218/r10.json)")
parser.add_argument("--overlay", help="workspace-relative expected backend source tree")
parser.add_argument("--scene", action="append", help="story only: source:scene, repeatable, e.g. OT:s01_02a.sob")
parser.add_argument("--core", help="receipts: workspace-relative core report; uses profile default when omitted")
parser.add_argument("--runs", help="receipts: parent of label folders; defaults to core's grandparent")
args = parser.parse_args()
if args.group != "receipts" and (args.core or args.runs):
    parser.error("--core and --runs require receipts")
if args.group in ("receipts", "receipt-test") and (args.game or args.overlay):
    parser.error("receipt checks do not read game folders or overlays")
if args.group == "receipt-test" and (args.pck or args.profile):
    parser.error("receipt-test uses the bundled regression fixtures")
if args.scene and args.group != "story":
    parser.error("--scene requires story")
if args.group == "selftest" and any([args.game, args.profile, args.pck, args.overlay]):
    parser.error("selftest targets shipped release fixtures only")
sys.exit(launch(HERE / "worker.py", [json.dumps(vars(args))]))
