"""Preserve face-side contours while a stroke moves behind them."""
import temples,grays
from positions import *

def outer(b,j,v):
    # NAR10: the second pencil above the outer corner runs down/right,
    # entirely on the pale side of the brow shadow.
    j.spot(670,1,(152.36,154.28),(10.37,4.65),(161.,159.),.005,.157,.96,.998)
    # KOB14: face meets the ear along a diagonal, crossing the lash midway.
    v.masks.pop((577,4))
    b.lock(577,4,(113.12,117.53,127.,108.33,112.08,135.7,104.35,143.5),
            (119.4,137.,130.1,114.07,131.17,142.,107.44,157.91))
    b.lock(677,2,(195.54,206.51,175.1,187.53,195.52,186.22,181.93,197.62),
           (215.99,238.67,181.45,203.16,222.16,200.15,195.61,222.15))
    # Shadow between the two dark blue side strands. The left drawing at
    # this distance still has a pink contour just below the moving corner.
    j.spot(716,1,(174.16,166.27),(12.82,9.36),(192.,136.),.075,.296,-1.05,.997)
    j.spot(716,1,(179.32,155.15),(8.48,6.48),(193.15,137.26),.01,.158,1.16,.978)
    j.spot(716,1,(41.51,169.84),(3.71,5.44),(43.48,192.),.251,.522,.12,.979)
    j.spot(779,2,(154.05,117.67),(6.06,13.39),(136.24,193.41),.15,.497,.34,.981)
    # The overlapping fringe in ASU69 points out to the right, not into
    # the eye. Continue its contour down to the end of the source lock.
    b.area(798,2,(125.91,132.53,13.04,6.79,74.,198.,1.01,.994))
    b.area(798,2,(131.16,137.84,11.35,8.15,74.,198.,.951,.986))

def sunset(b,j,v):
    for n,dy in [(986,0.),(987,1.),(988,1.)]:
        b.area(n,1,(102.51,121.53+dy,15.36,6.17,110.63,110.81+dy,.842,.993),
               (110.08,127.76+dy,6.83,5.54,110.63,110.81+dy,.892,.975))
        b.lock(n,1,(93.21,99.41,99.01+dy,86.95,93.53,110.14+dy,82.47,125.15+dy),
               (119.54,127.13,115.35+dy,111.21,118.67,133.07+dy,105.94,150.01+dy))
    # The old lower-corner marks were copied from the eye, next to a true
    # highlight in the lock. Join the two equal-valued outline samples.
    v.masks.pop((991,2))
    b.parts[991,2]=[d for d in b.parts[991,2] if d[0]!='under']

def buildall():
    b,j,v=temples.buildall()
    outer(b,j,v);sunset(b,j,v)
    return b,j,v

def compose(b,j,v):
    base=grays.compose(b,j,v)
    base=[d for d in base if not (d['slots']==[991] and 'arc_ref' in d['after'] and '&& i==1' in d['after'])]
    return base+[
        grays.bridge(577,4,(132.43,153.64,98.34,199.),(1.11,12.39,13.74,.992)),
        grays.bridge(779,2,(156.37,103.42,156.87,143.34),(.14,12.67,12.07,.997)),
        grays.bridge(798,2,(119.11,116.62,150.45,164.44),(1.79,14.13,15.34,.987)),
        grays.bridge(991,2,(158.13,155.09,114.36,217.15),(.42,18.14,20.59,.998))]
def edits():return compose(*buildall())