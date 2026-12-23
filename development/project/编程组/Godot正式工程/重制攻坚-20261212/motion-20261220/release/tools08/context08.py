"""Read the locked 07 tools, preserving the same 06 production candidate as parent."""
from pathlib import Path
import hashlib,json,sys,zipfile
sys.dont_write_bytecode=True
HERE08=Path(__file__).resolve().parent
OLDER07=HERE08.parent/"tools07"
ROOT08=next(p for p in HERE08.parents if (p/"Galgame.md").is_file())
RUN08=ROOT08/"临时/Wingless-FullMotion-20261219/formal/release"
T07="f06c70b1fe91a5491f6677ef0401bc0c769792e0c79870c0f2d5707829b47dfb"
if not __debug__ or ROOT08.drive.upper()!="X:" or hashlib.sha256((RUN08/"tools07.zip").read_bytes()).hexdigest()!=T07:
    raise SystemExit("wrong 07 tools archive")
with zipfile.ZipFile(RUN08/"tools07.zip") as z:
    for key,pin in json.loads(z.read("manifest.json"))["files"].items():
        if "/" not in key and hashlib.sha256((OLDER07/key).read_bytes()).hexdigest()!=pin:
            raise SystemExit("changed source "+key)
sys.path.insert(0,str(OLDER07))
import cold07,pair07
from context07 import (f,m,a,policy,require,DOC06,BRFILES,BRIDGE,HOST,PLAYER,STORE,P06,D06,Q06,LABEL06,
                       B10,ROLL,read_parent,RULE06,A07,actors05,STAGE,ADAPTER)
require(STORE==RUN08 and all(Path(mod.__file__).resolve().parent==OLDER07 for mod in (cold07,pair07)),
        "incorrect 07 dependencies")
TRIAL11="3a041bd30647458cfc0c881d367a78393448417c31787ffb550914c8d82d0edb"
