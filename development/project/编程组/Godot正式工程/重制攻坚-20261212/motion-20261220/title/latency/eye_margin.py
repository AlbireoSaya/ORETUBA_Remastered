"""HIY09 r01 on a 1920x1080 display. Numerical geometry only, no rendered output."""
from io import BytesIO
import json
import math
import re

import numpy as np
from PIL import Image

from baseline import identity, require, sealed


def smooth(a, b, v):
    x = np.clip((v-a)/(b-a), 0., 1.)
    return x*x*(3.-2.*x)


def curves(rows):
    """Same 256 bounded Hermite columns as eyes.gd. Lines hold four different tracks."""
    tracks = []
    j = 0
    for x in np.linspace(rows[0,0], rows[-1,0], 256):
        while j+2 < len(rows) and rows[j+1,0] < x:
            j += 1
        p,a,b,n = rows[max(0,j-1)], rows[j], rows[j+1], rows[min(len(rows)-1,j+2)]
        dx = b[0] - a[0]
        u = (x-a[0])/dx
        v = 1-u
        start, finish = (b-p)*dx/(b[0]-p[0]), (n-a)*dx/(n[0]-a[0])
        v4 = a + (b-a)*u*u*(3-2*u) + u*v*(v*start-u*finish)
        v4 = np.clip(v4, np.minimum(a,b), np.maximum(a,b))
        v4[2] = max(v4[1], v4[2])
        tracks.append([x,*v4[1:]])
    return np.array(tracks)


def mapped(dense):
    text = sealed()["motion/title/routes/eyes/traces.gd"].decode()
    card = text.split('"hiy09": {',1)[1].split('\n\t}',1)[0]
    fx,fy,ax,ay,angle = map(float, re.search(
        r'frame": Vector4\((.+?),(.+?),(.+?),(.+?)\), "angle": (.+?),',card).groups())
    uv = []
    for found in re.finditer(r'"line": (\[\[.*?\]\])',card,re.S):
        rows = np.array(json.loads(found[1]),float)
        if dense:
            rows = curves(rows)
        uv.extend((x-ax,y-ay) for x,*heights in rows for y in heights)
    c,s = math.cos(angle),math.sin(angle)
    xy = np.array(uv) @ np.array([[c,s],[-s,c]])+[fx,fy]
    return xy*np.array([800/1934,600/1450])


def fields(points, ellipses):
    value = np.zeros(len(points))
    for x,y,rx,ry,degrees,*tail in ellipses:
        gain = tail[0] if tail else 1.
        core = tail[1] if len(tail)>1 else .56
        c,s = math.cos(math.radians(degrees)),math.sin(math.radians(degrees))
        d = points-[x,y]
        radius = np.hypot((c*d[:,0]+s*d[:,1])/rx,(-s*d[:,0]+c*d[:,1])/ry)
        value = np.maximum(value,(1-smooth(core,1,radius))*gain)
    return value


def basis(points):
    # Values from hiy09 in body/anatomy.gd. The near arm has its own pinned region.
    x,y = points.T
    require(np.all(x-.69*y <= 191), "chef sheet also moves these control points")
    skull = fields(points, [(181,187,201,183,24,1,.68),(222,205,137,144,13,1,.72),
                             (110,298,88,111,-34,.67)])
    trunk = fields(points, [(293,357,176,149,34),(356,380,172,103,36),(216,374,96,92,32,.73)])
    arm = fields(points, [(389,310,100,86,34,1,.67),(453,387,99,58,43,.83),(382,484,109,83,40,.38)])
    pin = fields(points, [(410,278,66,58,31,1,.38),(145,17,130,44,0,1,.57)])
    w = (1-pin)*smooth(-269,-202,-x+.70*y)*smooth(-221,-149,x-.90*y)
    w[w<.00001] = 0
    trim = np.column_stack((smooth(0,73,np.minimum(x,800-x)),smooth(0,76,np.minimum(y,600-y))))
    h,g,b = (a[:,None] for a in (skull*w,arm*(1-skull)*w,trunk*(1-arm)*(1-skull)*w))
    axis = np.array([-.71,-.70])/math.hypot(.71,.70)
    side = np.array([-axis[1],axis[0]])
    spread = np.clip((points-[297,262])@side/133,-1,1)[:,None]
    reach = (points-[297,262])*h
    return np.stack([
        (axis*(3.55+.43*spread)+side*1.02*spread)*b,
        (axis*2.68+side*.43*.78)*h,
        (axis*1.86+side*.27*.43)*g,
        (-side*2.12-axis*1.31)*(h+b*.73+g*.52),
        axis*(b*.79-h*.65+g*.52)-side*h*.68,
        [2.43,0]*h, [0,2.33]*h,
        np.column_stack((-reach[:,1],reach[:,0])),reach
    ],axis=0)*trim


