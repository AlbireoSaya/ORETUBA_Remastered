"""Inspect the existing approved movement data on the 1440 x 1080 viewport.
Seven per-person basis vectors and phase functions come from the existing
numeric verifier. Eye colour changes do not alter the vertex stage.
"""
from __future__ import annotations
from evidence import pack,checked,fit,prepare,samples,eye_alignment,check_contacts,sha,dump,H,MASTER
import argparse
import hashlib
import json
import numpy as np

TICKS=np.unique(np.r_[np.arange(0,12.001,.2),.81,3.24])
TIMES=[round(t,3) for t in TICKS]+['high','low']


def probe(c):
    grid,basis,params=prepare(c)
    n=len(params)
    natural=np.concatenate(list(samples(TICKS,params)),axis=1)
    poles=np.tile([[1,1,1,0,0,0,0],[-1,-1,-1,0,0,0,0]],(1,n))
    tests=np.concatenate([natural,poles]).astype('f')
    offset,wh=fit(c)
    size=(wh/np.asarray(c['rect'][2:])).astype('f')
    unit=(wh/[160,120]).astype('f')
    basis=basis*size[None,:,None,None]
    field=(tests@basis.reshape(len(basis),-1)).reshape((len(tests),2,121,161))
    along=max(float(abs(field[:,1,:,[0,-1]]).max()),float(abs(field[:,0,[0,-1],:]).max()))
    normal=max(float(abs(field[:,0,:,[0,-1]]).max()),float(abs(field[:,1,[0,-1],:]).max()))
    moved=np.hypot(field[:,0],field[:,1]).max(axis=0)
    fx=np.diff(field,axis=3)/unit[0]
    fy=np.diff(field,axis=2)/unit[1]
    fx[:,0]+=1.
    fy[:,1]+=1.
    def metric(dx,dy):
        a,b,c,d=dx[:,0],dy[:,0],dx[:,1],dy[:,1]
        det=a*d-b*c
        # Exact principal stretches, per triangle, in screen units.
        longest=.5*(np.hypot(a+d,b-c)+np.hypot(a-d,b+c))
        shortest=det/longest
        def where(z,maximize):
            j=int(z.argmax() if maximize else z.argmin())
            ts,y,x=np.unravel_index(j,z.shape)
            xy=np.rint(offset+(np.array([x,y])+.5)*unit).astype(int)
            return [round(float(z[ts,y,x]),6),TIMES[ts],int(xy[0]),int(xy[1])]
        return min(1e9,float(det.min())),float(det.max()),where(longest,True),where(shortest,False)
    a=metric(fx[:,:,:-1,:],fy[:,:,:,1:])
    b=metric(fx[:,:,1:,:],fy[:,:,:,:-1])
    peak_slice=[]
    for i in range(n):
        idx=slice(7*i,7*i+7)
        local=(tests[:-2,idx]@basis[idx].reshape(7,-1)).reshape((-1,2,121,161))
        dx,dy=np.ptp(local,axis=0)
        total=np.hypot(dx,dy)
        y,x=np.unravel_index(int(total.argmax()),total.shape)
        hair=basis[7*i+6]
        peak_slice.append(dict(person=i,axis_span_px=[round(float(dx.max()),5),round(float(dy.max()),5)],
            peak_area=np.rint(offset+np.array([x,y])*unit).astype(int).tolist(),
            hair_gain_px=round(float(np.hypot(hair[0],hair[1]).max()),6)))
    out=dict(area=[round(min(a[0],b[0]),6),round(max(a[1],b[1]),6)],
        longest=max((a[2],b[2]),key=lambda q:q[0]),shortest=min((a[3],b[3]),key=lambda q:q[0]),
        edge_normal=round(normal,6),edge_tangent=round(along,6),
        peak_displacement=round(float(moved.max()),6),still_fraction=round(float((moved<.00001).mean()),6),artists=peak_slice)
    return out,moved


def run(save):
    rows,cards,_=pack()
    out=[];cache={}
    for q in rows:
        ref=q['id']
        c=cards[ref]
        if q['mode']=='static':
            assert not c['people']
            out.append(dict(n=q['n'],id=ref,mode='static'))
            continue
        distances=eye_alignment(c)
        assert len(distances)==q['eyes']
        desc=[c['size'],c['rect'],[{k:v for k,v in p.items() if k!='eyes'} for p in c['people']]]
        key=hashlib.sha256(json.dumps(desc,sort_keys=True).encode()).hexdigest()
        if key not in cache: cache[key]=probe(c)
        geometry,moved=cache[key]
        contacts=check_contacts(c,moved,ref[3:])
        out.append(dict(n=q['n'],id=ref,mode='motion',rig=key,
                        iris_count=len(distances),fixed=contacts,**geometry))
    encoded=dump(out)
    if save: print(checked(H/'mesh.jsonl',encoded))
    active=[q for q in out if q['mode']=='motion']
    print('active',len(active),'unique',len(cache),'margin normal',max(v['edge_normal'] for v in active))
    print('area',min(v['area'][0] for v in active),max(v['area'][1] for v in active))
    print('longest',sorted([(v['longest'],v['id']) for v in active],reverse=True)[:6])
    print('shortest',sorted([(v['shortest'],v['id']) for v in active])[:6])
    print('stationary',max(p[2] for v in active for p in v['fixed']))


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    run(cli.parse_args().write)

