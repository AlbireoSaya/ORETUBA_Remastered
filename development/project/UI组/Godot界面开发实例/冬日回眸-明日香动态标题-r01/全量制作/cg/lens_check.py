"""HIY11. Full 60 Hz checks on the spectacle temples, hands and basin.
The marked paths are original 1600 x 1200 image pixels, not frame pixels.
"""
import hashlib
import math
import numpy as np
from build import verified
from measure import prepare, samples

# Each centreline is expanded to an enclosing corridor. The conservative
# test includes every lattice vertex touching the strip on either side.
TRACES={
    'left_arm':(23,[(590,809),(594,820),(590,865),(586,890),(579,922),(578,950),
                    (596,982),(613,1005),(632,1030),(649,1051)]),
    'right_arm':(23,[(795,693),(825,707),(863,717),(894,727),(918,743),(939,764),(950,790),(962,815)]),
    'left_grip':(14,[(550,1092),(627,1042),(667,1015),(709,1125),(720,1182)]),
    'right_grip':(14,[(917,816),(1033,761),(1117,798),(1180,872),(1126,963),(1032,970)]),
    'basin':(14,[(754,1194),(1226,938),(1350,1142)]),
}
VARIANTS=('hiy11','hiy11a','hiy11b')


def line_mask(w,h,pts,radius):
    xs=[]
    for a,b in zip(pts,pts[1:]):
        length=math.ceil(math.dist(a,b))
        xs.append(np.linspace(a,b,length+1))
    track=np.vstack(xs)
    x,y=np.rint(track).astype(int).T
    delta=np.zeros((h+1,w+1),int)
    i0,i1=(x-radius).clip(0,w),(x+radius+1).clip(0,w)
    j0,j1=(y-radius).clip(0,h),(y+radius+1).clip(0,h)
    np.add.at(delta,(j0,i0),1)
    np.add.at(delta,(j0,i1),-1)
    np.add.at(delta,(j1,i0),-1)
    np.add.at(delta,(j1,i1),1)
    return (delta.cumsum(0).cumsum(1)>0)[:-1,:-1]


def sample_views(rows,review,items):
    for name in VARIANTS:
        k='cg:'+name
        assert rows[k]['eligible'] and review[k]['decision']=='ordinary' and review[k]['evidence']
        assert rows[k]['sha256']==items[k]['sha256'] and rows[k]['size']==[1600,1200]
    source={k:verified(rows['cg:'+k]) for k in VARIANTS}
    inputs={}
    for name,(rad,path) in TRACES.items():
        roi=line_mask(1600,1200,path,rad)
        y,x=np.where(roi)
        gy,gx=np.divmod(y,10)[0],np.divmod(x,10)[0]
        nodes=np.zeros((121,161),bool)
        for j in (0,1):
            for i in (0,1):
                nodes[gy+j,gx+i]=True
        inputs[name]=(nodes,{k:hashlib.sha256(im[roi].tobytes()).hexdigest() for k,im in source.items()})
    times=np.arange(721,dtype=float)/60.
    report={}
    for name in VARIANTS:
        card=items['cg:'+name]
        assert card['rect']==[0,0,800,600]
        _,basis,p=prepare(card)
        seq=np.concatenate(list(samples(times,p)),axis=1)
        ends=np.tile([[1,1,1,0,0,0,0],[-1,-1,-1,0,0,0,0]],(1,len(p)))
        factors=np.vstack([seq,ends]).astype('f')
        tests={}
        for label,(mask,digests) in inputs.items():
            subset=basis[:,:,mask]
            field=(factors@subset.reshape(len(factors[0]),-1)).reshape(len(factors),2,-1)
            # 800 x 600 chart units to the 1440 x 1080 viewport.
            peak=np.hypot(field[:-2,0],field[:-2,1]).max()*1.8
            span=np.linalg.norm(field[-1]-field[-2],axis=0).max()*1.8
            tests[label]=dict(original_sha256=digests[name],vertices=int(mask.sum()),
                              peak_px=round(float(peak),6),extreme_delta_px=round(float(span),6))
        report[name]=tests
    return dict(times='0..12s @ 60 Hz inclusive plus two forced breath poles',viewport=[1440,1080],
                traces=TRACES,results=report)


