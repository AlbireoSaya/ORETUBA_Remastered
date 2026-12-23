"""Verify fixed, ordinary-only calibration and the unchanged installed vertex program."""
from pathlib import Path
import hashlib,sys,json,runpy,copy,math
import numpy as np

here=Path(__file__).resolve().parent
folder=here/sys.argv[1]
cg=here.parent/'cg'
j=lambda f:json.loads(f.read_bytes())
sha=lambda b:hashlib.sha256(b).hexdigest()
digest=lambda f:sha(f.read_bytes())
engine=runpy.run_path(str(folder/'soft.py'))
events=folder/'project/motion/events'
shader=events/'soft_lids.gdshader'
spec=cg/'soft-input.json'
source=cg/'preview01.py'
assert digest(source)=='c0c1bb115a88b7f7bd9baf892e7d957fa89198e10ce2e778a26022310cea3733'
assert digest(spec)=='e81d565837f6f6a01f2521c2962e56bfba3fc97bc31a2aa6338449ed699142d4'
ctx={'__file__':str(source)}
# The preamble validates the original PCK, age-rating index, object sha, census
# and catalogue. No test writes, pack rebuild or new gallery admissions.
exec(source.read_text(encoding='utf-8').split('allowed_roles=')[0],ctx)
stock=ctx['base']['motion/events/basic.gdshader']
assert sha(stock)=='386a3d20364cc3b265a91cffb8e49512546c51d31d3db611abee0a2624298867'
body=shader.read_bytes()
assert body.startswith(stock.split(b'vec4 contour_at')[0].rstrip())
assert body.rstrip().endswith(stock[stock.rindex(b'void fragment()'):].rstrip())
assert body.count(b'motion *= 0.15;')==1
stats=[]
nr=0
for rec in j(spec):
 i=rec['id'];assert i in ctx['catalog'] and i not in ctx['block']
 if i not in engine['ADMITTED']:continue
 card,metrics,im=ctx['prepare'](rec)
 old=copy.deepcopy(card)
 raw=np.asarray(im);out=engine['apply'](rec,card,raw)
 assert out is card and out.keys()==old.keys() and np.array_equal(raw,np.asarray(im))
 for k in set(card)-{'finish','people'}:assert old[k]==card[k]
 assert len(out['people'])==len(old['people'])
 for a,b in zip(out['people'],old['people']):
  assert all(a[k]==b[k]for k in a if k!='eyes')
  assert len(a['eyes'])==len(b['eyes'])<=2
  for e,o in zip(a['eyes'],b['eyes']):
   assert len(e['line'])==len(e['knots'])==17 and np.isfinite(e['line']).all()
   assert all(r[0]<=r[1]<=r[2]for r in e['line'])
   if card['group'] in ('MIS61','MIS61B'):
    assert e['skin']==[1.,1.,.92941] and o['skin']==[1.,.9216,.8471]
    assert all(e[k]==o[k]for k in e if k not in {'line','skin'})
   else:assert all(e[k]==o[k]for k in e if k!='line')
 count=sum(len(p['eyes'])for p in out['people']);assert 0<count<=8 and count==len(card['finish'])
 for n in range(count):
  f=card['finish'][str(n)]
  assert len(f['brush'])==8 and f['brush'][2]>0 and f['brush'][7]>.91
  assert len(f['pen'])==12 and min(f['pen'])>=0 and max(f['pen'])<=1
  assert all(f[k]==old['finish'][str(n)][k]for k in ('code','aperture'))
  roots=f.get('roots',[])
  assert len(roots)<=5
  for a,b,d,w in roots:
   assert math.isclose(a*a+b*b,1.,abs_tol=2.0e-5) and d<-1. and 1.14<w<=3.5
 before=ctx['payload'](out)
 assert ctx['payload'](engine['apply'](rec,copy.deepcopy(old),raw))==before
 stats.append(dict(label=card['group'],id=i,eyes=count,guarded=sum(bool(s.get('roots'))for s in card['finish'].values()),sha256=card['sha256'],card=sha(before)))
 nr+=count
assert len(engine['ADMITTED'])==len(stats)
report=dict(script=digest(folder/'soft.py'),shader=digest(shader),source=digest(source),input=digest(spec),cards=len(stats),eyes=nr,approved=stats)
print(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2))