def align(points):
    # The two triangle orientations are split along the 10x10 cell diagonal.
    cell = points/10
    first = np.floor(cell)
    u,v = (cell-first).T
    adjacent = first+np.column_stack((u>=v,u<v))
    return (basis(first*10)*(1-np.maximum(u,v))[:,None] +
            basis(adjacent*10)*np.abs(u-v)[:,None] + basis((first+1)*10)*np.minimum(u,v)[:,None])


def bump(t,a,b,c,d):
    return smooth(a,b,t)*(1-smooth(c,d,t))


def motion(t,hover=False):
    # Personal paintings use the summer branch of timeline.sample. A sustained
    # hover starts the first greeting at 1.90 s (no blink in that window).
    greet = t-1.9 if hover else t+100
    def joy(q):
        return max([bump(greet+q-t,.25,.57,1.03,1.44)]+
                   [bump(q%53.30-v,0,.31,.78,1.18) for v in (4.63,17.98,29.27,45.15)])
    def lift(q):
        time = q/4.63+.129+.034*math.sin(q*.515+.4)+.018*math.sin(q*.839+.6)
        depth = .84+.108*math.sin(.472*q+.47)+.058*math.sin(.837*q+.94)
        amount = (1.88*bump(time%1,0,.362,.399,.906)-.88)*depth-.098*joy(q-.24)
        return max(-1,min(1,amount))
    sin = math.sin
    glance = bump(t%11.70,3.47,3.85,4.22,4.79)
    look = bump(greet,0,.29,.86,1.74)
    opener = 1-smooth(.2,1.06,t)
    gaze = -(.158*sin(t*1.31)+.123*sin(t*.426)-.49*opener+.28*look-.35*glance)
    hx = -(.23*sin(t*.858-.67)+.17*sin(t*.43+.89)-.41*opener+.22*look+.064*gaze)
    gust = max(bump(t%16.69,1.98,2.96,3.31,5.60),bump(t%27.85,10.65,11.76,12.32,14.4))
    neck = lift(t-.16)
    lean = .348*sin(t*.742-.60)+.113*sin(t*.337+.21)-.238*lift(t-.37)
    smile = joy(t-.075)
    brace = .76*smooth(.09,.97,gust)
    react = 1-(1-.88*smile)*(1-brace)
    hx += -.18*brace+.096*smile
    hy = (.099*sin(.73*t-.31)+.062*sin(.442*t+.83)+.284*bump(greet,.17,.72,.80,1.65)
          +.189*smile+.080*glance+.105*brace-.093*neck)
    hx,hy = np.clip([hx,hy],-1,1)
    angle = math.radians(.96*(hx+.18*hy-.28*lean+.08*neck-.20*react))
    return [lift(t),neck,lift(t-.24),lean,react,hx,hy,sin(angle),math.cos(angle)-1]


def alphas():
    alpha = {}
    for path,data in sealed().items():
        if path.endswith(".png"):
            # Read alpha from the shipped menu. Never save, transform or crop pictures.
            with Image.open(BytesIO(data)) as im:
                require(im.mode == "RGBA", path)
                alpha[path.split("/")[-1][:-4]] = np.asarray(im)[:,:,3].copy()
    return alpha


def top_edges(alpha):
    result = {}
    for key in ("garden","normal_0","selected_0"):
        plane = alpha[key]
        require(plane.shape == (100,470), key)
        row = np.nonzero(plane)[0].min()
        # Bilinear support begins half a texel before row. Ink can scale about y=50.
        factor = 1 if key == "garden" else 1.025
        result[key] = dict(first_nonzero_row=int(row),
                           earliest=round(float(527+.90*(-15+50+(row-.5-50)*factor)),3))
    return result


def mist(plane,x,y):
    x,y = x-.5,y-.5
    i,j = np.floor(x).astype(int),np.floor(y).astype(int)
    require(j.min()>=0 and j.max()<1079, "vertical sampling")
    u,v = x-i,y-j
    k = np.clip(i,0,448)
    value = ((plane[j,k]*(1-u)+plane[j,k+1]*u)*(1-v)
             +(plane[j+1,k]*(1-u)+plane[j+1,k+1]*u)*v)
    return np.where((x>=0)&(x<449),value*smooth(.41,.53,(y+.5)/1080),0)


