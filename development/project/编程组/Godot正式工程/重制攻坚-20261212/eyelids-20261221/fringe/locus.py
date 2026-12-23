from build import *
def charts(slots,tag):
 for slot in slots:
  r=selected[slot];src=np.asarray(gallery(r))
  for n,e in enumerate(eyes(r)):
   pp,(a,b,c,d),info=fit_eye(r,n,e,src)
   orig=src[b:d,a:c].astype(float);lit=mix(orig,pp[:,:,:3],pp[:,:,3]/255.)
   ix,iy=np.nonzero(pp[:,:,3])
   x0,y0=max(0,iy.min()-5),max(0,ix.min()-6)
   x1,y1=min(c-a,iy.max()+6),min(d-b,ix.max()+6)
   size=min(9,680//(x1-x0))
   w,h=size*(x1-x0),size*(y1-y0)
   view=Image.new('RGB',((w+67)*2,h+40),(15,15,18));draw=ImageDraw.Draw(view)
   font=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',13)
   for k,img in enumerate([orig,lit]):
    pic=Image.fromarray(img[y0:y1,x0:x1].astype(np.uint8)).resize((w,h),Image.Resampling.NEAREST)
    ox=k*(w+67)+43;oy=29
    view.paste(pic,(ox,oy))
    for x in range(x0,x1,5):
     cx=ox+size*(x-x0)
     draw.text((cx-5,oy-22),str(x+a),font=font)
     for y in range(y0,y1,5):
      cy=oy+size*(y-y0)
      if x==x0:draw.text((ox-34,cy-6),str(y+b),font=font)
      draw.rectangle([cx,cy,cx+1,cy+1],fill=(57,189,159))
   view.save(T/f'loc-{tag}-{slot}-{n}.png')
if __name__=='__main__':charts(list(map(int,sys.argv[2:])),sys.argv[1])
