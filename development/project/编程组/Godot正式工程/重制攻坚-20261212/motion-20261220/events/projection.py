"""Project calibrated, full-sheet coordinates onto each verified formal display texture."""
import math
import numpy as np
from PIL import Image
import json
from measure import OUT, checked, encode, inventory, require, sha, write_new, raster, boxes

MEASURE='b2a298dfede08894d57e247fe43775e8a354b0fe30f29276f18475aa68f01eed'

def window(orig,shown,uv):
    x,y,rx,ry=uv
    area=(max(0.,x-rx),max(0.,y-ry),min(1.,x+rx),min(1.,y+ry))
    record={'uv':[round(t,6)for t in uv],'inside':0.<=x<=1. and 0.<=y<=1.}
    if area[2]<=area[0] or area[3]<=area[1]:
        return record
    def sample(image):
        box=tuple(k*s for k,s in zip(area,image.size*2))
        return np.asarray(image.resize((48,32),Image.Resampling.BILINEAR,box=box),np.float32)
    left,right=sample(orig),sample(shown)
    diff=np.abs(left-right)
    scores=[(float(np.mean(np.abs(left[2:-2,2:-2]-right[2+y:30+y,2+x:46+x]))),x,y)
            for y in range(-2,3) for x in range(-2,3)]
    best=min(scores,key=lambda t:(round(t[0],3),t[1]**2+t[2]**2))
    record.update(mae=round(float(diff.mean()),4),p95=round(float(np.percentile(diff,95)),2),
                  shift=[best[1],best[2]],gain=round(scores[12][0]-best[0],4))
    return record

def project(card,orig,shown,prior):
    x,y,w,h=card['rect']
    mode='full'
    error=prior['sheet']
    if 'crop_trial' in prior:
        require(card['size']==[1920,1080] and shown.width*3==shown.height*4,'unproven projection')
        # The approved widescreen master has a central 1440x1080 drawing.
        # Do not extend the viewport, distort UV, recrop or replace the actual texture.
        require(prior['crop_trial']*3 < min(prior['sheet'],prior['crop_formal']),'ambiguous crop')
        x+=w*.125
        w*=.75
        orig=orig.crop((240,0,1680,1080))
        error=prior['crop_trial']
        mode='center75'
    measured=dict(card,rect=[x,y,w,h])
    joints=[]
    for actor in card['people']:
        px,py=actor['neck']
        joints.append(window(orig,shown,((px-x)/w,(py-y)/h,.10,.13)))
        for region in actor.get("head",[]):
            ox,oy,rx,ry=region[:4]
            joints.append(window(orig,shown,((ox-x)/w,(oy-y)/h,rx/w,ry/h)))
    eyes=[window(orig,shown,uv)for uv in boxes(measured)]
    return dict(id=prior['id'],project=mode,rect=measured['rect'],sheet=error,eyes=eyes,poses=joints)

def main():
    baseline=json.loads(checked(OUT/'measure01.json',MEASURE))
    cards,pairs,gallery,story,skips=inventory()
    require((gallery,story,skips)==(baseline['gallery'],baseline['story'],baseline['skipped']),'replay drift')
    out={}
    for (h1,h2),(rid,one,two,size) in sorted(pairs.items()):
        uid=h1+'/'+h2
        prior=baseline['comparisons'][uid]
        original,alpha=raster(one,h1,cards[rid]['size'])
        shown,beta=raster(two,h2,size)
        require(prior['opaque'] and alpha and beta and rid==prior['id'],'opacity')
        out[uid]=project(cards[rid],original,shown,prior)
    data=encode(dict(schema='wingless-events-projection/1',measure_sha256=MEASURE,pairs=out))
    write_new(OUT/'projection01.json',data)
    print('projected',len(out),sha(data))

if __name__=='__main__':
    main()
