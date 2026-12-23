"""Detect a missed lower stroke near the iris on the original artwork.

Measurements use source colours only. Side locks and cheek decorations are
independent from a long near-black ink run underneath the pupil.
"""
import numpy as np
from eligible import HERE, check, lines, read
from trace import grey,sample


def detached(im,eye):
    x,high,_,low,_=np.asarray(eye['line'],float).T
    cx,_,rx,_=eye['iris']
    xs=cx+np.linspace(-.66,.66,33)*rx
    surface=np.interp(xs,x,low)
    depth=np.median(low[5:12]-high[5:12])
    distance=np.linspace(.017,.36,31)[:,None]*depth
    ys=surface+distance
    before=grey(sample(im,eye['origin'],eye['angle'],xs,ys))
    after=grey(sample(im,eye['origin'],eye['angle'],xs,ys+.11*depth+1))
    ink=(before<104)&(after-before>55)&(after>135)
    # A lock leaving the lower edge of the sample window is not a detached
    # stroke within that window. Preserve the lock in the source.
    flags=ink.any(axis=0) & ~ink[-1]
    edges=np.flatnonzero(np.diff(np.r_[0,flags,0])).reshape(-1,2)
    return max((int(b-a) for a,b in edges),default=0)


def scan():
    table=lines((HERE/'eyes.jsonl').read_bytes())
    scores=[]
    negative=None
    for record in table:
        if not record['eyes']:
            continue
        k=record['id'][3:]
        im=read(k)
        for e in record['eyes']:
            score=detached(im,e)
            scores.append((score,k,e['actor']))
            if k=='mis72' and e['actor']==1:
                # Artificially truncate just this one curve, in memory.
                # The checker must notice the detached lower stroke.
                wrong=dict(e,line=[[*z[:3],min(z[3],28.),z[4]] for z in e['line']])
                negative=detached(im,wrong)
    print(len(scores),'eyes, largest runs of 33 probes',sorted(scores,reverse=True)[:10])
    print('intentionally truncated mis72 (metadata only)',negative)
    check(negative is not None and negative>16,'missed detached lower lid')
    check(all(n<11 for n,_,_ in scores),'review a long lower stroke')


if __name__=='__main__':
    scan()

