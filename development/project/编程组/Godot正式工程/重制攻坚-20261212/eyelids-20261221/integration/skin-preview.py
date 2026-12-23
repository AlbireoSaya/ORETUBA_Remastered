from local import *
import hashlib
base=W.parent/'skin/r02'
lookup=json.loads((base/'patch.json').read_bytes())
buf=base/'project/motion/events/iris.bin'
out=Image.new('RGB',(1400,8*148),'#0c141a');dr=ImageDraw.Draw(out)
cards=json.loads((W/'asuka-r03.json').read_bytes())
for j,slot in enumerate([195,196,197,201,464,537,735,984]):
 r=next(q for q in data if q['slot']==slot);key=r['card']or next(iter(cards));im=Image.open(F/r['row']['image']['file']).convert('RGB')
 desc=lookup[key];x,y,w,h=desc['region'];assert tuple(desc['size'])==im.size
 with buf.open('rb')as f:
  f.seek(desc['offset']);pix=f.read(desc['bytes']);assert hashlib.sha256(pix).hexdigest()==desc['digest']
  patch=Image.frombytes('RGBA',(w,h),pix)
 sup=im.copy();sup.paste(patch,(x,y),patch)
 dr.text((0,j*148),r['row']['label'])
 for i,e in enumerate([e for p in cards.get(key,r['detail'])['people']for e in p['eyes']]):
  l,t,b,c=desc['rect']
  u=(e['origin'][0]-l)*im.width/b;v=(e['origin'][1]-t)*im.height/c
  rad=max(e['hi'],-e['lo'])*1.55*im.width/b/e['metric'][0]
  box=(round(u-rad),round(v-.91*rad),round(u+rad),round(v+.91*rad))
  for n,img in enumerate([im,sup]):
   out.paste(img.crop(box).resize((160,145),Image.Resampling.BICUBIC),(70+i*330+n*161,j*148))
out.save(T/'asuka-r02-preview.png')
