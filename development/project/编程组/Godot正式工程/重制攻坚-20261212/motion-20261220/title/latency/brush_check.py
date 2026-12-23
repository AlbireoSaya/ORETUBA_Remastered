"""Numerical HIY09 corner check for the r01 no-donor eyelash branch.

Probe only source-chart ordinates, not image patches. These estimates do not
model subviewport resampling, artistic texture colours or exact hit detection.
"""
import json
import math
import re
import numpy as np

from baseline import sealed, require
from eye_margin import smooth, bump, motion, curves, align, alphas


def lid(t, hover):
    # Fixed 30 Hz. The first greeting at 1.9 has no nearby natural blink.
    def at(q):
        expression = np.maximum.reduce([bump(q%53.30-v,0,.31,.78,1.18)
                                        for v in (4.63,17.98,29.27,45.15)])
        return np.maximum(expression,bump(q-1.9,.25,.57,1.03,1.44)) if hover else expression
    joy = at(t)
    blink = np.zeros_like(t)
    for mark in (.80,5.39,9.58,14.37,18.11,22.82,26.10,31.75,35.07):
        elapsed = t%39.40-mark
        u = np.clip((elapsed-.182)/(.420-.182),0,1)
        allowed = (at(t-elapsed-.32)==0.) & (at(t-elapsed+.74)==0.)
        blink = np.maximum(blink,allowed*smooth(0,.126,elapsed)*(1-smooth(0,1,u))*(1-.40*u*u))
    travel = np.where(joy>0.,joy,blink)
    return travel-.048*travel*(1-travel), joy


def project(x,y,movement):
    c,s = math.cos(-1.24),math.sin(-1.24)
    raw = np.stack([523+(x-225)*c-(y-180)*s,500+(x-225)*s+(y-180)*c],axis=2)
    points = raw*np.array([800/1934,600/1450])
    field = align(points.reshape(-1,2)).reshape(9,*points.shape)
    return (points+np.einsum("tk,ktij->tij",movement,field))*1.8


def scan(hover):
    card = sealed()["motion/title/routes/eyes/traces.gd"].decode().split('"hiy09": {',1)[1].split('\n\t}',1)[0]
    require('"style": 4' in card and '"sign": -1' in card and '"lid": 11' in card
            and '"shut"' not in card and '"laugh"' not in card, "HIY09 no donor")
    trace = curves(np.array(json.loads(re.search(r'"line": (\[\[.*?\]\])',card,re.S)[1]),float))
    # Upright chart x=24 is the first outer tip. Smaller x points down on screen.
    x = np.arange(214,601,dtype=float)[None,:]/10.
    top,inside,lower,target = (np.interp(x,trace[:,0],trace[:,j]) for j in range(1,5))
    z = 1-2*(x-24)/158
    taper = (1-.31*z*z)*(1-smooth(.82,1.06,z))
    # An entire tapered stroke falls in the convex hull of endpoint discs
    # with radii r+.76 and .76. Use its greatest possible ordinate.
    plume = np.full_like(x,-np.inf)
    for x0,y0,x1,y1,r in [(57,1,67,11,2.4),(63,2,74,13,2.8),(69,1,81,13,2.6),(76,0,89,10,2.2)]:
        support = (x0-r-.76 <= z*90)&(z*90 <= x1+.76)
        plume = np.where(support,np.maximum(plume,max(y0+r,y1)+.76+(z*90-67)*.12),plume)
    # Quantize conservatively and include both endpoints of garden's x tween.
    garden = alphas()["garden"]
    onset = np.array([np.nonzero(v)[0][0] if v.any() else 100 for v in garden.T])
    times = np.arange(130 if hover else 1600,dtype=float)/30
    max_y, min_gap = {},{}
    for first in range(0,len(times),16):
        t = times[first:first+16]
        controls = np.array([motion(v,hover) for v in t])
        b,joy = lid(t[:,None],hover)
        target_y = target+smooth(0,.98,joy)*(181+43*(.045+.52*z*z)-target)
        center = .5*(top+inside)*(1-b)+target_y*b
        depth = np.maximum(0,(inside-top)*(1-b)+11*taper*b)
        # Include the entirety of the old patch, brush, feather tips and shadow.
        # Keep the auxiliary alpha's support separate from the ink coverage.
        ink = np.maximum(np.where(z<=1.02,depth*.5+.935,-np.inf),
                         np.where(z<=.99,depth*.5+5*.935,-np.inf))
        changed = np.maximum(lower+4.1,np.where(b>0,center+np.maximum(plume,ink),-np.inf))
        outer = np.maximum(lower+4.1,np.where(b>0,center+1.95*11,-np.inf))
        for label,edge in [("patch_stroke_shadow",changed),("auxiliary_alpha",outer)]:
            # The nominal flank has alpha=0 at its extreme x=21.4. Treat
            # it conservatively as if the region included that endpoint.
            points = project(x,edge,controls)
            sx,sy = points[:,:,0],points[:,:,1]
            idx = np.floor(sx/.9).astype(int)
            require(np.min(idx)>2 and np.max(idx)<459,"garden x index")
            row = np.minimum.reduce([onset[idx+d] for d in range(-2,12)])
            gap = 527+.9*(row-.5-15)-sy
            def at(a,where):
                i,j = np.unravel_index(where,a.shape)
                return dict(clock=round(float(t[i]),6),x=round(float(sx[i,j]),3),
                            y=round(float(sy[i,j]),3),gap=round(float(gap[i,j]),3))
            if label not in max_y or sy.max()>max_y[label]["y"]:
                max_y[label]=at(sy,sy.argmax())
            if label not in min_gap or gap.min()<min_gap[label]["gap"]:
                min_gap[label]=at(gap,gap.argmin())
    return dict(clocks=len(times),chart_samples=x.size,max_y=max_y,min_gap=min_gap)


if __name__=="__main__":
    print(json.dumps({"natural":scan(False),"first_hover":scan(True)},indent=2))
