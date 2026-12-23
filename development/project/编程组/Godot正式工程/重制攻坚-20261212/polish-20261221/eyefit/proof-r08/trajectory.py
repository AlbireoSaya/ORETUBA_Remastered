"""Read-only RGB measurements on actual gallery capture strips."""
from pathlib import Path
import numpy as np,json,sys,hashlib
from PIL import Image
root=next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file())
cg=root/'工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/Godot正式工程/重制攻坚-20261212/polish-20261221/cg'
qa=root/'临时/Wingless-Polish-20261221/qa'/sys.argv[1]/'lids'
events=cg/sys.argv[2]/'project/motion/events'
j=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
run=j(qa/'result.json');cards=j(events/'lids.json'); links=j(events/'links.json')['gallery']
assert run['all_ages']
stats={}
for label,r in run['samples'].items():
 if r['name'] not in cards or not cards[r['name']].get('soft'):continue
 c=cards[r['name']];link=links[r['id']]
 assert r['mode']=='motion'
 if sys.argv[1]!='dense01':assert r['shader']=='res://motion/events/soft_lids.gdshader'
 assert r['source']==c['sha256'] and r['name']==link['id'] and c['group']==label
 assert np.allclose([v[0]['closure']for v in r['phases']],[0,.08,.17,.32,.5,.68,.80,.89,.95,1,.68,.17,0])
 assert all(all(q['shoulder']==q['neck']==q['arm']==0 for q in v)for v in r['phases'])
 rect=np.array(link['rect']);bias=np.array(link.get('eye_bias',[0,0]))
 sx,sy,sw,sh,cw,ch=r['geometry']
 eyes=[e for p in c['people']for e in p['eyes']]
 assert len(eyes)==len(r['eyes'])
 for i,(e,chk) in enumerate(zip(eyes,r['eyes'])):
  xb,yb,w,h=chk['box'];path=qa/(label+'-eye%02d.png'%(i+1))
  arr=np.asarray(Image.open(path).convert('RGB'))
  assert chk['changed'] and len(chk['sha'])==12
  assert chk['sha'][10]==chk['sha'][5] and chk['sha'][11]==chk['sha'][2]
  assert arr.shape==(h*3,w*4,3)
  frames=arr.reshape((3,h,4,w,3)).transpose((0,2,1,3,4)).reshape(12,h,w,3)
  assert np.array_equal(frames[10],frames[5])and np.array_equal(frames[11],frames[2])and r['open']==r['return']
  assert e['factor']==1
  origin=np.array(e['origin'])+bias;metric=np.array(e['metric'])
  p0=(origin-rect[:2])/rect[2:]*[sw,sh]+[sx-xb-.5,sy-yb-.5]
  scale=np.array([sw,sh])/rect[2:]/metric
  u=np.array([np.cos(e['angle']),np.sin(e['angle'])]);v=np.array([-u[1],u[0]])
  px=np.linalg.norm(v*scale)
  b=np.array([e['lo'],e['hi']]);weight=e['weight']
  lines=np.array(e['line']);arc=c['finish'][str(i)]['brush'][:4]
  def shape(x):
   s=2*(x-b[0])/(b[1]-b[0])-1
   z=np.clip((s-.028*arc[3])/.957,-1.,1.)
   meet=arc[0]+arc[1]*z-arc[2]*z*z
   top=np.interp(x,e['knots'],lines[:,0]);inner=np.interp(x,e['knots'],lines[:,1]);floor=np.interp(x,e['knots'],lines[:,2])
   return (s,top,(top+inner)*.5,floor,meet)
  # A transverse band marks the upper edge. Search for the strongest
  # luminance drop along the original eye, excluding its lower stroke, without using the
  # expected closure to position the search or imposing monotonicity.
  dx=np.linspace(-.155,.155,19)*(b[1]-b[0])+b.mean()
  dy=np.arange(min(lines[5:12,0])-weight*.7,max(lines[5:12,2]),.33/px)
  coords=p0+(dy[:,None,None]*v+dx[None,:,None]*u)*scale
  xx=np.clip(coords[...,0],0,w-1.01);yy=np.clip(coords[...,1],0,h-1.01)
  xi=xx.astype(int);yi=yy.astype(int);a=xx-xi;d=yy-yi
  light=frames[...,0]*.64+frames[...,1]*.36
  profile=(light[:,yi,xi]*(1-a)+light[:,yi,xi+1]*a)*(1-d)+(light[:,yi+1,xi]*(1-a)+light[:,yi+1,xi+1]*a)*d
  distance=max(2,int(round(.55*weight*px/.33)))
  row=(profile[:,:-distance]-profile[:,distance:]).mean(axis=2)
  raw_high=np.median(lines[6:11,0]);raw_low=np.median(lines[6:11,2])
  probe=dy[:-distance]+.5*distance*.33/px
  # Exclude the bottom outline. At the first four phases it is still strong
  # and unchanged, so limit the edge search to the upper part of the open eye.
  row[:4,probe>raw_high+.48*(raw_low-raw_high)]=-1e8
  row[0,probe>raw_high+.24*(raw_low-raw_high)]=-1e8
  row[4:,probe>raw_high+.875*(raw_low-raw_high)]=-1e8
  edge=(dy[np.argmax(row,axis=1)]+.5*distance*.33/px)*px
  contrast=np.max(row,axis=1)
  # A preselected interior of the aperture, excluding antialiasing and
  # changing contours. Keep textured source pixels; test all 9 unit offsets.
  yy,xx=np.mgrid[0:h,0:w]
  pos=(np.stack((xx,yy),axis=-1)-p0)/scale
  x=pos@u;y=pos@v;s,top,center,floor,meet=shape(x)
  orig=frames[0].astype(np.int16)
  gradient=np.maximum(np.max(np.abs(orig-np.roll(orig,1,axis=1)),axis=-1),np.max(np.abs(orig-np.roll(orig,1,axis=0)),axis=-1))
  inside=(abs(s)<.50)&(gradient>=5)&(orig[...,0]<241)&(y>top+weight*1.35)&(y<floor-1.64*weight)&(xx>0)&(xx<w-1)&(yy>0)&(yy<h-1)
  fidelity={}
  for z,m in enumerate([.08,.17,.32,.50,.68],1):
   a0=center*(1-m)+meet*m
   mask=inside&(y>a0+1.16*weight+1.25/px)
   if m>.50:mask&=(abs(s)<.36)&(y<.62*floor+.38*meet-1.76*weight)
   elif m>.32:mask&=(abs(s)<.43)&(y<floor-1.94*weight)
   iy,ix=np.where(mask)
   if not len(ix):continue
   target=frames[z,iy,ix].astype(np.int16)
   shift=[np.abs(target-orig[iy+j,ix+k]).sum(axis=1) for j in (-1,0,1)for k in (-1,0,1)]
   fidelity[str(m)]=[len(ix),int(np.count_nonzero(shift[4])),int(shift[4].sum()),int(min(a.sum()for k,a in enumerate(shift)if k!=4))]
  # Where dark bangs intersect the lash, the contrast search can latch
  # onto an iris highlight at rest. Independently find the first minimum
  # of the mean red channel across a fixed seven-pixel band, in a fixed
  # 37-row window. These two checks are additional, not replacements.
  ink_scan={}
  column={'ASU53#2':(55,26),'XX_03#2':(49,36)}.get(label+'#'+str(i+1))
  if column:
   ax,ay=column
   strip=frames[:,ay:ay+37,ax-3:ax+4,0].mean(axis=2)
   ink_scan={'x':ax,'y':ay,'dark_rows':(ay+strip.argmin(axis=1)).tolist(),'red':strip.min(axis=1).round(2).tolist()}
  stats[label+'#'+str(i+1)]={'ink_scan':ink_scan,'pixels':fidelity,'edge':(edge-edge[0]).round(2).tolist(),'contrast':contrast.round(1).tolist(),'old_band':row[[0,4,5,9],np.argmax(row[0])].round(1).tolist(),'crop':sha(path)}
