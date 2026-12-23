"""Read-only checks for the approved special portraits. Python 3.10+, Pillow.

Examples from this folder:
    python -B verify.py
    python -B verify.py --merged
    python -B verify.py --records
SHA-256 binds the original signed inventory and the source art. The program
does not launch the engine, write images or modify any index.
"""
from pathlib import Path
import argparse
from collections import Counter
import hashlib
import json
import math
from PIL import Image
from profiles import rows, encode
from refinements import refine
from polish import polished
from articulation import pucker
from teeth import alignment
from oriented import oriented
from rim import settled
from profile_chin import locked_chin

HERE = Path(__file__).resolve().parent
P = HERE.parents[1]
S = P.parent
ROOT = S.parents[4]
MOTION = S / 'project/motion'
SCOPE = {
    MOTION/'portraits/index.json': '36dce44be302f613d7c499f788b68580ea20f0bdb06d945ca576267683951b98',
    MOTION/'catalog/index.json': '8fa832d5cbce9fcd248abfebc0a2a3826dd838d93dbc951a5eb9285ec300c355',
    P/'catalog/portraits.jsonl': '6beff70a96587acdf05890ad3949beef8ff59c41c2b7b41f3376ce583eb21681',
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def require(condition, *what):
    if not condition:
        raise ValueError(' '.join(map(str, what)))

def at(vals, u):
    pos = u*(len(vals)-1)
    i = min(len(vals)-2, max(0, int(pos)))
    return vals[i] + (pos-i)*(vals[i+1]-vals[i])

def versions():
    return {'speech.json': rows, 'speech.v2.json': refine(), 'speech.v3.json': polished(),
            'speech.v4.json': pucker(), 'speech.v5.json': alignment(),
            'speech.v6.json': oriented(), 'speech.v7.json': settled(),
            'speech.v8.json': locked_chin()}

def inventory():
    raw = [p.read_bytes() for p in SCOPE]
    for p,d in zip(SCOPE,raw):
        require(sha(d) == SCOPE[p], 'changed inventory',p)
    source = json.loads(raw[0])['portraits']
    approved = {r['id']: r for r in json.loads(raw[1])['portraits']}
    require(len(source) == len(approved) == 1667, 'signed library count')
    preserved = {r['id'] for r in source if r['facial']['mouth'].get('preserve')}
    focus = {r['id'] for r in source if r['id'].startswith(('portrait:ban','portrait:bok'))}
    require(len(preserved) == 52 and len(focus) == 13 and preserved & focus == {'portrait:bok01'},
            'review scope')
    selected = preserved | focus
    originals = {r['id']: r for r in map(json.loads, raw[2].splitlines()) if r['id'] in selected}
    require(set(originals) == selected and len(originals) == 64, 'source scope')
    for r in source:
        key = r['id']
        if key not in selected:
            continue
        m, cat, art = r['facial']['mouth'], approved[key], originals[key]
        require(r['eligible'] and cat['eligible'] and art['eligible'] and m['visible'] and m['speak'],
                key,'not approved')
        for field in ('sha256','size','actor_id','variant'):
            require(cat[field] == art[field],key,field)
        require(cat['actor_id'] == r['character_id'],key,'actor')
        path = (ROOT/art['file']).resolve()
        require(path.is_relative_to(ROOT) and path.suffix.lower() == '.png', key,'asset location')
        require(sha(path.read_bytes()) == art['sha256'],key,'art changed')
        with Image.open(path) as image:
            require(list(image.size) == cat['size'], key,'art size')
    return originals

def check_row(key, r, table, originals):
    w, h = originals[key]['size']
    x0,x1 = r['x']
    count = len(r['upper'])
    require(0 <= x0 < x1 <= w and 17 <= count <= 65, key,'horizontal range')
    require(r['kind'] in ('line','teeth','cavity') and r['gap'] > 0 and 0 <= r['lift'] <= 1,
            key,'type or aperture')
    for name in ('upper','lower','gate','top','bottom','split'):
        if name in r:
            require(len(r[name]) == count and all(math.isfinite(y) for y in r[name]),key,name)
    require(all(0 <= z <= 1 for z in r.get('gate',[])),key,'contact gate')
    require(('safe' in r) != ('top' in r or 'bottom' in r),key,'missing or conflicting guard')
    a,b = r.get('safe',(0,0))
    tt,bb = r.get('top',[a]*count),r.get('bottom',[b]*count)
    cu,cl = r['upper'],r['lower']
    require(all(0 <= t < u <= s <= l < d <= h for t,u,s,l,d in
                zip(tt,cu,r.get('split',cu),cl,bb)), key,'crossed contour')
    require((cu==cl) == (r['kind']=='line'),key,'closed/open mismatch')
    require('split' not in r or r['kind']=='teeth',key,'seam type')
    require('carry' not in r or (r['kind']=='cavity' and 0<r['carry']<=x1-x0),key,'lip guard')
    require('enamel' not in r or (r['kind']=='teeth' and .12<=r['enamel']<=1),key,'enamel')
    require('rest' not in r or (r['kind']=='cavity' and .04<=r['rest']<=.82),key,'rest')
    if 'turn' in r:
        cx,cy,theta = r['turn']
        require(key in ('portrait:sak01i','portrait:sak02i') and r['kind']=='cavity',key,'orientation')
        for i in range(count):
            x = x0+(x1-x0)*i/(count-1)
            for y in (tt[i],cu[i],cl[i],bb[i]):
                px = cx+(x-cx)*math.cos(theta)-(y-cy)*math.sin(theta)
                py = cy+(x-cx)*math.sin(theta)+(y-cy)*math.cos(theta)
                require(0 <= px <= w and 0 <= py <= h,key,'oriented range')
    if key.startswith('portrait:chi'):
        px,py,pw,ph = r['protect']
        require(x0 - (px+pw) >= 2, key,'cigarette gap')
    if 'protect' in r:
        px,py,pw,ph = r['protect']
        require(0 <= px < px+pw <= w and 0 <= py < py+ph <= h,key,'guard box')
        require(px+pw<=x0 or px>=x1 or py>=max(bb) or py+ph<=min(tt),key,'guard overlap')
    src = r.get('donor')
    if not src:
        require(r['kind']=='cavity' or key.startswith('portrait:mar'),key,'missing own reference')
        return
    require(r['kind']!='cavity' and src in table and table[src]['kind']=='cavity',key,'source type')
    require(originals[key]['actor_id']==originals[src]['actor_id'],key,'cross-actor reference')
    u,v,s,t = r['donor_band']
    require(0<=u<v<=1 and 0<=s<t<=1,key,'source band')
    donor=table[src]
    if 'depth' in r:
        x,y = r['depth']
        x0,x1 = donor['x']
        p = (x-x0)/(x1-x0)
        require(0<=p<=1 and at(donor['upper'],p)<y<at(donor['lower'],p),key,'source depth')

def sample_references(table, originals):
    results=[]
    seen=set()
    for r in table.values():
        if 'donor' not in r:
            continue
        src=r['donor']
        token=(src,tuple(r['donor_band']))
        if token in seen:
            continue
        seen.add(token)
        u0,u1,v0,v1 = r['donor_band']
        donor=table[src]
        a,b = donor['x']
        pale=warm=0
        with Image.open(ROOT/originals[src]['file']) as im:
            for i in range(128):
                u=u0+(u1-u0)*i/127
                x=int(a+(b-a)*u)
                top,bottom=at(donor['upper'],u),at(donor['lower'],u)
                for j in range(19):
                    v=v0+(v1-v0)*j/18
                    y=int(top+(bottom-top)*v)
                    rr,gg,bb,*alpha = im.getpixel((x,y))
                    require(not alpha or alpha[0]==255,src,'alpha')
                    pale+=int(bb>160 and bb>rr-27 and bb>gg-13)
                    warm+=int(rr-gg>46 and bb>=gg-22)
        results.append(dict(id=src,band=r['donor_band'],samples=128*19,pale=pale,warm=warm))
    return sorted(results,key=lambda d:(d['id'],d['band']))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--records',action='store_true',help='print one JSON object per portrait')
    ap.add_argument('--merged',action='store_true',help='also compare current shared candidate')
    args=ap.parse_args()
    originals=inventory()
    snapshots=versions()
    hashes={}
    for name, table in snapshots.items():
        raw=(HERE/name).read_bytes()
        require(raw==encode(table),name,'rebuild mismatch')
        require(set(table)==set(originals),name,'wrong IDs')
        hashes[name]=sha(raw)
        for key,r in table.items():
            check_row(key,r,table,originals)
    approved=json.loads((HERE/'priority.v5.json').read_bytes())
    require(len(approved)==13 and all(rows[k]==v for k,v in approved.items()),'pilot baseline')
    refs=sample_references(table,originals)
    if args.records:
        for k in sorted(table):
            r=table[k]
            o=originals[k]
            doc={'id':k,'actor':o['actor'],'size':o['size'],'art_sha256':o['sha256'],
                 'profile_sha256':sha(encode(r)),'fields':sorted(r),
                 'kind':r['kind'],'x':r['x'],'samples':len(r['upper']),'gap':r['gap'],
                 'source':r.get('donor',k if r['kind']=='cavity' else 'self pigment'),
                 'guard':r.get('protect'),'inclination':r.get('turn')}
            print(json.dumps(doc,ensure_ascii=False,separators=(',',':')))
        return
    stats={'snapshots':hashes,'signed_portraits':1667,'preserve':52,'priority':13,
           'overlap':['portrait:bok01'],'unique':len(originals),
           'actors':len({r['actor_id'] for r in originals.values()}),
           'kinds':dict(Counter(r['kind'] for r in table.values())),
           'fields':dict(Counter(f for r in table.values() for f in r)),
           'bands':refs}
    if args.merged:
        data=(P/'speech/project/motion/faces/speech.json').read_bytes()
        candidate=json.loads(data)
        require(all(candidate.get(k)==r for k,r in table.items()),'merged table has differing rows',
                [k for k,r in table.items() if candidate.get(k)!=r])
        stats.update(merged=sha(data),merged_rows=len(candidate))
    print(json.dumps(stats,ensure_ascii=False,sort_keys=True,indent=2))

if __name__=='__main__':
    main()
