"""同人闭眼的上缘、下缘、刘海与供图差异。所有数值仅用于定位复看。"""
from collections import Counter
import argparse
import numpy as np
from audit import Capture, active, OUT, write, encode
from inspect_pixels import sample, rnd

def longest(bits):
    run=best=0
    for bit in bits:
        run=run+1 if bit else 0
        best=max(best,run)
    return best

def span(mask):
    return [int(np.sum(mask)),int(longest(mask.any(axis=0)))]

def luma(q):
    return (q[...,0]*.30+q[...,1]*.59+q[...,2]*.11)

def steps(eye):
    x,y,w,h=eye["rect"]
    lo=np.asarray(eye.get("lower",[]),dtype=np.float64)
    if not len(lo):return {}
    # 以三原取样间隔内两侧同时上凹为候选，文档给出实机可复看的坐标。
    k=max(2,int(round(len(lo)*.105)))
    valley=np.minimum(lo[:-2*k],lo[2*k:])-lo[k:-k]
    i=int(np.argmax(valley))+k
    return {"notch_source_px":rnd(max(0,float(valley[i-k]))),
            "notch_at":[rnd(x+i*w/(len(lo)-1)),rnd(lo[i])],
            "notch_profile":[i-k,i,i+k],"notch_y":[rnd(lo[j]) for j in (i-k,i,i+k)]}

def match(c,key,idx):
    eye=c.profiles[key]["facial"]["eyes"][idx]
    scan=steps(eye)
    if key not in c.lids:return scan
    peer,scale,dx,dy,arch,_=c.lids[key]
    if peer not in c.records:return scan
    x,y,w,h=eye["rect"]
    pu,pv=np.meshgrid(np.linspace(-.21,1.21,65),np.linspace(-.25,1.49,61))
    a=x+w*pu; b=y+h*pv
    donor_eyes=c.profiles[peer]["facial"]["eyes"]
    def distance(i):
        left,top,width,height=donor_eyes[i]["rect"]
        return (scale*(x+w*.5)+dx-left-width*.5)**2+(scale*(y+h*.5)+dy-top-height*.5)**2
    nearest=min(range(len(donor_eyes)),key=distance)
    ref,refok=sample(c,peer,520,nearest,a*scale+dx,b*scale+dy)
    op,ok=sample(c,key,520,idx,a,b)
    mid,ok2=sample(c,key,850,idx,a,b)
    end,ok3=sample(c,key,925,idx,a,b)
    again,ok4=sample(c,key,1800,idx,a,b)
    stable=ok&ok2&ok3&ok4&refok
    l0,l1,l2,l3,ld=map(luma,(op,mid,end,again,ref))
    smoke=np.maximum(l0,l3)
    # 原开眼与参考闭眼都出现的深色发束中段，实机半闭、全闭是否瞬时漂白。
    stable_ink=stable&(smoke<120)&(ld<120)&(np.abs(l0-ld)<55)&(pv<.48)
    if eye.get('upper'):
        upper=np.interp(pu,np.linspace(0,1,len(eye["upper"])),eye["upper"])
        above=(b<upper-.037*h)
    else:
        above=pv<0
    # 睁眼与闭眼本应不同，以下是可疑区域，不自动赋予睫线、眉弓或头发的语义。
    clear=stable&(l2+68<ld)&(l2<145)&(ld>165)
    light=stable&(l2>183)&(smoke<120)&(l2-smoke>80)
    origin=clear&(smoke<138)
    lower=origin&(pv>.72)&(pu>-.04)&(pu<1.06)
    upper=clear&(pv<.4)&(pu>.03)&(pu<.97)
    edge=origin&((pu<.08)|(pu>.92))&(pv>.07)&(pv<1.14)
    # 眼角、下睑已有颜色上出现的细折角。取实际半闭新线而非把睫毛高光等同于异常。
    dark_mid=stable&(l1<112)&(np.minimum(np.minimum(l0,l3),l2)>172)&(pv>.5)&(pv<1.23)
    # 与直接映射的闭眼整幅比较上缘的黑白/肤色差。眼罩等真实遮挡仍须看图。
    scan.update({"dark_above":span(upper),"dark_below":span(lower),"dark_sides":span(edge),
                 "upper_loss":span(light&above&(pv<.24)),
                 "shared_ink_cut_half":span(stable_ink&(l1>183)),
                 "shared_ink_cut_closed":span(stable_ink&(l2>183)),
                 "new_lower_dark":span(dark_mid),
                 "donor_usable_fraction":rnd(stable.mean()),
                 "top_guard":rnd(min(.234,max(-.05,arch[min(idx,len(arch)-1)]-.30))),
                 "peer":peer,"mapped_eye":nearest})
    return scan

def run(c):
    out=[]
    for key,records in c.records.items():
        nb,ng,src=c.expected(key)
        if not nb:continue
        eyes=c.profiles[key]["facial"]["eyes"]
        row={"id":key,"row":(records[520][0]+5)//6,"source":src,
             "eyes":[dict(eye=i,**match(c,key,i)) for i,e in enumerate(eyes) if active(e) and e["blink"]]}
        flags=[]
        for metric,points,cols in [("dark_above",45,10),("dark_below",22,9),("dark_sides",20,2),
                  ("upper_loss",20,7),("shared_ink_cut_half",14,4),("shared_ink_cut_closed",14,4),("new_lower_dark",10,4)]:
            if any(e.get(metric,[0,0])[0]>=points and e.get(metric,[0,0])[1]>=cols for e in row["eyes"]):
                flags.append(metric)
        if any(e.get("notch_source_px",0)>=10 for e in row["eyes"]):flags.append("notch")
        row["review_signals"]=flags
        out.append(row)
    return out

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    c=Capture(args.batch,True)
    q=OUT/args.batch
    rec=run(c)
    h=write(q/"boundaries.jsonl","".join(encode(x)+"\n" for x in rec),args.check)
    print(encode({"rows":len(rec),"eyes":sum(len(x["eyes"]) for x in rec),"signals":dict(Counter(k for x in rec for k in x["review_signals"])),"sha":h},True))
