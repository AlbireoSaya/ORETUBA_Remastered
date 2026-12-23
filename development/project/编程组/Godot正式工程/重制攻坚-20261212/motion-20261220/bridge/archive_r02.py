from pathlib import Path
import json,hashlib
root=Path(__file__).resolve().parent
if root.name!="bridge" or root.drive.upper()!="X:":
    raise ValueError(root)
seal=root/"seals/r02.json"
if hashlib.sha256(seal.read_bytes()).hexdigest()!="33622d007e93d24df924938eec98929fc241f6c9cdcabd0bae7e400353aaf61b":
    raise ValueError("r02 changed")
out=root/"archive/r02"
archived=out/"seals/r02.json"
if archived.read_bytes()!=seal.read_bytes():
    raise ValueError("r02 archive seal mismatch")
for key,value in json.loads(archived.read_bytes())["files"].items():
    path=out/"project"/key
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=value["sha256"] or len(data)!=value["bytes"]:
        raise ValueError(key)
    print("archive/r02:",key,len(data),value["sha256"])
