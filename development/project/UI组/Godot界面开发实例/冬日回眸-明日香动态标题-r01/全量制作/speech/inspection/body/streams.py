"""Audit body-stream support on real alpha vertices. A transparent tip is not a failure by itself."""
import sys,json
from collections import Counter
import numpy as np
from measure import roster,read,lines,receipt,sha,Mesh,json_value,length,frame_span,SCALES,ORIGINAL


def smooth(low,high,t):
    u=np.clip((t-low)/(high-low),0,1)
    return u*u*(3-2*u)


def run(label):
    rows,profiles,saved=roster()
    path,probe=receipt(label,'inspector',saved)
    marks=probe['details']['landmarks']
    assert marks['ok'] and sha(path/'landmarks.jsonl')==marks['marks']
    by={}
    for r in lines(path/'landmarks.jsonl'):
        if r['id']==r['body']['group_id']:
            by.setdefault(r['id'],[]).append(r['body'])
    buf=(path/'body.mesh').read_bytes()
    result=[]
    special=[]
    for k,frames in by.items():
        meta=frames[0]['meta']
        if meta['kind']!='body':
            special.append(k)
            continue
        body=profiles[k]['body']
        if label not in ORIGINAL and k in SCALES:
            body={**body,'scale':SCALES[k]}
        mesh=Mesh(buf,meta,frames,body)
        pts=mesh.rest
        v=pts*mesh.z+mesh.shift
        seen=(mesh.alpha>=64)&((v>=0)&(v<[1440,1080])).all(axis=1)
        # With linear texture filtering, a transparent vertex can also move a
        # triangle whose other vertices cover the visible hair/sleeve.
        visible_tri=seen[mesh.ids].any(axis=1)
        support=np.zeros(pts.shape[0],dtype=bool)
        support[mesh.ids[visible_tri].ravel()]=True
        unpinned=np.ones(len(pts))
        for hand in body['hands']:
            local=(pts-hand['center'])/np.maximum(hand['radius'],1)
            unpinned=np.minimum(unpinned,smooth(1.08,2.18,length(local*local)))
        for role in ['hair','cloth']:
            strips=body[role]
            if not strips:continue
            signal=[]
            for strip in strips:
                start=np.array(strip['root'])
                axis=strip['tip']-start
                f=np.clip(((pts-start)*axis).sum(axis=1)/max(1,np.sum(axis*axis)),0,1)
                d=length(pts-start-f[:,None]*axis)/max(1,strip['width'])
                signal.append(smooth(0,.96,f)*(1-smooth(.35,1.5,d)))
            winner=np.argmax(np.array(signal),axis=0)
            for j,strength in enumerate(signal):
                field=(winner==j)&(strength>.0001)&(unpinned>0)
                valid=field&seen
                ink=field&support
                contact=np.nonzero(ink)[0]
                motion=0.
                if len(contact):
                    motion=frame_span(mesh.delta[:,contact]*mesh.z)
                result.append(dict(id=k,kind=role,strip=j,with_weight=int(field.sum()),
                    surface=int(valid.sum()),support=int(ink.sum()),
                    peak=float((strength*unpinned)[ink].max())if len(contact)else 0.,motion=motion))
    assert len(by)==440
    return dict(run=label,sheet_or_mapped=special,stream_count=Counter(x['kind']for x in result),
        zero=[x for x in result if not x['support'] or not x['motion']],data=result)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(run(sys.argv[1]),default=json_value))
