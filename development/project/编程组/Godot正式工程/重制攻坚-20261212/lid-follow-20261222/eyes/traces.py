"""Locate narrow, warm pen strokes above the painted upper lash.

All fitting is in the tangent frame of the corresponding eye. The shaft
colour must be visible between two banks of skin. Dark brows and foreground
strands are excluded from the fit, then from the replacement coverage.
"""
from measure import *
from anchor import first

rows=list(csv.DictReader((P/'qa/基线眼区.tsv').read_text('utf-8-sig').splitlines(),delimiter='\t'))
entries={r['卡']:r for r in rows[::-1] if r['卡'] in active and 'paired' not in cards[r['卡']] and r['入口']!='prelude'}
assert len(entries)==154
keys=sorted(entries,key=lambda k:(active[k],entries[k]['编号']))
def shot(key,i):
    r=entries[key]
    return Shot(r['lids目录'],r['标签'],i)
def eye(slot,i,owner=0):
    return shot([k for k in keys if active[k]==slot][owner],i)

def unit(x):
    return np.clip(x,0.,1.)
def blur(y,sigma=1.):
    t=np.arange(len(y))
    a=np.exp(-.5*((t[:,None]-t[None,:])/sigma)**2)
    return (a/a.sum(axis=1,keepdims=True))@y
def bright_ink(s,x,y,scale,frame):
    # Two separate channels of evidence. The moving frame can expose an
    # untouched skin bank that was originally covered by the lash.
    rgb=s.rgb(x,y,frame)
    hi=s.rgb(x,y-scale,frame)
    lo=s.rgb(x,y+scale,frame)
    red,g,b=np.moveaxis(rgb,-1,0)
    a=hi[...,1]-g
    c=lo[...,1]-g
    sym=np.minimum(a,c)
    contrast=np.maximum(0.,.74*sym+.13*(a+c))
    toned=unit((red-110)/48)*unit((g-60)/44)*unit((red-g+13)/29)
    toned*=unit((np.minimum(hi[...,0],lo[...,0])-135)/49)
    toned*=unit((np.minimum(hi[...,1],lo[...,1])-101)/42)
    return np.nan_to_num(toned*contrast),np.nan_to_num(rgb)

class Ridge:
    def __init__(self,s):
        self.s=s
        w=s.weight
        px=s.px
        # Accommodate nearly profile eyes and the largest foreground faces.
        reach=max(.30*w,2.58*px)
        self.lower=s.curve(s.X)
        self.step=max(.037*w,.29*px)
        t=np.arange(-max(2.62*w,5.4*px),.145*w,self.step)
        xs=s.X[None,:]
        ys=t[:,None]+self.lower[None,:]
        self.offset=t
        self.ys=ys
        a,rgb=bright_ink(s,xs,ys,reach,0)
        b,_=bright_ink(s,xs,ys,reach,9)
        # Require that the candidate was already drawn in the open art.
        gate=unit((rgb[...,0]-101)/48)*unit((rgb[...,1]-47)/47)
        score=np.maximum(a,np.minimum(np.maximum(a,b),.40*a+.89*b))*gate
        score*=np.maximum(.08,np.exp(-.5*((t[:,None]/max(w,4*px)+.745)/.717)**2))
        score*=unit((.098*w-t[:,None])/max(.16*w,.9*px))
        # Parallel offset line fragments are linked across the occluding
        # strands. This does not itself grant any permission to paint there.
        self.score=score
        self.op=a
        self.cl=b
        n,m=score.shape
        locality=.125*w+.314*px
        d=(t[:,None]-t[None,:])/locality
        cost=3.2*np.minimum(abs(d)**1.6,20.)
        acc=score.copy()
        back=np.zeros((n,m),int)
        for j in range(1,m):
            paths=acc[:,j-1][None,:]-cost
            back[:,j]=np.argmax(paths,axis=1)
            acc[:,j]+=paths.max(axis=1)
        idx=np.zeros(m,int)
        idx[-1]=np.argmax(acc[:,-1])
        for j in range(m-1,0,-1):idx[j-1]=back[idx[j],j]
        jj=np.arange(m)
        self.idx=idx
        self.raw=ys[idx,jj]
        self.conf=score[idx,jj]
        self.conf[((jj<3)|(jj>61))]=0
        votes=unit((self.conf-6)/15)
        # Do not fill a single dark fleck between a pair of light highlights.
        self.valid=votes*unit((blur(votes,1.28)-.20)/.27)
        self.support=np.count_nonzero(self.valid>.32)
        self.persist=b[idx,jj]
        self.persisted=np.count_nonzero((self.persist>9)&(self.valid>.32))
        self.weighted=np.sum(self.valid)
        avg=blur(self.raw*votes,1.22)/np.maximum(.004,blur(votes,1.22))
        conf=unit(blur(votes,1.22)/.6)
        self.old=self.raw+(avg-self.raw)*.61*conf
        self.reach=reach

def report(r):
    s=r.s
    return dict(slot=s.slot,tag=s.tag,eye=s.i,program=s.program,
                visible=int(r.support),retained=int(r.persisted),weight=round(float(r.weighted),2),
                columns=''.join('#' if q>.7 else '+' if q>.24 else '.' if q>0 else ' ' for q in r.valid))
def all_ridges(choose=None):
    for key in keys:
        if choose and active[key] not in choose:continue
        for i,e in enumerate(eyes(cards[key]),1):
            yield key,Ridge(shot(key,i))

if __name__=='__main__':
    out=[]
    for key,r in all_ridges():
        out.append(report(r)|{'card':key})
    print(len(out),np.histogram([r['visible'] for r in out],[0,3,6,10,15,24,30,39,45,50,60,66]))
    print('old',np.histogram([r['retained'] for r in out],[0,3,6,10,15,24,30,39,45,50,60,66]))
    (OUT/'scan.json').write_text(json.dumps(out,indent=1,ensure_ascii=False),'utf-8')
