from hair import *
import math
def chart(slot,n,src='asuka-r02.json'):
 d=json.loads((W/src).read_bytes());r=next(r for r in at.cases()if r['slot']==slot);r['detail']=d[r['card']]
 im=Image.open(at.src(r)).convert('RGB')
 e=r['detail']['people'][0]['eyes'][n]
 cx,cy=e['origin'];a=e['angle'];c=math.cos(a);s=math.sin(a)
 z=12
 q=im.crop((cx-35,cy-35,cx+35,cy+35)).resize((70*z,70*z),Image.Resampling.NEAREST)
 pen=ImageDraw.Draw(q,'RGBA')
 def pt(u,v):return ((35+.5*(u*c-v*s))*z,(35+.5*(u*s+v*c))*z)
 for u in range(-60,61,5):
  pen.line((*pt(u,-45),*pt(u,40)),(0,255,255,66))
  pen.text(pt(u,42),str(u),fill='red')
 for v in range(-45,41,5):
  pen.line((*pt(-60,v),*pt(60,v)),(0,255,255,66))
  pen.text(pt(-57,v),str(v),fill='red')
 for j in [0,2]:
  pen.line([pt(u,z[j])for u,z in zip(e['knots'],e['line'])],(210,255,0,186),width=2)
 f=r['detail']['finish'][str(n)]
 for k in ['left','right']:
  if k in f:pen.line([pt(u,v)for v,u in zip(f[k][::2],f[k][1::2])],(255,80,80,164),width=2)
 q.save(T/f'{slot}-{n}.png')
chart(201,0)
chart(195,0)
chart(195,1)
