from build import *
def plots(slots,tag):
 tiles=[];font=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',14)
 for slot in slots:
  r=selected[slot];src=np.asarray(gallery(r))
  for n,e in enumerate(eyes(r)):
   pp,(a,b,c,d),info=fit_eye(r,n,e,src)
   orig=src[b:d,a:c].astype(float);lit=mix(orig,pp[:,:,:3],pp[:,:,3]/255.)
   origin,axis=coords(r,e)
   h=258;ww=268
   cy,cx=np.mgrid[:h,:ww]
   rel=np.dstack([(cx-134)/100,(cy-132)/100])
   world=rel*e['hi']@np.linalg.inv(axis.T)+origin
   tile=Image.new('RGB',(ww*2,290),(27,25,29));dr=ImageDraw.Draw(tile)
   for i,pix in enumerate((orig,lit)):
    q=np.array(Image.fromarray(pix.astype(np.uint8)))
    ix=np.floor(world-[a,b]).astype(int)
    im=q[np.clip(ix[:,:,1],0,q.shape[0]-1),np.clip(ix[:,:,0],0,q.shape[1]-1)]
    tile.paste(Image.fromarray(im),(i*ww,0))
    for x in range(-120,125,20):
     for y in range(-120,125,20):
      xx,yy=134+x+i*ww,132+y
      dr.rectangle([xx,yy,xx+1,yy+1],fill=(180,125,25)if not x or not y else(26,167,172))
   dr.text((12,h+5),f"{slot} {n} {r['row']['label']}",font=font)
   tiles.append(tile)
 for i in range(0,len(tiles),12):
  view=Image.new('RGB',(536*3,4*290))
  for j,tile in enumerate(tiles[i:i+12]):view.paste(tile,(536*(j%3),290*(j//3)))
  view.save(T/f'scan-{tag}-{i//12}.png')
if __name__=='__main__':plots(list(map(int,sys.argv[2:])),sys.argv[1])
