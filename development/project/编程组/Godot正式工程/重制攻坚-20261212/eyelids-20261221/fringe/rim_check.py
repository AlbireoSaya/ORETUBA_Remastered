"""Use actual on-screen closures to compare colour steps along the former ink.
Locate the boundary once on the open image, then keep that ROI fixed."""
from inspect_eyes import *
def sample(tag,slot,n):
 r=selected[slot]
 folder=T.parent/'qa'/tag/'lids'
 sample=read(folder/'result.json')['samples']
 key,row=next((k,v)for k,v in sample.items() if v['id']==r['row']['id'])
 ox,oy,bw,bh=row['eyes'][n]['box']
 dx,dy,dw,dh,rw,rh=row['geometry']
 pix=np.array(Image.open(folder/f'{key}-eye0{n+1}.png').convert('RGB')).astype(float)
 images=pix.reshape(3,bh,4,bw,3).transpose(0,2,1,3,4).reshape(12,bh,bw,3)
 yy,xx=np.mgrid[oy:oy+bh,ox:ox+bw].astype(float)+.5
 tx=(xx-dx)*rw/dw;ty=(yy-dy)*rh/dh
 e=eyes(r)[n];org,axis=coords(r,e);pos=(np.dstack((tx,ty))-org)@axis.T
 x,y=pos.transpose(2,0,1)
 return images,x/e['hi'],y/e['hi'],tx,ty
def stats(tags):
 rows=[]
 for s in [546,547,550,552,1071]:
  for n in (0,1):
   samples=[sample(tag,s,n) for tag in tags]
   old,u,v,tx,ty=samples[0]
   e=eyes(selected[s])[n]
   low=np.interp(u*e['hi'],e['knots'],np.asarray(e['line'])[:,2])/e['hi']
   dark=(old[0,:,:,0]<180)&(np.abs(u)<.73)&(v>.11)&(abs(v-low)<.33)
   bottom=np.where(dark,np.arange(v.shape[0])[:,None],-1).max(axis=0)
   valid=(bottom>=5)&(bottom<v.shape[0]-7)
   base=old[9]
   yy=np.arange(v.shape[0])[:,None]-bottom
   skin=(base[:,:,0]>237)&(base[:,:,1]>162)&(base[:,:,1]-base[:,:,2]>8.)
   ring=(yy>=-1)&(yy<=4)&skin&np.roll(skin,1,0)&valid
   shade=(yy>=-7)&(yy<=4)&skin&np.roll(skin,1,0)&valid
   row=dict(slot=s,eye=n+1,columns=int(valid.sum()),pixels=int(ring.sum()),data={})
   assert row['pixels']>30
   for tag,(imgs,*_) in zip(tags,samples):
    assert np.array_equal(imgs[0],old[0])
    p=imgs[9]
    contrast=np.max(np.abs(p-np.roll(p,1,0)),axis=2)
    q=contrast[ring]
    ext=np.abs(imgs-old).max(axis=3)
    row['data'][tag]=dict(mean_step=round(float(q.mean()),3),p95=float(np.percentile(q,95)),maximum=int(q.max()),over3=int((q>3).sum()),over3_wide=int((contrast[shade]>3).sum()),all_phases_max_diff=int(ext.max()),changed_closed=int((ext[9]>0).sum()))
   rows.append(row)
 for tag in tags:
  print(tag,round(sum(q['data'][tag]['mean_step']*q['pixels']for q in rows)/sum(q['pixels']for q in rows),3),sum(q['data'][tag]['over3']for q in rows),sum(q['pixels'] for q in rows),max(q['data'][tag]['maximum'] for q in rows),max(q['data'][tag]['all_phases_max_diff']for q in rows))
 for q in rows:print(q['slot'],q['eye'],[q['data'][tag]['mean_step']for tag in tags],[q['data'][tag]['over3']for tag in tags])
 (T/('rim-'+'-'.join(tags)+'.json')).write_text(json.dumps(rows,indent=1),encoding='utf8')
if __name__=='__main__':stats(sys.argv[1:])
