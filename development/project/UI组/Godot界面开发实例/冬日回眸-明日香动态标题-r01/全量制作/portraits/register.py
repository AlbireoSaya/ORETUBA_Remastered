"""Measure the HD portraits in a 1200 x 1350 calibration frame.

The horizontal reference (600) is OT scene centre at 2x resolution, and y=0 is
the top of each source cell. NP full-screen and OTV cells require registration.
The frame is only an offline analysis view. Runtime samples the untouched PNG.
"""
from portrait_basis import *
import collections
import sys
from concurrent.futures import ThreadPoolExecutor

HELD = {"asu05j","nar04k","ten02e",*(f"asu_d{i}{s}" for i in (27,28) for s in "slx")}
META = {r["variant"]:r for r in read_rows(CATALOG) if r["eligible"] and r["variant"] not in HELD}
NP_SETS = dict(asu_a="asu01",asu_b="asu02",asu_c="asu03",asu_d="asu04",
               asu_e="asu05",asu_g="asu08",hiy_c="hiy03",hiy_e="hiy05")

def family(k):
    if k == "cit001": return "cit01"
    if k.endswith("_altota"): return "mis01v"
    if k.startswith("mis01") and META[k]["source"] in ("OTA","NP"): return "mis01v"
    if k[:5] in NP_SETS: return NP_SETS[k[:5]]
    return re.sub(r"(?<=\d)[a-z]$","",k)

def origin(k):
    m=META[k]
    for v in m["members"]:
        if v["source"]==m["source"] and v.get("anchor") and [d*2 for d in v["size"]]==m["size"]:
            return 800-v["anchor"][0]*2
    # Other sizes of the same character are not exchangeable. When the inventory
    # has no original anchor, use the identical crop within the same clothing set.
    matches = {800-p["anchor"][0]*2 for n,r in META.items() if family(n)==family(k)
               and r["size"]==m["size"] for p in r["members"] if p.get("anchor") and p["source"]==r["source"]}
    if len(matches)==1: return matches.pop()
    # Prelude sheets were checked independently against their matched heads.
    w,h=m["size"]
    return {("cit01",1224):610,("cit01",1120):558,("cit01",1122):560,
            ("hiy07",730):366,("mas02",886):442,("min01",912):456,("min01",948):456,
            ("miy07",762):368,("miy07",828):368,("pon01",1200):600}.get((family(k),w))

def native(k):
    return META[k]["source"] not in {"NP","OTV"}

def norm(im,tr,size=(1200,1350),box=(0,0),step=1):
    """Resample only for measuring. Never write or replace art."""
    s,tx,ty=tr
    return im.transform(size, Image.Transform.AFFINE, (s*step,0,tx+s*box[0],0,s*step,ty+s*box[1]), Image.Resampling.BILINEAR)

def direct(k):
    x=origin(k)
    if x is None: raise ValueError("Missing origin: "+k)
    return (1,x-600,0)

@lru_cache(None)
def nor_reference(fam):
    choice=min((k for k in META if family(k)==fam and native(k)),key=lambda k:(len(k),k))
    ref=norm(read_hd(choice),direct(choice),size=(1200,640))
    return choice,ref

def np_type(k):
    name=Path(META[k]["selected_name"]).stem
    if k in ("lr201e","chi01i"): return "zoom"
    return name[-1] if re.match("np_(asu|hiy)_[a-g][0-9][0-9][slx]$",name) else "v" if META[k]["source"]=="OTV" else "s"

def fit_initial(ref,dest,tag):
    """FFT cross correlation of a fixed head rectangle, independent of image width."""
    from numpy.fft import rfft2,irfft2
    # Matching occurs in a low-resolution high-pass image, followed by robust edge checks.
    stride=5
    def edges(im):
        y=np.asarray(im.convert("L"),dtype=np.float32)
        y=(y-125)*(np.asarray(im.getchannel("A"),np.float32)/255)
        return (y[2:,1:-1]+y[:-2,1:-1]+y[1:-1,2:]+y[1:-1,:-2]-4*y[1:-1,1:-1])
    b=edges(dest.resize((dest.width//stride,dest.height//stride),Image.Resampling.BILINEAR))
    bfft=rfft2(b)
    # The leading glyphs of near and close portrait galleries denote actual
    # native variants. Search the scale numerically before accepting a correspondence.
    lo,hi,step={"zoom":(1.42,2.22,.01),"s":(1.12,1.24,.01),"v":(.88,1.05,.01),"l":(1.52,1.88,.02),"x":(2.1,3.22,.02)}[tag]
    top=140 if tag in ("x","zoom") else 50
    raw=ref.crop((330,top,858,429))
    fits=[]
    for s in np.arange(lo,hi+step/2,step):
        a=edges(raw.resize((round(raw.width*s/stride),round(raw.height*s/stride)),Image.Resampling.BILINEAR))
        corr=irfft2(bfft*np.conj(rfft2(a,s=b.shape,axes=(-2,-1))),s=b.shape,axes=(-2,-1))
        yy,xx=np.unravel_index(corr.argmax(),b.shape)
        if xx>b.shape[1]-a.shape[1]*.6:xx-=b.shape[1]
        if yy>b.shape[0]-a.shape[0]*.6:yy-=b.shape[0]
        fits.append((corr.max()/np.sqrt(np.sum(a*a)),float(s),round(float(xx*stride-330*s),2),round(float(yy*stride-top*s),2)))
    return max(fits)[1:]

def key(k):
    return family(k)+"-"+np_type(k)

def calibrate(k):
    chosen,ref=nor_reference(family(k))
    im=read_hd(k)
    start=fit_initial(ref,im,np_type(k))
    a,b=gray(ref),gray(im)
    pts=landmarks(a,roi=(327,58,536,353),cap=1200)
    tr,e=search(pts,b,start,steps=((8,2),(4,1),(1,.4),(.4,.2)))
    return dict(id=k,ref=chosen,initial=list(start),tr=tr,err=e)

def probes():
    d=defaultdict(list)
    for k in META:
        if native(k): direct(k)
        else: d[key(k)].append(k)
    one=[min(ks,key=lambda k:(len(k),k)) for ks in d.values()]
    fits={}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for entry in pool.map(calibrate,one):
            k=entry["id"]
            print(key(k),k,entry["ref"],entry["tr"],entry["err"],flush=True)
            fits[key(k)]=entry
    write(HERE/"projection.json",json.dumps(fits,indent=2)+"\n")
if __name__=="__main__": probes()
