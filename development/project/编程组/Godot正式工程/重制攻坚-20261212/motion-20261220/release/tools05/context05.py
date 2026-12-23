"""Read the reviewed, immutable candidate gates. No diagnostic builder is imported."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import zipfile
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PREVIOUS=HERE.parent/"tools04"
ROOT=next(p for p in HERE.parents if (p/"Galgame.md").is_file())
RUNS=ROOT/"临时/Wingless-FullMotion-20261219/formal/release"
SHA04="d93d9b85fb521aaac17bb9854b87913e684d84d73ecbbc9cf4b338df4fa56e2d"
SCOPE="b8b41242f9239d268371f44d84b9d60d1814a77716f4a91726deb078b18c181b"
CHECKER="2a9bac019763ac91bf0d2afba23d8cd00cf81575e8cb1793c347b32b11ca65e9"
def direct(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()
if not __debug__ or ROOT.drive.upper()!="X:" or direct(RUNS/"tools04.zip")!=SHA04:
    raise SystemExit("wrong environment or tools04 archive")
with zipfile.ZipFile(RUNS/"tools04.zip") as z:
    for key,h in json.loads(z.read("manifest.json"))["files"].items():
        if key.endswith(".py") and "/" not in key and direct(PREVIOUS/key)!=h:
            raise SystemExit("changed tools04 source "+key)
sys.path.insert(0,str(PREVIOUS))
import route04
import prelude04
from context04 import f,require,a,m,policy,legacy,gates
for name in ("route04","prelude04","context04"):
    require(Path(sys.modules[name].__file__).resolve().parent==PREVIOUS,"wrong frozen import")
require(f.RUNS==RUNS,"wrong workspace")
spec=importlib.util.spec_from_file_location("image_links05",HERE.parent/"diagnostic/linked_inputs.py")
require(f.digest(Path(spec.origin))==CHECKER,"face source checker drift")
images=importlib.util.module_from_spec(spec)
spec.loader.exec_module(images)
RULE=json.loads(f.pinned(HERE/"scope05.json",SCOPE))
require(RULE["format"]=="wingless-static-boundaries/05" and RULE["base"]==f.PIN and
        len(RULE["fixed"])==143 and len(RULE["owners"])==149,"unexpected binding scope")

STAGE="formal/presentation_stage.gd"
BRIDGE="motion/bridge.gd"
HOST="formal/presentation.gd"
AYA="formal/otr_aya06_runtime.gd"
ADAPTER="formal/ot_approx_transition_adapter.gd"
EVENT="motion/events.gd"
DIR="motion/events/"
SURFACE=DIR+"surface.gd"
CONTRACT=DIR+"contract.gd"
PAPER=DIR+"paper.gdshader"
CUSTOM=DIR+"custom.gdshader"
