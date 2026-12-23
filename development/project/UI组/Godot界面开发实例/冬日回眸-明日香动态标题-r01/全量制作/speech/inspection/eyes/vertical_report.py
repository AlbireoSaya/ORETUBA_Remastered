"""收集已测眼角竖笔，量化原睁／实闭复用、旧下睑过渡及 A18L 双亮点。"""
from vertical_probe import *
from ghost_scan import OUTDIR
from ghost_cohorts import stream
from collections import Counter,defaultdict
NAMES={"strong":"强","weak":"弱","below":"未触发","n/a":"静态","unknown":"未判"}
def get(tag):
    d=STORE/tag;r=read(d/"receipt.json")
    need(r["label"]==tag and pin(HERE,r["scripts"])==r["scripts"]and r["data"]==digest(d/"eyes.jsonl")and
         r["matrix"]==digest(R/"reports"/(tag+"-matrix.json"))and r["input"]==digest(OUTDIR/tag/"receipt.json"),"竖笔量测签名变化")
    rows=list(records(d/"eyes.jsonl"))
    need(len(rows)==r["ids"]and len({q["id"]for q in rows})==r["ids"]and sum(len(q["eyes"])for q in rows)==r["eyes"],"范围")
    return rows
def cheek(tag,rows):
    k="portrait:asu_a18l"
    if k not in {q["id"]for q in rows}:return []
    c=Real(tag)if tag not in LABELS else Course(tag)
    d=OUTDIR/tag
    need(c.identity==read(d/"receipt.json")["capture"],"A18L 实采变更")
    e=next(e for r in records(d/"readings.jsonl")if r["id"]==k for e in r["eyes"]if e["side"]==1)
    z=setup(c,k,e["eye"],e)
    a,b,w,h=z.e["rect"];out=[]
    for f in (46,48,49,50,51,52,56,64,65,67,68,69,70,71,75):
        j=f-46;s=z.s[j];sx,sy=s["scale"];ax,ay=s["anchors"][e["eye"]]
        l,t,W,H=s["roi"];g=c.array(s);x=a+w*.5+(np.arange(W)+l+.5-ax)/sx
        y=b+h*.5+(np.arange(H)+t+.5-ay)/sy
        light=(g.min(2)>=236)&((g.max(2)-g.min(2))<=14)
        info={"label":tag,"id":k,"donor":c.ref[k],"frame":f,"side":1,"anchor":[ax,ay]}
        for name,left,right,top,bottom in [("lower",1374,1386,476,485),("upper",1379,1390,463,473)]:
            region=(x>=left)&(x<right)&(y[:,None]>=top)&(y[:,None]<bottom)
            iy,ix=np.nonzero(region&light)
            sub={"n":int(ix.size)}
            if ix.size:
                sub.update(source_center=[round(float(x[ix].mean()),2),round(float(y[iy].mean()),2)],
                       screen=[int(ix.min()+l),int(iy.min()+t),int(ix.max()+l),int(iy.max()+t)])
            info[name]=sub
        out.append(info)
    return out
def tsv(rows):
    return "\ufeff"+"\r\n".join("\t".join(str(y)for y in line)for line in rows)+"\r\n"
def vertical_focus(a):
    return next((r["measures"]for r in a["vertical"]["pairs"]if r["phase"]==[51,67]),[])