assert stats
early=np.asarray([s['edge'][:10] for s in stats.values()])
pixels=[r for s in stats.values()for r in s['pixels'].values()]
report=dict(qa=sys.argv[1],version=sys.argv[2],result=sha(qa/'result.json'),lids=sha(events/'lids.json'),shader=sha(events/'soft_lids.gdshader'),plates=len({k.split('#')[0]for k in stats}),eyes=len(stats),
 per_phase=[{'fraction':t,'samples':sum(t in d['pixels']for d in stats.values()),'pixels':sum(d['pixels'].get(t,[0])[0]for d in stats.values())}for t in ['0.08','0.17','0.32','0.5','0.68']],
 positive_08=int(np.count_nonzero(early[:,1]>0)),positive_17=int(np.count_nonzero(early[:,2]>0)),
 # This is a coarse locator, NOT ground truth. A reflection, hair crossing,
 # or a high-contrast lower stroke can make it choose a neighbouring edge.
 review=[k for k,d in stats.items()if min(np.diff(d['edge'][:10]))<-.5 or d['edge'][2]<1. or d['old_band'][3]>.40*max(12,d['old_band'][0])],
 comparisons=len(pixels),textured_pixels=sum(t[0]for t in pixels),different=sum(t[1]for t in pixels),
 closer_than_all_shifts=sum(t[2]<t[3]for t in pixels),
 sum_absolute_rgb=sum(t[2]for t in pixels),sum_best_shift_rgb=sum(t[3]for t in pixels),
 details=stats)
print(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=1))
