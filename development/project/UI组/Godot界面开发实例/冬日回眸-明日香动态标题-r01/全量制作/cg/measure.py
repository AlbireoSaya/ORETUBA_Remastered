"""Independent numerical reproduction of the 161 x 121 animated mesh.
No window, GPU, audio or media calls. Use alongside captured engine frames.
"""
import hashlib
import json
import math
from pathlib import Path
import argparse
import numpy as np
from anchors import OUT,HERE
from support import PINNED
from eyeline import distance

NX,NY=161,121
def ss(x):
    u=np.clip(x,0,1)
    return u*u*(3-2*u)

def profile(p,z):
    x,y,a,b,deg,g,c=z
    dx,dy=p[0]-x,p[1]-y
    vx,vy=math.cos(math.radians(deg)),math.sin(math.radians(deg))
    distance=np.sqrt(((vx*dx+vy*dy)/a)**2+((vx*dy-vy*dx)/b)**2)
    return g*(1-ss((distance-c)/(1-c)))

def prepare(card):
    x,y,w,h=card['rect']
    p=np.asarray(np.meshgrid(np.linspace(x,x+w,NX),np.linspace(y,y+h,NY)),dtype=np.float32)
    trim=ss(np.minimum(p-np.asarray([x,y])[:,None,None],
                      np.asarray([x+w,y+h])[:,None,None]-p)/np.asarray([63,65])[:,None,None])
    basis=[]; params=[]
    for a in card['people']:
        def key(part):
            f=np.zeros_like(p[0])
            for z in a[part]:f=np.maximum(f,profile(p,z))
            return f
        free=1-key('pin')
        for q,r,limit,band in a['cuts']:
            free*=ss((q*p[0]+r*p[1]-limit)/band)
        n=key('head')
        arm=key('arm')
        coat=key('coat')*(1-n)*(1-arm)
        sleeve=arm*(1-n)
        d=p-np.asarray(a['neck'])[:,None,None]
        ax,ay=a['axis']
        up=np.asarray([ax,ay])[:,None,None]/math.hypot(ax,ay)
        side=np.stack([-up[1],up[0]])
        bias=a['bias']
        spread=np.clip((d*side).sum(axis=0)/133.,-1,1)
        scale=a['gain']*trim*free
        locks=np.zeros_like(p)
        lag=np.zeros_like(p[0])
        peak=np.zeros_like(p[0])
        for z in a['lock']:
            f=profile(p,z)
            u,v=math.cos(math.radians(z[4])),math.sin(math.radians(z[4]))
            edge=(np.array([v,-u])*(-1 if v<-.0001 else 1))[:,None,None]
            sample=np.clip((u*(p[0]-z[0])+v*(p[1]-z[1]))/z[2],-1,1)
            mask=f>peak
            locks=np.where(mask,edge*f,locks)
            lag=np.where(mask,sample,lag)
            peak=np.maximum(peak,f)
        basis.extend([scale*coat*(up*(3.52+bias*spread)+side*spread*1.02),
                      scale*n*(up*2.65+side*.78*bias),
                      scale*(sleeve*(up*1.86+side*.27*bias)-locks*.34),
                      scale*(-side*1.7-up*1.10)*(n+.73*coat+.52*sleeve),
                      scale*n*np.stack((-d[1],d[0])),
                      scale*n*d,
                      scale*locks*1.65*(1.+lag*.28)])
        params.append([a['period'],a['phase'],a['roll']])
    return p,np.stack(basis).astype('f'),params


def samples(t,params):
    for i,(period,phase,roll) in enumerate(params):
        def pulse(t):
            v=t/period+phase+.018*np.sin(.73*t+5.47*phase)
            c=v%1
            y=ss(c/.363)*(1-ss((c-.412)/(.947-.412)))
            return (1.93*y-.91)*(.89+.075*np.sin(.411*t+3.88*phase))
        lead=pulse(t)
        neck=pulse(t-.124-.017*(i%5))
        sleeve=pulse(t-.24-.026*(i%5))
        sway=.26*np.sin(.714*t+math.tau*phase)-.14*pulse(t-.36-.026*(i%5))
        turn=math.radians(roll)*(.17*np.cos(.88*t+phase*math.tau)+.054*neck-.105*sway)
        breeze=.67*np.sin(1.85*t+phase*math.tau)+.22*np.sin(2.71*t+phase*4)-.18*sleeve
        yield np.stack([lead,neck,sleeve,sway,np.sin(turn),np.cos(turn)-1,breeze],1)


