"""Recompute registered geometry and RGB differences on the two approved QA captures.
The user PNGs are optional. Their annotation boundaries are stored as runs, never original pixels.
"""
from verify import *
from PIL import Image
from io import BytesIO
import argparse
CLIPS={'AI_07':'d21d7066-d9fb-456e-b6c3-653b68712ba0','AI_02':'a0b18784-9165-47d8-b088-62725e1ee5a2'}
SUB={'AI_07':{'rail':[884,363,929,431],'hair':[956,391,1057,491],'box':[751,265,1092,552]},
     'AI_02':{'lip':[775,595,830,640],'chin':[742,659,840,708],'cheek':[845,524,908,592],'box':[680,498,977,790]}}
TAGS=['early','rise','open','peak','fall','late']
TIMES=np.array([.05,.88,1.18,1.65,2.7,4.25])
FIRST_SHA='0516b30a2d47dd5595b3c565b414c450ad18af47a4402d0ea4ad52880ad8b815'
def read_qa(stage,label,safe,digest):
    path=TEMP/'qa'/stage
    done=json.loads((path/'complete.json').read_bytes())
    assert done['exit']==0
    run=json.loads(pinned(path/'run.json',done['run']))
    assert run['pack']==digest and run['case']=='breath'
    f=path/'breath'
    data=json.loads(pinned(f/'result.json',done['receipt']['result.json']))
    assert data['ok'] and data['pin']==digest and data['all_ages'] and not data['errors']
    d=data['series']['standard-'+label]
    assert d['id']==safe['id'] and d['image']==safe['digest'] and d['rect']==safe['rect']
    # current.zoom is recorded after capture, during a separate wheel-input check.
    probe=pinned(path/'probe.gd',run['probe'])
    assert b'is_equal_approx(v._zoom,1.0)' in probe and b'if not admitted():return ""' in probe
    assert np.max(abs(np.asarray(d['bounds'])-[240,0,1440,1080]))<1
    assert d['eyes']==2 and d['people']==2 and d['zoom']==1.25 and d['shader'].endswith('basic.gdshader')
    tags=TAGS+['shut','original']
    for mode,hz in zip(('low','standard','high'),RATES):
        s=data['series'][mode+'-'+label]
        assert s['hz']==hz and s['id']==d['id'] and s['bounds']==d['bounds']
        for tag,t in zip(tags,[*TIMES,1.18]):
            frame=s['phase'][tag]
            assert frame['t']==t and frame['raw']==d['phase'][tag]['raw']
            assert frame['channels'][0]['closure']==float(tag=='shut')
    frames={}
    for tag in tags:
        key=label+'-'+tag
        assert done['receipt'][key+'.png']==data['screens'][key]['sha256']
        if tag!='original':assert data['screens'][key]['raw']==d['phase'][tag]['raw']
        b=pinned(f/(key+'.png'),done['receipt'][key+'.png'])
        img=Image.open(BytesIO(b))
        assert img.size==(1920,1080)
        frames[tag]=np.asarray(img)[:,:,:3]
    return frames,d,dict(pack=digest,run=done['run'],result=done['receipt']['result.json'],bounds=d['bounds'])
def annotation(label,clipdir,reference):
    if clipdir is None:
        return json.loads((HERE/'annotations.json').read_bytes())[label]
    f=clipdir/('codex-clipboard-'+CLIPS[label]+'.png')
    b=f.read_bytes();q=np.asarray(Image.open(BytesIO(b)))[:,:,:3].astype(np.int16)
    assert q.shape==(1080,1920,3)
    samples=reference[130:940:3,240:1680:3].astype(np.int16)
    shifts=[float(np.mean(abs(q[130+d:940+d:3,240:1680:3]-samples))) for d in range(-1,5)]
    shift=int(np.argmin(shifts))-1
    r=float(np.corrcoef(q[130+shift:940+shift:3,240:1680:3].ravel(),samples.ravel())[0,1])
    assert shift==2 and r>.95
    # A single screenshot-coloured stroke. Only the AI_07 stroke has an open end.
    mark=np.max(abs(q-[250,81,81]),axis=2)<8
    if label=='AI_07':mark[414,1074:1089]=True
    yy,xx=np.where(mark)
    x0,y0,x1,y1=[int(x) for x in [xx.min()-2,yy.min()-2,xx.max()+2,yy.max()+2]]
    outside=set();stack=[(x0,y0)]
    while stack:
        x,y=stack.pop()
        if (x,y) in outside or not (x0<=x<=x1 and y0<=y<=y1) or mark[y,x]:continue
        outside.add((x,y))
        stack.extend(((x-1,y),(x+1,y),(x,y-1),(x,y+1)))
    mask=np.zeros_like(mark)
    mask[y0:y1+1,x0:x1+1]=True
    x,y=zip(*outside);mask[y,x]=False
    mask[mark]=False
    assert mask.sum()>40000
    runs=[]
    for y in range(y0,y1+1):
        edge=np.flatnonzero(np.diff(np.r_[0,mask[y],0]))
        for l,h in edge.reshape(-1,2):
            runs.append([y-shift,int(l),int(h)])
    return dict(sha256=sha(b),shift=shift,correlation=r,registration_mae=shifts,
                stroke_screen=[x0+2,y0+2,x1-2,y1-2],runs=runs)
