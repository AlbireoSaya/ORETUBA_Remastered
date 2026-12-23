"""Check hand/sleeve classification on all same-pose raw inputs; never save or alter pixels."""
from collections import defaultdict
from itertools import combinations
import io,json,os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from PIL import Image
import numpy as np
from measure import S,sha,read,roster,json_value,scalar
from sight_plan import key

X,Y=np.meshgrid(np.arange(3,1440,6),np.arange(3,1080,6))


def points(row,body,table,stream):
    z=body['scale']
    px,py=body['pivot']
    ix=np.floor((X-720)/z+px).astype('i4')
    iy=np.floor((Y-1081)/z+py).astype('i4')
    out=np.zeros((X.size,4),dtype='u1')
    for part in row.get('parts',[row]):
        rec=table['items'][part['file']]
        assert part['eligible'] and part['id'] in rec[5] and rec[2:4]==part['size']
        if rec[4]:block=(S/'project'/rec[4][6:]).read_bytes()
        else:
            stream.seek(rec[0]);block=stream.read(rec[1])
        assert sha(block)==part['sha256']
        ox,oy=part.get('offset',[0,0])
        # Lookup the exact authorized base sample. The real replacement wins
        # at all points inside its rectangle, including fully transparent ones.
        with Image.open(io.BytesIO(block)) as im:
            assert im.mode=='RGBA'
            t=np.asarray(im)
            yy,xx=np.nonzero((ix>=ox)&(ix<ox+rec[2])&(iy>=oy)&(iy<oy+rec[3]))
            out[yy*X.shape[1]+xx]=t[iy[yy,xx]-oy,ix[yy,xx]-ox]
    sample=out.reshape(X.shape+(4,)).astype('i2')
    region=iy>=body['neck'][1]+6/z
    alpha=sample[:,:,3]
    lo=np.minimum.reduce([alpha[1:-1,1:-1],alpha[2:,1:-1],alpha[:-2,1:-1],alpha[1:-1,:-2],alpha[1:-1,2:]])
    hi=np.maximum.reduce([alpha[1:-1,1:-1],alpha[2:,1:-1],alpha[:-2,1:-1],alpha[1:-1,:-2],alpha[1:-1,2:]])
    return sample,region,lo,hi


def check():
    rows,profiles,issued=roster()
    source=S/'project/motion/asset_map.json'
    assert sha(source)==issued['project/motion/asset_map.json']
    table=read(source)
    cohorts=defaultdict(list)
    for k,r in rows.items():cohorts[key(r)].append(k)
    stats=[]
    with (S/'Windows/AsukaMotion.assets').open('rb') as stream:
        assert stream.read(8)==b'AWINGS01' and stream.read(32).hex()==table['identity']
        for signature,ids in cohorts.items():
            if len(ids)<2:continue
            samples={k:points(rows[k],profiles[k]['body'],table,stream) for k in ids}
            for a,b in combinations(ids,2):
                l,ll,la,lb=samples[a]
                r,rr,ra,rb=samples[b]
                lower=ll&rr
                mask=((l[:,:,3]>=192)|(r[:,:,3]>=192))&lower
                both=((l[:,:,3]>=192)&(r[:,:,3]>=192))&lower
                gradient=np.abs(l[:,:,:3]-r[:,:,:3]).max(axis=2)
                bright=both&(gradient>60)
                silhouette=((la>192)&(rb<64))|((ra>192)&(lb<64))
                near=silhouette&lower[1:-1,1:-1]
                high_y,high_x=np.nonzero(near)
                point=[int(X[y+1,x+1]) for x,y in zip(high_x[:1],high_y[:1])]+[int(Y[y+1,x+1]) for x,y in zip(high_x[:1],high_y[:1])]
                assert mask.any() and both.any()
                stats.append([a[9:],b[9:],int(mask.sum()),int(bright.sum()),scalar(bright.sum()/mask.sum()),
                              int(near.sum()),int(silhouette.sum()),point])
    assert len(cohorts)==341
    return dict(groups=len(cohorts),included=sum(len(ids) for ids in cohorts.values()if len(ids)>1),
                fields=['first','second','below_neck','color_samples','color_fraction','body_shape','all_shape','location'],pairs=stats)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(check(),default=json_value))
