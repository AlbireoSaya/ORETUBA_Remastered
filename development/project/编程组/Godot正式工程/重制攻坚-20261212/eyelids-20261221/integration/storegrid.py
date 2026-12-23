from hair import *
import math
for r in at.cases():
 if r['slot']not in (464,537):continue
 for n,e in enumerate(at.eyes(r)):
  im=Image.open(at.src(r)).convert('RGB')
  u,v=at.origin(r,e);mx,my=at.metric(r,e);a=e['angle'];c=math.cos(a);s=math.sin(a)
  geom=(c*mx/8,-s*mx/8,u+mx*(-c*52+s*44),s*my/8,c*my/8,v+my*(-s*52-c*44))
  out=im.transform((832,672),Image.Transform.AFFINE,geom,Image.Resampling.BICUBIC)
  dr=ImageDraw.Draw(out,'RGBA')
  for x in range(-50,51,5):
   xx=(x+52)*8;dr.line((xx,0,xx,672),(60,250,240,90));dr.text((xx,110),str(x),fill='white')
  for y in range(-40,36,5):
   yy=(y+44)*8;dr.line((0,yy,832,yy),(55,210,140,70));dr.text((10,yy),str(y),fill='white')
  dr.line([(8*(x+52),8*(l[0]+44))for x,l in zip(e['knots'],e['line'])],(255,180,0,160),width=2)
  out.save(T/('grid-'+str(r['slot'])+'-'+str(n)+'.png'))
