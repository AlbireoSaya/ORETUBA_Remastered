"""Build the reviewed CG eyelid tables with Python 3.11+, Pillow and NumPy.

Default: recompute and compare with the frozen eye, coverage and audit
tables. Pass --write only to rebuild this module's three numeric tables.
Reading a frame is restricted to the positively reviewed SHA intersection.
"""
from __future__ import annotations
import argparse
import copy
import json
import math
from collections import Counter
import numpy as np
from eligible import HERE, rows, check, digest, read
from guides import CUSTOM, contour, CORNERS, RIMS
from landmarks import GUIDES, RETAIN, CAVEAT, MIRROR
from trace import diagnostics, fit


def packed(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':'))


def validate(k, actor, e, r, p, card):
    src=e['origin']
    xs=np.array(e['line'],float)
    check(0<e['weight']<100 and xs.shape==(17,5),(k,actor))
    check(e['actor']==actor and p['head'],(k,actor))
    check(abs(e['angle'])<math.pi and np.all(np.isfinite(xs)),k)
    ix,iy,rx,ry=e['iris']
    check(rx>0 and ry>0 and xs[0,0]<ix<xs[-1,0],k)
    check(np.interp(ix,xs[:,0],xs[:,1])<iy<np.interp(ix,xs[:,0],xs[:,3]),(k,e['iris']))
    co,si=math.cos(e['angle']),math.sin(e['angle'])
    local=np.column_stack([np.repeat(xs[:,0],2),xs[:,[1,3]].ravel()])
    world=src+local@np.array([[co,si],[-si,co]])
    check((world>=0).all() and (world<np.asarray(r['size'])).all(),(k,'image edge',world.tolist()))
    # Independent check of identity and coordinate conversions, including
    # non-4:3 sources where a single shared scale is insufficient.
    rect=card['rect']
    scale=np.array(r['size'])/rect[2:]
    stage=np.array(src)/scale+rect[:2]
    x,y,w,h,d=p['head'][0][:5]
    u,v=np.cos(np.deg2rad(d)),np.sin(np.deg2rad(d))
    dx,dy=stage-[x,y]
    radius=math.hypot((dx*u+dy*v)/w,(dy*u-dx*v)/h)
    check(radius<1.25,(k,actor,radius))
    back=(world/scale+rect[:2]-stage)*scale@np.array([[co,-si],[si,co]])
    check(np.max(np.abs(back-local))<1e-8,k)
    return round(radius,4)


def generate(k):
    row,card=rows[k]
    label=row['id']
    ref=MIRROR.get(k,k)
    base,other=rows[ref]
    check(row['sha256']==base['sha256'] and row['size']==base['size'],label)
    check(len(card['people'])==len(other['people']),label)
    im=read(k)
    eyes=[]
    audit=[]
    actors=[]
    for i,p in enumerate(card['people']):
        marked=[copy.deepcopy(v) for v in CUSTOM.get(ref,[]) if v['actor']==i]
        seeds=GUIDES.get(ref,{}).get(i,[])
        check(not (marked and seeds),label)
        for z,s in enumerate(seeds):
            marked.append(contour(ref,i,z,fit(im,i,s)))
        keep=RETAIN.get(ref,{}).get(i,'')
        caveat=CAVEAT.get(ref,{}).get(i,'')
        if not p['head']:
            keep='只露出局部身体或衣物，无头部区域。'
        check(0<=len(marked)<=2 and (bool(marked)!=bool(keep)),(label,i))
        check((len(marked)==1)==bool(caveat),(label,i,'incomplete pair'))
        for j,e in enumerate(marked):
            radius=validate(k,i,e,row,p,card)
            q=diagnostics(im,e)
            check(q['ink']>=.70 and q['rim']>=.70 and q['pupil']>=.42,(label,i,q))
            q.update(actor=i,eye=j,head_radius=radius,
                     method=('traced' if not seeds else 'corner' if (ref,i,j) in CORNERS else
                             'rim' if (ref,i,j) in RIMS else 'ink'))
            audit.append(q)
        eyes.extend(marked)
        actors.append(dict(actor=i,eyes=len(marked),reason=keep or caveat))
    check(len(eyes)<=8,label)
    reasons=list(dict.fromkeys(a['reason'] for a in actors if a['reason']))
    common=dict(id=label,sha256=row['sha256'])
    item=dict(**common,eyes=eyes)
    coverage=dict(**common,eyes=len(eyes),reason=''.join(reasons),actors=actors)
    if ref!=k:
        coverage['identical_to']=base['id']
    evidence=dict(id=label,alignments=audit)
    return item,coverage,evidence


def tables():
    planned=set(GUIDES).union(RETAIN,CUSTOM,MIRROR)
    check(set(rows)==planned,('unowned',sorted(set(rows)^planned)))
    triples=[generate(k) for k in sorted(rows)]
    eyes,coverage,audit=zip(*triples)
    by_sha={}
    for e in eyes:
        check(by_sha.setdefault(e['sha256'],e['eyes'])==e['eyes'],e['id'])
    stats=dict(cards=len(eyes),unique=len(by_sha),
               marked=sum(bool(e['eyes']) for e in eyes),
               marked_unique=sum(bool(v) for v in by_sha.values()),
               retained=sum(not e['eyes'] for e in eyes),
               eyes=sum(len(e['eyes']) for e in eyes),unique_eyes=sum(len(v) for v in by_sha.values()),
               actors=sum(len(c['actors']) for c in coverage),
               blinking_actors=sum(int(a['eyes']>0) for c in coverage for a in c['actors']),
               multi_blink=sum(sum(int(a['eyes']>0) for a in c['actors'])>=2 for c in coverage),
               per_picture=dict(sorted(Counter(len(e['eyes']) for e in eyes).items())))
    result={name:''.join(packed(a)+'\n' for a in data).encode('utf8') for name,data in
            [('eyes.jsonl',eyes),('coverage.jsonl',coverage),('alignment.jsonl',audit)]}
    return result,stats


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    result,stats=tables()
    for name,data in result.items():
        dst=HERE/name
        if args.write and (not dst.exists() or dst.read_bytes()!=data):
            tmp=dst.with_suffix('.partial')
            tmp.write_bytes(data)
            tmp.replace(dst)
        check(dst.read_bytes()==data,name+' content changed')
        print(name,digest(data))
    print(packed(stats))


if __name__=='__main__':
    main()

