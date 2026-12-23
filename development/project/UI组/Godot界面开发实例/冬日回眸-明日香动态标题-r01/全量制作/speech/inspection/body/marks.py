"""Detect large off-box differences on raw approved expressions. Report candidates only."""
from expression_risk import boxes,raw,np,key,defaultdict,Counter,combinations,json,S,T,roster,read,sha,silhouette,json_value,SCALES


def bbox(rects,body):
    q=list(rects.values())
    if not q:return None
    pad=np.clip((body['neck'][1]-body['head'][1])*.14,6,40)*body['scale']
    return np.r_[np.min(q,axis=0)[:2]-pad,np.max(q,axis=0)[2:]+pad]


def scan(pic):
    lum=((pic[...,0]*.30+pic[...,1]*.59+pic[...,2]*.11)*(pic[...,3]/255)).astype('i2')
    p=[lum[i:i+lum.shape[0]-2,j:j+lum.shape[1]-2]for i in range(3)for j in range(3)]
    return p[4],np.minimum.reduce(p),np.maximum.reduce(p)


def clusters(signal,x,y):
    pixels=set(zip(*np.nonzero(signal)))
    findings=[]
    while pixels:
        current=pixels.pop()
        stack=[current]
        points=[current]
        while stack:
            v,u=stack.pop()
            for j in range(v-1,v+2):
                for i in range(u-1,u+2):
                    p=(j,i)
                    if p not in pixels:continue
                    pixels.remove(p)
                    stack.append(p)
                    points.append(p)
        if len(points)<7:continue
        a,b=np.array(points).T
        findings.append([len(points),int(x[b.min()]),int(y[a.min()]),int(x[b.max()]),int(y[a.max()])])
    return sorted(findings,reverse=True)


def run(wanted=None):
    rows,profiles,saved=roster()
    cuts,_=silhouette(rows)
    path=S/'project/motion/asset_map.json'
    assert sha(path)==saved['project/motion/asset_map.json']
    index=read(path)
    groups=defaultdict(list)
    bodies={}
    for k,row in rows.items():
        b=profiles[k]['body'].copy()
        if k in SCALES:b['scale']=SCALES[k]
        bodies[k]=b
        groups[key(row)].append(k)
    report=[]
    with (S/'Windows/AsukaMotion.assets').open('rb') as stream:
        assert stream.read(8)==b'AWINGS01' and stream.read(32).hex()==index['identity']
        for group,ids in groups.items():
            if len(ids)<2 or (wanted and group[3] not in wanted):continue
            rects={k:bbox(boxes(profiles[k],bodies[k]),bodies[k])for k in ids}
            areas=[r for r in rects.values() if r is not None]
            if not areas:continue
            x,y=np.maximum([1,1],np.floor(np.min(areas,axis=0)[:2])-[176,126]).astype(int)
            x2,y2=np.minimum([1440,1080],np.ceil(np.max(areas,axis=0)[2:])+[176,106]).astype(int)
            raw.X,raw.Y=np.meshgrid(np.arange(x,x2,2),np.arange(y,y2,2))
            xy=raw.X[1:-1,1:-1]
            yy=raw.Y[1:-1,1:-1]
            xgrid=xy[0];ygrid=yy[:,0]
            union=np.zeros(xy.shape,dtype=bool)
            regions={}
            for k in ids:
                data,_,_,_=raw.points(rows[k],bodies[k],index,stream)
                regions[k]=scan(data)
            candidates=[]
            for a,b in combinations(ids,2):
                if tuple(sorted([a,b]))in cuts or rects[a] is None or rects[b] is None:continue
                p,l,h=regions[a];q,g,t=regions[b]
                # A strong light/dark departure from all 9 nearby samples in the
                # other source is unlikely to be a lone antialiased edge.
                d=((p-g<-54)|(p-t>54)|(q-l<-54)|(q-h>54))
                l0,t0=np.minimum(rects[a],rects[b])[:2]
                r0,b0=np.maximum(rects[a],rects[b])[2:]
                permitted=((xgrid>l0+.045*(r0-l0))&(xgrid<r0-.045*(r0-l0)))[None,:]&(
                   (ygrid>t0+.045*(b0-t0))&(ygrid<b0-.045*(b0-t0)))[:,None]
                d[permitted]=False
                union|=d
                count=int(d.sum())
                if count>6:candidates.append([count,a[9:],b[9:]])
            groups_found=clusters(union,xgrid,ygrid)
            if groups_found:report.append(dict(group=group,ids=[k[9:]for k in ids],members=sorted(candidates,reverse=True),zones=groups_found))
    return dict(count=len(report),groups=report)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    import sys
    print(json.dumps(run(sys.argv[1:]),default=json_value,ensure_ascii=False))
