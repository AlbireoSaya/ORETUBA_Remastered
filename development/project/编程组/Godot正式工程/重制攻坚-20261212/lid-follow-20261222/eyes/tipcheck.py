"""Find closed-plate hair colour inside the still open iris on onset."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from rimcheck import *
def intrusion(s):
    # Over the central portion of the original pupil. New skin and the
    # low eye rim are intentionally excluded.
    if s.slot==1143:s.base+=np.array([1.3442,-7.9394])
    if s.slot==984:s.base+=np.array([.6793,18.52818])
    rgb=s.frames.astype(np.int16)
    clean,early,mid,late=rgb[0],rgb[1],rgb[2],rgb[9]
    d=np.max(np.abs(early-clean),axis=2)
    e=np.max(np.abs(mid-clean),axis=2)
    proximity=np.max(np.abs(early-late),axis=2)
    m=np.max(np.abs(mid-late),axis=2)
    c=early[:,:,0];g=early[:,:,1]
    possible=(d>18)&(e>18)&(m<17)&(proximity<31)&(c<199)&(g<159)
    y,x=np.nonzero(possible)
    ax,ay=s.reverse(x,y)
    h=s.curve(ax,1)
    phase=(ay-h)/s.weight
    bound=abs((ax-s.lo)*2/s.w-1.)
    hit=(bound<.86)&(phase>-.11)&(ay<s.curve(ax,2)-s.weight*.35)
    possible[y,x]&=hit
    y,x=np.nonzero(possible)
    if len(x):extent=(int(x.min()),int(x.max()),int(y.min()),int(y.max()),round(float(np.max(phase[hit])),2))
    else:extent=(0,0,0,0,0.)
    return dict(slot=s.slot,i=s.i,card=s.card_id,tag=s.tag,run=s.folder.parent.name,shader=s.program,
        hits=int(len(x)),box=','.join(map(str,extent)))
def candidates(paths,name):
    data=available(paths)
    m=sorted((intrusion(Shot(*r)) for r in data.values()),key=lambda q:-q['hits'])
    if name:dump(name,m)
    print(len(m),'observations',len(set((q['card'],q['i']) for q in m)),'unique')
    seen=set()
    for q in m:
        if q['hits']<4:break
        k=q['card'],q['i']
        if k in seen: continue
        print(*(q[p] for p in 'slot i tag run shader hits box'.split()));seen.add(k)
        if len(seen)>=55:break
if __name__=='__main__':candidates(sys.argv[2:],sys.argv[1])
