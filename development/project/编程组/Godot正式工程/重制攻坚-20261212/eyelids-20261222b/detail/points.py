"""Numerical calibration of small foreground masks in the existing iris atlas.

Coordinates are the 07 or first 22 QA eye rectangles. No assets are drawn
or resampled. Each hint is interpreted on a card's original RGBA texel grid.
"""
import csv
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

from base import HERE,EVENTS,sha,scope,emit

ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
D=HERE.parents[1]
PRE=D/'eyelids-20261221'
Q=ROOT/'临时/Wingless-Eyelids-20261221/qa'
A=ROOT/'临时/Wingless-Eyelids-20261222/qa'
LARGE=Path('E:/Wingless-Eyelids-20261222b/detail')
J=PRE/'integration/r07/project/motion/events'
load=lru_cache(None)(lambda path:json.loads(path.read_bytes()))
table=PRE/'reviews/eyelids07-逐图.tsv'
hints={int(r['槽位']):r for r in csv.DictReader(table.read_text('utf-8-sig').splitlines(),delimiter='\t')}
cards=load(EVENTS/'index.json')['items'] | load(J/'lids.json')
links=load(J/'links.json')
gids={r['slot']:r['picture_id'] for r in scope['gallery']}


def save(f,raw):
    f.parent.mkdir(exist_ok=True,parents=True)
    if f.exists():
        assert f.read_bytes()==raw
    else:
        with f.open('xb') as stream:stream.write(raw)


def write_json(f,obj):
    data=(json.dumps(obj,indent=2,ensure_ascii=False)+'\n').encode()
    save(f,data)
    return sha(data)


@lru_cache(None)
def source(which):
    slot=which if type(which)==int else which[0]
    r=hints[slot]
    if type(which)==int:
        entry=links['gallery'][gids[slot]]
        key=r['图库前缀']
        for d in [A/f'gallery{n:02}' for n in range(4,0,-1)]+[Q/r['图库采集']]:
            sample=load(d/'lids/result.json')['samples'].get(key)
            if sample and 'eyes' in sample:
                break
        assert sample['id']==gids[slot]
    else:
        uid=str(which[1])
        entry=links['story'][uid]
        for d in [A/f'story{n:02}' for n in range(4,0,-1)]+[Q/r['剧情采集']]:
            if (d/'lids/result.json').is_file():
                found=next(((k,v) for k,v in load(d/'lids/result.json')['samples'].items() if str(v.get('uid'))==uid or k.endswith('_'+uid)),None)
                if found:
                    key,sample=found
                    break
        assert sample['source']==entry['sha']
    assert entry['mode']=='motion' and sample['name']==entry['id']
    assert cards[entry['id']]['iris_slot']==slot
    return slot,entry,sample,d.name,key


def ease(a,b,x):
    q=np.clip((x-a)/(b-a),0.,1.)
    return q*q*(3.-2.*q)


