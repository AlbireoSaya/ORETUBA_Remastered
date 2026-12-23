"""Integrate only against the original three shader pins with the caller's live surface pin."""
from pathlib import Path
import hashlib,json
P=Path(__file__).resolve().parent
E="motion/events/"
def sha(raw):
 return hashlib.sha256(raw).hexdigest()
def rep(value,old,new):
 if value.count(old.encode())!=1:raise ValueError("pin anchor "+old)
 return value.replace(old.encode(),new.encode())
def apply(dim):
 out=dim.copy()
 records=json.loads((P/'manifest.json').read_bytes())
 surf,contract=out[E+'surface.gd'],out[E+'contract.gd']
 original=sha(surf)
 for item in records['files']:
  k=item['path'];v=(P/'project'/k).read_bytes()
  if sha(dim[k])!=item['base'] or sha(v)!=item['sha']:raise ValueError(k)
  out[k]=v
  if k.endswith('/paper.gdshader'):contract=rep(contract,item['base'],item['sha'])
  else:surf=rep(surf,item['base'],item['sha'])
 out[E+'surface.gd']=surf
 out[E+'contract.gd']=rep(contract,original,sha(surf))
 return out
