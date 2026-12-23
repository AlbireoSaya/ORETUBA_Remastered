"""比较实际采集使用的 49 列眼睑引导值。纵向阶差只表示复看候选。"""
from pathlib import Path
import argparse, re
import numpy as np
from sequence import Series
from audit import H,OUT,PROBE,need,read,digest,write,encode
from inspect_pixels import rnd

def analyze(c,guides):
    samples=[]
    for key,entry in guides.items():
        if key not in c.records:continue
        tracks=entry['guides'] if isinstance(entry,dict) else entry
        eyes=[e for e in c.profiles[key]['facial']['eyes'] if e.get('visible') and not e.get('closed') and (e.get('gaze') or e.get('blink'))]
        need(len(eyes)==len(tracks),key+" 眼数不符")
        for i,(eye,data) in enumerate(zip(eyes,tracks)):
            x,y,w,h=eye["rect"]
            fields=np.asarray(data,dtype=np.float64)/1000.
            need(fields.shape==(5,49),key+" 非五条曲线")
            xs=x+w*(np.arange(49)/48*1.24-.12)
            ys=y+h*fields[0]
            shifts=np.abs(np.diff(ys))
            j=int(np.argmax(shifts))
            jump=float(shifts[j])
            samples.append({"id":key,"eye":i,"number":c.targets.index(key)+1,"source":c.ref[key],
              "cols":[j,j+1],"x":[rnd(z) for z in xs[j:j+2]],"y":[rnd(z) for z in ys[j:j+2]],
              "fraction":rnd(jump/h),"step":rnd(jump),"focus":jump>15 and jump/h>.18,
              "tall":jump>30 and jump/h>.20,"intervals":int(np.sum((shifts>15)&(shifts>.18*h)))})
    return sorted(samples,key=lambda s:(-s['step'],s['id'],s['eye']))

def run(label,version,check):
    need(re.fullmatch(r"wide[0-9]{2}[a-z]?",version),"版本")
    path=H/"renderer/eyes"/version
    c=Series(label,False)
    marks={}
    for f in ("portrait.gdshader","face.gd","joins.json","lids.json","eyes.gdshaderinc"):
        marks[f]=digest(path/f)
        need(marks[f]==c.runtime["motion/faces/"+f],f+" 与现场不同")
    rows=analyze(c,read(path/"joins.json"))
    need(len(rows)>0,"无引导数据")
    base=OUT/"trials"/label
    groups={k:{"eyes":sum(1 for r in rows if r[k]),"ids":len({r["id"] for r in rows if r[k]})} for k in ("focus","tall")}
    result={"label":label,"version":version,"inputs":marks,
        "coverage":{"eyes":len(rows),"ids":len({r["id"] for r in rows})},
        "marks":c.intact()["captured"]["landmarks.jsonl"],"script":digest(Path(__file__)),
        "groups":groups,"rows":rows}
    print(encode(result["coverage"]),encode(groups))
    print(write(base/"guide.json",encode(result,True)+"\n",check))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("label")
    p.add_argument("version")
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    run(a.label,a.version,a.check)
