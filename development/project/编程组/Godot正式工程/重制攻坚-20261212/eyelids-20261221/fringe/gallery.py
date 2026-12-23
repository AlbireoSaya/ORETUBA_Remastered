from build import *
def liveplot(tag,slots):
 for slot in slots:
  r=selected[slot];a=np.array(gallery(r));p,(x,y,w,h)=patch(r);origin=a[y:y+h,x:x+w]
  full=mix(origin.astype(float),p[:,:,:3],p[:,:,3]/255.).astype('uint8')
  ims=[origin,full]
  if slot==579:box=[90,100,211,185]
  else: box=[x-12,y-14,x+w+12,y+h+10]
  sx,sy,ex,ey=box
  multiple=8 if slot==579 else 5
  W0=(ex-sx)*multiple;h0=(ey-sy)*multiple;f=ImageFont.truetype("C:/Windows/Fonts/consola.ttf",13)
  out=Image.new('RGB',(W0+80,(h0+45)*2),(18,18,18));dr=ImageDraw.Draw(out)
  for j,im in enumerate(ims):
   ac=a.copy();ac[y:y+h,x:x+w]=im
   layer=Image.fromarray(ac).crop(box).resize((W0,h0),Image.Resampling.NEAREST)
   top=35+(h0+45)*j;left=50
   out.paste(layer,(left,top))
   for i in range(sx,ex,5):
    xx=(i-sx)*multiple+left
    dr.text((xx-6,top-20),str(i),font=f)
    for k in range(sy,ey,5):
     yy=(k-sy)*multiple+top
     dr.rectangle((xx,yy,xx+1,yy+1),fill=(45,194,141))
     if i==sx:dr.text((10,yy-5),str(k),font=f)
  out.save(T/f'chart-{slot}-{tag}.png')
if __name__=='__main__':liveplot(sys.argv[1],list(map(int,sys.argv[2:])))
