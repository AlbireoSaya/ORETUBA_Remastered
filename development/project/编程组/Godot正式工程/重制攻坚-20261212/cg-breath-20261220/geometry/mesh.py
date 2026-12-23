"""CPU reconstruction of the event meshes. Float64 model, no pixel assets."""
from math import cos, sin, radians, pi
import numpy as np

X,Y=np.meshgrid(np.arange(161)/160,np.arange(121)/120)
UV=np.stack((X.ravel(),Y.ravel()),axis=1)
I=np.arange(len(UV)).reshape(121,161)[:-1,:-1].ravel()
TRI=np.vstack((np.c_[I,I+1,I+162],np.c_[I,I+162,I+161]))
RATES=(12,24,30)
SAMPLE_TICKS=np.unique(np.concatenate([np.arange(12*h+1)*(120//h) for h in RATES]))
SAMPLE=SAMPLE_TICKS/120
ZONE=('head','coat','arm','lock','pin')
PAPER='2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd'
def length(q): return np.hypot(q[...,0],q[...,1])
def unit(p):
    a=np.asarray(p['axis'])
    return a/length(a)
def smooth(a,b,x):
    v=np.clip((x-a)/(np.asarray(b)-a),0,1)
    return v*v*(3-2*v)
def perp(q): return np.stack((-q[...,1],q[...,0]),axis=-1)
def xy(q,z):
    c,s=cos(radians(z[4])),sin(radians(z[4]))
    return (q-z[:2])@np.array([[c,-s],[s,c]])/z[2:4]
def clock(p,i,t,manual=None):
    phase=p['phase']
    def lift(u):
        c=np.mod(u/p['period']+phase+.018*np.sin(.73*u+5.47*phase),1.)
        h=smooth(0,.363,c)*(1.-smooth(.412,.947,c))
        return (1.93*h-.91)*(.89+.075*np.sin(.411*u+3.88*phase))
    angle=2*pi*phase
    lead=lift(t)
    lag=.240+.026*(i%5)
    neck=lift(t-.124-.017*(i%5))
    arm=lift(t-lag)
    sway=.26*np.sin(.714*t+angle)-.14*lift(t-lag-.12)
    turn=.17*np.cos(.88*t+angle)+.054*neck-.105*sway
    breeze=.67*np.sin(t*1.85+angle)+.22*np.sin(t*2.71+phase*4)-.18*arm
    if manual is not None:
        lead=neck=arm=manual
        sway=turn=breeze=np.zeros_like(lead)
    roll=radians(p['roll'])*turn
    return np.array([lead,neck,arm,sway,breeze,np.sin(roll),np.cos(roll)-1]),roll
def blink(p,i,t):
    period=4.83+p['phase']*.91+.33*(i%3)
    age=np.mod(t-1.02-1.16*i-p['phase']*.37,2*period)
    def lid(v):return smooth(0,.126,v)*(1.-smooth(.182,.420,v))
    return np.maximum(lid(age),lid(age-period+.42))
def pulses(people,paper,t,manual=None):
    # Manual breath clamps lead, neck and arm to the same scalar, zeroing gesture harmonics.
    w=[];amp=[]
    for i,p in enumerate(people):
        vec,roll=clock(p,i,t,manual)
        w.append(vec)
        # max |lift| = .98430 in normal play, <= 1 including the forced end stops.
        sway=.26+.14
        bound=abs(radians(p['roll']))*(.17+.054+.105*sway)
        amp.extend([1,1,1,sway,1.07,bound,bound**2/2])
        if i==0: roll0=roll; bound0=bound
    if paper:
        w.append(np.array([np.sin(.33*roll0),np.cos(.33*roll0)-1]))
        amp.extend([.33*bound0,(.33*bound0)**2/2])
    return np.vstack(w),np.array(amp)
def actor(q,p):
    # Spatial coefficients for lead, neck, arm, sway, breeze and both rotation terms.
    parts={};hair=np.zeros_like(q);loose=np.zeros(len(q));delay=loose.copy()
    for part in ZONE:
        m=np.zeros(len(q))
        for zone in p[part]:
            v=xy(q,zone)
            f=zone[5]*(1-smooth(zone[6],1,length(v)))
            if part=='lock':
                sel=f>loose
                u=radians(zone[4]); n=np.array([sin(u),-cos(u)])
                if n[0]<-.0001:n*=-1
                hair[sel]=n*f[sel,None]
                delay[sel]=np.clip(v[sel,0],-1,1)
                loose[sel]=f[sel]
            m=np.maximum(m,f)
        parts[part]=m
    h=parts['head']
    sleeve=parts['arm']*(1-h)
    coat=parts['coat']*(1-h)*(1-parts['arm'])
    allow=(1-parts['pin'])*(h+parts['coat']+parts['arm']+loose>.00001)
    for nx,ny,lo,w in p['cuts']:
        allow*=smooth(lo,lo+w,q@[nx,ny])
    up=unit(p); side=perp(up)
    a=q-p['neck'];bias=p['bias']
    spread=np.clip((a@side)/133,-1,1)
    lift=up*(3.52+bias*spread)[:,None]+side*(1.02*spread[:,None])
    basis=np.stack((lift*coat[:,None],
                    (up*2.65+side*.78*bias)*h[:,None],
                    (up*1.86+side*.27*bias)*sleeve[:,None]-.34*hair,
                    (-side*1.7-up*1.10)*(h+.73*coat+.52*sleeve)[:,None],
                    1.65*(1+.28*delay[:,None])*hair,
                    perp(a)*h[:,None],a*h[:,None]),axis=-1)
    return basis*(p['gain']*allow[:,None,None])
def old_basis(q,rect,people,paper):
    basis=np.concatenate([actor(q,p) for p in people],axis=-1)
    if paper:
        # YY_02 card alone blends a rigid paper-and-fingers transform.
        tube=np.maximum(abs(q-[266,182.5])-[116,38.5],0)
        grip=np.maximum(abs(q-[263,176])-[91,56],0)
        f=np.maximum(1-smooth(3,43,length(tube)),1-smooth(3,46,length(grip)))
        f*=1-smooth(383,421,q[:,0])
        f*=1-smooth(345,389,q[:,0])*(1-smooth(122,151,q[:,1]))
        pivot=np.array([[290.,175.]])
        basis*=1-f[:,None,None]
        basis[:,:,:7]+=f[:,None,None]*actor(pivot,people[0])*np.array([.07,.90])[None,:,None]
        radius=q-pivot
        basis=np.concatenate((basis,np.stack([perp(radius),radius],axis=-1)*f[:,None,None]),axis=-1)
    edge=np.minimum(UV,1-UV)*rect[2:]
    return basis*smooth(0,[63,65],edge)[:,:,None]
def near_triangle(z):
    # Minimum distance of the origin to each closed triangle, in normalized ellipse space.
    a=z;b=np.roll(z,-1,axis=1);v=b-a
    cross=v[:,:,0]*a[:,:,1]-v[:,:,1]*a[:,:,0]
    inside=(np.min(cross,axis=1)>=0)|(np.max(cross,axis=1)<=0)
    mu=np.clip(-np.sum(a*v,axis=2)/np.sum(v*v,axis=2),0,1)
    gap=np.min(length(a+v*mu[:,:,None]),axis=1)
    return np.where(inside,0,gap)
def restrictions(key):
    # Enclose annotated screen rectangles, including a vertical registration guard.
    boxes={'cg:cg_ai_02':[278,271,414,445],'cg:e_ai_02':[242,271,416,445],
           'cg:ai_07':[280,142,479,312],'cg:yy_02':[120,90,410,275]}
    return boxes.get(key)
def check_support(q,people,p,key,tri):
    # Culling is at vertices. Test the *union of all incident triangles*, including
    # each edge and interior, then require a common convex coat ellipse per face.
    v=q[tri]; ok=np.zeros(len(v),bool);max_gauge=np.full(len(v),np.inf)
    for z in p['coat']:
        gauge=np.max(length(xy(v,z)),axis=1)
        ok|=gauge<=.76
        max_gauge=np.minimum(max_gauge,gauge)
    assert ok.all(),(key,'coat',max_gauge.max())
    min_clear=1e9
    for person in people:
        for part in ['head','lock','pin','arm']:
            for z in person[part]:
                d=near_triangle(xy(v,z))
                min_clear=min(min_clear,(d.min()-1)*min(z[2],z[3]))
                assert d.min()>1,(key,part,d.min())
        for eye in person['eyes']:
            span=max(abs(eye['lo']),abs(eye['hi']))*eye['factor']
            d=near_triangle(v-eye['origin'])-max(22,1.45*span)
            min_clear=min(min_clear,d.min())
            assert d.min()>0,(key,'eye',d.min())
    for nx,ny,lo,w in p['cuts']:
        d=(v@[nx,ny]-lo-w)/np.hypot(nx,ny)
        min_clear=min(min_clear,d.min())
        assert d.min()>0,(key,'cut',d.min())
    box=restrictions(key)
    if box:
        assert np.all((v[:,:,0].max(1)<box[0])|(v[:,:,1].max(1)<box[1])|
                      (v[:,:,0].min(1)>box[2])|(v[:,:,1].min(1)>box[3])),(key,'annotation')
    return float(max_gauge.max()),float(min_clear)
def new_basis(q,people,zones,key):
    base=np.zeros((len(q),2,len(people)))
    counts=np.zeros(len(TRI),int); info=[]
    for i,(person,(x,y,r)) in enumerate(zip(people,zones,strict=True)):
        if not r:
            info.append(None);continue
        f=np.maximum(0,1-np.sum((q-[x,y])**2,axis=1)/r**2)
        base[:,:,i]=unit(person)*(min(.1,.003*r)*f[:,None]**3)
        # Include nearly tangent vertices also, in case float32 moves one ulp inward.
        selected=(np.sum((q-[x,y])**2,axis=1)<=r*r+.05)
        incident=selected[TRI].any(axis=1);faces=TRI[incident]
        assert np.any(f>0) and not np.any(selected&(np.minimum(UV,1-UV)==0).any(1))
        counts+=incident
        gauge,clear=check_support(q,people,person,key,faces)
        v=q[faces.ravel()]
        info.append(dict(core=[x,y,r],outer_bbox=[*v.min(0),*v.max(0)],max_coat=gauge,
                         clearance_lb=clear,vertices=int((f>1e-9).sum()),protected_triangles=len(faces)))
    assert counts.max()<=1,(key,'overlap')
    return base,info
def screen(size,rect):
    pixels=np.asarray(size)*min(1440/size[0],1080/size[1])
    return pixels/rect[2:]
def project(basis,scale,people=None):
    q=basis*np.asarray(scale)[None,:,None]
    if people is not None:
        axes=np.array([unit(p) for p in people])
        q*=np.minimum(1,2.2/np.maximum(.001,length(axes*scale)))
    return q
def gradient(basis,rect,amp,pixel_scale=(1,1)):
    # First face edges are (00->10,10->11), second (01->11,00->01).
    dx=(basis[I+1]-basis[I])*(160/(rect[2]*pixel_scale[0]))
    dy=(basis[I+161]-basis[I])*(120/(rect[3]*pixel_scale[1]))
    dx2=(basis[I+162]-basis[I+161])*(160/(rect[2]*pixel_scale[0]))
    dy2=(basis[I+162]-basis[I+1])*(120/(rect[3]*pixel_scale[1]))
    def bound(a,b):
        return np.sqrt(np.sum((np.abs(a)@amp)**2+(np.abs(b)@amp)**2,axis=-1))
    return float(max(bound(dx,dy2).max(),bound(dx2,dy).max()))
def slices(q,people):
    areas={k:np.zeros(len(q),bool) for k in ZONE+('eye',)}
    interior=np.zeros(len(q),bool)
    for p in people:
        for part in ZONE:
            for z in p[part]:
                d=length(xy(q,z));areas[part]|=d<=1
                if part!='pin':interior|=d<=.76
        for eye in p['eyes']:
            span=max(abs(eye['lo']),abs(eye['hi']))*eye['factor']
            areas['eye']|=length(q-eye['origin'])<=max(22,1.45*span)
    areas['periphery']=~interior
    areas['outside']=~np.logical_or.reduce([areas[k] for k in ('head','arm','coat','lock')])
    return areas
def extremes(basis,weights,scale):
    # Actual nominal-clock witness over all vertices, all three rates. Avoid N*K*T intermediates.
    chosen=np.flatnonzero(np.any(basis!=0,axis=(1,2)))
    peak=np.zeros(len(basis));out=np.zeros((len(RATES),2))
    masks=[(SAMPLE_TICKS%(120//h))==0 for h in RATES]
    for k in range(0,len(chosen),960):
        ix=chosen[k:k+960]
        x=np.square(basis[ix,0,:]@weights);y=np.square(basis[ix,1,:]@weights)
        mag=x+y
        peak[ix]=np.sqrt(mag.max(1))
        m=mag.max(0);s=(scale[0]**2*x+scale[1]**2*y).max(0)
        for i,mask in enumerate(masks):
            out[i]=np.maximum(out[i],[m[mask].max(),s[mask].max()])
    return peak,np.sqrt(out)
def evaluate(key,card,rect,zones):
    people=card['people'];paper=card['sha256']==PAPER
    q=rect[:2]+UV*rect[2:]
    old=old_basis(q,rect,people,paper);new,info=new_basis(q,people,zones,key)
    op,oa=pulses(people,paper,SAMPLE)
    npulse=np.array([np.sin(2*pi*(SAMPLE/(p['period']+1.1)+p['phase'])) for p in people])
    na=np.ones(len(people));manual=np.array([-1.,0.,1.])
    om,_=pulses(people,paper,np.zeros(3),manual)
    areas=slices(q,people)
    blink_status=[]
    for i,p in enumerate(people):
        if not p['eyes']:continue
        blink_status.append([int((blink(p,i,np.arange(h*12+1)/h)>.95).sum()) for h in RATES])
    return (q,old,new,op,npulse,oa,na,om,areas,info,blink_status)
def measures(data,rect,scale,people):
    q,old,new,op,npulse,oa,na,om,areas,info,blink_status=data
    metrics=dict(support=info,blink_ticks_above_95=blink_status)
    for tag,basis,amp,pulse,manual in [('old',old,oa,op,om),('new',new,na,npulse,np.ones((len(na),1)))]:
        peak,rates=extremes(basis,pulse,scale)
        if tag=='new':
            # Nominal samples at 1x may already need the projected-axis cap.
            _,screen_rates=extremes(project(basis,scale,people=people),pulse,np.ones(2))
            rates[:,1]=screen_rates[:,0]
        horizon=length(abs(basis)@amp)
        forced=np.hypot(basis[:,0,:]@manual,basis[:,1,:]@manual).max()
        assert peak.max()<=horizon.max()+1e-7 and forced<=horizon.max()+1e-7
        by_area={k:float(peak[mask].max(initial=0)) for k,mask in areas.items()}
        if tag=='new':
            assert all(by_area[k]==0 for k in ('head','arm','lock','pin','eye','periphery','outside'))
        def projected(factor):
            m=project(basis,scale*factor,people if tag=='new' else None)
            return float(length(abs(m)@amp).max())
        screen_max=[projected(z) for z in [1,2,4]]
        grad=gradient(basis,rect,amp)
        if tag=='new':assert max(screen_max)<=.2200001 and grad<.01
        metrics[tag]=dict(clock_sheet_px=rates[:,0].tolist(),clock_screen_px=rates[:,1].tolist(),
            manual_sheet=float(forced),upper_sheet=float(horizon.max()),upper_screen=screen_max,
            grad_frob_upper=grad,regions=by_area,n_active_verts=int((peak>1e-8).sum()))
    return metrics
