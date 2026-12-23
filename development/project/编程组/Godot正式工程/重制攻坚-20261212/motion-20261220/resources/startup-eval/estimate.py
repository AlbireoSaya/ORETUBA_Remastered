"""Offline vertex-coefficient and eyelid-curve cost analysis. No art, renders or engine access."""
from pathlib import Path
import sys, os
for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[name]="1"
import numpy as np
from collections import Counter,defaultdict
import math,hashlib,json,zlib,time
ROOT=next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file())
F=Path(__file__).resolve().parents[2]
I=ROOT/'临时/Wingless-FullMotion-20261219/formal'
OUT=I/'resources/startup-eval'
REL=F/'events/project/motion/events'
R=I.parent/'speech/inspection/eventcritical/revisions/50'
LAB=I/'events/latency/lab01/event/verified.json'
PINS={REL/'index.json':"93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d",
    REL/'paper.gdshader':"7623c4619b104e76bb4f1bf02d5a184537dd13f1e5642ec52a8be226bb104b83",
    REL/'surface.gd':"8b9b8f9855a8ab8ee216afda25ed74a514dde4bb71a7932693763329dfd0bc7c",
    R/'paper.gdshader':"f9447264a003005938f1811fece5306d0174091df8b2adf7c8702e071ae9460d",
    R/'surface.gd':"df88d35158f5fdc945235ae6722a7d5e019cae2fbad291983bf72162af33b707",
    LAB:"9f5e8d2169e3db7b9ad804ca5ef5041861bb3b2afadc6f310088ae0bfef6f58d"}
f=np.float32
dbl=np.float64
parts=['head','coat','arm','lock','pin','cuts']
keys=parts+['neck','axis','bias']
N=161*121
def require(v,m):
    if not v:raise ValueError(str(m))

def sha(b):return hashlib.sha256(b).hexdigest()
def pin():
    require(ROOT.drive.upper()=="X:" and sys.dont_write_bytecode and OUT.resolve(strict=True)==OUT,'workspace')
    for v in ('TEMP','TMP','TMPDIR'):
        require(Path(os.environ[v]).resolve()==OUT,'temp')
    for p,h in PINS.items():require(sha(p.read_bytes())==h,p)
    for name,start,end in [('paper.gdshader','float field_at(','vec4 contour_at('),
            ('surface.gd','static func _lattice','static func _v4s'),('surface.gd','static func _lift','func details(')]:
        a,b=[(p/name).read_text('utf8').split(start,1)[1].split(end,1)[0] for p in (R,REL)]
        require(a==b,(name,start))
    rows=json.loads((REL/'index.json').read_bytes())['items']
    controls=json.JSONDecoder().raw_decode((R/'surface.gd').read_text('utf8').split('const FINISH := ',1)[1])[0]
    require(len(rows)==242 and len([r for r in rows.values() if r['mode']=='motion'])==236,'count')
    lab=json.loads(LAB.read_bytes())["summary"]["lab"]
    return rows,controls,{k:r["draw_ms"][0] for k,r in lab.items()}

def polynomial(p):
    # Preserve the evaluation order of the shader, even when u lies beyond either end.
    a,b,c,d=p[[max(k-1,0) for k in range(8)]],p[:8],p[1:],p[[min(k+2,8) for k in range(8)]]
    return np.stack((b,c-a,2*a-5*b+4*c-d,3*(b-c)+d-a),axis=1)

