"""Build/display only approved package metadata. This script never decodes artwork."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

U = Path(__file__).resolve().parent
P = U.parents[2]
ROOT = P.parents[5]
T = ROOT/'临时'/'Wingless-FullMotion-20261219'
R = T/'release'
H = T/'speech'/'inspection'/'event'
RUNS = T/'speech'/'release'
MASTER = R/'combo'/'motion'/'cg'/'index.json'
BROWSER = P/'project'/'motion'/'catalog'/'index.json'
GATE = P/'cg'/'release_gate.jsonl'
ORDER = 'ec55609d2ae803207245d485d4b501d267513400b01373fef1e2a8ff7a5346ab'
PINS = {
    MASTER:'93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d',
    BROWSER:'8fa832d5cbce9fcd248abfebc0a2a3826dd838d93dbc951a5eb9285ec300c355',
    GATE:'9c803c0688fffcc7926b503c808fafc5f8c234cfb1c7d6ea7640fde91a81a18f',
}
BATCHES = {'A':(1,62),'B':(63,122),'C':(123,183),'D':(184,242)}
FILES = ('art','low','high','half','shut')


def sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source,'sha256').hexdigest()


def records(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines() if line]


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def dump(rows):
    return ''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows).encode('utf8')


def bounds(card,eye,pad=23):
    # Conservative viewport envelope including draw-time motion, used only for measuring and viewing.
    w,h = card['size']
    x,y,rx,ry = card['rect']
    ratio = min(1440/w,1080/h)
    dx,dy = eye.get('metric',[1,1])
    ca,sa = math.cos(eye['angle']),math.sin(eye['angle'])
    x0,y0 = eye['origin']
    span = [z for line in eye['line'] for z in line]
    pts = []
    for ex in (eye['lo'],eye['hi']):
        for ey in (min(span),max(span)):
            px = x0+(ca*ex-sa*ey)*eye['factor']/dx
            py = y0+(sa*ex+ca*ey)*eye['factor']/dy
            pts.append(((1440-w*ratio)*.5+(px-x)*w*ratio/rx,(1080-h*ratio)*.5+(py-y)*h*ratio/ry))
    xx,yy = zip(*pts)
    return [max(0,math.floor(min(xx))-pad),max(0,math.floor(min(yy))-pad),
            min(1440,math.ceil(max(xx))+pad),min(1080,math.ceil(max(yy))+pad)]


def build():
    for f,value in PINS.items():
        if sha(f)!=value: raise ValueError('Frozen metadata mismatch '+f.name)
    accepted = {g['id']:g for g in records(GATE) if g['gate']=='released' and g['packaged'] and g['runtime'] and g['id']==g['main_id']}
    cg = read(BROWSER)['cg']
    cards = read(MASTER)['items']
    assert len(cg)==len(cards)==len(accepted)==242
    assert set(accepted)==set(cards)=={r['id'] for r in cg}
    assert hashlib.sha256(''.join(r['id']+' '+r['sha256']+'\n' for r in cg).encode()).hexdigest()==ORDER
    agenda=[]
    for n,r in enumerate(cg,1):
        k=r['id']
        g,card = accepted[k],cards[k]
        assert r['eligible'] is True and r['sha256']==card['sha256'] and r['file']=='res://motion/assets/'+r['sha256']+'.blob'
        assert r['mode']==card['mode']==g['mode'] and card['size']==r['size']
        windows=[]
        for i,p in enumerate(card['people']):
            boxes=[bounds(card,e) for e in p.get('eyes',[])]
            if not boxes: continue
            left,top,right,bottom=zip(*boxes)
            box=[max(0,min(left)-32),max(0,min(top)-30),min(1440,max(right)+32),min(1080,max(bottom)+30)]
            assert box[2]>box[0] and box[3]>box[1]
            windows.append(dict(person=i,eyes=boxes,box=box))
        assert sum(len(z['eyes']) for z in windows)==g['eyes']
        tags = FILES[:1 if r['mode']=='static' else (5 if windows else 3)]
        batch=next(b for b,(lo,hi) in BATCHES.items() if lo<=n<=hi)
        agenda.append(dict(n=n,batch=batch,id=k,sha256=r['sha256'],group=r['group'],mode=r['mode'],
            actor=r['actor'],size=r['size'],people=len(card['people']),eyes=g['eyes'],tags=tags,windows=windows,hint=g['reason']))
    assert Counter(a['mode'] for a in agenda)=={'motion':236,'static':6}
    assert sum(a['eyes'] for a in agenda)==419 and sum(len(a['windows']) for a in agenda)==221
    assert sum(len(a['tags']) for a in agenda)==1066
    return agenda,cards


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--init',action='store_true')
    cli.add_argument('--batch',choices=list(BATCHES))
    opt=cli.parse_args()
    rows,_=build()
    nav=U/'agenda.jsonl'
    if opt.init and not nav.exists():
        with nav.open('xb') as f: f.write(dump(rows))
    if nav.read_bytes()!=dump(rows): raise ValueError('Navigation does not match package')
    print('agenda.jsonl',sha(nav))
    for name in BATCHES:
        if opt.batch and name!=opt.batch: continue
        group=[r for r in rows if r['batch']==name]
        print(name,BATCHES[name],len(group),'motion',sum(r['mode']=='motion' for r in group),
              'eyes',sum(r['eyes'] for r in group),'frames',sum(len(r['tags']) for r in group))
        if opt.batch:
            for r in group:
                hint='手握蓝色纸卷，另一只手落在纸面。' if r['n']==214 else r['hint']
                print(r['n'],r['id'],r['actor'],r['people'],r['eyes'],hint)