def regions(label,record):
    mask=np.zeros((1080,1920),bool)
    for y,x0,x1 in record['runs']:mask[y,x0:x1]=True
    result={'circle':np.where(mask)}
    for k,(x0,y0,x1,y1) in SUB[label].items():
        # Include both the supplied rectangle and its registered position.
        y,x=np.mgrid[y0-record['shift']:y1+1,x0:x1+1];result[k]=y.ravel(),x.ravel()
    return result
def rgb(v):
    y,x=np.where(v>0) if v.ndim==2 else ([],[])
    return dict(pixels=int(v.size),changed=int((v>0).sum()),above_one=int((v>1).sum()),above_seven=int((v>=8).sum()),
                peak=int(v.max()),mean=float(v.mean()),p95=float(np.percentile(v,95)),
                bounds=[int(x.min()),int(y.min()),int(x.max()),int(y.max())] if len(x) else None)
def pixel_tests(frames,roi):
    # Temporal range in each RGB channel using only matched open-eye poses.
    low=frames[TAGS[0]].copy();high=low.copy()
    for tag in TAGS[1:]:
        np.minimum(low,frames[tag],out=low);np.maximum(high,frames[tag],out=high)
    body=np.max(high-low,axis=2)
    eyes=np.max(abs(frames['open'].astype(np.int16)-frames['shut']),axis=2)
    result=dict(body=rgb(body),eyes=rgb(eyes),motion_regions={k:rgb(body[idx]) for k,idx in roi.items()},
                eye_regions={k:rgb(eyes[idx]) for k,idx in roi.items()})
    return result
def spot_mesh(data,roi,card,bounds,version):
    q,old,new,op,npulse,oa,na,om,areas,info,blink_status=data
    rect=q[-1]-q[0]
    scale=np.array(bounds[2:])/rect
    step=np.array(bounds[2:])/[160,120]
    people=card['people']
    if version=='old':
        basis=project(old,scale)
        coeff=pulses(people,False,TIMES)[0]
        amp=oa
    else:
        basis=project(new,scale,people)
        coeff=np.array([np.sin(2*pi*(TIMES/(p['period']+1.1)+p['phase'])) for p in people])
        amp=na
    # Evaluate displacement at each reference pixel centre via the actual mesh diagonal.
    # The reported Jacobian norm is of displacement, with identity already subtracted.
    out={}
    for name,(y,x) in roi.items():
        sx=(x+.5-bounds[0])/step[0];sy=(y+.5-bounds[1])/step[1]
        col=sx.astype(int);row=sy.astype(int);fx=sx-col;fy=sy-row
        start=row*161+col
        upper=fx>=fy
        left=np.where(upper,start,start+161)
        top=np.where(upper,start+1,start)
        u=np.unique(np.stack([left,top],axis=1),axis=0)
        gx=(basis[u[:,0]+1]-basis[u[:,0]])@coeff/step[0]
        gy=(basis[u[:,1]+161]-basis[u[:,1]])@coeff/step[1]
        gradient=np.sqrt(np.sum(gx*gx+gy*gy,axis=1))
        det=(1+gx[:,0])*(1+gy[:,1])-gy[:,0]*gx[:,1]
        diag=np.minimum(fx,fy)
        side=np.where(upper,start+1,start+161)
        ref=(basis[start]*(1.-np.maximum(fx,fy))[:,None,None]+
             basis[start+162]*diag[:,None,None]+basis[side]*abs(fx-fy)[:,None,None])
        dist=ref@coeff
        mag=np.hypot(dist[:,0],dist[:,1])
        span=np.zeros(len(x))
        for i in range(1,len(TIMES)):
            span=np.maximum(span,np.hypot(dist[:,0,:i]-dist[:,0,i,None],dist[:,1,:i]-dist[:,1,i,None]).max(1))
        # Stronger than tests of the centres alone, no incident face may have any active corner.
        corners=np.unique(np.concatenate((start,side,start+162)))
        upper_px=length(abs(basis[corners])@amp)
        out[name]=dict(points=len(x),triangles=len(u),peak_px=float(mag.max()),span_px=float(span.max()),span_p95=float(np.percentile(span,95)),
                       jacobian_displacement_norm_max=float(gradient.max()),area_ratio=[float(det.min()),float(det.max())],
                       all_phase_corner_upper_px=float(upper_px.max()))
        if version=='new':assert upper_px.max()==0
    out['full_mesh_cap_px']=float(length(abs(basis)@amp).max())
    return out
