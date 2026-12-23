"""Extend the frozen candidate gate without changing its calibration or runtime files."""
from pathlib import Path
import hashlib
import json
import sys
import zipfile

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
OLDER=HERE.parent/"tools03"
ROOT=next(q for q in HERE.parents if (q/"Galgame.md").is_file())
SNAP=ROOT/"临时/Wingless-FullMotion-20261219/formal/release/tools03.zip"
PREVIOUS="1f09f8a5549eb2041da08a71c4d1618b4bd404a71f792ef6ef72e64c24e57723"
if not __debug__ or ROOT.drive.upper()!="X:" or hashlib.sha256(SNAP.read_bytes()).hexdigest()!=PREVIOUS:
    raise SystemExit("wrong runtime or frozen tool version")
with zipfile.ZipFile(SNAP) as z:
    for k,h in json.loads(z.read("manifest.json"))["files"].items():
        if k.endswith(".py") and hashlib.sha256((OLDER/k).read_bytes()).hexdigest()!=h:
            raise SystemExit("tools03 source changed: "+k)
sys.path.insert(0,str(OLDER))
import policy03 as policy
import assemble03 as legacy
import gates03 as gates
from policy03 import f,a,m,require

for mod in (policy,legacy,gates):
    require(Path(mod.__file__).resolve().parent==OLDER,"wrong module")
OUT=f.RUNS/"tools04"
