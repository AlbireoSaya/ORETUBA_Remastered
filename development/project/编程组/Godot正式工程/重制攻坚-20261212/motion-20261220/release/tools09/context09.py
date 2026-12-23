"""Read the locked 08 tools, preserving the same 06 production candidate as parent."""
from pathlib import Path
import hashlib,json,sys,zipfile
sys.dont_write_bytecode=True
HERE09=Path(__file__).resolve().parent
OLDER08=HERE09.parent/"tools08"
ROOT09=next(p for p in HERE09.parents if (p/"Galgame.md").is_file())
RUN09=ROOT09/"临时/Wingless-FullMotion-20261219/formal/release"
T08="98dd205fed299a90b3fe25274b4d2784b4c8065e39d5b26c90ace4eee5a655ac"
if not __debug__ or ROOT09.drive.upper()!="X:" or hashlib.sha256((RUN09/"tools08.zip").read_bytes()).hexdigest()!=T08:
    raise SystemExit("wrong 08 tools archive")
with zipfile.ZipFile(RUN09/"tools08.zip") as z:
    for key,pin in json.loads(z.read("manifest.json"))["files"].items():
        if "/" not in key and hashlib.sha256((OLDER08/key).read_bytes()).hexdigest()!=pin:
            raise SystemExit("changed source "+key)
sys.path.insert(0,str(OLDER08))
import pair08
from context08 import (f,m,a,policy,pair07,require,DOC06,BRFILES,BRIDGE,HOST,PLAYER,STORE,P06,D06,Q06,LABEL06,
                       ROLL,read_parent,RULE06,A07,actors05,STAGE,ADAPTER)
from context07 import route04,legacy,images,old,events05,SHADER,PARENT
require(STORE==RUN09 and Path(pair08.__file__).resolve().parent==OLDER08,"wrong 08 dependencies")
BR13="bridge:r13:b6a51a0b403b602d0e8d188a38ff9c7d67f21f75ac5ea69a948b8b50c5c349e4"
FACE=pair08.FACE
FACE78="2e815a9f0ff0626372b5284f876f19dab4fc999d8f3f618ce6a89fae7786a269"
PRIOR_SHADER="99427e0b5604233ffc950e71f9ba7ec7795035da5973b74a88997fae4f3b4b11"
require(DOC06["overlay"][SHADER]["sha256"]==PRIOR_SHADER,"wrong production shader")