class Panel:
    def __init__(self,which):
        self.which=which
        self.slot,entry,self.sample,self.tag,self.label=source(which)
        self.card=entry['id']
        self.desc=d=cards[self.card]['iris_patch']
        with (EVENTS/'iris.bin').open('rb') as f:
            f.seek(d['offset'])
            raw=f.read(d['bytes'])
        assert sha(raw)==d['digest']
        l,t,w,h=d['region']
        self.original=np.frombuffer(raw,np.uint8).reshape(h,w,4)
        self.valid=self.original[:,:,3]==255
        self.work=self.original[:,:,:3].astype(float)
        self.notes=[]
        # The artwork rectangle is fitted per request, not per named card.
        sx,sy,sw,sh=entry['rect']
        x0,y0,gw,gh=self.sample['geometry'][:4]
        ax,ay,aw,ah=d['rect']
        px=ax+(l+.5+np.arange(w))*aw/d['size'][0]
        py=ay+(t+.5+np.arange(h))*ah/d['size'][1]
        self.screen_x=x0+(px-sx)*gw/sw-.5
        self.screen_y=y0+(py-sy)*gh/sh-.5

    def xy(self,eye):
        a,b,w,h=self.sample['eyes'][eye-1]['box']
        return self.screen_x[None,:]-a,self.screen_y[:,None]-b

    def colour(self,eye,x,y,radius=1.85,mode='middle'):
        X,Y=self.xy(eye)
        r=(X-x)**2+(Y-y)**2
        ys,xs=np.where(r<=radius**2)
        assert len(xs),(self.slot,eye,x,y)
        v=self.original[ys,xs,:3].astype(float)
        sort=np.argsort(v[:,0]+v[:,1])
        if mode=='dark':return v[sort[len(xs)//4]]
        if mode=='light':return v[sort[3*len(xs)//4]]
        return v[sort[len(xs)//2]]

    def apply(self,eye,weight,donor,code,control):
        weight=np.where(self.valid,weight,0.)
        assert 0<=weight.min()<=weight.max()<=1.00001
        before=self.work.copy()
        self.work+=(donor-self.work)*weight[:,:,None]
        change=abs(np.rint(self.work)-np.rint(before)).max(axis=2)
        self.notes.append(dict(eye=eye,kind=code,guide=list(control),count=int((change>0).sum()),
                               max_delta=int(change.max()),sample=[int(v) for v in donor] if donor.ndim==1 else None))

    def point(self,eye,ax,ay,bx,by,radius,strength=.88,*,dark=True):
        X,Y=self.xy(eye)
        dx,dy=bx-ax,by-ay
        norm=dx*dx+dy*dy
        u=((X-ax)*dx+(Y-ay)*dy)/norm
        across=abs((X-ax)*dy-(Y-ay)*dx)/norm**.5
        pen=radius*np.clip(1.-u,0.,1.)
        fringe=max(.76,.46*max(self.screen_x[1]-self.screen_x[0],self.screen_y[1]-self.screen_y[0]))
        weight=1.-ease(pen-fringe,pen+fringe,across)
        weight*=ease(.0,.22,u)*(1.-ease(.82,1.035,u))
        colour=self.colour(eye,ax,ay,mode='dark')
        if dark:
            weight*=ease(0.,28.,self.work[:,:,0]-colour[0])
        self.apply(eye,weight*strength,colour,'taper',(ax,ay,bx,by,radius,strength))

    def spot(self,eye,x,y,rx,ry,dx,dy,strength=.86,mode='middle'):
        X,Y=self.xy(eye)
        band=((X-x)/rx)**2+((Y-y)/ry)**2
        donor=self.colour(eye,dx,dy,mode=mode)
        self.apply(eye,(1.-ease(.08,1.,band))*strength,donor,'blend',(x,y,rx,ry,dx,dy,strength))

    def finish(self):
        result=self.original.copy()
        result[:,:,:3]=np.clip(np.rint(self.work),0,255).astype('uint8')
        dirty=(result!=self.original).any(axis=2)
        assert np.all(self.valid[dirty])
        assert (self.original[:,:,3]==result[:,:,3]).all()
        facts=dict(slot=self.slot,card=self.card,art=self.sample['source'],reference=self.tag+'/'+self.label,
                   changed=int(dirty.sum()),guides=self.notes)
        return result.tobytes(),facts


def panels(spec,skip=None):
    for key,tips in spec.items():
        if skip and key not in skip:continue
        p=Panel(key)
        for hint in tips:
            if hint[0]=='s':p.spot(*hint[1:])
            else:p.point(*hint)
        yield p


def publish(tag,rows,items):
    data=bytearray()
    patches={}
    shared={}
    report=[]
    for p in items:
        buf,info=p.finish()
        assert info['changed'] and p.card not in patches and len(buf)==p.desc['bytes'],info
        assert all(h['count'] for h in info['guides']),info
        addr=p.desc['offset']
        if addr not in shared:
            shared[addr]=(len(data),sha(buf))
            data.extend(buf)
        offset,signature=shared[addr]
        assert sha(buf)==signature,(p.slot,addr)
        patches[p.card]=dict(p.desc,offset=offset,digest=signature)
        report.append(info)
    emit(tag,rows)
    if patches:
        f=LARGE/tag/'project/motion/events/iris.bin'
        assert f.resolve()==f and f.is_relative_to(LARGE)
        save(f,data)
        print('iris.bin',len(data),sha(data))
        print('patch.json',len(patches),write_json(HERE/tag/'patch.json',patches))
        print('checks.json',sum(r['changed']for r in report),write_json(HERE/tag/'checks.json',report))