# Coordinates in the original, on the boundary of the palm and cheek.
# Each pair straddles the line, 6 source pixels apart horizontally.
CHEEK=[(457,251),(412,268),(407,293),(402,315),(392,335),(379,350),
       (362,370),(344,390),(326,409),(312,424)]


def trajectory(card,points):
    assert card['size']==[1600,1200] and card['rect']==[0,0,800,600]
    _,basis,params=prepare(card)
    seq=np.concatenate(list(samples(np.arange(721,dtype=float)/60.,params)),axis=1)
    poles=np.tile([[1,1,1,0,0,0,0],[-1,-1,-1,0,0,0,0]],(1,len(params)))
    scales=np.vstack([seq,poles]).astype('f')
    pos=np.asarray(points,dtype=float)/10.
    x,y=np.floor(pos).astype(int).T
    dx,dy=pos.T-[x,y]
    # _lattice uses a common top-left to bottom-right diagonal.
    weights=(basis[:,:,y,x]*(1-np.maximum(dx,dy))+
             basis[:,:,y,x+1]*np.maximum(0,dx-dy)+
             basis[:,:,y+1,x+1]*np.minimum(dx,dy)+
             basis[:,:,y+1,x]*np.maximum(0,dy-dx))
    return (scales@weights.reshape(scales.shape[1],-1)).reshape(len(scales),2,-1)*1.8


def main():
    import argparse
    import json
    from build import load_catalog,save,OUT,HERE,flat
    import supplemental as rules
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--phase01',action='store_true',help='Use the authorized isolated library snapshot.')
    args=parser.parse_args()
    rows,review=load_catalog()
    raw=(OUT/'index.json').read_bytes()
    items=json.loads(raw)['items']
    visual=rules.table(rules.VISUAL,'key')
    library=rules.signed_library(args.phase01)
    for name in (*VARIANTS,'asu69','asu69a'):
        k='cg:'+name
        assert rules.approved(rows[k],visual,library) and rows[k]['eligible'] is True
        assert review[k]['decision']=='ordinary' and review[k]['evidence']
        assert rows[k]['sha256']==items[k]['sha256'] and rows[k]['size']==[1600,1200]
    report=sample_views(rows,review,items)
    report['input']=hashlib.sha256(raw).hexdigest()
    report['sleeves']={}
    for name,values in report['results'].items():
        assert all(v['peak_px']==v['extreme_delta_px']==0 for v in values.values()),name
        # Beside the fixed upper right temple and on the companion's sleeve.
        points=[[737,630],[1140,330]]
        delta=trajectory(items['cg:'+name],points)
        ranges=np.ptp(delta[:-2,1],axis=0)
        assert ranges.min()>1 and np.corrcoef(delta[:-2,1].T)[0,1]<.95
        report['sleeves'][name]=dict(points=points,y_range_px=np.round(ranges,6).tolist())
    report['cheek']={}
    for name in ('asu69','asu69a'):
        k='cg:'+name
        source=verified(rows[k])
        # This rectangle includes the palm, fingers and lower cheek.
        tag=hashlib.sha256(source[240:495,308:521].tobytes()).hexdigest()
        points=[(x+dx,y) for x,y in CHEEK for dx in (-3,3)]
        delta=trajectory(items[k],points)
        mismatch=np.linalg.norm(delta[:,:,::2]-delta[:,:,1::2],axis=1)
        ranges=np.ptp(delta[:-2,1],axis=0)
        eyes=[len(a['eyes']) for a in items[k]['people']]
        assert eyes==([2,0] if name=='asu69' else [0,0])
        assert mismatch.max()<.5 and ranges.min()>2,(name,mismatch.max(),ranges.min())
        report['cheek'][name]=dict(original_sha256=tag,points=points,eyes=eyes,
            max_relative_px=round(float(mismatch.max()),6),min_y_range_px=round(float(ranges.min()),6))
    assert len({t['original_sha256'] for t in report['cheek'].values()})==1
    out=HERE/'spectacles.json'
    payload=(flat(report)+'\n').encode('utf8')
    if args.check:
        assert out.read_bytes()==payload
    else:
        save(out,payload)
    print('HIY11: 3 variants, 5 strips per image, 721 samples + 2 breath extremes; stationary')
    print('HIY11 sleeve range',report['sleeves']['hiy11'])
    print('ASU69 maximum finger/cheek displacement difference',report['cheek']['asu69']['max_relative_px'])


if __name__=='__main__':
    assert __debug__
    main()

