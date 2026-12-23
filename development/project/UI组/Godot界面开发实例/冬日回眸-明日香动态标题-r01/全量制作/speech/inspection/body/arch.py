"""Compare the two truncated hair arches with issued full drawings in the same exact pose."""
from measure import roster,sha,read,S,ROOT,json_value
from PIL import Image
import io
import numpy as np
import json
from itertools import product

SAME=(('yuu02','yuu02c',304),('yuu02m','yuu02a',266))


def original(row,lookup):
    where,size,w,h,special,allowed=lookup['items'][row['file']]
    assert row['eligible'] and row['id'] in allowed and row['size']==[w,h] and not special
    with (S/'Windows/AsukaMotion.assets').open('rb') as fd:
        assert fd.read(8)==b'AWINGS01' and fd.read(32).hex()==lookup['identity']
        fd.seek(where)
        block=fd.read(size)
        assert sha(block)==row['sha256']
    with Image.open(io.BytesIO(block)) as im:
        return np.asarray(im)[:128].astype('f4')


def examine():
    rows,profiles,signed=roster()
    path=S/'project/motion/asset_map.json'
    assert sha(path)==signed['project/motion/asset_map.json']
    lookup=read(path)
    checked={}
    for dest,source,x0 in SAME:
        k='portrait:'+dest;ref='portrait:'+source
        assert all(rows[k][field]==rows[ref][field] for field in ('actor_id','outfit','pose_id','camera'))
        old=original(rows[k],lookup)
        new=original(rows[ref],lookup)
        assert rows[k]['size']==[2560,1440] and rows[ref]['size'][1]==1214
        a,b=profiles[k]['body'],profiles[ref]['body']
        pivot=np.array(a['pivot'])
        donor=np.array(b['pivot'])
        ratio=b['scale']/a['scale']
        nominal=pivot-donor*ratio
        x,y=np.meshgrid(np.arange(1110,1384),np.arange(0,16))
        hit=old[y,x].astype('f8')
        def score(params):
            dx,dy=params
            u=(x+.5-nominal[0]-dx)/ratio-.5
            v=(y+.5-nominal[1]-dy)/ratio-.5
            i,j=np.floor(u).astype(int),np.floor(v).astype(int)
            ux=(u-i)[:,:,None];vy=(v-j)[:,:,None]
            projected=((1-ux)*new[j,i]+ux*new[j,i+1])*(1-vy)+((1-ux)*new[j+1,i]+ux*new[j+1,i+1])*vy
            delta=np.abs(hit-projected)
            ink=(hit[...,3]>220)&(projected[...,3]>220)
            return [round(float(delta[:,:,3].mean()),6),round(float(delta[ink,:3].mean()),6),int(ink.sum()),list(params)]
        exact=score((0.,0.))
        grid=sorted(score(pair) for pair in product(np.arange(-1.5,1.51,.25),repeat=2))
        front=new[:24,:,3]
        cols=np.where(front>0)[1]
        assert min(cols)>=x0 and max(cols)<x0+218
        mid_x=np.nonzero(old[0,:,3]>=25)[0]
        gap=int(np.max(np.diff(mid_x))-1)
        assert gap>125 and len(np.nonzero(new[6,:,3]>=25)[0])>60
        assert np.sum(old[:10,1200:1310,3])==0
        checked[k]=dict(ref=ref,identity=rows[k]['sha256'],donor=rows[ref]['sha256'],
              ratio=ratio,anchor=nominal,projected_left=x0*ratio+nominal[0],
              projected_top=nominal[1],bottom_overlap=nominal[1]+24*ratio,visible=gap,
              donor_region=[x0,0,218,24],bounds=[min(cols),max(cols)],nominal=exact,best=grid[0],
              close=grid[:3],worst=grid[-1])
    return checked

if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(examine(),ensure_ascii=False,default=json_value))
