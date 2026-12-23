"""Screen same-pose static artwork for displaced dark marks. No rendered frame is inferred."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
from collections import defaultdict,Counter
from itertools import combinations
import json
import numpy as np
from measure import S,T,sha,read,roster,SCALES,json_value
from sight_plan import key
from audit_families import silhouette
import samepose as raw


def boxes(entry,b):
    data=entry.get('facial',{})
    out={}
    z=b['scale']
    shift=np.array([720.,1081.])-z*np.array(b['pivot'])
    for i,eye in enumerate(data.get('eyes',[])):
        for feature in ['rect','brow']:
            q=eye.get(feature,[])
            if len(q)!=4:continue
            s=eye.get('side',i)
            out[('eye' if feature=='rect' else 'brow')+str(s)]=np.r_[shift+z*np.array(q[:2]),shift+z*(np.array(q[:2])+q[2:])]
    q=data.get('mouth',{}).get('rect',[])
    if len(q)==4:
        out['mouth']=np.r_[shift+z*np.array(q[:2]),shift+z*(np.array(q[:2])+q[2:])]
    return out


def prep(p):
    y=(p[...,0]*.30+p[...,1]*.59+p[...,2]*.11).astype('i2')
    opaque=p[...,3]>209
    vals=np.where(opaque,y,0)
    # Compare a line to the darkest counterpart within +/-2 stage pixels.
    return y[1:-1,1:-1],np.minimum.reduce([vals[i:i+y.shape[0]-2,j:j+y.shape[1]-2]
                 for i in range(3)for j in range(3)]),opaque[1:-1,1:-1]


def run():
    rows,profiles,saved=roster()
    cuts,_=silhouette(rows)
    table=S/'project/motion/asset_map.json'
    assert sha(table)==saved['project/motion/asset_map.json']
    index=read(table)
    groups=defaultdict(list)
    profiles_by_id={}
    for k,r in rows.items():
        b=profiles[k]['body'].copy()
        if k in SCALES:b['scale']=SCALES[k]
        profiles_by_id[k]=b
        groups[key(r)].append(k)
    session=Counter()
    stats=[]
    with (S/'Windows/AsukaMotion.assets').open('rb') as stream:
        assert stream.read(8)==b'AWINGS01' and stream.read(32).hex()==index['identity']
        for label,items in groups.items():
            if len(items)<2:continue
            regions={k:boxes(profiles[k],profiles_by_id[k])for k in items}
            all_boxes=[v for c in regions.values()for v in c.values()]
            samples={}
            if all_boxes:
                x,y=np.maximum([1,1],np.floor(np.min(all_boxes,axis=0)[:2])-6).astype(int)
                r,b=np.minimum([1440,1080],np.ceil(np.max(all_boxes,axis=0)[2:])+6).astype(int)
                raw.X,raw.Y=np.meshgrid(np.arange(x,r,2),np.arange(y,b,2))
                for k in items:
                    data,_,_,_=raw.points(rows[k],profiles_by_id[k],index,stream)
                    samples[k]=prep(data)
            for a,b in combinations(items,2):
                if tuple(sorted([a,b])) in cuts:
                    session['direct']+=1
                    continue
                if not regions[a] or not regions[b]:
                    session['missing_feature_box']+=1
                    continue
                left,lmin,used=samples[a]
                right,rmin,used2=samples[b]
                old_only=used&(rmin-left>=64)
                new_only=used2&(lmin-right>=64)
                attention=set()
                peak={}
                for name in regions[a].keys()|regions[b].keys():
                    area=[r[name]for r in (regions[a],regions[b])if name in r]
                    start=np.maximum([0,0],np.floor((np.min(area,axis=0)[:2]-[x,y])/2.0).astype(int)-1)
                    end=np.ceil((np.max(area,axis=0)[2:]-[x,y])/2.0).astype(int)
                    pixels=np.s_[start[1]:end[1],start[0]:end[0]]
                    lost=int(old_only[pixels].sum());gained=int(new_only[pixels].sum())
                    typ=name.rstrip('01')
                    q=min(lost,gained)
                    peak[typ]=max(peak.get(typ,0),q)
                    if q>=4:attention.add(typ)
                for part in attention:session[part]+=1
                session['compared']+=1
                if attention:session['opposing_marks']+=1
                if 'mouth' in attention and ('eye'in attention or 'brow'in attention):
                    session['eyes_and_mouth']+=1
                stats.append([a[9:],b[9:],peak.get('eye',0),peak.get('brow',0),peak.get('mouth',0)])
    assert sum(session[k]for k in ['compared','missing_feature_box','direct'])==5424
    return dict(counts=session,criterion='two-way >=4 dark samples in one feature, >=64 luma vs 3x3 neighborhood, 2 stage px grid',
         fields=['a','b','eye','brow','mouth'],pairs=stats)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(run(),default=json_value))
