"""Trace upper and lower eyelid margins in an already registered portrait.

Inputs and outputs use final source-image pixels. This module only measures
the supplied image. It neither changes nor saves the illustration.
"""
import math

import numpy as np


def _roll(a, n):
    return a[np.clip(np.arange(a.shape[0])+n, 0, a.shape[0]-1)]


def _trace(gray, y, expect, span, sign):
    # Look for a continuous dark stroke with a brighter outer edge. The
    # neighbouring column score prevents an iris catchlight from becoming
    # a lid. Bounded slope and a soft spatial prior reject brows and bangs.
    dark = np.clip((143.0-gray)/112.0, 0., 1.)
    inner = _roll(dark, sign*max(1, round(.043*span)))
    outer = _roll(gray, -sign*max(2, round(.066*span)))
    before = _roll(gray, -sign*max(3, round(.12*span)))
    transition = np.clip((.65*outer+.35*before-gray)/151., 0., 1.)
    q = .52*dark + .21*inner + .55*transition
    prev = np.pad(q, ((0,0),(1,1)), mode="edge")
    q = .24*prev[:,:-2]+.52*q+.24*prev[:,2:]
    distance = (y[:,None]-expect[None,:])/max(span, 16.)
    score = q - 5.7*distance**2
    score[np.abs(distance)>.35] = -100.
    step = min(5,max(2,round(.067*span)))
    offset = np.arange(-step,step+1)[:,None]
    candidates = np.arange(len(y))[None,:]+offset
    near = np.clip(candidates,0,len(y)-1)
    loss = 0.087*np.abs(offset)**1.35
    best = score[:,0]
    path = np.empty(score.shape, dtype=np.int16)
    for j in range(1,gray.shape[1]):
        choices = best[near]-loss
        ix = np.argmax(choices,axis=0)
        path[:,j] = near[ix,np.arange(len(y))]
        best = score[:,j] + np.max(choices,axis=0)
    out = np.empty(gray.shape[1], dtype=np.int32)
    out[-1] = np.argmax(best)
    for j in range(len(out)-1,0,-1):
        out[j-1] = path[out[j],j]
    return y[out], q[out,np.arange(len(out))]


def _blur(values, size=3):
    return np.convolve(np.pad(values,size//2,mode="edge"),np.ones(size)/size,"valid")


def _edge(eye, image):
    x0,y0,w,h = map(float,eye["rect"])
    if w < 8 or h < 6:
        return False, "small"
    pad_x = max(3,min(10,round(.105*w)))
    start = max(0,math.floor(x0)-pad_x)
    stop = min(image.width,math.ceil(x0+w)+pad_x)
    upper = max(0,math.floor(y0-.32*h-3))
    lower = min(image.height,math.ceil(y0+1.32*h+3))
    if stop - start < 8 or lower - upper < 8:
        return False, "cropped"
    rgb = np.asarray(image.crop((start,upper,stop,lower)).convert("RGB"),dtype=float)
    gray = .226*rgb[:,:,0]+.674*rgb[:,:,1]+.1*rgb[:,:,2]
    xs = np.arange(start,stop)+.5
    ys = np.arange(upper,lower)+.5
    axis = np.clip((xs-(x0+.5*w))/(.5*w),-1.,1.)
    tilt = np.clip(float(eye.get("tilt",0.)),-.5,.5)
    shift = np.tan(tilt)*w*.5*axis
    hi_expected = y0 + (.085+.275*axis**2)*h + shift
    lo_expected = y0 + (.945-.235*axis**4)*h + shift
    hi, top_q = _trace(gray,ys,hi_expected,h,1)
    lo, bottom_q = _trace(gray,ys,lo_expected,h,-1)

    # The pupil is a stronger constraint than the outer corner. Let the
    # measured lower rim win around it. An empty corner follows the upper
    # stroke closely instead of wiping a diagonal strand of hair below it.
    iris = eye.get("iris") or []
    cx = float(iris[0]) if len(iris)==4 else x0+.5*w
    core = (np.abs(xs-cx) <= .215*w) & (np.abs(axis)<.9)
    if not np.any(core):
        return False, "outside"
    if np.mean(top_q[core]>.6)<.48 or np.mean(bottom_q[core]>.53)<.28:
        return False, "weak_rim"
    if np.median((lo-hi)[core]) < .32*h:
        return False, "narrow"
    dark = gray < 89.
    persistence = np.mean(dark[(ys>=y0-.05*h)&(ys<=y0+1.05*h)],axis=0)
    good = (top_q > .57) & (np.abs(hi-hi_expected) < .32*h)
    good &= (persistence < .87) | (np.abs(axis)<.60)
    near = np.where(good & (np.abs(axis)<.80))[0]
    if not len(near):
        return False, "hidden"
    c = int(near[np.argmin(np.abs(xs[near]-cx))])
    gap = max(2,round(.09*w))
    left = right = c
    bounds = np.where(good)[0]
    for i in bounds[bounds<c][::-1]:
        if left-i > gap:
            break
        left = i
    for i in bounds[bounds>c]:
        if i-right > gap:
            break
        right = i
    if right-left < .48*w or right-left < 7:
        return False, "short"
    # Suppress isolated tips beyond both edges of the registered box.
    left = max(left,round(x0-start-.05*w))
    right = min(right,round(x0+w-start+.05*w))
    if right-left < .48*w:
        return False, "disconnected"
    a = max(0,left-1)
    z = min(len(xs)-1,right+1)
    extent = max(.8,.024*h)
    hi = _blur(hi)-extent
    lo = _blur(lo)+extent
    outside = np.clip((np.abs(xs-cx)/w-.32)/.17,0.,1.)
    weak = np.clip((.66-_blur(bottom_q,5))/.48,0.,1.)
    lo = lo + (hi+.20*h-lo)*outside*weak
    lo = np.maximum(hi+1.6,lo)
    top = max(0.,float(min(hi[a:z+1])))
    base = min(float(image.height),float(max(lo[a:z+1])))
    if base-top > h*1.55 or base-top < .38*h:
        return False, "geometry"
    n = min(49,max(17,2*round((z-a)/5)+1))
    px = np.linspace(xs[a],xs[z],n)
    eye["rect"] = [round(xs[a],2),round(top,2),round(xs[z]-xs[a],2),round(base-top,2)]
    eye["upper"] = np.clip(np.interp(px,xs,hi),0,image.height).round(2).tolist()
    eye["lower"] = np.clip(np.interp(px,xs,lo),0,image.height).round(2).tolist()
    return True,"measured"


def refine(facial, image):
    """Refine visible open eyes in place, retaining all author prohibitions."""
    for eye in facial.get("eyes",[]):
        if not eye.get("blink") or eye.get("closed") or not eye.get("visible"):
            continue
        ok,reason = _edge(eye,image)
        eye["trace_quality"] = reason
        if not ok:
            eye["blink"] = eye["gaze"] = False
    return facial
