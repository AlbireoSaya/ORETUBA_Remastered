"""Measure bright overrun at the face/forelock boundary from actual samples.
This works on the 12 actual render positions, never resizes or saves imagery.
The flagged coordinates are inspected against the two native source cameras.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from analyse import *

def components(yx):
    pairs={(int(x),int(y)) for y,x in zip(*yx)}
    while pairs:
        p=pairs.pop();q=[p];out=[p]
        while q:
            x,y=q.pop()
            for n in ((x-1,y),(x,y-1),(x+1,y),(x,y+1),(x-1,y-1),(x-1,y+1),(x+1,y-1),(x+1,y+1)):
                if n in pairs:
                    q.append(n);out.append(n);pairs.remove(n)
        yield np.array(out)

def flag(s):
    frames=s.frames.astype(np.int16)
    r0,g0,b0=frames[0].transpose(2,0,1)
    if s.slot==1143:s.base+=np.array([1.3442,-7.9394])
    if s.slot==984:s.base+=np.array([.6793,18.52818])
    dark=((r0<187)&(g0<156))|((r0<214)&(g0<133))
    tested=frames[[1,2,3,4,5,7,9]]
    r,g,b=tested.transpose(3,0,1,2)
    skin=(r>183)&(r-b>3)&(r-g>1)&(g>117)&(r-r0>46)&(g-g0>42)
    both=skin[[2,3,4,6]].sum(axis=0)>=2
    stable=dark&(~skin.any(axis=0))
    near=np.zeros_like(dark)
    for i in range(1,5):
        near[i:]|=stable[:-i];near[:-i]|=stable[i:]
        near[:,i:]|=stable[:,:-i];near[:,:-i]|=stable[:,i:]
    candidate=dark&near&skin.any(axis=0)
    y,x=np.nonzero(candidate)
    ax,ay=s.reverse(x,y)
    top=s.curve(ax)
    side=np.abs((ax-s.lo)*2./s.w-1.)
    over=(top-ay)/s.px
    # Check central bangs, lower side locks, and both lateral margins.
    hair=(over>1.21)&(side<.843)
    edge=(side>.843)&(side<1.66)
    lower=((ay-s.curve(ax,2))/s.px>2.09)&(side>.55)
    candidate[y,x]&=hair|edge|lower
    greatest=[]
    for a in components(np.nonzero(candidate)):
        if len(a)<4:continue
        x,y=a[:,0],a[:,1]
        ax,ay=s.reverse(x,y)
        side=np.abs((ax-s.lo)*2./s.w-1.)
        over=(s.curve(ax)-ay)/s.px
        flank=(side>.93).sum()
        span=(side>.81).sum()
        fixed=both[y,x].sum()
        bright=np.amax(r[:,y,x]-r0[y,x],axis=0)
        topdx=(over>2.01).sum()
        # Some dark red pencils are warm enough to be mistaken for hair.
        # Keep them as separate warnings if the lateral distance is large.
        severity=(fixed*.75+.8*flank+.31*span+topdx*.33+len(a)*.16)*min(1.,np.mean(bright)/98.)
        greatest.append((round(severity,1),len(a),int(flank),int(fixed),int(topdx),int(x.min()),int(x.max()),int(y.min()),int(y.max())))
    greatest.sort(reverse=True)
    g=greatest[0] if greatest else (0,)*9
    keys='score size outside fixed top x0 x1 y0 y1'.split()
    return {'slot':s.slot,'i':s.i,'tag':s.tag,'program':s.program,'card':s.card_id,'run':s.folder.parent.name,**dict(zip(keys,g)),
        'count':len(greatest),'others':str(greatest[1:5])}
def main(paths,destination,all_slots=False):
    poses=available(paths,all_slots)
    rows=sorted((flag(Shot(*r)) for r in poses.values()),key=lambda q:-q['score'])
    dump(destination,rows)
    printed=set()
    print(len(rows),'observations',len(set((q['card'],q['i']) for q in rows)),'unique')
    for q in rows:
        key=q['card'],q['i']
        if key in printed:continue
        printed.add(key)
        print(*(q[k] for k in 'slot i tag run score size outside fixed top x0 x1 y0 y1'.split()))
        if len(printed)>=55:break
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('destination');parser.add_argument('paths',nargs='+');parser.add_argument('--all',action='store_true')
    a=parser.parse_args()
    main(a.paths,a.destination,a.all)
