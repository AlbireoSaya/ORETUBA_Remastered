"""Read only the eye crops and finite-width iris atlas of rev12."""
from pathlib import Path
from functools import lru_cache
import io
import hashlib
import json
import math
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
P=HERE.parent
D=P.parent
ROOT=next(d for d in P.parents if (d/'Galgame.md').is_file())
T=Path('E:/Wingless-LidFollow-20261222/details')
BASE=Path('E:/Wingless-Gallery-20261222/integration/r12/project/motion/events')
ART=ROOT/'成品/我们没有翅膀 重制版/formal_data'
load=lambda p:json.loads(p.read_bytes())
sha=lambda x:hashlib.sha256(x).hexdigest()
base=load(P/'integration/baseline.json')
pin='d17decb22c9ae0173ab43535a08c1c777fff613bcf9f6e7dfef1b57f14a2a867'
assert base['base']==pin and base['manifest']=='5c3cd4cd1a076eb69df7a82e44a6c238f2070886b9f6e658126b25270ad53de4'
manifest=D/'gallery-revision-20261222/integration/r12/manifest.json'
assert sha(manifest.read_bytes())==base['manifest']
baseline=load(manifest)['files']
def payload(name):
    data=(BASE/name).read_bytes()
    assert sha(data)==baseline['motion/events/'+name]
    return data
cards=json.loads(payload('index.json'))['items']|json.loads(payload('lids.json'))
selected=(776,777,933,935,977,994,996,997,1068,1070)
assert sorted(base['owners']['g3'])==list(selected)
registry=load(ART/'gallery-catalog/index.json')['pictures']
@lru_cache(None)
def atlas():
    return payload('iris.bin')


def sampler(arr,x,y):
    xx=np.clip(x,0,arr.shape[1]-1.000001)
    yy=np.clip(y,0,arr.shape[0]-1.000001)
    a=xx.astype(int)
    b=yy.astype(int)
    ax=(xx-a)[...,None]
    by=(yy-b)[...,None]
    return ((1-ax)*arr[b,a]+ax*arr[b,a+1])*(1-by)+((1-ax)*arr[b+1,a]+ax*arr[b+1,a+1])*by


class Card:
    def __init__(self,n):
        assert n in selected
        self.slot=n
        rows=[r for r in base['configs'] if r['owner']=='g3' and base['active'][r['card']]==n]
        self.gallery=next(r for r in rows if isinstance(r['positions'][0],str))
        self.plot=next(r for r in rows if isinstance(r['positions'][0],int))
        self.key=rows[0]['card']
        assert len(rows)==2 and self.key==rows[1]['card']
        self.card=cards[self.key]
        self.chart=[e for person in self.card['people'] for e in person['eyes']]
        self.patch=d=self.card['iris_patch']
        self.offset=d['offset']
        buf=atlas()[self.offset:self.offset+d['bytes']]
        assert sha(buf)==d['digest']
        self.left,self.top,w,h=d['region']
        self.size=np.asarray(d['size'])
        self.before=np.frombuffer(buf,np.uint8).reshape(h,w,4)
        self.raw=self.before.copy()
        reg=registry[n-1]['image']
        assert reg['sha256']==self.gallery['sha'] and reg['size']==d['size']
        assert d['rect']==self.plot['rect']==self.gallery['rect']==[0,0,800,600]
        for kind,group,source in [('origin',self.gallery,ART/reg['file']),
                                  ('detail',self.plot,ART/'image-library/objects'/self.plot['sha'][:2]/(self.plot['sha']+'.png'))]:
            blob=source.read_bytes()
            assert sha(blob)==group['sha']
            with Image.open(io.BytesIO(blob)) as im:
                scale=np.asarray(im.size)/self.size
                bounds=np.rint([self.left-4,self.top-4,self.left+w+4,self.top+h+4]*np.tile(scale,2)).astype(int)
                piece=im.crop(tuple(bounds))
                setattr(self,kind,np.array(piece.convert('RGB'),np.float64))
                if kind=='detail':
                    # Extra local context at the brow side only. This is used
                    # to pull the real highlights of the adjacent locks.
                    self.pad=32
                    rect=bounds+np.array([-self.pad,-self.pad,self.pad,0])
                    self.bangs=np.array(im.crop(tuple(rect)).convert('RGB'),np.float64)
            if kind=='detail':
                self.shift=np.asarray([self.left,self.top])*scale-bounds[:2]
                self.scale=scale
        self.eyes=[]
        self.x,self.y=np.meshgrid((np.arange(w)+.5)*self.scale[0]+self.shift[0]-.5,
                                  (np.arange(h)+.5)*self.scale[1]+self.shift[1]-.5)
        for eye in self.chart:
            ox,oy=eye['origin']
            mx,my=eye.get('metric',[1.,1.])
            dx=((self.x+.5-self.shift[0])/self.scale[0]+self.left)*800/self.size[0]-ox
            dy=((self.y+.5-self.shift[1])/self.scale[1]+self.top)*600/self.size[1]-oy
            cp,sp=np.cos(eye['angle'])/eye['factor'],np.sin(eye['angle'])/eye['factor']
            xx=dx*mx*cp+dy*my*sp
            yy=dy*my*cp-dx*mx*sp
            curves=np.asarray(eye['line'])
            knots=eye.get('knots',[])
            if len(knots)!=len(curves):
                knots=np.linspace(eye['lo'],eye['hi'],len(curves))
            ink=np.interp(xx,knots,curves[:,0])
            under=np.interp(xx,knots,curves[:,2])
            self.eyes.append(((xx-eye['lo'])/(eye['hi']-eye['lo']),(yy-ink)/eye['weight'],
                              (yy-under)/eye['weight']))
        self.notes=[]


def spans(a,shade=100):
    idx=np.flatnonzero(np.diff(np.r_[0,a<shade,0]))
    return ' '.join(str(s) if s==t-1 else f'{s}-{t-1}' for s,t in zip(idx[::2],idx[1::2]))


def probe(n,first,end,step,x0=0,x1=999,shade=110,k=0):
    c=Card(n)
    print(n,c.detail.shape,c.shift)
    for y in range(first,end,step):
        arr=c.detail[y,:,k].copy()
        arr[:x0]=255
        arr[x1:]=255
        print(y,spans(arr,shade))
