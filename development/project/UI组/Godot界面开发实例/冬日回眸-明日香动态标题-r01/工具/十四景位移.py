"""Measure local motion between uncompressed 1440x1080 engine frames, without changing either frame."""
from pathlib import Path
import json
import sys
import numpy as np
from PIL import Image

sys.dont_write_bytecode=True
from 十四景运行 import TEMP,digest,write

GROUP={"tl2_bg1":{
    "shoulder_top":[471,165],"shoulder_left":[168,222],"shoulder_right":[622,226],"shoulder_front":[315,372],
    "eye_top":[484,120],"eye_left":[159,174],"eye_right":[630,180],"eye_front":[311,321],
    "support_a":[395,395],"support_b":[537,335],"support_c":[512,423],"support_d":[690,329]}}

def grey(path):
    with Image.open(path) as im:
        assert im.size==(1440,1080)
        return np.asarray(im.convert("L"),dtype=np.float32)

def locate(a,b,pt,r=19,w=26):
    """Find integer minimum of patch error, then parabolic subpixel estimate. Units in display pixels."""
    x,y=[round(t*1.8) for t in pt]
    m=2*r+1
    y0,x0=y-r,x-r
    window=a[y0:y0+m,x0:x0+m]
    assert window.shape==(m,m)
    lo_x,lo_y=max(x0-w,0),max(y0-w,0)
    scan=b[lo_y:y0+w+m,lo_x:x0+w+m]
    views=np.lib.stride_tricks.sliding_window_view(scan,(m,m))
    costs=np.mean(np.square(views-window),axis=(-1,-2))
    i,j=map(int,np.unravel_index(np.argmin(costs),costs.shape))
    def fraction(row,index):
        if index==0 or index>=len(row)-1 or row[index]==0:return 0.
        l,c,r=[float(z) for z in row[index-1:index+2]]
        return (l-r)/(2*(l+r-2*c)+1e-6)
    delta=(round(j+lo_x-x0+fraction(costs[i,:],j),3),round(i+lo_y-y0+fraction(costs[:,j],i),3))
    return {"pt":pt,"xy":delta,"rms":round(float(np.sqrt(costs[i,j])),3),"std":round(float(window.std()),3),
            "before_rms":round(float(np.sqrt(costs[y0-lo_y,x0-lo_x])),3)}

def measure(d,id_,points):
    first,second=[d/(id_+"-"+s+".png") for s in ("exhale","inhale")]
    a,b=grey(first),grey(second)
    return dict(endpoints=[digest(first),digest(second)],points={tag:locate(a,b,point) for tag,point in points.items()})

if __name__=="__main__":
    d=TEMP/sys.argv[1]
    coords=GROUP if len(sys.argv)==2 else json.loads(Path(sys.argv[2]).read_bytes())
    data={k:measure(d,k,v) for k,v in coords.items()}
    write(d/'movement.json',data)
    for k,info in data.items():
        print(k,{tag:(v["xy"],v["rms"],v["std"]) for tag,v in info["points"].items()})
