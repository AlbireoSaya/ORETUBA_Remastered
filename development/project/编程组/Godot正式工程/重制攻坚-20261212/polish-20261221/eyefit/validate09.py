"""Verify precisely which earlier samples can be reused. Run after trajectory.py."""
from pathlib import Path
from PIL import Image
import hashlib,json,sys
import numpy as np
here=Path(__file__).resolve().parent/'proof-r08'
cg=here.parent.parent/'cg'
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
j=lambda f:json.loads(f.read_bytes())
def eyes(c):return [e for p in c['people']for e in p['eyes']]
def motion(c):
 p=cg/c/'project/motion/events'
 return {v['group']:v for v in j(p/'lids.json').values()if v.get('soft')}
def eq_except(u,v,names):
 assert set(u)^set(v)<=set(names)
 assert all(u[k]==v[k]for k in set(u)-set(names))
def smooth(lo,hi,x):
 u=np.clip((x-lo)/(hi-lo),0.,1.)
 return u*u*(3.-2.*u)
# For every retained card require an exact equality match with a measured
# profile (full people, rig, materials, guard curves and image identity).
# Do not transplant an eye proof across variants or between lookalikes.
anchor=motion('preview12')
version=sys.argv[1]
right=motion(version)
assert set(right)<=set(anchor)
excluded=sorted(set(anchor)-set(right))
assert 'YY_08' in excluded and 'ASU53' in excluded
shader=here.parent/'r09/project/motion/events/soft_lids.gdshader'
assert sha(cg/version/'project/motion/events/soft_lids.gdshader')==sha(shader)
runs=['dense12','dense13']+sys.argv[2:]
verified=[]
for qa in runs:
 rec=j(here/(qa+'.json'))
 loc=cg/rec['version']/'project/motion/events'
 assert rec['shader']==sha(shader)==sha(loc/'soft_lids.gdshader')
 assert rec['lids']==sha(loc/'lids.json')
 verified.append((rec,motion(rec['version'])))
a,b=anchor['ASU64'],right['ASU64']
eq_except(a,b,['finish','people'])
assert len(eyes(a))==4 and len(eyes(b))==2 and eyes(b)==eyes(a)[:2]
assert b['people'][0]==a['people'][0]
eq_except(a['people'][1],b['people'][1],['eyes'])
assert b['finish']=={str(i):a['finish'][str(i)]for i in range(2)}
details={}
minimum=1e8
chosen={}
for lab,card in right.items():
 ok=[rec for rec,vs in verified if vs.get(lab)==card and lab+'#1' in rec['details']]
 assert ok,lab
 evidence=ok[-1]
 chosen[lab]=evidence['qa']
 for k,e in enumerate(eyes(card)):
  label=lab+'#'+str(k+1)
  details[label]=evidence['details'][label]
  f=card['finish'][str(k)]
  a,b,c,wing,r,g,h,m=f['brush'];co=np.array(e['line'])
  t=np.linspace(0,1,501)[:,None];s=np.linspace(-1,1,17)[None,:]
  top=.5*(co[:,0]+co[:,1]);z=np.clip((s-.028*wing)/.957,-1.,1.);v=a+b*z-c*z*z
  fit=f['pad'][0]+s*(f['pad'][1]+h*s)
  center=(top+(fit-top)*smooth(.11,.51,t))*(1.-t)+t*v
  dt=np.diff(center,axis=0)
  minimum=min(minimum,float(dt[:,4:13].min()*500))
assert len(details)==sum(len(eyes(v))for v in right.values()) and minimum>0
pixels=[r for s in details.values()for r in s['pixels'].values()]
# Compare each remeasured panel with its predecessor in screen pixels.
# A different layer or camera must never inherit an old comparison.
root=next(p for p in here.parents if (p/'Galgame.md').exists())
qa=root/'临时/Wingless-Polish-20261221/qa'
windows={}
for rec,vs in verified[1:]:
 label=rec['qa'];frames={}
 for key in rec['details']:
  name,num=key.split('#');num=int(num)
  if key not in verified[0][0]['details']:continue
  if name not in right:continue
  def panel(tag):
   fp=qa/tag/'lids'/(name+'-eye%02d.png'%num)
   a=np.asarray(Image.open(fp).convert('RGB'))
   h,w=a.shape[0]//3,a.shape[1]//4
   return a.reshape((3,h,4,w,3)).transpose((0,2,1,3,4)).reshape((12,h,w,3))
  f0,f1=panel('dense12'),panel(label)
  assert f0.shape==f1.shape and np.array_equal(f0[0],f1[0]),key
  diff=np.any(f0!=f1,axis=-1)
  y,x=np.where(diff.any(axis=0))
  frames[key]=dict(closed=int(diff[9].sum()),region=None if not len(x)else [int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)])
 windows[label]=frames
report=dict(delta_pixels=windows,script=sha(here.parent/'r09/soft.py'),shader=sha(shader),lids=sha(cg/version/'project/motion/events/lids.json'),
             version=version,series=chosen,excluded=excluded,plates=len(right),eyes=len(details),
             comparisons=len(pixels),closer_than_all_shifts=sum(t[2]<t[3]for t in pixels),
             checked=sum(t[0] for t in pixels),different=sum(t[1]for t in pixels),sum_absolute_rgb=sum(t[2]for t in pixels),sum_best_shift_rgb=sum(t[3]for t in pixels),
             differences={lab: {k:v for k,v in r['pixels'].items()if v[1]} for lab,r in details.items()if any(v[1]for v in r['pixels'].values())},
             arc_min_slope=minimum,arc_n=len(details)*9*500,
             gradient08=sum(r['edge'][1]>0 for r in details.values()),gradient17=sum(r['edge'][2]>0 for r in details.values()),
             gradient_review={lab:r['edge'][:4]for lab,r in details.items()if min(np.diff(r['edge'][:10]))<-.5 or r['edge'][1]<=0.},
             centre_dark_rows={lab:r['ink_scan']['dark_rows'][:10]for lab,r in details.items()if r.get('ink_scan')},
             summaries={n:sha(here/(n+'.json'))for n in ['dense01']+runs})
print(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=1))
