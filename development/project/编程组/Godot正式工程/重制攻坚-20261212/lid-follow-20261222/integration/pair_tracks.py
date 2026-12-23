"""Follow paired art using two measured crease tracks in the local lash frame."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
from PIL import Image
import numpy as np, math
from functools import lru_cache
@lru_cache(maxsize=1)
def get(s,i):
 r=b.catalog[s];c=b.cards[r['card']];e=[e for p in c['people'] for e in p.get('eyes',[])][i];q=c['paired'];x,y,w,h=q['region']
 donor=np.frombuffer(b.F[b.M+'lids.bin'],dtype=np.uint8,count=q['bytes'],offset=q['offset']).reshape((h,w,4))
 img=b.mapping[s]['row']['image']
 assert b.sha((b.DATA/img['file']).read_bytes())==img['sha256']
 orig=np.asarray(Image.open(b.DATA/img['file']))[...,:3]
 raster=np.array(q.get('raster',c['size']))
 assert list(raster)==[orig.shape[1],orig.shape[0]]
 origin=(np.array(e['origin'])-r['rect'][:2])*raster/r['rect'][2:]
 tangent=np.array([np.cos(e['angle']),np.sin(e['angle'])])
 normal=np.array([-tangent[1],tangent[0]])
 return c,e,np.array([x,y]),donor,orig,origin,tangent,normal
def sample(im,pt):
 pt=pt-.5;h,w=im.shape[:2]
 valid=(pt[...,0]>=0)&(pt[...,1]>=0)&(pt[...,0]<w-1)&(pt[...,1]<h-1)
 j=np.minimum(np.maximum(pt,0),[w-1.01,h-1.01]).astype(int);fx,fy=np.moveaxis((pt-j)[...,None],-2,0)
 u,v=j[...,0],j[...,1]
 return (((1-fx)*im[v,u]+fx*im[v,u+1])*(1-fy)+((1-fx)*im[v+1,u]+fx*im[v+1,u+1])*fy)*valid[...,None]
def trace(s,i,xx,delta=np.arange(-25.,8)):
 c,e,corner,d,a,org,t,n=get(s,i)
 knots=np.array(e['knots']);line=np.array(e['line'])
 yo,yc=[np.interp(xx,knots,line[:,k]) for k in (0,1)]
 pe=org+np.asarray(xx)[...,None]*t
 dd=sample(d,pe[...,None,:]-corner+(yc[...,None]+delta)[...,None]*n)
 aa=sample(a,pe[...,None,:]+(yo[...,None]+delta)[...,None]*n)
 return aa,dd

def smooth(x,minv,maxv):
 f=np.clip((x-minv)/(maxv-minv),0.,1.)
 return f*f*(3.-2.*f)
def filter1(a,sz=2):
 for j in range(sz):
  x=np.concatenate((a[:1],a,a[-1:]))
  a=.25*x[:-2]+.5*x[1:-1]+.25*x[2:]
 return a
def solve(s,i,xx,w,cross,closed):
 h=max(.64,min(w*.109,1.21))
 delta=np.arange(0.,w*3.7+2.,.24)
 samples=trace(s,i,xx,-delta)[closed]
 # A thin warm dark stroke bracketed by skin. Require skin on BOTH
 # sides, so that shadows, eyebrows and abrupt bang edges are disfavoured.
 a=samples[...,:3]
 gap=round(max(1.65,min(3.74,w*.39))/.24)
 up=np.roll(a,-gap,axis=1)
 dn=np.roll(a,gap,axis=1)
 val=a[...,1]
 diff=np.minimum(up,dn)-a
 score=diff[...,1].clip(0,118)*smooth(a[...,0],90,154)*smooth(val,40,103)
 score*=smooth(np.minimum(up[...,1],dn[...,1]),108,180)
 score*=smooth(np.minimum(up[...,0],dn[...,0]),155,209)
 if closed:
  score*=smooth(samples[...,3],46,163)
 score[:,0:gap]=0.
 score[:,-gap:]=0.
 # Seed the normal offset in this drawing's local coordinates. Fit the
 # line separately on each source, leaving real fringe interruptions intact.
 prior=w*(1.17 if closed else .91)
 edge=1-.80*np.clip(cross/(3.5*w),0,1)
 prior=prior*(1.+.22*edge)
 if s==627:
  prior=np.interp(xx,[-55,-44,-33,-20,-10,0,12,23,30,40,48,56],
                  [19,18,17,14.6,13,13.2,13.6,15.5,16,17,18,19] if closed else [13,12,11,10,9.4,9.1,9,10,10,10,11,12])
 penalty=max(1.1,.30*w)
 def fitted(prior):
  preference=np.exp(-.5*((delta-prior[:,None])/penalty)**2)
  prior_score=score*preference
  at=np.argmax(prior_score,axis=1)
  rows=np.arange(len(xx))
  strength=prior_score[rows,at]
  offsets=delta[at]
  return offsets,strength,at
 prior=np.maximum(prior,2.6)
 d0=prior.copy()
 for n in range(3):
  offsets,strength,at=fitted(prior)
  trust=(strength/76).clip(0.,1.)*smooth(cross,-.45*w,.2*w)
  radius=max(1.6,2.1*w)
  decay=np.exp(-.5*((xx[None,:]-xx[:,None])/radius)**2)
  local=decay*trust[None,:]
  prior=d0+(local@(offsets-d0))/(local.sum(1)+.74)
  penalty=max(.81,.18*w)
 offsets,strength,at=fitted(prior)
 valid=smooth(strength,8,55)
 dist=prior+filter1((offsets-prior)*valid,2)*.86
 if s==627:
  dist=d0*.70+dist*.30
 # Transfer the local colour contrast, never resample the whole skin
 # panel along with the line. The contrast is measured across its own normal.
 rows=np.arange(len(xx))
 color=np.maximum(.0,((dn+up)*.5-a)[rows,at]/255)
 k=smooth(strength,6.,42.)
 weights=k*smooth(cross,-.26*w,.36*w)
 proxy=np.array([.173,.312,.277])
 if weights.sum()>1.5:
  proxy=np.average(color,axis=0,weights=weights)
 avg=filter1(weights[:,None]*color,5)+.27*proxy
 tint=avg/(filter1(weights,5)[:,None]+.27)
 return dist,tint,k

def guide(s,i):
 c,e,*_=get(s,i)
 xx=np.linspace(e['lo'],e['hi'],65)
 curve=np.array(e['line'])
 knots=e['knots']
 w=e['weight']
 cross=np.interp(xx,knots,curve[:,3])
 opened,ink1,ko=solve(s,i,xx,w,cross,0)
 closed,ink2,kc=solve(s,i,xx,w,cross,1)
 t=np.zeros((4,65,4))
 # Open and closed track, native line weight and taper.
 width=max(.534,min(1.023,w*.101))
 envelope=smooth(cross,-.18*w,1.02*w)
 if s==627:
  envelope=smooth(xx,-49,-38)*(1.-smooth(xx,40,50))
  width=.876
 t[0,:,0]=opened
 t[0,:,1]=closed
 t[0,:,2]=width
 t[0,:,3]=envelope
 t[1,:,:3]=ink1.clip(0,.49)
 t[2,:,:3]=ink2.clip(0,.49)
 t[1,:,3]=ko
 t[2,:,3]=kc
 t[3,:,0]=np.interp(xx,knots,curve[:,0])
 t[3,:,1]=np.interp(xx,knots,curve[:,1])
 t[3,:,2]=cross
 t[3,:,3]=w
 return t

def make(version,slots,emit):
 tables={}
 for k,s in sorted(b.active.items(),key=lambda row:row[1]):
  if s not in slots:continue
  c=b.cards[k]
  assert 'paired' in c
  track=[]
  for i in range(b.eyes(c)):
   t=guide(s,i)
   obs=t[0,:,3]>.5
   print(s,i,'open/closed',*(round(t[0,32,j],1) for j in [0,1]),'visible',*(round(np.mean(t[j,obs,3]),2) for j in (1,2)),'strength',*(round(np.mean(t[j,obs,1]),2) for j in (1,2)))
   track.append(t)
  tables[k]=np.round(np.concatenate(track).ravel(),5).tolist()
 if version is None:return
 root=b.HERE/'paired'/version
 source=(b.HERE/'fold_pair.gdshader.inc').read_text(encoding='utf-8')
 def edit(before,after):
  return dict(slots=sorted(slots),files=['paired.gdshader'],before=before,after=after)
 start='vec3 paired_eye(vec3 base, vec2 p, vec2 px, int i, float shut) {'
 end=' return result;\n}\nvoid fragment() {'
 data=[edit(start,source+'\n'+start),edit(end,' return carry_pair_crease(result,base,px,normal,x,y,curve,bounds,i,t,closed,upper);\n}\nvoid fragment() {')]
 for n,v in [('guides',tables),('edits',data)]:
  b.save(root/(n+'.json'),b.pack(v),emit)
if __name__=='__main__':
 ap=argparse.ArgumentParser()
 ap.add_argument('--version')
 ap.add_argument('--slots',nargs='+',type=int)
 ap.add_argument('--emit',action='store_true')
 args=ap.parse_args()
 make(args.version,set(args.slots or [s for s in b.patterns if 'paired' in b.patterns[s]]),args.emit)
