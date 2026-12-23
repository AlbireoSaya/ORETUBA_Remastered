"""Relate the no-pair gallery inspection strips to the fixed calibration set."""
from pathlib import Path
import json,sys,hashlib,subprocess
here=Path(__file__).resolve().parent
root=next(p for p in here.parents if (p/'Galgame.md').is_file())
temp=root/'临时/Wingless-Polish-20261221/qa'
cg=here.parent/'cg'
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
approved={e['label']:e for e in read(here/'r04/checked.json')['approved']}
proof={}
for name,reference in (('eyes05','preview06'),('eyes06','preview06'),('eyes07','preview07')):
 path=temp/name/'lids'
 meta=path/'result.json'
 r=read(meta);assert r['all_ages']
 # Use the same reference geometry for both of the first two passes.
 vals=json.loads(subprocess.check_output([sys.executable,'-B',str(here/'lower.py'),name,reference]))
 eyes={};crops={}
 for obj in vals['details']:
  label=obj['label'];n=obj['index'];e=approved[label]
  q=r['samples'][label]
  assert q['id']==e['id'] and q['source']==e['sha256']
  assert all(abs(q['phases'][k][0]['closure']-v)<1.e-5 for k,v in enumerate([0,.2,.5,1,0]))
  assert len(q['eyes'])==e['eyes'] and q['eyes'][n-1]['changed']
  crops[label+'#'+str(n)]=digest(path/f'{label}-eye{n:02d}.png')
  eyes.setdefault(label,[]).append({k:obj[k]for k in ('index','stroke','dark','rough')})
 assert len(crops)==vals['eyes']
 proof[name]=dict(result=digest(meta),reference=reference,plates=len(eyes),eyes=vals['eyes'],
                    dark=vals['dark'],stroke=vals['stroke'],rough=vals['rough'],measurements=eyes,files=crops)
assert set(proof['eyes07']['measurements'])==set(approved)-{'XX_61','XX_66','HIY03'}
assert proof['eyes05']['stroke']==proof['eyes06']['stroke']
print(json.dumps(proof,sort_keys=True,indent=1))