def summarize(tags,dest,create):
    store={};means=defaultdict(dict);stats={};totals={};alltips=[];matches=[];cheeks=[]
    hdr=["批次","行组","图号","侧别","人物","本次档","上次同号档","相位","两侧取样距离","实采左上","实采右下","独立屏幕高度","配准行数","相对眼高","源眼横坐标","原睁支持","实闭支持"]
    alert=[hdr];previous={};wh=[];lower=[["批次","序号","图号","眼侧","帧","屏幕列跨度","源X开始","源X结束","源Y","屏幕横坐标","屏幕纵坐标","睁眼亮度","当前亮度","实闭亮度","全下缘支持点"]]
    for tag in tags:
        rows=get(tag)
        if tag not in LABELS:cheeks+=cheek(tag,rows)
        g="build01"if tag in LABELS else tag
        stats.setdefault(g,Counter());totals.setdefault(g,Counter())
        def count(category,n):stats[g][category]+=n
        for q in rows:
            count("ids",1);count("active",int(q["moving"]))
            k=q["id"];status=[]
            for a in q["eyes"]:
                side=a["side"];i=(k,side);flag=a["status"];status.append(flag)
                need(i not in means[g],"同代重复眼侧")
                means[g][i]=flag
                count("eye_"+flag,1);count("white_"+a["white_status"],1)
                old=previous.get(i)
                head={"label":tag,"id":k,"number":q["number"],"side":side,"status":flag,"old":old,"actor":q["actor"]}
                ticks=vertical_focus(a)
                if flag in ("strong","weak") or old=="strong":
                    matches.append({**head,"pair":ticks,"peaks":a["vertical"]["one_phase_strong"]})
                if flag=="strong"or old=="strong":
                    for t in (ticks or [None]):
                        row=[tag,q["number"],k,"画右"if side else"画左",q["actor"],NAMES[flag],NAMES.get(old,"")]
                        if t:
                            x,y,r,b=t["screen"]
                            row.extend([t["frame"],t["flank_px"],f"{x},{y}",f"{r},{b}",b-y+1,t["rows"],t["height_ratio"],t["source"][0],t["open"],t["shut"]])
                            if flag=="strong"and b-y+1<t["rows"]:count("repeated_sample",1)
                        row+=[""]*(len(hdr)-len(row))
                        alert.append(row)
                if a["white_status"]=="paired"or k=="portrait:kob04n":wh.append({**head,"class":a["white_status"],"values":a["white"]})
                if "edges"in a and tag not in LABELS:
                    for f,each in a["edges"]["phases"].items():
                        row=[tag,q["number"],k,"画右"if side else"画左",f]
                        if each["ink_to_grey"]:
                            width,l,r,y,x0,x1,ys,b0,b1,b2=each["ink_to_grey"][0]
                            row.extend([width,l,r,y,f"{x0}–{x1}",ys,b0,b1,b2])
                        else:row.extend([0]+[""]*8)
                        lower.append(row+[each["grey_support"]])
                if old is not None:
                    totals[g]["paired"]+=1
                    totals[g]["new_strong"]+=int(flag=="strong"and old!="strong")
                    totals[g]["retired"]+=int(flag!="strong"and old=="strong")
                previous[i]=flag
            count("ids_strong",int("strong"in status))
            count("ids_weak_only",int("weak"in status and "strong"not in status))
        store[tag]=digest(STORE/tag/"receipt.json")
    if set(LABELS)<=set(tags):need(stats["build01"]["ids"]==983 and stats["build01"]["active"]==982,"原四批独立分母")
    if "blinkwide57"in tags:
        known={("portrait:asu_a12l",0),("portrait:hiy_c05l",1)}
        ok=[x for x in matches if x["label"]=="blinkwide57"and x["status"]=="strong"and(x["id"],x["side"])in known]
        need(len(ok)==2 and all([s["frame"]for s in entry["pair"]]==[51,67]for entry in ok),"已知竖线校准丢失")
    files={"竖笔优先.tsv":tsv(alert),"灰段端点.tsv":tsv(lower),"pairs.jsonl":stream(matches),"highlights.jsonl":stream(wh),"A18L.jsonl":stream(cheeks)}
    out={"inputs":store,"script":digest(HERE/"vertical_report.py"),"stats":stats,"changes":totals,
         "notes":"屏幕实际高度与源列配准行数分列，缩放时可能有重复行。上一次同号只按传入次序比较，不合成任何实机版本。弱与强按每只眼同一侧同位重复笔计算，角端或高光归属不由分值决定。",
         "outputs":{k:save(STORE/dest/k,v,create)for k,v in files.items()}}
    print(save(STORE/dest/"receipt.json",encode(out,True)+"\n",create),flush=True)
if __name__=="__main__":
    cmd=argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("labels",nargs="+");cmd.add_argument("--create",action="store_true");cmd.add_argument("--name",required=True)
    a=cmd.parse_args()
    need(re.fullmatch("summary-[0-9a-z-]+",a.name)and all(tag in LABELS or re.fullmatch(r"blinkwide\d{2}[a-z]?",tag)for tag in a.labels),"批次")
    summarize(a.labels,a.name,a.create)