def pen_trial(rows,controls):
    u=np.r_[np.linspace(-.25,1.25,1537),np.linspace(0.,1.,1237)].astype(f)
    r=np.clip(u*8,0,8);k=np.minimum(r.astype(np.int32),7);t=r-k.astype(f)
    total=changed=0;worst=0;eyes=pens=0;families=Counter();ai={}
    raw=[]
    for key,row in rows.items():
        es=[e for a in row["people"] for e in a["eyes"]]
        if row["mode"]!="motion":continue
        labels=set()
        for i,eye in enumerate(es):
            tag=controls.get(row["sha256"],{}).get(str(i),{})
            labels.add((eye["style"],tag.get("code",0)))
            pen=tag.get('pen',[])
            if len(pen)!=12:pen=[0.]*12
            else:pens+=1
            eyes+=1
            vals=np.asarray(pen[3:],f)
            a,b,c,d=(vals[np.clip(k+off,0,8)] for off in (-1,0,1,2))
            ref=np.clip(b+f(.5)*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a))),np.minimum(b,c),np.maximum(b,c))
            def evaluate(poly):
                z=np.vstack((poly,np.array([*pen[11:],*pen[:3]],f)))
                x,y,m,w=z[k].T
                up=z[k+1,0]
                out=np.clip(x+f(.5)*t*(y+t*(m+t*w)),np.minimum(x,up),np.maximum(x,up))
                return out,z
            val,packed=evaluate(polynomial(vals))
            require(ref.dtype==val.dtype==f and ref.tobytes()==val.tobytes(),'f32 coefficients')
            raw.append(packed.tobytes())
            high,_=evaluate(polynomial(np.array(pen[3:],dbl)).astype(f))
            total+=len(u);diff=int(np.count_nonzero(high!=ref))
            dx=float(np.max(np.abs(high-ref)))
            changed+=diff;worst=max(worst,dx)
            if key=="cg:ai_07":ai[i]={"changed_64":diff,"max_64":dx,"samples":len(u)}
        families["plain" if not labels else ("basic" if labels=={(0,1)} else "special")]+=1
    return {"families":dict(families),"eyes":eyes,"pen_rows":pens,"u_per_eye":len(u),"tests":total,
            "strict_f32_mismatch":0,"double_then_cast_mismatch":changed,"max_err_double":worst,
            "old_bytes":eyes*48,"new_bytes":eyes*144,"zlib6":len(zlib.compress(b''.join(raw))),"ai07":ai}

# FMA emulation for products of two float32 values summed with a rounded float32 addend.
# A nonzero difference is a sensitivity example, never a statement about an installed GPU.
def fm(a,b,c):
    return (np.asarray(a,dbl)*np.asarray(b,dbl)+np.asarray(c,dbl)).astype(f)
def dot(x,y,u,v,fused=False):
    return fm(x,u,y*v) if fused else x*u+y*v
def smooth(lo,hi,x):
    q=np.clip((x-lo)/(hi-lo),0,1)
    return q*q*(f(3)-f(2)*q)
