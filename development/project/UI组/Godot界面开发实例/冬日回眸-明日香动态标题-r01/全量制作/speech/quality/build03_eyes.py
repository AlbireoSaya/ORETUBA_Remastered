"""Recompute the measured mouth and eye intersections in the signed 60-item build03 sample."""
from pathlib import Path
from collections import Counter
import argparse,json,hashlib
import packed_clock as K
Q=K.HERE;TQ=K.TMP;RUNS=K.RELEASE;read0=K.load;hash0=K.sha
import packed_clock as K, numpy as np
D=RUNS/'setdelta03';old=RUNS/'set08'
L=read0(RUNS/'reports/build03-lineage.json');act=read0(D/'actual.json');stage=read0(RUNS/'build03/staged.json')
assert hash0(RUNS/'reports/build03-lineage.json')=='7e137f6b21b88bbc2d4947cc20fc654bae5cbbdf5574e089983288821bfb82f7'
assert hash0(D/'result.json')=='573b18c1d938c440b0eed3c17d79c903af7eba99c7bee93f26f79f320d68af57'
assert read0(D/'pack-read.json')['sha256']==stage['pack']==L['actual']
assert read0(D/'probe.json')['packed'] and '--main-pack' in act['cmd']
res=read0(D/'result.json')
assert not res['errors'] and res['source_unchanged'] and res['terminal']['cleanup_ok'] and res['terminal']['desktop_closed'] and res['terminal']['returncode']==0
md,series=K.C.evidence('setdelta03')
doc,ledger=K.V.read(TQ/'set08/r01')
assert doc['inputs']['geometry']==md['geometry'] and hash0(old/'mouth.jsonl')==doc['inputs']['visibility']['index']
oldrows={z['id']:z for z in map(json.loads,(old/'mouth.jsonl').open('rb'))}
rows={}
with (old/'mouth.rgb').open('rb')as seq:
 for row,pr,s in series:
    uid=row['id']; a=oldrows[uid]
    assert all(row.get(k)==a.get(k)for k in ['id','rect','center','scale','source_size','roi','actual_center','sha256','parts','voice','recipe_id'])
    previous={};delta={}
    vx,vy,w,h=a['roi']
    for tag in s:
        src=a['states'][tag];seq.seek(src['offset']);buf=seq.read(src['bytes'])
        assert K.digest(buf)==ledger[uid]['rgb_sha'][tag]
        assert src['center']==row['states'][tag]['center']
        previous[tag]=np.frombuffer(buf,dtype=np.uint8).reshape(h,w,3).astype(np.int16)
        delta[tag]=s[tag]-previous[tag]
    assert not delta['art'].any() and np.array_equal(delta['end'],delta['mute'])
    hit=[tag for tag in delta if delta[tag].any()]
    assert set(hit)==set(L['changed_mouths'].get(uid,[]))
    dyn=np.maximum.reduce([np.abs(d-delta['end']).max(axis=2)for k,d in delta.items()if k!='art'])
    static=np.abs(delta['end']).max(axis=2)
    active=np.logical_or.reduce([np.any(previous[k]!=previous['end'],axis=2) for k in s if k!='art'])
    f=K.C.Field(row,pr,'end') if pr else None
    mask=f.live|f.arc if f else np.zeros_like(active)
    rows[uid]=(row,pr,s,previous,dyn,static,active,mask)
