"""Read captured RGB pixels, no image creation or writes. Python 3.10+, NumPy."""
import argparse
import hashlib
import json
import math
import re
import numpy as np
from verify import P, ROOT, require, versions, inventory, sha

RELEASE = ROOT/'临时/Wingless-FullMotion-20261219/speech/release'
PHASES = ('end','mute','rest','weak','half','peak')

def rgb_hash(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1048576), b''):
            h.update(block)
    return h.hexdigest()

def merged_table(digest):
    paths = (RELEASE/'history'/(digest+'.json'),P/'speech/project/motion/faces/speech.json')
    for path in paths:
        if path.is_file():
            b=path.read_bytes()
            if sha(b)==digest:
                return json.loads(b)
    raise ValueError('No frozen geometry for '+digest)

def load_batch(name, scope):
    require(re.fullmatch('[a-zA-Z0-9_-]+',name),'bad label')
    path=RELEASE/name
    result=json.loads((path/'result.json').read_bytes())
    probe=json.loads((path/'probe.json').read_bytes())
    actual=json.loads((path/'actual.json').read_bytes())
    require(result['source_unchanged'] and not probe['errors'] and not result['errors'],name,'capture failed')
    vis=probe['details']['visibility']
    overlay=actual['overlay']['overlay']
    require(vis['speech']==overlay['motion/faces/speech.json'],name,'wrong geometry digest')
    geometry=merged_table(vis['speech'])
    data=(path/'mouth.jsonl').read_bytes()
    raw=path/'mouth.rgb'
    require(sha(data)==vis['index'] and raw.stat().st_size==vis['bytes'] and
            rgb_hash(raw)==vis['rgb'],name,'changed pixels')
    lines=data.splitlines()
    require(len(lines)==vis['count'],name,'missing screen rows')
    eligible={}
    for flat in lines:
        row=json.loads(flat)
        key=row['id']
        if key not in scope:
            continue
        require(key not in eligible and row['available'] and row['ready'] and row['voice'],
                name,key,'bad actor metadata')
        require(row['sha256']==scope[key]['sha256'],key,'wrong source')
        require(row['speech_kind']==geometry[key]['kind'],key,'wrong recipe')
        eligible[key]=row
    batch=dict(index=vis['index'],rgb=vis['rgb'],geometry=vis['speech'],window=probe['window'],
               shader=overlay['motion/faces/speech.gdshaderinc'],selected=len(eligible))
    return batch,raw,eligible,geometry

def read_pixels(f, row):
    _,_,w,h=row['roi']
    out={}
    for phase in PHASES:
        s=row['states'][phase]
        require(s['bytes']==w*h*3,row['id'],'bad dimensions')
        f.seek(s['offset'])
        out[phase]=np.frombuffer(f.read(s['bytes']),dtype=np.uint8).reshape(h,w,3).astype(np.int16)
    return out

def tests(record, row, f):
    frames=read_pixels(f,record)
    x0,y0,w,h=record['roi']
    rx,ry,rw,rh=record['rect']
    cx,cy=record['center']
    sx,sy=record['scale']
    x,y=np.meshgrid((np.arange(w)+.5+x0-cx)/sx+rx+rw*.5,(np.arange(h)+.5+y0-cy)/sy+ry+rh*.5)
    if 'turn' in row:
        mx,my,theta=row['turn']
        x,y=(mx+(x-mx)*math.cos(theta)+(y-my)*math.sin(theta),
             my-(x-mx)*math.sin(theta)+(y-my)*math.cos(theta))
    left,right=row['x']
    den=(x-left)/(right-left)
    if 'safe' in row:
        top,bot=row['safe']
    else:
        top=np.interp(den,np.linspace(0,1,len(row['top'])),row['top'])
        bot=np.interp(den,np.linspace(0,1,len(row['bottom'])),row['bottom'])
    # One measured panel pixel for the antialiased projection of edges.
    outside=(x<left-1/sx)|(x>right+1/sx)|(y<top-1/sy)|(y>bot+1/sy)
    # Hard exclusions have no such tolerance.
    guard=np.zeros_like(outside)
    if 'protect' in row:
        l,t,d,e=row['protect']
        guard=(x>=l)&(x<l+d)&(y>=t)&(y<t+e)
    delta=np.maximum.reduce([np.abs(v-frames['end']).max(-1) for v in frames.values()])
    fixed=np.zeros_like(outside)
    if row['kind']=='cavity' and row.get('lift')==1.0:
        edge=np.interp(den,np.linspace(0,1,len(row['lower'])),row['lower'])
        fixed=(x>=left)&(x<=right)&(y>=edge+1/sy)&(y<=bot+6/sy)
    def changes(a,b):
        return int((np.abs(frames[a]-frames[b]).max(-1)>10).sum())
    evidence={'mute_same':bool(np.array_equal(frames['end'],frames['mute'])),
              'end_rest':changes('end','rest'),'rest_weak':changes('rest','weak'),
              'weak_half':changes('weak','half'),'half_peak':changes('half','peak'),
              'rest_peak':changes('rest','peak'),'end_peak':changes('end','peak'),
              'outside':int(((delta>10)&outside).sum()),
              'protected':int(((delta>10)&guard).sum()),
              'guard_samples':int(guard.sum()),
              'fixed_lower_samples':int(fixed.sum()),
              'fixed_lower_changed':int(((delta>10)&fixed).sum()),
              'phase_hashes':{p:sha(frames[p].astype(np.uint8).tobytes()) for p in PHASES}}
    return evidence

def report(labels, version):
    scope=inventory()
    selected=versions()[version]
    entries={}
    runs={}
    for label in labels:
        batch,raw,eligible,table=load_batch(label,scope)
        runs[label]=batch
        with raw.open('rb') as f:
            for k,m in eligible.items():
                if selected[k]!=table[k]:
                    continue
                entries[k]=dict(batch=label,**tests(m,table[k],f))
    counts={field:sum(v[field] for v in entries.values()) for field in
            ('outside','protected','guard_samples','fixed_lower_samples','fixed_lower_changed')}
    counts.update(mute_different=sum(not v['mute_same'] for v in entries.values()),
                  active_rest_peak=sum(v['rest_peak']>0 for v in entries.values()))
    return dict(version=version,runs=runs,covered=len(entries),pending=sorted(set(scope)-set(entries)),
                counts=counts,entries=entries)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('labels',nargs='+',help='release batches in oldest to newest order')
    cli.add_argument('--version',choices=list(versions()),default=list(versions())[-1])
    cli.add_argument('--summary',action='store_true')
    args=cli.parse_args()
    out=report(args.labels,args.version)
    if args.summary:
        out.pop('entries')
    print(json.dumps(out,ensure_ascii=False,indent=2,sort_keys=True))
