"""按本次实机取用的闭眼来源及原服装比对。排序供人查看，不以深色判定表情。"""
from audit import Capture, OUT, write, encode
import argparse
from inspect_pixels import sample
from collections import defaultdict
import numpy as np

def run(c):
    uses=defaultdict(list)
    for key in c.records:
        ref=c.expected(key)[2]
        if ref in c.records:
            uses[ref].append(key)
    rec=[]
    u,v=np.meshgrid(np.linspace(.15,.85,44),np.linspace(0,1.08,58))
    for k,keys in uses.items():
        scores=[]
        for i,eye in enumerate(c.profiles[k]["facial"]["eyes"]):
            a,b,w,h=eye["rect"]
            ss,ok=sample(c,k,520,i,a+w*u,b+h*v)
            dark=(ss[:,:,0]*.3+ss[:,:,1]*.59+ss[:,:,2]*.11<90)&ok
            high=dark.sum(axis=0)
            ys=np.where(dark,v,0).sum(axis=0)/np.maximum(1,high)
            dx=np.median(ys[-10:])-np.median(ys[:10])
            area=(np.abs(v-np.median(ys)-dx*(u-.5)/.55)<.075)
            fill=dark[area].mean() if area.any() else .0
            peak=high.mean()/len(v)
            dark_area=ss[(v>.3)&(v<.91)&(u>.23)&(u<.77)]
            light=np.count_nonzero((dark_area.min(axis=-1)>215))
            scores.append({"fill":round(float(fill),4),"peak":round(float(peak),4),"light":int(light)})
        rec.append({"id":k,"number":(c.records[k][520][0]+5)//6,"targets":keys,"eyes":scores,
                   "score":round(float(np.mean([x["fill"] for x in scores])),4) if scores else 0.0})
    return sorted(rec,key=lambda x:(-x["score"],x["number"]))

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    c=Capture(args.batch,True)
    rec=run(c)
    print("donors sha256",write(OUT/args.batch/"donors.jsonl","".join(encode(x)+"\n" for x in rec),args.check))
    for x in rec[:40]:print(x["id"][9:],x["score"],len(x["targets"]))
