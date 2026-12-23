from atlas import *
from PIL import ImageFont
def panel(slots,name,cell=330,nx=4):
 spec=[(r,i,e)for r in cases() if r['slot']in slots for i,e in enumerate(eyes(r)) if 'story'not in r]
 out=Image.new('RGB',(nx*cell,((len(spec)+nx-1)//nx)*cell),'#15283b')
 draw=ImageDraw.Draw(out)
 for n,(r,i,e)in enumerate(spec):
  x,y,w,h=box(r,e,4)
  s=min((cell-33)/w,(cell-35)/h)
  x0=(n%nx)*cell+30;y0=(n//nx)*cell+20
  im=Image.open(src(r)).convert('RGB').crop((x,y,x+w,y+h))
  out.paste(im.resize((round(w*s),round(h*s)),Image.Resampling.BICUBIC),(x0,y0))
  step=10 if s<5 else 5
  draw.text((x0-27,y0-20),f"{r['slot']}.{i}",fill='yellow')
  for a in range(x,x+w):
   if a%step==0:
    u=round(x0+(a-x)*s)
    draw.text((u-6,y0-12),str(a),fill='white')
    for b in range(y,y+h):
     if b%step==0:draw.point((u,round(y0+(b-y)*s)),'cyan')
  for a in range(y,y+h):
   if a%step==0:
    v=round(y0+(a-y)*s)
    draw.text((x0-25,v-6),str(a),fill='white')
 out.save(U/f'{name}.png')
if __name__=='__main__':panel(set(map(int,sys.argv[2:])),sys.argv[1])