assert len(rows)==60 and set(rows)==set(read0(D/'target.json'))
import regions as R
from types import FunctionType
W=Q.parent/'project/motion'
assert hash0(W/'portraits/index.json')==stage['source']['motion/portraits/index.json']
records={R.ident(k['id']):k for k in read0(W/'portraits/index.json')['portraits']}
proj=FunctionType(R.projection.__code__,dict(R.projection.__globals__,ROWS=records))
lines=[];points=[];count=Counter()
for uid,(row,pr,s,previous,dyn,static,active,mask) in sorted(rows.items()):
    layers,eye,reach=proj(row,pr,'end')
    assert np.array_equal(mask,layers['live']|layers['curve'])
    assert np.array_equal(active,R.activity(previous)) and np.array_equal(active,R.activity(s))
    assert not dyn.any()
    hit=static>0
    vx,vy,w,h=row['roi'];rx,ry,rw,rh=row['rect']
    cx,cy=row['states']['end']['center'];sx,sy=row['scale']
    y,x=np.nonzero(hit);ay,ax=np.nonzero(active)
    ox=x+vx;oy=y+vy
    X=rx+.5*rw+(ox+.5-cx)/sx;Y=ry+.5*rh+(oy+.5-cy)/sy
    source=[round(float(f),4) for f in (X.min(),Y.min(),X.max(),Y.max())]if x.size else None
    box=[int(f)for f in (ox.min(),oy.min(),ox.max(),oy.max())]if x.size else None
    borders={'active':active,'live':mask,'near':layers['adjacent'],'expanded':layers['expanded'],'inner_eye':eye,'outside_eye':~reach}
    flags={k:int(np.count_nonzero(hit&v))for k,v in borders.items()}
    dmin=np.sqrt(((ax[None,:]-x[:,None])**2+(ay[None,:]-y[:,None])**2).min(axis=1))if x.size and ax.size else None
    delta=s['end']-previous['end']
    result=dict(id=uid,roi=row['roi'],source=source,cells=int(x.size),box=box,max_channel=int(static.max()),
           active_min=round(float(dmin.min()),3)if dmin is not None else None,**{k+'_count'if k!='outside_eye'else k:v for k,v in flags.items()})
    lines.append(result)
    if x.size:
        detail=[]
        for ix in range(x.size):
            a=int(x[ix]);b=int(y[ix]); bits=sum((1<<i)for i,f in enumerate(borders.values())if f[b,a])
            detail.append([int(ox[ix]),int(oy[ix]),round(float(X[ix]),4),round(float(Y[ix]),4),*map(int,delta[b,a]),bits])
        points.append(dict(id=uid,xy=detail))
    count.update(flags)
assert all(not count[k] for k in ('active','live','near','expanded','outside_eye'))
assert len(points)==len(L['changed_mouths'])==29
final={n:hash0(D/n) for n in ('result.json','pack-read.json','actual.json','probe.json','target.json','mouth.jsonl','mouth.rgb')}
for fn in ('faces/joins.json','faces/face.gd','faces/portrait.gdshader','faces/speech.json'):
    assert hash0(W/fn)==stage['source']['motion/'+fn]
before=read0(RUNS/'build01/staged.json')
changed={k:v for k,v in stage['source'].items()if v!=before['source'].get(k)}
assert set(changed)=={'motion/cg/surface.gd','motion/faces/joins.json','motion/faces/face.gd','motion/faces/portrait.gdshader'}
assert before['pack']==read0(old/'pack-read.json')['sha256']==L['mouth_origins'][0]
assert hash0(TQ/'set08/r01/package.json')=='743cac06dde6888fda79a694102de567df477dd25179f74954cf002cbc79a672'
assert hash0(TQ/'set08/r01/manifest.json')=='34ac9b7c8731db2192706f062bf683adef5c200897652c9acebe692809d1fd82'
payload={'regions.jsonl':K.jsonl(lines),'points.jsonl':K.jsonl(points)}
summary=dict(approved=L['approved'],pack=stage['pack'],before=before['pack'],lineage=hash0(RUNS/'reports/build03-lineage.json'),
             inputs=final,delta_files=changed,code=hash0(Path(__file__)),methods={k:hash0(Q/k)for k in ('regions.py','frames.py','packed_clock.py')},
             paired=len(lines),same=len(lines)-len(points),changed=len(points),all_dynamic_differences_equal=True,
             cells=sum(z['cells']for z in lines),max_channel=max(z['max_channel']for z in lines),
             nearest=min(z['active_min']for z in lines if z['active_min']is not None),counts=dict(count),
             fields=['screen_x','screen_y','source_x','source_y','delta_r','delta_g','delta_b','bits'],bits=list(borders.keys()),
             rows={k:K.digest(v)for k,v in payload.items()})
payload['summary.json']=K.serial(summary)
cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument('--check',action='store_true')
K.persist(TQ/'setdelta03/r01',payload,cli.parse_args().check)
print({k:K.digest(v)for k,v in payload.items()})

