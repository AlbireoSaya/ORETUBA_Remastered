"""Spot-read source and motion colours at the exact on-screen render size."""
from traces import *
from spans import wide
RUNS=['gallery11b','gallery13a','gallery15','gallery18','gallery19b','gallery21','gallery23']
@lru_cache(None)
def view(n,i):
    for run in RUNS[::-1]:
        p=T/'qa'/run/'lids'
        if not (p/'result.json').is_file():continue
        for tag,o in receipt(p).items():
            k=o.get('name','')
            if active.get(k)==n:return Shot(p,tag,i)
    raise KeyError((n,i))
def listdark(v,offset):
    d=np.flatnonzero(np.diff(np.r_[False,v,False]))+offset
    return ' '.join(f'{a}-{b-1}' for a,b in zip(d[::2],d[1::2]))
def bounds(n,i,x0,x1,y0,y1,threshold=172,step=4,flip=False,channel=0,phases=(0,9)):
    s=view(n,i)
    print(n,i,s.tag,s.box,s.program)
    if flip:
        f=s.frames.transpose(0,2,1,3)
    else:f=s.frames
    for y in range(y0,y1,step):
        print(y,' / '.join(listdark(f[p,y,x0:x1,channel]<threshold,x0) for p in phases))
def pixels(n,i,y,lo,hi,step=1,flip=False,phases=(0,9)):
    s=view(n,i)
    f=s.frames.transpose(0,2,1,3) if flip else s.frames
    print(n,i,s.tag,s.box,s.program)
    for x in range(lo,hi,step):
        print(x,'/'.join('%02x%02x%02x'%tuple(f[p,y,x]) for p in phases))
