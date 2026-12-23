"""Locate an actual source pair for each connected off-box feature candidate."""
from marks import raw,np,roster,sha,read,S,T,SCALES,silhouette,boxes,bbox,scan,json_value,json
from itertools import combinations
from collections import Counter


def run():
    rows,profiles,manifest=roster()
    cuts,_=silhouette(rows)
    source=S/'project/motion/asset_map.json'
    assert sha(source)==manifest['project/motion/asset_map.json']
    table=read(source)
    prior=T/'speech/inspection/body/mark-regions.json'
    assert sha(prior)=='68d3006a0384ced8a2b502d2713d93a1805bb9adeab7af15133d22d0631d124a'
    groups=read(prior)['groups']
    records=[]
    with (S/'Windows/AsukaMotion.assets').open('rb') as stream:
        assert stream.read(8)==b'AWINGS01' and stream.read(32).hex()==table['identity']
        for n,old in enumerate(groups,1):
            ids=['portrait:'+k for k in old['ids']]
            bodies={k:{**profiles[k]['body'],'scale':SCALES.get(k,profiles[k]['body']['scale'])}for k in ids}
            rects={k:bbox(boxes(profiles[k],bodies[k]),bodies[k])for k in ids}
            areas=[r for r in rects.values() if r is not None]
            x,y=np.maximum([1,1],np.floor(np.min(areas,axis=0)[:2])-[176,126]).astype(int)
            x2,y2=np.minimum([1440,1080],np.ceil(np.max(areas,axis=0)[2:])+[176,106]).astype(int)
            raw.X,raw.Y=np.meshgrid(np.arange(x,x2,2),np.arange(y,y2,2))
            xg=raw.X[1,1:-1];yg=raw.Y[1:-1,1]
            regions={k:scan(raw.points(rows[k],bodies[k],table,stream)[0])for k in ids}
            zones=old['zones']
            scores=[]
            for a,b in combinations(ids,2):
                if tuple(sorted([a,b]))in cuts or rects[a] is None or rects[b] is None:continue
                p,l,h=regions[a];q,g,t=regions[b]
                d=((p-g<-54)|(p-t>54)|(q-l<-54)|(q-h>54))
                l0,t0=np.minimum(rects[a],rects[b])[:2]
                r0,b0=np.maximum(rects[a],rects[b])[2:]
                d[((xg>l0+.045*(r0-l0))&(xg<r0-.045*(r0-l0)))[None,:]&(
                   (yg>t0+.045*(b0-t0))&(yg<b0-.045*(b0-t0)))[:,None]]=False
                support=[int(d[(y0-y)//2-1:(y1-y)//2,(x0-x)//2-1:(x1-x)//2].sum())for size,x0,y0,x1,y1 in zones]
                if not any(support):continue
                scores.append(dict(ids=[a[9:],b[9:]],support=support))
            assert scores
            focus=[]
            for i,(_,x0,y0,x1,y1) in enumerate(zones):
                top=max(scores,key=lambda r:(r['support'][i],sum(r['support'])))
                assert top['support'][i]>0
                focus.append(dict(ids=top['ids'],box=[x0,y0,x1,y1],hits=top['support'][i],size=zones[i][0]))
            strongest=focus[0]
            score=max((q['hits']for q in focus),default=0)
            records.append(dict(n=n,group=old['group'],ids=strongest['ids'],box=strongest['box'],
                   hits=strongest['hits'],largest=score,zones=focus))
    return dict(count=len(records),groups=records)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(run(),default=json_value,ensure_ascii=False))
