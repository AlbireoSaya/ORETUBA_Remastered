"""Bridge between explicit source-pixel landmarks and the deformation chart."""
import copy
import hashlib
import json
import math
from anchors import P

ADDITIONS = P/'cg_eyes/eyes.jsonl'
CHANGES = P/'cg_eyes/r5/eyes.jsonl'
PROFILE = P/'cg_eyes/r6/eyes.jsonl'
RESERVED = set('asu62 mis63 mis63a xx_01 xx_01a e_xx_01a'.split())


def supplements(rows,review,allowed):
    # SHA grouping matters for aliases in the gallery, but must never admit
    # new scenes. Only cards already present after all reviews get eyes.
    grouped={}
    expected={'cg:'+k for k,v in allowed.items() if v['people'] and k not in RESERVED
              and not v['origin'].startswith('ota_delta:')}
    seen=set()
    assert hashlib.sha256(ADDITIONS.read_bytes()).hexdigest()=='0e1a373bf0ac1caeb830d1f04cec549cd002adb798e45162b65b74870c762c19'
    delta=CHANGES.read_bytes()
    assert hashlib.sha256(delta).hexdigest()=='06298b222130b97c4524830333fea1bc29fe4f130a62201dec6906237a37d19a'
    revisions={}
    for line in delta.decode('utf-8-sig').splitlines():
        if not line.strip():
            continue
        item=json.loads(line)
        key=item['id']
        assert key in expected and key not in revisions,key
        revisions[key]=item
    detail=PROFILE.read_bytes()
    assert hashlib.sha256(detail).hexdigest()=='e9a21abb977719a7424774899399f05dfc81fd2730935f9a30db1007596eebe2'
    patch=json.loads(detail)
    key='cg:mis72'
    assert patch['id']==key and patch['sha256']==revisions[key]['sha256']
    before=revisions[key]['eyes']
    after=patch['eyes']
    assert len(before)==len(after)==2 and before[1]==after[1]
    assert before[0]['actor']==after[0]['actor']==0
    assert all(before[0][f]==after[0][f] for f in ('origin','angle','iris'))
    # Keep the r5 cheek samples used for the tested r6 shot. Stretching the
    # eyelid over a dark lash must not shift the area used to sample skin.
    after[0]['swatch']=[before[0]['line'],before[0]['weight']]
    revisions[key]=patch
    for line in ADDITIONS.read_text('utf-8-sig').splitlines():
        if not line.strip():
            continue
        src=json.loads(line)
        key=src['id']
        assert key in expected and key not in seen,key
        seen.add(key)
        assert key in rows and review[key]['decision']=='ordinary' and review[key]['evidence'],key
        row=rows[key]
        assert row['variant'] in allowed and row['variant'] not in RESERVED,key
        assert row['sha256']==src['sha256'],key
        specs=src['eyes']
        if key in revisions:
            refined=revisions[key]
            assert refined['sha256']==src['sha256'],key
            assert [e['actor'] for e in specs]==[e['actor'] for e in refined['eyes']],key
            specs=refined['eyes']
        if not specs:
            continue
        assert len(specs)<=8
        prev=grouped.setdefault(row['sha256'],specs)
        assert prev==specs, ('inconsistent image alias',key)
    assert seen==expected, ('missing eye review',expected-seen)
    return grouped,seen


def distance(q,z):
    x,y,w,h=z[:4]
    theta=math.radians(z[4] if len(z)>4 else 0.)
    dx,dy=q[0]-x,q[1]-y
    u,v=math.cos(theta),math.sin(theta)
    return math.hypot((dx*u+dy*v)/w,(dy*u-dx*v)/h)


def attach(people,row,rect,eyes):
    w,h=row['size']
    sx,sy=w/rect[2],h/rect[3]
    for raw in eyes:
        spec=copy.deepcopy(raw)
        x,y=spec['origin']
        assert 0<=x<w and 0<=y<h,(row['id'],x,y)
        p=[round(rect[0]+x/sx,7),round(rect[1]+y/sy,7)]
        who=spec.pop('actor',None)
        if who is None:
            _,who=min((distance(p,z),ix) for ix,a in enumerate(people) for z in a['head'][:1])
        assert isinstance(who,int) and 0<=who<len(people), (row['id'],who)
        assert len(people[who]['eyes'])<2, (row['id'],who)
        assert people[who]['head'], (row['id'],who)
        line=spec['line']
        assert 9<=len(line)<=25 and all(len(a)==5 for a in line), row['id']
        assert all(left[0]<right[0] for left,right in zip(line,line[1:])),row['id']
        assert all(y0<=y1<=base for _,y0,y1,base,seam in line),row['id']
        assert 0<spec['weight']<100 and len(spec['iris'])==4
        eye={k:spec[k] for k in ('angle','weight','iris','line')}
        eye.update(origin=p,factor=1.,metric=[round(sx,7),round(sy,7)],style=int(spec.get('lens',0)))
        if 'fringe' in spec:
            assert row['id']=='cg:mis72' and who==0 and not people[who]['eyes']
            assert len(spec['fringe'])==5 and len(line)==17
            for strip in spec['fringe']:
                assert len(strip)==7 and all(math.isfinite(x) for x in strip)
                assert strip[0]<strip[1] and strip[3]>0 and all(0<=c<=1 for c in strip[4:])
            eye.update(fringe=spec['fringe'],swatch=spec['swatch'])
        people[who]['eyes'].append(eye)

