"""Find palette and shape differences beyond the earlier narrow near-face prescreen."""
from marks import *
from marks import raw
from measure import HERE,sha

def run():
    rows,profiles,issued=roster()
    path=S/'project/motion/asset_map.json'
    assert sha(path)==issued['project/motion/asset_map.json']
    table=read(path)
    G=T/'speech/inspection/body/mark-regions.json'
    assert sha(G)=='68d3006a0384ced8a2b502d2713d93a1805bb9adeab7af15133d22d0631d124a'
    registry=defaultdict(list)
    for k,r in rows.items():registry[key(r)].append(k)
    cuts,_=silhouette(rows)
    out=[]
    def features(im):
        alpha=im[...,3]
        gray=((im[...,0]*.30+im[...,1]*.59+im[...,2]*.11)*(alpha/255.)).astype('i2')
        return scan(im),alpha[1:-1,1:-1],scan(np.dstack([alpha]*3+[np.full_like(alpha,255)]))
    with (S/'Windows/AsukaMotion.assets').open('rb') as stream:
        assert stream.read(8)==b'AWINGS01' and stream.read(32).hex()==table['identity']
        for g,ids in registry.items():
            if len(ids)<2:continue
            bodies={k:{**profiles[k]['body'],'scale':SCALES.get(k,profiles[k]['body']['scale'])} for k in ids}
            rects={k:bbox(boxes(profiles[k],bodies[k]),bodies[k]) for k in ids}
            ids=[k for k in ids if rects[k] is not None]
            if not ids:continue
            L,U=np.maximum([1,1],np.min([rects[k]for k in ids],axis=0)[:2]-[365,216]).astype(int)
            R,B=np.minimum([1440,1080],np.max([rects[k]for k in ids],axis=0)[2:]+[365,246]).astype(int)
            raw.X,raw.Y=np.meshgrid(np.arange(L,R,3),np.arange(U,B,3))
            x,y=raw.X[1,1:-1],raw.Y[1:-1,1]
            ref={}
            for k in ids:
                vals=features(raw.points(rows[k],bodies[k],table,stream)[0])
                options=[a for a in ref if tuple(sorted([a,k])) not in cuts]
                if not options:
                    ref[k]=vals
                    continue
                a=options[0]
                (p,l,h),ap,(oa,li,hi)=ref[a];(q,g0,t),aq,(ob,lj,hj)=vals
                diff=((p-g0<-38)|(p-t>38)|(q-l<-38)|(q-h>38)|(oa-lj<-65)|(oa-hj>65)|(ob-li<-65)|(ob-hi>65))
                left,top=np.minimum(rects[k],rects[a])[:2]
                right,bottom=np.maximum(rects[k],rects[a])[2:]
                diff[((x>left+.035*(right-left))&(x<right-.035*(right-left)))[None,:]&
                     ((y>top+.035*(bottom-top))&(y<bottom-.035*(bottom-top)))[:,None]]=False
                items=clusters(diff,x,y)
                if items:out.append([a[9:],k[9:],items])
    return dict(pairs=out)
if __name__=='__main__':
    assert __debug__
    print(json.dumps(run(),ensure_ascii=False,default=json_value))
