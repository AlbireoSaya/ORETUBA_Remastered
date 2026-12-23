"""Check each observed card, ordered phases and protected foreground samples.
Receipt digests include alpha. Pixel checks and the contact sheets are QA only."""
from inspect_eyes import *
def proof(tag,version,folder):
 runner=T.parent/'qa'/tag/'lids'
 report=read(runner/'result.json')
 assert report['ok'] and report['all_ages']
 spec=read(W.parent/'qa'/(tag+'.json'))
 assert report['pin']==spec['pck']
 names={v['id']:k for k,v in report['samples'].items()}
 merged=W.parent/'integration'/folder
 manifest=read(merged/'manifest.json')
 calibration=read(W/version/'cards.json')
 archive=(W/version/'project/motion/events/iris3.bin').read_bytes()
 for fn in ('soft_lids.gdshader','paired.gdshader'):
  rel='motion/events/'+fn
  assert manifest['files'][rel]==digest((W/version/'project'/rel).read_bytes())
 bundle=(merged/'project/motion/events/iris.bin').read_bytes()
 tiles=[];checks=[];skip=[]
 for slot,r in selected.items():
  pid=r['row']['id']
  if pid not in names:
   skip.append(slot);continue
  label=names[pid];row=report['samples'][label]
  if row.get('uid'):
   hits=[q['active'] for q in r['calls'] if q.get('active') and str(q['request']['use_id'])==str(row['uid']) and q['native']==pid]
   assert len(hits)==1 and hits[0]['sha']==row['source'] and hits[0]['id']==row['name'],label
  else:
   assert row['source']==r['row']['image']['sha256']
  assert row['phases_expected'][9][1]==1
  assert row['open']==row['return'] and row['r68']==row['p68'] and row['r17']==row['p17']
  if r['card'] in calibration:
   ref=calibration[r['card']]['iris_patch']
   region=ref['region']
   plate=archive[ref['offset']:ref['offset']+ref['bytes']]
   assert digest(plate)==ref['digest']
   # Confirm the exact region is in the actual integrated atlas.
   assert bundle.find(plate)>=0
   area=np.frombuffer(plate,np.uint8).reshape(region[3],region[2],4)
   alpha=area[:,:,3]; assert alpha.max()==255
   m=np.zeros(tuple(ref['size'][::-1]),np.uint8)
   x0,y0,wi,he=region;m[y0:y0+he,x0:x0+wi]=alpha
   padded=np.maximum.reduce([np.roll(m,(dy,dx),axis=(0,1)) for dx in (-1,0,1) for dy in (-1,0,1)])
  else:
   assert r['detail'].get('paired');padded=None
  assert len(row['eyes'])==len(eyes(r))
  for n,(eye,e) in enumerate(zip(row['eyes'],eyes(r))):
   origx,origy,bw,bh=eye['box']
   name=label+'-eye%02d.png'%(n+1)
   img=Image.open(runner/name).convert('RGBA')
   frame=np.array(img).reshape(3,bh,4,bw,4).transpose(0,2,1,3,4).reshape(12,bh,bw,4)
   assert [digest(x.tobytes())for x in frame]==eye['sha'],name
   assert not np.array_equal(frame[0],frame[9]),name
   assert np.array_equal(frame[2],frame[11]) and np.array_equal(frame[5],frame[10]),name
   dx,dy,dw,dh,rw,rh=row['geometry']
   yy,xx=np.mgrid[origy:origy+bh,origx:origx+bw].astype(float)+.5
   tx=(xx-dx)*rw/dw;ty=(yy-dy)*rh/dh
   oo,axis=coords(r,e);pos=(np.dstack([tx,ty])-oo)@axis.T
   x,y=pos[:,:,0],pos[:,:,1]
   upper=np.interp(x,e['knots'],np.array(e['line'])[:,0])
   hair=0;leaks=0
   if padded is not None:
    good=(tx>=0)&(ty>=0)&(tx<rw)&(ty<rh)
    mask=np.zeros_like(xx,dtype=bool)
    mask[good]=padded[ty[good].astype(int),tx[good].astype(int)]==0
    mask&=(np.abs(x)<e['hi']*1.14)&(y<upper)&(y>upper-2.7*e['weight'])&(frame[0,:,:,0]<175)
    hair=int(mask.sum())
    leaks=int((np.max(np.abs(frame.astype(int)-frame[:1]),axis=(0,3))[mask]>2).sum())
   checks.append(dict(slot=slot,name=name,shader=row['shader'],hair=hair,leaks=leaks))
   tw,th=113,100
   tile=Image.new('RGB',(5*(tw+1),th+18),(19,20,26))
   for xj,phase in enumerate((0,2,4,5,9)):
    pix=Image.fromarray(frame[phase,:,:,:3])
    sc=min(tw/bw,th/bh)
    pix=pix.resize((round(sc*bw),round(sc*bh)),Image.Resampling.LANCZOS)
    tile.paste(pix,((tw+1)*xj+(tw-pix.width)//2,(th-pix.height)//2))
   ImageDraw.Draw(tile).text((5,th),f'{slot} {label} {n+1}',font=ImageFont.truetype("C:/Windows/Fonts/consola.ttf",14))
   tiles.append(tile)
 for page in range(0,len(tiles),24):
  out=Image.new("RGB",(tile.width*3,tile.height*8))
  for k,q in enumerate(tiles[page:page+24]):out.paste(q,((k%3)*q.width,(k//3)*q.height))
  out.save(T/f'live-{tag}-{page//24}.png')
 info={'pck':report['pin'],'case':tag,'manifest':digest((merged/'manifest.json').read_bytes()),'observed':len(set(p['slot']for p in checks)),'eyes':len(checks),'protected':sum(p['hair'] for p in checks),'leaks':sum(p['leaks']for p in checks),'skip':skip}
 print(info)
 print([p for p in checks if p['leaks']][:12])
 (T/f'{tag}-receipt.json').write_text(json.dumps(dict(info,items=checks),ensure_ascii=False,indent=1),encoding='utf8')
if __name__=='__main__':proof(*sys.argv[1:])
