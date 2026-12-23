from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parent
if root.name!="bridge" or root.drive.upper()!="X:":
    raise ValueError(root)
seal=root/"seals/r01.json"
if hashlib.sha256(seal.read_bytes()).hexdigest()!="6c7b182f872e1cf7498744704eea3f65c47d3aa7bedee5e7914334285443cbc4":
    raise ValueError("r01 changed")
out=root/"archive/r01"
archived=out/"seals/r01.json"
if archived.read_bytes()!=seal.read_bytes():
    raise ValueError("r01 archive seal mismatch")
for key,value in json.loads(archived.read_bytes())["files"].items():
    path=out/"project"/key
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=value["sha256"] or len(data)!=value["bytes"]:
        raise ValueError(key)
    print("archive/r01:",key,len(data),value["sha256"])