def run(clipdir):
    idx,links,rest,finish,custom,pins=inputs()
    safe=permitted(links)
    # Compare archived first run against the entire new fixed delta except the 67451 centre.
    r1=parse(pinned(TEMP/'release/preview01/Wingless.pck',FIRST_SHA))
    stem='motion/events/'
    previous=gdconst(r1[stem+'surface.gd'].decode(),'REST')
    assert previous.keys()==rest.keys()
    changed={h for h in rest if previous[h]!=rest[h]}
    assert changed=={idx['cg:e_ai_02']['sha256']}
    assert {k for k,d in links['story'].items() if idx[d['id']]['sha256'] in changed}=={'67451'}
    assert not any(idx[d['id']]['sha256'] in changed for d in links['gallery'].values())
    for k,h in pins['candidate'].items():
        if k not in (stem+'surface.gd',stem+'contract.gd'):assert sha(r1[k])==h
    s1=r1[stem+'surface.gd'].decode()
    s2=(CAND/'r02/project/motion/events/surface.gd').read_text('utf8')
    assert re.sub(r'^const REST := .*','',s1,flags=re.M)==re.sub(r'^const REST := .*','',s2,flags=re.M)
    annotations={};tests={}
    for key,(label,ordinal,dyn,digest) in TARGETS.items():
        t=tests[label]={}
        old,od,ob=read_qa('base01',label,safe[key],BASE_SHA)
        new,nd,nb=read_qa('first01',label,safe[key],FIRST_SHA)
        assert np.array_equal(old['original'],new['original']) and od['bounds']==nd['bounds']
        rec=annotations[label]=annotation(label,clipdir,old['original'])
        roi=regions(label,rec)
        card=idx[key]
        data=evaluate(key,card,od['rect'],rest[card['sha256']])
        for version,frames,desc,runinfo in [('old',old,od,ob),('new',new,nd,nb)]:
            pixels=pixel_tests(frames,roi);mesh=spot_mesh(data,roi,card,desc['bounds'],version)
            checks=[]
            for i,p in enumerate(card['people']):
                if version=='old':
                    estimate=clock(p,i,TIMES)[0][0]
                else:
                    r=rest[card['sha256']][i][2]
                    estimate=min(.1,.003*r)*np.sin(2*pi*(TIMES/(p['period']+1.1)+p['phase']))
                seen=[desc['phase'][tag]['channels'][i]['shoulder'] for tag in TAGS]
                checks.append(float(np.max(abs(estimate-seen))))
            assert max(checks)<1e-6 and pixels['eyes']['changed']>10000
            if version=='new':
                assert all(v['changed']==0 for v in pixels['motion_regions'].values())
                assert pixels['body']['peak']<=1
                x0,y0,x1,y1=pixels['body']['bounds']
                a,b,c,d=data[9][0]['outer_bbox'];lx,ly,w,h=desc['bounds']
                ox,oy,sx,sy=desc['rect']
                assert lx+(a-ox)*w/sx-1<=x0<=x1<=lx+(c-ox)*w/sx+1
                assert ly+(b-oy)*h/sy-1<=y0<=y1<=ly+(d-oy)*h/sy+1
            t[version]=dict(runtime=runinfo,rgb=pixels,mesh=mesh,clock_abs_error=checks)
            print(label,version,compact(pixels['body']),compact(mesh['circle']))
    write('spots.json',tests)
    write('annotations.json',annotations)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--clips',type=Path)
    run(parser.parse_args().clips)
