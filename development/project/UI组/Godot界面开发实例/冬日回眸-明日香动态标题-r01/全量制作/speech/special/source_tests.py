"""Measure fixed original pixels for the bite seam and rotated rectangular mouths."""
import json
import math
from PIL import Image
import numpy as np
from verify import ROOT, inventory, require, versions

LUMA = np.array([.299,.587,.114])

def read_pixels(art):
    with Image.open(ROOT/art['file']) as im:
        return np.asarray(im)[:,:,:3]

def seam(art,old,new):
    # Centroid of non-white ink in a fixed stripe around the original estimate.
    a=read_pixels(art)
    x=np.arange(415,522)+.5
    def trace(r):
        return np.interp(x,np.linspace(*r['x'],len(r['split'])),r['split'])
    reference=trace(old)
    candidate=trace(new)
    y=np.arange(344,375)+.5
    measured=[]
    for i,xx in enumerate(x):
        inside=(y>=reference[i]-5.9)&(y<=reference[i]+6.5)
        luma=a[y[inside].astype(int),int(xx)]@LUMA
        measured.append(np.average(y[inside],weights=255-luma+.001))
    errors=np.abs(np.array([reference,candidate])-np.asarray(measured))
    return dict(columns=len(x),mean_error_source_px=errors.mean(1).round(4).tolist(),
                max_error_source_px=errors.max(1).round(4).tolist())

def slope(art,r):
    a=read_pixels(art)
    cx,cy,angle=r['turn']
    result={}
    c,s=math.cos(angle),math.sin(angle)
    for key in ('upper','lower'):
        y0=r[key][0]
        select=[]
        for x in np.arange(cx-37,cx+38):
            y=np.arange(y0-3,y0+3.1,.5)
            xx=cx+(x-cx)*c-(y-cy)*s
            yy=cy+(x-cx)*s+(y-cy)*c
            luma=a[yy.astype(int),xx.astype(int)]@LUMA
            select.append(y[luma.argmin()])
        result[key]={'columns':len(select),'trace':y0,
                     'dark_y_p05_p50_p95':np.percentile(select,[5,50,95]).tolist()}
    return result

def main():
    originals=inventory()
    library=versions()
    current=list(library.values())[-1]
    key='portrait:chi01h'
    check=seam(originals[key],library['speech.json'][key],current[key])
    require(check['max_error_source_px'][1]<.5,'bite seam exceeds 0.5 source pixel')
    output={key:check}
    for key in ('portrait:sak01i','portrait:sak02i'):
        z=slope(originals[key],current[key])
        for edge,val in z.items():
            require(abs(val['trace']-val['dark_y_p05_p50_p95'][1])<=1.,key,edge)
        output[key]=z
    print(json.dumps(output,indent=2,sort_keys=True))

if __name__=='__main__':
    main()
