from views import *
import numpy as np
from PIL import ImageFont
for slot in [195,196,197,201]:
 r=next(r for r in data if r['slot']==slot)
 d=W/'r03/project/motion/events'
 c=json.loads((d/'index.json').read_bytes())['items']|json.loads((d/'lids.json').read_bytes())
 key=json.loads((d/'links.json').read_bytes())['gallery'][r['row']['id']]['id']
 p=c[key]['iris_patch'];x,y,w,h=p['region']
 src=Image.open(F/r['row']['image']['file']).convert('RGB');edited=src.copy()
 with (d/'iris.bin').open('rb')as f:
  f.seek(p['offset']);m=Image.frombytes('RGBA',(w,h),f.read(p['bytes']))
 edited.paste(m,(x,y),m)
 out=Image.new('RGB',(3*380,440),'black')
 for i,a in enumerate([src,edited]):
  box=(195,103,233,147)
  q=a.crop(box).resize((380,440),Image.Resampling.NEAREST)
  out.paste(q,(380*i,0))
  if i==1:
   dr=ImageDraw.Draw(q,'RGBA')
   for group in [0,1]:
    for k in range(5,38,5):
     x=k*10;dr.line(((x,0),(x,440)),(70,250,200,120));dr.text((x,5),str(k+box[0]))
    for k in range(2,44,5):
     y=k*10;dr.line(((0,y),(380,y)),(70,250,200,120));dr.text((350,y),str(k+box[1]))
   out.paste(q,(760,0))
 out.save(T/f'edge-{slot}.png')
