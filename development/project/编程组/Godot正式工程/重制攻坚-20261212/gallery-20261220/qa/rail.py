"""Use the pinned private host and common profile for the updated count and footer."""
from pathlib import Path
import sys,argparse,hashlib
Q=Path(__file__).resolve().parent
if hashlib.sha256((Q/'run.py').read_bytes()).hexdigest()!='3e56e8c31f93ab5b239be4aa6cc909284c644e3f2431f64a002f5ee5ba6794ee':
    raise SystemExit('unexpected runner')
sys.path.insert(0,str(Q))
import run
parser=argparse.ArgumentParser(allow_abbrev=False)
parser.add_argument('label')
parser.add_argument('case',choices=['rail'])
for arg in ('pack','candidate','delta'):parser.add_argument('--'+arg,required=True)
parser.add_argument('--seat')
run.collect(parser.parse_args())
