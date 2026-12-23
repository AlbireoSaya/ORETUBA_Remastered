"""Numerical lip tracing over the signed source pixels, with inspected geometry."""
import csv
from measure import *
from hiy import first

TAG={r["variant"]:r for r in csv.DictReader((HERE/"inspection.tsv").read_text("utf8").splitlines(),delimiter="\t")}
assert set(TAG)==set(NORMAL)
ORDER=list(TAG)
def smooth(v,n=1):
    for i in range(n):v=np.convolve(np.pad(v,(1,1),mode="edge"),[.21,.58,.21],mode="valid")
    return v
def pack(v):return np.round(np.asarray(v,dtype=float),2).tolist()
def sample(a,x,y):
    # Bilinear sampling uses the same half-pixel centers as the engine.
    x=np.clip(x-.5,0,a.shape[1]-1.001)
    y=np.clip(y-.5,0,a.shape[0]-1.001)
    i=x.astype(int);j=y.astype(int);u=(x-i)[...,None];v=(y-j)[...,None]
    return (a[j,i]*(1-u)+a[j,i+1]*u)*(1-v)+(a[j+1,i]*(1-u)+a[j+1,i+1]*u)*v

def trace(k):
    r=ROWS[k]
    tag=TAG[k]; kind=tag["kind"]
    x,y,w,h=r["facial"]["mouth"]["rect"]
    s=r["registration"]["transform"][0]
    (x0,y0),a=get(k)
    # Upper and lower limits of the prior contour are only a search region.
    # Visible white teeth occasionally terminate several rows below its ink.
    yy=np.arange(a.shape[0])+y0+.5
    xx=np.arange(a.shape[1])+x0+.5
    Y=yy[:,None];X=xx[None,:]
    margin=max(1.,1.3*s)
    bx=(X>=x-margin)&(X<=x+w+margin)
    zone=bx&(Y>=y-margin)&(Y<=y+h+margin)
    pad=bx&(Y>=y-5*s)&(Y<=y+h+5*s)
    bands=(Y<y-margin)|(Y>y+h+margin)
    R,G,B,A=np.moveaxis(a,2,0)
    exposed=pad&bands&(A>246)
    skin=np.percentile(a[exposed,:3],63,axis=0)
    # Estimate the local value under the stroke from neighboring skin. Differing
    # skin tones and exposure between editions do not share a fixed RGB key.
    light=np.clip(np.percentile(G[bands[:,0]],65,axis=0),skin[1]-12,skin[1]+7)
    ink=np.maximum(light-G,0)
    white=(B>max(201,skin[2]+14))&(G>max(180,skin[1]-26))&(B+15>R)&(A>244)
    threshold=np.clip(np.max(ink[zone])*.115,10,23)
    fg=(ink>=threshold)&zone
    tooth=white&bx&(Y>=y-margin)&(Y<=y+h+max(1.8,2.4*s))
    if kind=="teeth":fg|=tooth
    col=np.where(fg.any(axis=0))[0]
    assert len(col)>=2,(k,threshold,skin,np.max(ink[zone]))
    # Non-contiguous corner strokes are kept as a pair. Lower-lip marks are
    # outside this strip, and absent columns are interpolated between corners.
    fx=xx[col]
    first=np.argmax(fg[:,col],axis=0)
    last=len(yy)-1-np.argmax(fg[::-1,col],axis=0)
    weights=fg[:,col]*(1+ink[:,col])**1.22
    line=np.sum(weights*Y,axis=0)/np.maximum(weights.sum(axis=0),1e-5)
    c=np.minimum((last-first)*.31,max(.45,s*.71))
    upper=yy[first]+c
    lower=yy[last]-c
    if kind=="line":
        upper=lower=line
    else:
        # Inside a non-inked lower boundary, retain the real bright contour.
        left=fg[first,col]&white[first,col]
        right=fg[last,col]&white[last,col]
        upper[left]=yy[first][left]-.1*s
        lower[right]=yy[last][right]+.1*s
    xleft=fx[0]-.15*s; xright=fx[-1]+.15*s
    if xright-xleft<3:
        xleft-=.8;xright+=.8
    width=xright-xleft
    n=17 if width<23 else 33 if width<60 else 49 if width<94 else 65
    grid=np.linspace(xleft,xright,n)
    ups=smooth(np.interp(grid,fx,upper),2)
    lows=np.maximum(ups,smooth(np.interp(grid,fx,lower),2))
    depth=np.max(lows-ups)
    normw=width/s; normh=depth/s
    # Target an individually sized jaw excursion with a smaller contribution
    # for a near-profile mouth or a drawn, extremely deep exclamation.
    jaw=s*np.clip(6.4+.296*normw,8.8,22.5)
    gap=jaw if kind=="line" else depth+jaw*(.80 if kind=="teeth" else .57)
    if kind=="cavity":
        gap=depth+min(.60*jaw,s*10)*np.clip(1.3-depth/width,.28,1.)
    lift=.29 if kind=="line" else .235
    # Allow the main downstroke to carry the lower lip. Rigid features outside
    # the mouth get a bound, not an independent rotation from the face angle.
    up=ups.min()-max(6*s,4*s+(gap-depth)*lift*1.58)
    dn=lows.max()+max(9*s,4.7*s+(gap-depth)*(1-lift)*1.60)
    up=max(1,up);dn=min(y0+a.shape[0]-1,dn)
    row=dict(x=pack([xleft,xright]),upper=pack(ups),lower=pack(lows),
        safe=pack([up,dn]),kind=kind,gap=round(float(gap),2),lift=lift)
    evidence=dict(n=int(tag["n"]),w=round(float(normw),2),d=round(float(normh),2),
        coverage=round(len(col)/(fx[-1]-fx[0]+1),3),
        ratio=round(float(width/w),3),white=int(tooth.sum()),threshold=round(float(threshold),2),
        skin=pack(skin),tilt=round(float(np.arctan2(ups[-1]-ups[0],width)),3),
        overlap=int(np.count_nonzero(zone&(A<245))),
        max_step=round(float(max(np.max(abs(np.diff(ups))),np.max(abs(np.diff(lows))))/s),2))
    return row,evidence

def manual(data):
    # Six manually sampled HIY07 drawings were used in the first engine test.
    for key,v in first().items():
        k=key[9:]
        if k not in data:continue
        data[k]=v
        alt="hiy02"+k[5:]
        if alt not in data:continue
        # Both cuts share the same offset from the artist's larger canvas.
        assert ROWS[k]["registration"]["face"]==alt
        assert ROWS[k]["registration"]["transform"]==[1,-234,0]
        row=dict(v)
        assert ROWS[k]['facial']['mouth']['rect']==ROWS[alt]['facial']['mouth']['rect']
        assert ROWS[k]['registration']['transform']==ROWS[alt]['registration']['transform']
        assert data[k]['x']==row['x']
        if row.get("donor"):row["donor"]=row["donor"].replace("hiy07","hiy02")
        data[alt]=row

def main():
    rows={};ev={}
    for k in ORDER:
        rows[k],ev[k]=trace(k)
    manual(rows)
    put(TEMP/"pretrace.json",compact(rows))
    put(TEMP/"diagnostics.json",compact(ev))
    print(len(rows))
if __name__=="__main__":main()
