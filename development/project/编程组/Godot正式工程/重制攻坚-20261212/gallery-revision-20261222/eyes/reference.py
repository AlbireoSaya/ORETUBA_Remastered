"""Read only r16 and its per-eye screen coordinates. No game or original writes."""
from pathlib import Path
from functools import lru_cache
from hashlib import sha256
import csv,json
import numpy as np
from PIL import Image

G=Path(__file__).resolve().parent
D=G.parents[1]
B=D/'eyelids-20261222b'
L=Path('E:/Wingless-Eyelids-20261222b')
OUT=Path('E:/Wingless-Gallery-20261222/eyes')
Q=L/'qa'
R=L/'integration/r16/project/motion/events'
PLAIN=D/'stage210-20261220/motion/project/motion/events/plain.gdshader'
sha=lambda data:sha256(data).hexdigest()
def pinned(path,expected):
    data=path.read_bytes()
    assert sha(data)==expected,path
    return data
def read(path):
    return json.loads(path.read_bytes())
def table(path):
    return list(csv.DictReader(path.read_text('utf-8-sig').splitlines(),delimiter='\t'))
manifest=json.loads(pinned(B/'integration/r16/manifest.json','eddfa12ad76ca0bac2b3eb5d60a0e55c1f5a9a7ad6decd9266b626b4f6d31cdf'))
def r16(name):
    if name=='plain.gdshader':
        return pinned(PLAIN,'22f5aa7d62e853fb5fdc8e4357afeb2c6e3e5ce837b96c906052ae7236e37b05')
    return pinned(R/name,manifest['files']['motion/events/'+name])
cards=json.loads(r16('index.json'))['items'] | json.loads(r16('lids.json'))
scope={int(row['槽位']):row for row in table(G.parent/'用户复查范围.tsv') if row['本轮工作'] in {'精修','移发'} or int(row['槽位']) in (652,662)}
proof=table(B/'integration/coverage/r16-全量定相.tsv')
prior=table(Q/'baseline.tsv')
@lru_cache(None)
def meta(which):
    slot,uid=(which,'') if isinstance(which,int) else which
    r=next(x for x in proof if int(x['槽位'])==slot and x['剧情调用']==str(uid))
    if r['本轮批次']:
        folder=Q/r['本轮批次']/'lids'
        tag=r['本轮标签']
    else:
        p=next(x for x in prior if int(x['slot'])==slot and x['uid']==str(uid))
        folder=Path(p['folder'])
        tag=p['tag']
    item=read(folder/'result.json')['samples'][tag]
    assert r['原图摘要']==item['source'] and r['卡']==item['name']
    return r,folder,tag,item
def eye_shot(which,eye,folder=None,tag=None):
    r,old,key,item=meta(which)
    folder=folder or old
    tag=tag or key
    raw=folder/f'{tag}-eye{eye:02d}.png'
    with Image.open(raw) as photo:
        width,height=photo.size
        assert (width%4,height%3)==(0,0)
        return np.asarray(photo.convert('RGB')).reshape(3,height//3,4,width//4,3).transpose(0,2,1,3,4).reshape(12,height//3,width//4,3)
class Card:
    def __init__(self,which):
        row,self.folder,self.tag,self.qa=meta(which)
        self.which=which
        self.key=row['卡']
        self.slot=int(row['槽位'])
        self.data=cards[self.key]
        assert self.slot in scope and self.slot==self.data['iris_slot'] and self.slot!=994
        self.patch=d=self.data['iris_patch']
        self.boxes=[e['box'] for e in self.qa['eyes']]
        self.label=str(self.folder.parent.name)+'/'+self.tag
        l,t,w,h=d['region']
        with (R/'iris.bin').open('rb') as file:
            file.seek(d['offset'])
            data=file.read(d['bytes'])
        assert sha(data)==d['digest']
        self.before=np.frombuffer(data,np.uint8).reshape(h,w,4)
        self.raw=self.before.copy()
        self.notes=[]
        # Share the same art coordinates even when the story uses a larger raster.
        x,y,sw,sh=map(float,row['裁幅'].split())
        a,b,c,f=self.qa['geometry'][:4]
        ax,ay,aw,ah=d['rect']
        self.sx=a+(ax+(l+.5+np.arange(w))*aw/d['size'][0]-x)*c/sw-.5
        self.sy=b+(ay+(t+.5+np.arange(h))*ah/d['size'][1]-y)*f/sh-.5
    def inspect(self,eye,x0,y0,x1,y1):
        bx,by,_,_=self.boxes[eye-1]
        ii=(self.sx-bx>=x0)&(self.sx-bx<=x1)
        jj=(self.sy-by>=y0)&(self.sy-by<=y1)
        return self.sx[ii]-bx,self.sy[jj]-by,self.raw[jj][:,ii]
def table_span(a,lo,hi=None):
    f=(a<lo) if hi is None else ((a>=lo)&(a<hi))
    change=np.flatnonzero(np.diff(np.r_[0,f,0]))
    return ' '.join(f'{x}-{y-1}' if x+1<y else str(x) for x,y in zip(change[::2],change[1::2]))
def spans(which,eye,start,stop,step=3,lo=142,chan=0):
    plate=eye_shot(which,eye)
    print(which,eye,plate.shape[1:3])
    for y in range(start,stop,step):
        print(f'{y:3}',table_span(plate[0,y,:,chan],lo).ljust(30),table_span(plate[9,y,:,chan],lo))
def diagram(which,eye,box,chan=0):
    card=Card(which)
    xx,yy,r=card.inspect(eye,*box)
    print(which,eye,np.round(xx[::5],1))
    for y,row in zip(yy,r):
        s=''.join(' ' if not t[3] else '0#@%:.*-'[min(t[chan]//32,7)] for t in row)
        print(f'{y:5.1f} '+' '.join(s[a:a+5] for a in range(0,len(s),5)))