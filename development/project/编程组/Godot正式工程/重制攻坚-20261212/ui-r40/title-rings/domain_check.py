import sys,argparse
from pathlib import Path
task=Path(__file__).resolve().parent
sys.path.insert(0,str(task.parent/'release'))
import private as v
v.TASK=task
v.private(argparse.Namespace(revision=sys.argv[1],label=sys.argv[2],probe='domains.gd',personal=False,legacy=False,resume='last8-save',case='domain-check',actions=[],timeout=80))
