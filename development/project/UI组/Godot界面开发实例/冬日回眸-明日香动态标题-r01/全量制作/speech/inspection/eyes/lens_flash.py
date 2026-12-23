"""近镜范围内分开亮点、只亮一帧的亮点、成片高光。按具体版本逐点回查。"""
import argparse
from line_capture import Real,OUT,HERE,pin,digest,need,encode,read
from lens_audit import SPECIAL,FR
from wide_sequence import save
import json
from collections import Counter

def analyze(target):
    d=OUT/"lines"/target
    meta=read(d/"lens.receipt.json")
    need(meta["label"]==target and meta["frames"]==FR and
         pin(HERE,meta["scripts"])==meta["scripts"] and digest(d/"lens.jsonl")==meta["lines"],"脚本或取样变更")
    need(Real(target).identity==meta["capture"],"实拍身份")
    rows=[]
    for sample in map(json.loads,(d/"lens.jsonl").read_text("utf8").splitlines()):
        need([f["t"]for f in sample["frames"]]==FR,"时相错位")
        byframe=[]
        for frame in sample["frames"][1:-1]:
            left=frame["left"]
            dark=left["dots"]
            # Shape control. A region may contain independent moving specs or reveal a highlight.
            flashes=[dot for dot in dark if min(dot[7:])>=0 and dot[4]-max(dot[7:])>=45]
            groups=[]
            by={(p[0],p[1]):p for p in flashes}
            while by:
                start=next(iter(by))
                group=[by.pop(start)]
                for point in group:
                    x,y=point[:2]
                    for dx in (-1,0,1):
                        for dy in (-1,0,1):
                            pos=(x+dx,y+dy)
                            if pos in by:group.append(by.pop(pos))
                groups.append(group)
            peak=max(flashes,key=lambda dot:dot[4]-max(dot[7:]),default=[])
            byframe.append({"t":frame["t"],"white":len(dark),"bracket":left["raw"],
                            "flashes":len(flashes),"islands":groups,"peak":peak,
                            "cluster_pixels":sum(len(g)for g in groups if len(g)>=3),
                            "max_area":max(map(len,groups),default=0)})
        selected=[f for f in byframe if f["t"]in SPECIAL]
        rows.append({"id":sample["id"],"number":sample["number"],"witness":byframe,
                     "white":sum(f["white"]for f in selected),
                     "flashes":sum(f["flashes"]for f in selected),
                     "cluster_pixels":sum(f["cluster_pixels"]for f in selected),
                     "small":sum(sum(len(a)<=2 for a in f["islands"]) for f in selected),
                     "flat":sample["mark_right"]})
    need(len(rows)==meta["n"]and len(set(v["id"]for v in rows))==len(rows),"数量或身份")
    return d,rows

def output(target,create):
    folder,rows=analyze(target)
    stats={}
    for key in ("white","flashes","cluster_pixels","max_area"):
        stats[key]={}
        for t in SPECIAL:
            values=[r["witness"][t-47][key]for r in rows]
            stats[key][str(t)]=[sum(values),sum(v>0 for v in values),max(values)]
    table=["采集号\t立绘\t取样帧亮点总数\t前后帧均暗的亮点总数\t成片亮点像素总数\t独立小亮点组数\t各帧瞬亮像素\t各帧最大片面积\t右侧近直边帧"]
    for r in rows:
        def seq(key):return " ".join(str(t)+"/"+str(r["witness"][t-47][key])for t in SPECIAL)
        table.append("\t".join(map(str,[r["number"],r["id"],r["white"],r["flashes"],
                       r["cluster_pixels"],r["small"],seq("flashes"),seq("max_area"),",".join(map(str,r["flat"]))])))
    head={"label":target,"input":digest(folder/"lens.receipt.json"),
          "sequence":list(range(47,75)),"summary_frames":SPECIAL,"items":len(rows),"summary":stats,
          "definition":"同一头部坐标前后帧亮度均比当帧低至少45。八连通至少3像素算成片，1–2像素另记。汇总为总和、涉及图数、单张最大值。按帧计亮点，不将像素数当作缺陷数。斜移高光、睫毛错位、白底露出均可能产生相同信号，需实拍复看。",
          "code":digest(HERE/"lens_flash.py")}
    head["table"]=save(folder/"镜片复看.tsv","\ufeff"+"\n".join(table)+"\n",create)
    head["data"]=save(folder/"lens.flash.jsonl","".join(encode(r)+"\n"for r in rows),create)
    print(target,save(folder/"lens.flash.receipt.json",encode(head,True)+"\n",create),sum(r["flashes"]for r in rows))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for s in a.labels:output(s,a.create)
