"""Use the released eye coordinates, chart axes and actual rev12 screenshots."""
from pathlib import Path
from hashlib import sha256
from functools import lru_cache
import sys,csv,json,math
import numpy as np
from PIL import Image

G=Path(__file__).resolve().parent
P=G.parent
D=P.parent
T=Path('E:/Wingless-LidFollow-20261222')
OUT=T/'eyes'
V=Path('E:/Wingless-Gallery-20261222')
Q=V/'qa'
L=Path('E:/Wingless-Eyelids-20261222b')
R=V/'integration/r12/project/motion/events'
read=lambda p:json.loads(p.read_bytes())
sha=lambda data:sha256(data).hexdigest()
base=read(P/'integration/baseline.json')
assert base['base']=='d17decb22c9ae0173ab43535a08c1c777fff613bcf9f6e7dfef1b57f14a2a867'
meta=read(D/'gallery-revision-20261222/integration/r12/manifest.json')
def pin(name):
    buf=(R/name).read_bytes()
    assert sha(buf)==meta['files']['motion/events/'+name]
    return buf
cards=json.loads(pin('index.json'))['items']|json.loads(pin('lids.json'))
cfg=base['configs']
active=base['active']
def eyes(c):
    return [e for a in c['people'] for e in a.get('eyes',[])]
def grid(v):
    return np.linspace(-.14,1.14,v)
def sample(a,x,y):
    h,w=a.shape[:2]
    ii=np.clip(np.floor(x).astype(int),0,w-2)
    jj=np.clip(np.floor(y).astype(int),0,h-2)
    fx=np.clip(x-ii,0,1)[...,None]
    fy=np.clip(y-jj,0,1)[...,None]
    m=a[jj,ii]*(1.-fx)+a[jj,ii+1]*fx
    n=a[jj+1,ii]*(1.-fx)+a[jj+1,ii+1]*fx
    c=m*(1.-fy)+n*fy
    return np.where(((x<0)|(x>w-1)|(y<0)|(y>h-1))[...,None],np.nan,c)

@lru_cache(None)
def receipt(folder):
    return read(folder/'result.json')['samples']

class Shot:
    def __init__(self,folder,tag,i):
        folder=Path(folder)
        m=receipt(folder)[tag]
        self.tag=tag
        self.card_id=m['name']
        self.card=c=cards[self.card_id]
        self.slot=c['iris_slot']
        self.folder=folder
        self.i=i
        self.row=r=next(t for t in cfg if t['card']==self.card_id and t['sha']==m['source'] and any(p+'.gdshader' in m['shader'] for p in t['programs']))
        self.program=m['shader'].split('/')[-1].split('.')[0]
        self.eye=e=eyes(c)[i-1]
        self.bx,self.by,w,h=self.box=m['eyes'][i-1]['box']
        self.sx,self.sy,sw,sh=m['geometry'][:4]
        self.rx,self.ry,rw,rh=r['rect']
        self.scale=np.array([sw/rw,sh/rh])
        phi=e['angle']; cp,sp=math.cos(phi),math.sin(phi)
        self.matrix=np.array([[cp,-sp],[sp,cp]])*e['factor']
        self.matrix*=((self.scale/np.array(e.get('metric',[1,1])))[:,None])
        self.base=np.array([self.sx-self.bx-.5,self.sy-self.by-.5])+self.scale*(np.array(e['origin'])+c.get('eye_bias',[0,0])-np.array([self.rx,self.ry]))
        self.px=1./np.linalg.norm(self.matrix[:,1])
        self.weight=e['weight']
        self.lo=e['lo'];self.hi=e['hi'];self.w=self.hi-self.lo
        self.X=grid(65)*self.w+self.lo
        self.path=folder/f'{tag}-eye{i:02d}.png'
        with Image.open(self.path) as im:
            assert im.size==(4*w,3*h),self.path
            self.frames=np.array(im.convert('RGB')).reshape(3,h,4,w,3).transpose(0,2,1,3,4).reshape(12,h,w,3)
        self.ink=np.array(e['line'])
        self.knots=np.array(e.get('knots',[]))
        if len(self.knots)!=17:
            self.knots=np.linspace(self.lo,self.hi,len(self.ink))
    def forward(self,x,y):
        return self.base[0]+x*self.matrix[0,0]+y*self.matrix[0,1],self.base[1]+x*self.matrix[1,0]+y*self.matrix[1,1]
    def reverse(self,u,v):
        p=np.linalg.inv(self.matrix)
        return (u-self.base[0])*p[0,0]+(v-self.base[1])*p[0,1],(u-self.base[0])*p[1,0]+(v-self.base[1])*p[1,1]
    def curve(self,x,n=0):
        return np.interp(x,self.knots,self.ink[:,n])
    def rgb(self,x,y,n=0):
        return sample(self.frames[n],*self.forward(x,y))
    def probe(self,a,b,step=1,n=0):
        # Contrast diagram for measured eye-local coordinates.
        print(self.tag,self.i,self.program,'w',self.weight,'px',round(self.px,3),self.lo,self.hi)
        print('     '+''.join(str(x//10) if x%10==0 else ' ' for x in range(65)))
        print('     '+''.join(str(x%10) for x in range(65)))
        for y in np.arange(a,b,step):
            r,g,z=np.moveaxis(self.rgb(self.X,y,n),1,0)
            mark=np.select([~np.isfinite(g),r<65,r<112,r<162,g<111,g<146,g<170,g<190,g<205,g<220,g<235,g<248],
                           ['?','#','X','+','o','x','*','^','~',':','.',','],default=' ')
            print(f'{y:4.1f}',''.join(mark))
    def table(self,x,n=0,a=-22,b=-2):
        for y in np.arange(a,b):
            q=self.rgb(self.X[x],y,n)
            print(y,' '.join(''.join('%02x'%min(255,int(b)) if np.isfinite(b) else '__' for b in c) for c in q))
