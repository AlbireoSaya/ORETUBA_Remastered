from chart import *
from PIL import ImageDraw
Q=json.loads((D.parent/'qa/base.json').read_bytes())
def live(r,i,job='base'):
 k=r['row']['id'];z=Q['reused'].get(k)
 if job=='base'and z:
  path=R/'临时/Wingless-Polish-20261221/qa'/z['job']/'lids';label=z['label']
 else:
  path=U.parent/'qa'/job/'lids';label=Q['tags'].get(k,r['row']['label'])
 a=path/f"{label}-eye{i+1:02d}.png"
 if not a.is_file():return []
 frame=Image.open(a).convert("RGB")
 w=frame.width//4;h=frame.height//3
 return [frame.crop((x*w,y*h,(x+1)*w,(y+1)*h))for y in range(3)for x in range(4)]
def make(images,job,nframes=3,ncol=4,nrow=12,size=(129,106)):
 grid=ncol*nrow;w,h=size;bw=w*nframes+42;bh=h+1
 for p in range(0,len(images),grid):
  out=Image.new('RGB',(ncol*bw,nrow*bh),'#172637');draw=ImageDraw.Draw(out)
  for z,(title,parts)in enumerate(images[p:p+grid]):
   x=z%ncol*bw;y=z//ncol*bh
   draw.text((x+2,y+10),title,fill='white')
   for n,img in enumerate(parts):
    scale=min(w/img.width,h/img.height)
    out.paste(img.resize((max(1,int(img.width*scale)),max(1,int(img.height*scale))),Image.Resampling.LANCZOS),(x+42+n*w,y))
  out.save(U/f'{job}-{p//grid}.jpg',quality=96,subsampling=0)
if __name__=='__main__':
 job=sys.argv[1];images=[];missing=[]
 for r in old:
  for i,e in enumerate(eyes(r)):
   f=live(r,i,job)
   if not f:missing.append(r["slot"])
   images.append((str(r['slot'])+'.'+str(i),[f[j]for j in [0,4,9]]if f else []))
 make(images,job)
 print(len(images),len(missing),sorted(set(missing)))