def vertex(rect,fused=False):
    uv=np.arange(N)
    u,v=(uv%161/160.).astype(f),(uv//161/120.).astype(f)
    x,y,w,h=np.asarray(rect,f)
    p=(fm(u,w,x),fm(v,h,y)) if fused else (x+u*w,y+v*h)
    return p,(smooth(f(0),f(63),np.minimum(u,1-u)*w),smooth(f(0),f(65),np.minimum(v,1-v)*h))

def static(p,g,fused=False):
    x,y=p
    head,coat,sleeve,loose,pin=[np.zeros(len(x),f) for _ in range(5)]
    dx=np.zeros(len(x),f);dy=dx.copy();delay=dx.copy()
    best=np.zeros(len(x),np.int16)
    for role,mask in zip(parts[:5],(head,coat,sleeve,loose,pin)):
        for idx,z in enumerate(g[role]):
            ang=math.radians(z[4])
            ax,ay,sx,sy,c,s,gain,k=[f(v) for v in (z[0],z[1],1./z[2],1./z[3],math.cos(ang),math.sin(ang),z[5],z[6])]
            u=x-ax;v=y-ay
            px=dot(u,v,c,s,fused)*sx;py=dot(u,v,-s,c,fused)*sy
            radius=np.sqrt(dot(px,py,px,py,fused))
            a=gain*(1.-smooth(k,f(1),radius))
            if role=='lock':
                win=a>mask
                nx,ny=(-s,c) if s<f(-.0001) else (s,-c)
                dx[win]=a[win]*nx;dy[win]=a[win]*ny
                delay[win]=1+np.clip(px[win],-1,1)*f(.28)
                best[win]=idx+1
            np.maximum(mask,a,out=mask)
    free=1-pin
    for z in g['cuts']:
        a,b,c,d=np.asarray(z,f)
        free*=smooth(c,c+d,dot(x,y,a,b,fused))
    active=(head+coat+sleeve+loose>f(.00001))&(free!=0)
    up=np.asarray(g['axis'],f)
    up=up/np.sqrt(dot(*up,*up,fused))
    rx=x-f(g["neck"][0]);ry=y-f(g["neck"][1])
    spread=np.clip(dot(rx,ry,-up[1],up[0],fused)/f(133),-1,1)
    vals=np.stack((head,sleeve*(1-head),coat*(1-head)*(1-sleeve),free,spread,dx,dy,delay),axis=1)
    vals[~active]=0
    require(vals.dtype==f and np.isfinite(vals).all(),"static")
    return vals,active,best,up,rx,ry

def clock(person,i,t):
    period,phase=person['period'],person['phase']
    def ss(a,b,t):
        n=max(0,min((t-a)/(b-a),1))
        return n*n*(3-2*n)
    def lift(t):
        v=(t/period+phase+.018*math.sin(.73*t+5.47*phase))%1.
        return (1.93*ss(0,.363,v)*(1.-ss(.412,.947,v))-.91)*(.89+.075*math.sin(.411*t+3.88*phase))
    arm=.240+.026*(i%5)
    lead,neck,hand=lift(t),lift(t-.124-.017*(i%5)),lift(t-arm)
    sway=.26*math.sin(t*.714+math.tau*phase)-.14*lift(t-arm-.12)
    turn=.17*math.cos(t*.88+phase*math.tau)+.054*neck-.105*sway
    breeze=.67*math.sin(t*1.85+phase*math.tau)+.22*math.sin(t*2.71+phase*4.)-.18*hand
    return np.asarray([lead,neck,hand,sway,math.radians(person['roll']*turn),breeze,person['gain']],f)

def move(tab,up,rx,ry,g,i,t):
    h,s,c,free,spread,hx,hy,delay=tab.T
    lead,neck,hand,sway,roll,breeze,gain=clock(g,i,t)
    bias=f(g['bias'])
    result=[]
    for u,v,a,b,hair in ((up[0],-up[1],rx,-ry,hx),(up[1],up[0],ry,rx,hy)):
        lift=(u*(f(3.52)+bias*spread)+v*(spread*f(1.02)))*lead
        hat=(u*f(2.65)+v*f(.78)*bias)*neck
        hat=hat+(np.sin(roll)*b+(np.cos(roll)-f(1))*a)
        sleeve=(u*f(1.86)+v*f(.27)*bias)*hand
        swing=(-v*f(1.7)-u*f(1.10))*sway
        core=lift*c+hat*h+sleeve*s+swing*(h+f(.73)*c+f(.52)*s)
        delta=hair*(f(1.65)*breeze*delay-f(.34)*hand)
        result.append(free*gain*(core+delta))
    r=np.stack(result,axis=1)
    require(r.dtype==f and np.isfinite(r).all(),"displacement")
    return r

def encode_tabs(blocks):
    # Runtime proposal: one R32F offset+mask word followed by two 4-float records per nonzero actor.
    # Disk variant B keeps the 1-byte masks and regenerates the 4-byte directory by prefix scan.
    n=len(blocks)
    require(n<=6,'6-bit packing')
    all_rows=np.stack([v[0] for v in blocks],axis=1)
    used=np.stack([v[1] for v in blocks],axis=1)
    bitmask=(used*(1<<np.arange(n))).sum(axis=1).astype('u1')
    weight=used.sum(axis=1)
    start=np.cumsum(weight)-weight
    header=(start*64+bitmask).astype('<f4')
    require(header.max()<16777216,'exact float directory')
    q=all_rows[used]
    raw=q.astype('<f4').tobytes()
    fast=header.tobytes()+raw
    compact=bitmask.tobytes()+raw
    b=zlib.compress(fast,6)
    c=zlib.compress(compact,6)
    # Unpack exactly as lookup via the vertex index and the preceding flags would.
    physical=zlib.decompress(b)
    require(physical==fast and zlib.decompress(c)==compact,'packing')
    table=np.frombuffer(physical,'<f4',count=N).astype(np.int32)
    point=np.frombuffer(physical,'<f4',offset=N*4).reshape(-1,8)
    offsets=table>>6
    activated=table&63
    restored=[]
    for i in range(n):
        a=(activated&(1<<i))!=0
        z=np.zeros((N,8),f)
        z[a]=point[offsets[a]]
        offsets+=a
        require(np.array_equal(a,used[:,i]) and z.tobytes()==blocks[i][0].tobytes(),'directory')
        restored.append(z)
    result=dict(records=len(q),max_overlap=int(weight.max()),occupied=int(np.sum(weight>0)),
                direct_raw=len(fast),direct_zlib6=len(b),compact_zlib6=len(c),dense=N*32*n,
                sparse_runtime_padded=4*N+((2*len(q)+255)//256)*256*16,
                count_sha256=sha(fast))
    return restored,result

def special(original,p,card,tf):
    # Paper and hand are one simultaneous transform, outside the general coefficient records.
    if card['sha256']!='2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd':
        return original
    x,y=p
    idx=35*161+58
    require((x[idx],y[idx])==(290.,175.),"paper pivot")
    def influence(ox,oy,ex,ey,hi):
        a=np.maximum(np.abs(x-f(ox))-f(ex),0)
        b=np.maximum(np.abs(y-f(oy))-f(ey),0)
        return 1.-smooth(f(3),f(hi),np.sqrt(a*a+b*b))
    w=np.maximum(influence(266,182.5,116,38.5,43),influence(263,176,91,56,46))
    w*=1.-smooth(f(383),f(421),x)
    w*=1.-smooth(f(345),f(389),x)*(1.-smooth(f(122),f(151),y))
    # Pivot belongs to actor 0, even for multi-person cards.
    turn=f(.33)*clock(card['people'][0],0,tf)[4]
    rx=x-f(290);ry=y-f(175)
    return (1-w[:,None])*original+w[:,None]*(original[idx]*np.asarray([.07,.9],f)+
        np.stack([-ry,rx],axis=1)*np.sin(turn)+(np.cos(turn)-1)*np.stack([rx,ry],axis=1))

def test_card(card,frames):
    p,edge=vertex(card['rect'])
    q,_=vertex(card['rect'],True)
    source=[static(p,g) for g in card['people']]
    changed=[static(q,g,True) for g in card['people']]
    restored,report=encode_tabs(source)
    report['fused_active_flips']=sum(int((a[1]!=b[1]).sum()) for a,b in zip(source,changed))
    report['fused_winning_hair_flips']=sum(int(((a[2]!=b[2])&(a[1]|b[1])).sum()) for a,b in zip(source,changed))
    report['fused_changed_actor_vertices']=sum(int(np.any(a[0]!=b[0],axis=1).sum()) for a,b in zip(source,changed))
    report['samples']=len(frames)*N
    report['storage_mismatch']=0
    report['max_alt_dot_in_native_px']=0.
    report['changed_after_alt_dot']=0
    report['max_half_in_native_px']=0.
    edge=np.stack(edge,axis=1)
    px=np.asarray(card['size'],f)/np.asarray(card['rect'][2:],f)
    require(len(card['people'])==1 or not card['sha256'].startswith('2335786e'),"paper actor count assumption")
    for t in frames:
        paths=[]
        for mode in range(4):
            vector=np.zeros((N,2),f)
            for idx,g in enumerate(card['people']):
                field,_,_,up,rx,ry=(changed if mode==2 else source)[idx]
                tab=restored[idx] if mode==1 else (field.astype(np.float16).astype(f) if mode==3 else field)
                vector+=move(tab,up,rx,ry,g,idx,t)
            paths.append(special(vector,(q if mode==2 else p),card,t)*edge)
        ref,roundtrip,altered,half=paths
        require(ref.tobytes()==roundtrip.tobytes(),'motion mismatch')
        report['max_alt_dot_in_native_px']=max(float(np.max(np.abs(altered-ref)*px)),report['max_alt_dot_in_native_px'])
        report['max_half_in_native_px']=max(float(np.max(np.abs(half-ref)*px)),report['max_half_in_native_px'])
        report['changed_after_alt_dot']+=int(np.sum(np.any(ref!=altered,axis=1)))
    return report

def geo_key(card):
    return sha(json.dumps([card['rect'],[[p[k] for k in keys] for p in card['people']]],separators=(',',':')).encode())
def run():
    rows,controls,lab=pin()
    eye=pen_trial(rows,controls)
    groups=defaultdict(list)
    for key,r in rows.items():
        if r["mode"]=="motion":
            groups[geo_key(r)].append(key)
    require(len(groups)==142,"groups")
    # Extended poses for the trial painting, wide view, densest scene, most actors and special pivot.
    selected={"cg:ai_07","cg:yy_02","cg:hiy09",
        max(rows,key=lambda k:len(rows[k]["people"])),
        max(rows,key=lambda k:sum(len(p[z]) for z in parts for p in rows[k]["people"]))}
    picks={}
    unique={}
    for geo,names in groups.items():
        k=next((k for k in names if k in selected),names[0])
        frames=[.0,.19,.68,1.02,1.16,1.32,1.76,2.11,2.81,3.45,4.04,4.82,6.59,7.88,8.94,11.37] if k in selected else [1.16]
        r=test_card(rows[k],frames)
        r.update(example=k,users=len(names),actors=len(rows[k]['people']))
        unique[geo]=r
        if k in selected:picks[k]=r
    keys=['records','direct_raw','direct_zlib6','compact_zlib6','dense']
    allcost={k:sum(v[k]*v['users'] for v in unique.values()) for k in keys}
    total={k:sum(v[k] for v in unique.values()) for k in
           keys+['occupied','samples','storage_mismatch','fused_active_flips','fused_winning_hair_flips',
                 'fused_changed_actor_vertices','changed_after_alt_dot']}
    peaks={k:max([v[k],v['example']] for v in unique.values()) for k in
        ['sparse_runtime_padded','max_overlap','direct_zlib6','direct_raw','max_alt_dot_in_native_px','max_half_in_native_px']}
    unique_binary=len(set(r["count_sha256"] for r in unique.values()))
    cost_unique=sum(v['direct_zlib6'] for v in {r['count_sha256']:r for r in unique.values()}.values())
    require(pin()[2]==lab,'source drift')
    return dict(schema='estimated_numeric_only/1',gpu_or_image_verified=False,source={k.relative_to(ROOT).as_posix():v for k,v in PINS.items()},
            tool=sha(Path(__file__).read_bytes()),profiles=eye,draw_ms=lab,groups=len(groups),unique_binary=unique_binary,
            direct_zlib6_unique_bytes=cost_unique,total_cards=len(rows),dynamic=sum(len(r) for r in groups.values()),
            people=sum(len(v['people']) for v in rows.values()),non_shared=allcost,shared=total,peaks=peaks,examples=picks)

if __name__=='__main__':
    report=run()
    dest=OUT/'cost01.json'
    if not dest.exists():
        with dest.open('x',encoding='utf-8',newline='\n') as fp:
            json.dump(report,fp,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
            fp.write('\n')
    require(json.loads(dest.read_bytes())==json.loads(json.dumps(report)),'prior result drift')
    print(json.dumps({k:report[k] for k in ('groups','unique_binary','direct_zlib6_unique_bytes','shared','peaks','non_shared')}))
    print('AI_07',report['examples']['cg:ai_07'])
    print('receipt',sha(dest.read_bytes()))
