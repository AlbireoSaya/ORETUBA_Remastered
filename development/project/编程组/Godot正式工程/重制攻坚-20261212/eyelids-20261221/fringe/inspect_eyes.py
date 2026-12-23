"""Read-only gallery eye coordinates, component contact sheets and signed sampling."""
from pathlib import Path
import json, sys, math, hashlib
import numpy as np
from PIL import Image,ImageDraw,ImageFont
W=Path(__file__).resolve().parent
B=W.parents[1]; R=next(p for p in W.parents if (p/'Galgame.md').exists())
T=R/'临时/Wingless-Eyelids-20261221/fringe'; Q=R/'临时/Wingless-Polish-20261221/qa'
D=R/'成品/我们没有翅膀 重制版/formal_data'
C=B/'polish-20261221/cg/r03/project/motion/events'
def read(p):return json.loads(p.read_bytes())
def digest(blob):return hashlib.sha256(blob).hexdigest()
rows=read(W.parent/'integration/map.json')
links=read(C/'links.json')['gallery']
selected={r['slot']:r for r in rows if r['slot'] in (546,547,550,552,575,576,1071) or (r['detail'] and (r['detail'].get('soft') or r['detail'].get('paired')))}
baseline=read(Q/'binding03.json')['admitted_records']
assert len(selected)==65
def eyes(r): return [eye for person in r['detail']['people']for eye in person['eyes']]
def gallery(r):
 f=r['row']['image'];p=D/f['file'];assert digest(p.read_bytes())==f['sha256']
 return Image.open(p).convert('RGB')
def coords(r,e):
 rect=links[r['row']['id']]['rect']
 u=math.cos(e['angle']);v=math.sin(e['angle']);x,y=e['origin']
 mx,my=e['metric'];w,h=r['row']['image']['size']
 m=np.diag([mx*rect[2]/w,my*rect[3]/h])/e['factor']
 rot=np.array([[u,v],[-v,u]])
 axis=rot@m
 origin=np.array([(x-rect[0])*w/rect[2],(y-rect[1])*h/rect[3]])
 return origin,axis
def audit(tag):
 root=T/tag if tag else Q
 entries=[]
 for slot,r in selected.items():
  q=baseline.get(r['row']['id'])
  if not q: continue
  for i,e in enumerate(eyes(r)):
   path=(root/q['job']/'lids' if not tag else root)/(q['label']+'-eye%02d.png'%(i+1))
   if not path.exists():continue
   im=Image.open(path).convert('RGB')
   bw,bh=im.width//4,im.height//3
   cw,ch=124,94;tile=Image.new("RGB",(cw*3+3,ch+23),(18,20,28))
   for idx,j in enumerate((0,4,9)):
    x,y=bw*(j%4),bh*(j//4)
    pic=im.crop((x,y,x+bw,y+bh))
    rat=min(cw/bw,ch/bh)
    pix=pic.resize((round(bw*rat),round(bh*rat)),Image.Resampling.LANCZOS)
    tile.paste(pix,((cw+1)*idx+(cw-pix.width)//2,(ch-pix.height)//2))
   ImageDraw.Draw(tile).text((8,ch+2),f"{slot} {q['label']}-{i+1} "+q['shader'].split('.')[0], font=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',15))
   entries.append(tile)
 for j in range(0,len(entries),32):
  out=Image.new('RGB',(4*entries[0].width,8*entries[0].height),(22,22,22))
  for i,tile in enumerate(entries[j:j+32]):out.paste(tile,((i%4)*tile.width,(i//4)*tile.height))
  out.save(T/f'baseline-{tag or "previous"}-{j//32}.png')
def grid(slots):
 for slot in slots:
  r=selected[slot];im=gallery(r)
  pic=Image.new('RGB',(1440,650),(25,25,28)); dr=ImageDraw.Draw(pic)
  for i,e in enumerate(eyes(r)):
   orig,axis=coords(r,e)
   print(slot,i+1,orig,axis)
   # A plot of the input samples in normalised eye coordinates x=-1.5..1.5, y=-1.25..1.25.
   mul=e['hi']/200
   ids=np.mgrid[:520,:600]
   xx=np.stack([(ids[1]-300)*mul,(ids[0]-260)*mul],axis=0)
   xy=np.linalg.inv(axis)@xx.reshape(2,-1)+orig[:,None]
   ix=xy.astype(int)
   pix=np.asarray(im)[ix[1].clip(0,im.height-1),ix[0].clip(0,im.width-1)].reshape((520,600,3))
   left=60+720*i;top=50
   pic.paste(Image.fromarray(pix),(left,top))
   f=ImageFont.truetype("C:/Windows/Fonts/consola.ttf",15)
   for step in range(-7,8):
    x=left+300+40*step
    for y in (top-20,top+525):dr.text((x-16,y),'%.1f'%(step*.2),font=f)
    if abs(step)<7:
     y=top+260+40*step
     for x in (left-45,left+607):dr.text((x,y-7),'%.1f'%(step*.2),font=f)
     for x in range(left+20,left+600,40): dr.ellipse((x-1,y-1,x+1,y+1),fill=(31,190,180))
   dr.text((left,600),f"{slot} {r['row']['label']} eye {i+1}",font=f)
  pic.save(T/f'grid-{slot}.png')
if __name__=='__main__':
 if len(sys.argv)>1:grid([int(v) for v in sys.argv[1:]])
 else:audit(None)

