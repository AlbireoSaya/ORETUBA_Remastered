from build import *
def display(tag,slots):
 cases=read(T.parent/f'qa/{tag}/lids/result.json')['samples']
 for s in slots:
  r=selected[s]; k=next(k for k,v in cases.items()if v['id']==r['row']['id']); q=cases[k]
  for n,e in enumerate(eyes(r)):
   ox,oy,bw,bh=q['eyes'][n]['box']
   img=np.array(Image.open(T.parent/f'qa/{tag}/lids/{k}-eye0{n+1}.png')).astype(float)
   dx,dy,dw,dh,rw,rh=q['geometry']
   frame=img[bh*2:bh*3,bw:2*bw,:3]
   open_=img[:bh,:bw,:3]
   raw=np.array(gallery(r)).astype(float)
   pp,(a,b,c,d),info=fit_eye(r,n,e,raw)
   u,v,ink,lo,top,fl=info
   yt,xt=np.mgrid[oy:oy+bh,ox:ox+bw]+.5
   xc=(xt-dx)*rw/dw;yc=(yt-dy)*rh/dh
   osx,osy=xc.astype(int),yc.astype(int)
   aa,bb=np.clip(osy-b,0,d-b-1),np.clip(osx-a,0,c-a-1)
   guard=(pp[aa,bb,3]>160)&(osx>=a)&(osx<c)&(osy>=b)&(osy<d)
   ref=(np.asarray(e['skin'])*255)
   views=[frame,128+(frame-ref)*9.,128+(open_-ref)*9.,128+(frame-open_)*9.,128+(frame-ref)*9.]
   views[-1][guard,1]=255
   out=Image.new('RGB',(bw*6,bh*4),(12,10,16))
   dr=ImageDraw.Draw(out)
   for i,view in enumerate(views):
    out.paste(Image.fromarray(np.clip(view,0,255).astype(np.uint8)).resize((bw*2,bh*2),Image.Resampling.NEAREST),((i%3)*bw*2,(i//3)*bh*2))
   out.save(T/f'quality-{tag}-{s}-{n}.png')
if __name__=='__main__':display(sys.argv[1],list(map(int,sys.argv[2:])))
