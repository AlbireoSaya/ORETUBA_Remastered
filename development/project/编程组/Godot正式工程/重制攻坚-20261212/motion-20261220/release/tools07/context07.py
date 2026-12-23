"""The frozen 06 candidate is a reference only; keep its reviewed code and receipts immutable."""
from pathlib import Path
import hashlib,json,re,sys,zipfile
sys.dont_write_bytecode=True
HERE07=Path(__file__).resolve().parent
OLDER06=HERE07.parent/"tools06"
ROOT07=next(k for k in HERE07.parents if (k/"Galgame.md").is_file())
STORE=ROOT07/"临时/Wingless-FullMotion-20261219/formal/release"
T06="83ea10341f887e97015466798683ff67d54c2e67d49cf97a2523efa9af1bbf94"
if not __debug__ or ROOT07.drive.upper()!="X:" or hashlib.sha256((STORE/"tools06.zip").read_bytes()).hexdigest()!=T06:
    raise SystemExit("requires the original approved tools06")
with zipfile.ZipFile(STORE/"tools06.zip") as z:
    for key,pin in json.loads(z.read("manifest.json"))["files"].items():
        if "/" not in key and hashlib.sha256((OLDER06/key).read_bytes()).hexdigest()!=pin:
            raise SystemExit("changed source "+key)
sys.path.insert(0,str(OLDER06))
import motion06 as v6
from context06 import (f,m,a,policy,legacy,route04,actors05,events05,old,images,EXTRA,EXACT,
                       RULE as RULE06,require,STAGE,HOST,BRIDGE,ADAPTER)
require(Path(v6.__file__).resolve().parent==OLDER06 and f.RUNS==STORE,"wrong modules")
LABEL06="tools03-motion06"
D06="83f880a42c9001d277e033e2f2740a4139a17ad4a2619b8d930f44b3dc76b765"
P06="142da67f2513d3abb977c7b3ea6c2cde4b1efdc64fb32b97072e34ed3547086d"
Q06="9e07d2c320186414cca796a526ba373befd455d84dc1605f73c0ec554b394c24"
PLAN06="e71064e6e0d6bb2ba104f94d6b67af9a825ae6056ac16bd0270c45cd7224f702"
A07="actors:r07:6b6a6647bb978c2c8fd7b251bce84118510dbd5ac24734ef79c79647eefeb7b2"
B10=EXACT["bridge"]
ROLL=EXACT["performance"]
PLAYER="formal/player.gd"
SHADER="motion/faces/portrait.gdshader"
BRFILES={BRIDGE,HOST,PLAYER}
PARENT=STORE/LABEL06
DOC06=json.loads(f.pinned(PARENT/"delta.json",D06))
require(DOC06["format"]==a.FORMAT and DOC06["label"]==LABEL06 and DOC06["pck"]==P06 and
        DOC06["base"]==f.PIN and DOC06["sidecars"]==RULE06["sidecars"] and
        DOC06["modules"]==sorted([*RULE06["modules"].values(),A07]),"wrong 06 baseline")
v6.roster(DOC06["overlay"])


def read_parent():
    q=json.loads(f.pinned(STORE/"tools03"/(LABEL06+".qualification.json"),Q06))
    require(q["plan_sha256"]==PLAN06 and q["pck"]==P06 and q["delta_sha256"]==D06,"06 evidence")
    v6.check_seals(DOC06,{s.split(":")[0]:f.pinned(PARENT/"seals"/(s.split(":")[0]+".json"),a.signature(s)[2])
                          for s in DOC06["modules"]})
    raw=f.pinned(PARENT/f.PACK,P06,shared=True)
    pack=m.pk.parse(raw)
    require(m.MARKER not in pack and len(pack)==DOC06["members"] and all(
            len(pack[k])==row["bytes"] and f.sha(pack[k])==row["sha256"]
            for k,row in DOC06["overlay"].items()),"parent pack altered")
    return raw,pack