def envelope(p, m, alpha):
    """Bound any hover phase at the 2048 trace points, without extrapolating to the whole patch."""
    # Gaze magnitude pre-clamp is at most .158+.123+.49+.28+.35=1.401.
    # |lean| <= .348+.113+.238, brace<=.76, reaction<=1-.12*.24.
    # hx >= -(.23+.17+.22+.064*1.401+.18*.76), hy in [-.254,.912].
    lo = np.array([-1,-1,-1,-.699,0,-.847,-.254])
    hi = np.array([1,1,1,.699,.972,1,.913])
    a = math.radians(.96)*np.array([0,.08,0,-.28,-.20,1,.18])
    coeff = m[:7]+a[:,None,None]*m[7]
    u = math.radians(.96*1.74)
    # Carry the signed first-order roll with the original controls.
    # |sin(r)-r|<=|r|^3/6 and -r^2/2<=cos(r)-1<=0.
    error = np.abs(m[7])*u**3/6
    low = (p+np.minimum(coeff*lo[:,None,None],coeff*hi[:,None,None]).sum(0)
           -error-np.maximum(m[8],0)*u**2/2)*1.8
    high = (p+np.maximum(coeff*lo[:,None,None],coeff*hi[:,None,None]).sum(0)
            +error-np.minimum(m[8],0)*u**2/2)*1.8
    winner = int(high[:,1].argmax())
    # Only a track approaching row 0 of the first art rectangle needs testing.
    # Align to the 1920x1080 foreground origin and allow 2 extra x samples for
    # subpixel centring and bilinear support. Garden translates by -8..0.
    # The ink scales about 234 by [.967,1.025] and moves by -6..6.
    margin = {}
    for key in ("garden","normal_0","selected_0"):
        gaps = []
        for i in np.where(high[:,1] >= 510)[0]:
            x = [low[i,0]/.9,high[i,0]/.9]
            xs = [x[0],x[1]+8] if key == "garden" else [
                (v-234-d)/z+234 for v in x for d in (-6,6) for z in (.967,1.025)]
            l = max(0,math.floor(min(xs))-2)
            r = min(470,math.ceil(max(xs))+3)
            rows = np.nonzero(alpha[key][:,l:r])[0]
            if not rows.size:
                continue
            z = 1 if key == "garden" else (1.025 if rows.min()<=50 else .967)
            y = 527+.9*(-15+50+(rows.min()-.5-50)*z)
            gaps.append((float(y-high[i,1]),int(i),float(y)))
        gap,idx,y = min(gaps)
        margin[key] = dict(gap=round(gap,3), min_art_y=round(y,3), index=idx)
    return dict(max_y=round(float(high[winner,1]),3), max_index=winner,
                possible_x=[round(float(v[winner,0]),3) for v in (low,high)],
                menu_hit_box_clearance=round(float(527-high[winner,1]),3),
                visible_ink_and_garden_clearance=margin), low, high


def measure(times, p, m, plane, low, high, hover=False):
    transforms = np.array([motion(t,hover) for t in times])
    best_y = best_a = None
    for start in range(0,len(times),48):
        current = transforms[start:start+48]
        xy = (p+np.einsum("ij,jkl->ikl", current, m))*1.8
        require(np.all(xy>=low-1e-5) and np.all(xy<=high+1e-5), "pose outside analytical envelope")
        x,y = xy[:,:,0],xy[:,:,1]
        opacity = mist(plane,x,y)
        def candidate(key):
            i,j = np.unravel_index(key.argmax(),key.shape)
            return dict(time=round(float(times[start+i]),6), index=int(j),
                        x=round(float(x[i,j]),3), y=round(float(y[i,j]),3),
                        mist_alpha_255=round(float(opacity[i,j]),3))
        edge, haze = candidate(y),candidate(opacity)
        if best_y is None or edge["y"]>best_y["y"]:
            best_y = edge
        if best_a is None or haze["mist_alpha_255"]>best_a["mist_alpha_255"]:
            best_a = haze
    return dict(sample_count=len(times), greatest_y=best_y, highest_mist=best_a)


def collect():
    old,_ = identity()
    alpha = alphas()
    plane = alpha["mist"]
    x,y = (mapped(False)*1.8).T
    k = np.where(x<450)
    value = plane[np.floor(y[k]).astype(int),np.floor(x[k]).astype(int)]*smooth(.41,.53,y[k]/1080)
    index = k[0][value.argmax()]
    check = [float(round(v,2)) for v in (value.max(),x[index],y[index])]
    require(check == old["hiy09_max_lower_mist_alpha_and_xy"], "original samples disagree")
    p = mapped(True)
    require(len(p)==2048, "curve correspondence")
    m = align(p)
    bounds, lower, upper = envelope(p,m,alpha)
    times = [i/30 for i in range(1600)]
    point = lambda at: measure([at],p,m,plane,lower,upper)
    natural = measure(times,p,m,plane,lower,upper)
    greet = measure([i/30 for i in range(130)],p,m,plane,lower,upper,True)
    return dict(grid="1440x1080 unaligned painting plane in a 1920x1080 window",
                source_points=len(x), prior_floor_alpha_x_y=check, plotted_points=len(p),
                alpha_onset=top_edges(alpha), bounds=bounds,
                entry=point(0), t3=point(3), no_hover=natural, first_hover=greet)


if __name__ == "__main__":
    print(json.dumps(collect(), ensure_ascii=False, indent=2))

