"""Geometry only. Pinned user annotations use registered QA screen coordinates."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check import *
ann=json.loads(verified(geom/'annotations.json','00adb38f217dc924c504b6f83df72fbe9837dfbe758a23f12e0a027c86689df0'))
reference=json.loads(verified(geom/'evidence/spots.json','dc72498704182bb3c42b8116ca8c4989b01bf4f14c5b6044a5979e6c321448cb'))
boxes={'AI_07':{'rail':[884,363,929,431],'hair':[956,391,1057,491],'box':[751,265,1092,552]},
       'AI_02':{'lip':[775,595,830,640],'chin':[742,659,840,708],'cheek':[845,524,908,592],'box':[680,498,977,790]}}
times=np.array([.05,.88,1.18,1.65,2.70,4.25])
report={}
for label,key in [('AI_07','cg:ai_07'),('AI_02','cg:cg_ai_02')]:
    rec=reference[label]['old']
    assert rec['runtime']['pack']==old_sha and ann[label]['shift']==2
    entry,=[v for use,v in links['gallery'].items() if v['id']==key and labels[use]==label]
    card=index[key];people=card['people']
    rect=np.array(entry['rect'])
    bounds=rec['runtime']['bounds']
    step=np.array(bounds[2:])/[160,120]
    q=rect[:2]+M.UV*rect[2:]
    basis=M.project(M.old_basis(q,rect,people,False),np.array(bounds[2:])/rect[2:])
    coeff,amp=M.pulses(people,False,times)
    Y0=[];X0=[]
    for y,a,z in ann[label]['runs']:
        Y0.extend([y]*(z-a));X0.extend(range(a,z))
    areas={'circle':(np.array(Y0),np.array(X0))}
    for k,(x0,y0,x1,y1) in boxes[label].items():
        y,x=np.mgrid[y0-ann[label]['shift']:y1+1,x0:x1+1]
        areas[k]=(y.ravel(),x.ravel())
    report[label]={}
    for area,(y,x) in areas.items():
        u=(x+.5-bounds[0])/step[0];v=(y+.5-bounds[1])/step[1]
        i=u.astype(int);j=v.astype(int);dx=u-i;dy=v-j
        start=j*161+i
        side=np.where(dx>=dy,start+1,start+161)
        pts=np.unique(np.concatenate([start,start+162,side]))
        vertex=basis@coeff
        sample=(vertex[start]*(1-np.maximum(dx,dy))[:,None,None]+
                vertex[start+162]*np.minimum(dx,dy)[:,None,None]+
                vertex[side]*abs(dx-dy)[:,None,None])
        span=np.zeros(len(x))
        for n in range(1,len(times)):
            span=np.maximum(span,np.linalg.norm(sample[:,:,:n]-sample[:,:,n,None],axis=1).max(axis=1))
        faces=np.unique(np.stack([np.where(dx>=dy,start,start+161),np.where(dx>=dy,start+1,start)],axis=1),axis=0)
        dx0=(basis[faces[:,0]+1]-basis[faces[:,0]])/step[0]
        dy0=(basis[faces[:,1]+161]-basis[faces[:,1]])/step[1]
        def jacobian(c,f):
            gx=dx0@(c*f);gy=dy0@(c*f)
            det=(1+gx[:,0])*(1+gy[:,1])-gx[:,1]*gy[:,0]
            return {'gradient':float(np.sqrt(np.sum(gx**2+gy**2,axis=1)).max()),'area':[float(det.min()),float(det.max())]}
        original=rec['mesh'][area]
        before=jacobian(coeff,1.)
        assert len(x)==original['points'] and len(faces)==original['triangles']
        assert abs(span.max()-original['span_px'])<1e-9
        assert abs(before['gradient']-original['jacobian_displacement_norm_max'])<1e-9
        assert np.allclose(before['area'],original['area_ratio'])
        after=jacobian(coeff,.15)
        assert abs(after['gradient']-.15*before['gradient'])<1e-10
        assert np.max(abs(.15*vertex-(basis*.15)@coeff))<1e-12
        all_phase=M.length(abs(basis[pts])@amp).max()
        sampled=jacobian(M.pulses(people,False,M.SAMPLE)[0],.15)
        report[label][area]=dict(points=len(x),triangles=len(faces),before_span=float(span.max()),span=float(.15*span.max()),
            span_p95=float(.15*np.percentile(span,95)),peak=float(.15*np.linalg.norm(sample,axis=1).max()),
            all_phase_corner_limit=float(.15*all_phase),before=before,six_phase=after,twelve_seconds=sampled)
        print(label,area,'span/px %.6f -> %.6f; gradient %.6f; area'% (span.max(),span.max()*.15,after['gradient']),after['area'])
save('spots.json',report)