def measure(card):
    grid,basis,params=prepare(card)
    n=len(params)
    times=np.arange(0,12.01,.25)
    seq=np.concatenate(list(samples(times,params)),1)
    poles=np.tile([[1,1,1,0,0,0,0],[-1,-1,-1,0,0,0,0]],(1,n))
    tests=np.concatenate([seq,poles]).astype('f')
    field=(tests @ basis.reshape(len(basis),-1)).reshape((len(tests),2,NY,NX))
    total=grid[None,:,:,:]+field
    dx=np.diff(total,axis=-1)/(grid[0,0,1]-grid[0,0,0])
    dy=np.diff(total,axis=-2)/(grid[1,1,0]-grid[1,0,0])
    def det(u,v):return u[:,0]*v[:,1]-u[:,1]*v[:,0]
    a=det(dx[:,:,:-1,:],dy[:,:,:,1:])
    b=det(dx[:,:,1:,:],dy[:,:,:,:-1])
    edge=max(abs(field[:,0,:,[0,-1]]).max(),abs(field[:,1,[0,-1],:]).max())
    moved=np.hypot(field[:,0],field[:,1]).max(axis=0)
    span=np.ptp(field[:-2,1],axis=0)
    peaks=[]
    for i in range(n):
        sl=slice(7*i,7*i+7)
        own=(seq[:,sl].astype('f')@basis[sl,1].reshape(7,-1))
        own_span=np.ptp(own,axis=0)
        j=int(own_span.argmax())
        peaks.append([round(float(v),3) for v in [*grid.reshape((2,-1))[:,j],own_span[j],times[own[:,j].argmin()]]])
    report=dict(min_area=min(a.min(),b.min()),max_area=max(a.max(),b.max()),max_step=moved.max(),
              max_range=span.max(),still=(moved<.0001).mean(),edge=edge)
    return dict(**{k:round(float(v),6) for k,v in report.items()},actors=peaks), moved


def check_contacts(c,moved,key):
    # Include every vertex incident to a triangle that could cover these
    # 23-pixel squares. Zero at all such vertices implies zero inside.
    if key not in PINNED:
        return []
    w,h=c['size']
    z=min(1440/w,1080/h)
    sx,sy=w*z/(NX-1),h*z/(NY-1)
    ox,oy=(1440-w*z)*.5,(1080-h*z)*.5
    observed=[]
    for x,y in PINNED[key]:
        start_x=math.floor((x-11.5-ox)/sx)
        start_y=math.floor((y-11.5-oy)/sy)
        end_x=math.ceil((x+11.5-ox)/sx)
        end_y=math.ceil((y+11.5-oy)/sy)
        assert 0<=start_x<end_x<NX and 0<=start_y<end_y<NY
        delta=moved[start_y:end_y+1,start_x:end_x+1].max()
        observed.append([x,y,round(float(delta),7)])
    return observed


def eye_alignment(card):
    """Iris positions must belong to their own deformed head area."""
    distances=[]
    for i,p in enumerate(card['people']):
        for e in p['eyes']:
            a=e['angle']
            x,y=e['iris'][:2]
            point=np.array([x*math.cos(a)-y*math.sin(a),x*math.sin(a)+y*math.cos(a)])
            point=point*e['factor']/e.get('metric',[1.,1.])+e['origin']
            own=min(distance(point,z) for z in p['head'])
            assert own<.91 and all(distance(point,other['head'][0])>own
                   for j,other in enumerate(card['people']) if j!=i and other['head'])
            distances.append(own)
    return distances


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path,default=HERE/'geometry.json')
    args=parser.parse_args()
    raw=(OUT/'index.json').read_bytes()
    cards=json.loads(raw)['items']
    results={}; cache={}; invalid=[]; contacts={}; iris=[]
    def digest(p):
        return hashlib.sha256((OUT/p).read_bytes()).hexdigest()
    for key,c in cards.items():
        if c['mode']!='motion':
            assert c['mode']=='static' and not c['people']
            continue
        iris.extend(eye_alignment(c))
        unique=json.dumps([c['rect'],[{k:v for k,v in p.items() if k!='eyes'} for p in c['people']]],sort_keys=True)
        if unique not in cache:
            cache[unique]=measure(c)
        r,moved=cache[unique]
        checks=check_contacts(c,moved,key[3:])
        if checks:
            contacts[key]=checks
            if any(x[-1]>.00001 for x in checks):
                invalid.append([key,checks])
        results[key]=r
        if (r['min_area']<.16 or r['max_area']>2.0 or r['max_range']<.2 or r['edge']>.0001
            or min(z[2] for z in r['actors'])<.18):
            invalid.append([key,r])
    summary={'input':{p:digest(p) for p in ('paper.gdshader','stage.gd','surface.gd','index.json')},
             'times':'0 to 12 s inclusive, 0.25 s steps + forced shoulder/neck/sleeve -1 and +1',
             'moving_items':len(results),'unique_geometry':len(cache),'grid':[NX,NY],
             'triangles':(NX-1)*(NY-1)*2,'min_area':min(r['min_area'] for r in results.values()),
             'max_area':max(r['max_area'] for r in results.values()),'edge':max(r['edge'] for r in results.values()),
             'min_local_motion':min(r['max_range'] for r in results.values()),
             'max_local_motion':max(r['max_range'] for r in results.values()),
             'stationary_patches':sum(map(len,contacts.values())),
             'iris_count':len(iris),'max_eye_distance':round(max(iris),6),
             'min_unmoved_share':min(r['still'] for r in results.values()),'failures':len(invalid)}
    print(summary)
    if invalid: print(invalid[:10])
    report=json.dumps({'summary':summary,'items':results,'fixed':contacts},ensure_ascii=False,sort_keys=True,indent=2)+'\n'
    args.report.write_bytes(report.encode('utf8'))
    assert not invalid


if __name__=='__main__':
    assert __debug__
    main()

