from views import *
import sys
from PIL import ImageChops
def patch_view(version):
 D=W/version/'project/motion/events'
 read=lambda name:json.loads((D/(name+'.json')).read_bytes())
 c=read('index')['items']|read('lids')
 l=read('links')['gallery']
 out=Image.new('RGB',(1344,7*170),'#0f1420');dr=ImageDraw.Draw(out)
 for j,slot in enumerate([195,196,197,201,464,537,735]):
  r=next(r for r in data if r['slot']==slot)
  g=l[r['row']['id']];card=c[g['id']]
  m=card['iris_patch']
  image=Image.open(F/r['row']['image']['file']).convert('RGB')
  assert image.size==tuple(m['size'])
  ox,oy,w,h=m['region']
  with (D/'iris.bin').open('rb')as f:
   f.seek(m['offset']);patch=Image.frombytes('RGBA',(w,h),f.read(m['bytes']))
  fill=image.copy()
  fill.paste(patch,(ox,oy),patch)
  mask=Image.new('L',image.size)
  mask.paste(patch.getchannel('A'),(ox,oy))
  dr.text((0,170*j),r['row']['label'],fill='white')
  eyes=[eye for p in card['people']for eye in p['eyes']]
  for n,e in enumerate(eyes[:2]):
   u,v=e['origin'];x,y,d,b=g['rect'];u=(u-x)*image.width/d;v=(v-y)*image.height/b
   rad=max(e['hi'],-e['lo'])*1.58*image.width/d/e['metric'][0]
   box=(round(u-rad),round(v-rad*.83),round(u+rad),round(v+rad*.83))
   for k,im in enumerate([image,mask,fill]):
    tile=im.crop(box).resize((198,164),Image.Resampling.BICUBIC)
    out.paste(tile,(85+623*n+k*202,j*170))
 out.save(T/('fit-'+version+'.png'))
if __name__=='__main__':patch_view(sys.argv[1])
