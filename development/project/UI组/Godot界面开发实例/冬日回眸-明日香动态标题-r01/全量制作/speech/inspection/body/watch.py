"""Verify peer-reported edges against the exact preexisting signed sources."""
import json
import numpy as np
from PIL import Image
from measure import P,ROOT,T,S,sha,read,roster,json_value,lines,Mesh,PHASES

CHECKS={
    'eri01':[(915,1116),(917,1116)],
    'hiy_e10s':[(1566,1272)],
    'hiy03b':[(704,988)],
    'sak02b':[(680,718)],
    **{'nar02'+s:[(555,458),(555,456)]for s in ('','a','b','c','n')},
}


def run():
    manifest=read(T/'speech/inspection/body/sight-images.json')
    assert manifest['verified']==682
    rows,profiles,saved=roster()
    library=P.parents[3]/'资源组/美术统一_超分/立绘'
    marks=ROOT/'parts03/landmarks.jsonl'
    reg=read(T/'speech/inspection/body/parts03-body.json')
    assert sha(marks)==reg['marks'] and sha(marks.parent/'body.mesh')==reg['binary']
    mesh=(marks.parent/'body.mesh').read_bytes()
    frames={}
    for r in lines(marks):
        k=r['id']
        if k==r['body']['group_id']:frames.setdefault(k,[]).append(r['body'])
    index={row['id']:row for i in range(1,6)for row in read(P/'speech/inspection/body/sight'/f'{i:02d}.json')['rows']}
    observations={}
    for code,spots in CHECKS.items():
        k='portrait:'+code
        row=rows[k]
        assert row['eligible'] and row['sha256']==sha(library/(code+'.png'))
        raw=library/(code+'.png')
        seq=frames[reg['rows'][k]['representative']]
        body=profiles[k]['body']
        rig=Mesh(mesh,seq[0]['meta'],seq,body)
        with Image.open(raw) as rgb:
            assert rgb.mode=='RGBA' and list(rgb.size)==row['size']
            X=np.asarray(rgb)
        facts={'sha256':sha(raw),'size':row['size'],'pose':row['pose_id'],'native':[]}
        if code=='eri01':
            facts['last_column']=[int(X[y,-1,3])for y in range(1090,1150)]
            facts['x915_opaque_rows']=int((X[1090:,915,3]>128).sum())
            assert facts['x915_opaque_rows']==36 and max(facts['last_column'])==78
        if code.startswith('nar02'):
            assert (X[458,554:559,3]>127).all() and (X[456,554:559,3]<128).all()
            facts['shoulder_alpha']={str(y):X[y,554:559,3].tolist()for y in range(454,461)}
        if code=='sak02b':
            assert list(X[718,680])==[120,111,115,37]
            facts['nearby_alpha']=X[716:721,678:683,3].tolist()
        if code=='hiy_e10s':assert list(X[1272,1566])==[43,44,43,255]
        if code=='hiy03b':assert X[988,704,3]==0
        area=index.get(k)
        shots=[]
        if area is not None:
            for path in area['frames']:
                label,file=path.split('/')
                raw_frame=ROOT/path
                assert sha(raw_frame)==manifest['evidence'][label]['files'][file]
                with Image.open(raw_frame)as f:shots.append(np.asarray(f))
        for x,y in spots:
            at=np.asarray([[x+.5,y+.5]])
            offsets,inside,alpha=rig.project(at)
            pixels=[]
            for col,j in enumerate([1,4]):
                t=PHASES[j]
                uv=(at*rig.z+rig.shift+offsets[j])[0]
                q={'t':t,'at':np.round(uv,3)}
                if shots:
                    a,b=np.floor(uv).astype('i4')
                    q.update(pixel=shots[col][b,a].tolist(),nearby=shots[col][b-1:b+2,a-1:a+2].min(axis=0).min(axis=0).tolist())
                pixels.append(q)
            facts['native'].append(dict(at=[x,y],rgba=X[y,x].tolist(),rendered=pixels))
        observations[code]=facts
    return observations


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(run(),ensure_ascii=False,default=json_value))
