"""复查画右颊部亮点，区分固定坐标、附近亮带和完整闭合期。"""
from collections import deque
import argparse
from pathlib import Path
import numpy as np
from line_capture import Real,OUT,HERE,need,read,pin,digest,encode
from early_marks import PLAN,OLD,TOOLS
from wide_sequence import save

def cluster(rgb,x,y,level):
    todo=deque([(x,y)])
    seen=set()
    points=[]
    h,w=rgb.shape
    while todo:
        u,v=todo.popleft()
        if u<0 or u>=w or v<0 or v>=h or (u,v) in seen:continue
        seen.add((u,v))
        if rgb[v,u]<level:continue
        points.append((u,v))
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            todo.append((u+dx,v+dy))
    if not points:return None
    coords=np.array(points)
    return [len(points),*np.ptp(coords,axis=0).astype(int).tolist()]
def verify(tag):
    d=OUT/"lines"/tag
    a=read(d/"cheek_motion.json")
    need(a["plan"]==digest(PLAN) and a["basis"]==digest(OLD) and a["inputs"]==pin(HERE,TOOLS),"锚与脚本")
    c=Real(tag)
    need(c.identity==a["evidence"] and a["frames"]==list(c.frames),"实机身份")
    need(a["ids"]==[v["id"] for v in a["items"]] and len(set(a["ids"]))==len(a["items"]),"身份错位")
    full=[]
    for r in a["items"]:
        k=r["id"]
        need(c.targets[r["number"]-1]==k and c.ref[k]==r["ref"] and len(r["series"])==30,"人物供图")
        for t,s in zip(a["frames"],r["series"],strict=True):
            need(t==s["frame"],"时相错位")
            if not (55<=t<=60 and s["two_separate"]):continue
            st=c.records[k][t][1]["eyes"]
            need(st["blink"]>.93,"未收至真闭睫")
            lx,ly=st["roi"][:2]
            area=c.array(st).min(axis=-1)
            for p,dist,gap in s["two_separate"]:
                site=s["sites"][p]
                x,y=site["screen"]
                full.append({"id":k,"frame":t,"slot":p,"distance":dist,"valley":gap,
                    "source":site["source"],"peak":site["peak"],"center":site["center"],
                    "components":[cluster(area,int(x)-lx,int(y)-ly,j) for j in (205,215,225)]})
    return c,a,full
def run(tag,create):
    c,a,full=verify(tag)
    out=OUT/"lines"/tag
    total=30*len(a["ids"])
    count=lambda key:sum(len(v[key]) for v in a["items"])
    info={"tag":tag,"input":digest(out/"cheek_motion.json"),"items":len(a["items"]),"checks":total,
          "original_neighbourhood":count("original_glint"),"two_nearby_peaks":count("doubles"),
          "two_specific_centres":count("added_at_centres"),"insufficient":count("partial"),
          "fully_closed_nearby":full,"script":digest(Path(__file__)),
          "scope":"窗口内亮峰不等于指定位置新增第二颗脸颊高光。第55到60帧另测三通道最小值达205、215、225的四邻域，依次写面积、横跨度和纵跨度。临界帧、近眼白和镜片须原倍率回看。"}
    rows=["序号\t立绘\t原测点来源\t原点附近亮部帧数\t附近有两处亮峰的帧\t两个指定中心同时变亮的帧\t取样不足帧\t第56帧上方原测点亮度\t上点相对邻域亮度\t原脸颊测点亮度\t原点相对邻域亮度"]
    for v in a["items"]:
        s=v["series"][10]["sites"]
        fields=[v["number"],v["id"],v["basis"],len(v["original_glint"]),
           *[" ".join(map(str,v[q])) for q in ("doubles","added_at_centres","partial")],
           *(s[0]["center"] if s[0] and s[0]["center"] is not None else ["",""]),
           *(s[1]["center"] if s[1] and s[1]["center"] is not None else ["",""])]
        rows.append("\t".join(map(str,fields)))
    info["table"]=save(out/"眼下亮点.tsv","\ufeff"+"\n".join(rows)+"\n",create)
    print(tag,save(out/"mark.receipt.json",encode(info,True)+"\n",create),count("original_glint"),count("added_at_centres"),len(full))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for t in a.labels:run(t,a.create)
