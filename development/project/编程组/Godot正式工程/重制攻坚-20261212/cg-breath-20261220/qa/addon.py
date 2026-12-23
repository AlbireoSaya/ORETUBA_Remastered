"""Additional checks with the fixed B4 private runner."""
from pathlib import Path
import argparse,hashlib,sys
Q=Path(__file__).resolve().parent
if hashlib.sha256((Q/'run.py').read_bytes()).hexdigest()!='00c38f1ba4a18695492bd3bbf0604b42af8c4a84d0232ce0d9b839abc899254c':
    raise SystemExit('unexpected runner')
sys.path.insert(0,str(Q))
import run
cli=argparse.ArgumentParser(allow_abbrev=False)
cli.add_argument('label')
cli.add_argument('case',choices=['still','matrix','delta'])
for k in ('pack','candidate','delta'):cli.add_argument('--'+k,required=True)
cli.add_argument('--seat')
run.collect(cli.parse_args())
