"""第72批日和子三图。只定位已标明的列、行、挂笔、眼白与邻帧。"""
from pen_delta import *
from cheek_pairs import matrix
from corner_delta66 import runs
from delta68 import tsv
BASE=STORE/"delta-72"
PINS={
    69:"8109f0d348d2d797318e17360e5a9af494d5b753a34a36be3c5d63587c29dec5",
    70:"c26cac7809f12d5a7e4c5356c012ca2bdb65b3bf7e6d019fd92ffb197d103304",
    71:"e19b2dbdc47b507cd3ca0c1467e12ba91d33b74d00414dfd1094d3b17c7ca31c",
    72:"7fcb321954954d8c29eca57d875c411bb5ab01d9fc41983ec8ef9c8693405ee2"}
LOC=[
    ("hiy_c11l",1,"发夹下蓝白片",(1306,1362,330,392),[46,51,52,53,56,65,66,67]),
    ("hiy_c05x",1,"发夹棕角",(1440,1501,284,396),[46,50,51,52,65,67]),
    ("hiy_c05x",1,"内眦斜笔",(1262,1320,302,386),[46,50,51,52,65,67]),
    ("hiy_c08x",1,"内眦斜笔",(1258,1310,310,382),[46,50,51,52,65,67]),
    ("hiy_c08x",0,"外眦棕角",(972,1040,365,459),[46,50,51,52,65,67]),
    ("hiy_c08x",0,"鼻侧下睫",(1095,1160,438,499),[46,69,70,71,75])]
SITE=[("hiy_c11l",1,("发夹下蓝白片",),[52,66],[1335,1339,1341,1343,1345,1347,1358]),
      ("hiy_c05x",1,("发夹棕角",),[51,52,67],[1467,1470,1473,1475,1477,1480,1482,1498]),
      ("hiy_c05x",1,("内眦斜笔",),[51,67],[1293,1295,1298,1300,1302,1304,1305]),
      ("hiy_c08x",1,("内眦斜笔",),[51,67],[1264,1267,1269,1271,1275,1285,1298,1303]),
      ("hiy_c08x",0,("外眦棕角",),[51,52,67],[1003,1006,1009,1011,1014,1016,1018]),
      ("hiy_c08x",0,("鼻侧下睫",),[69,70,71],[1124,1128,1132,1134,1136,1138,1141])]
def signed_real(n):
    tag=f"blinkwide{n}";file=R/'reports'/(tag+'-matrix.json')
    need(digest(file)==PINS[n],"实拍矩阵")
    spec=read(file);c=Real(tag)
    need(spec["marks"]==c.identity["landmarks.jsonl"]and spec["rgb"]==c.identity["eyes.rgb"]and spec["items"]==len(c.targets),"实拍实体")
    names=R.parent/'renderer/eyes'/(tag+'-scope.json')
    cfg=read(names)
    need(all(c.runtime[k]==sig['after']for k,sig in cfg["candidate"].items()),"候选谱系")
    return c,{"matrix":PINS[n],"scope":digest(names),"input":c.identity}
def sample(arc,k,rect):
    l,r,t,b=rect;x=np.arange(l,r+1);y=np.arange(t,b+1)
    g,ok=arc.sample(k,*np.meshgrid(x,y))
    need(ok.all(),"有部分透明或窗外")
    return x,y,g.astype(int)
def vectors(g,axis,screen):
    r,c,b=g.astype(int).T;v=(c*2+b)/3
    def coord(m):return runs(m,axis,screen)
    return {"d":coord(v<133),"thin":coord(v<154),"blue":coord((b>=155)&(b-r>=7)),
            "cool":coord((b>=134)&(b-r>=-6)&(c>=119)),"white":coord(g.min(1)>228)}
def bycolumn(z,rect,raw=False):
    if raw:x,y,g=z;l=0;t=0
    else:x,y,g,l,t,sx,sy=z
    left,right,u,b=rect
    Y=np.flatnonzero((y>=u)&(y<=b))
    need(len(Y)>0 and x[0]<=left and x[-1]>=right,"列窗外")
    out={}
    for value in range(left,right+1):
        ix=int(np.argmin(abs(x-value)))
        out[value]={"x":round(float(x[ix]),2),"ix":int(x[ix])if raw else l+ix,
           **vectors(g[Y,ix],y[Y],y[Y]if raw else t+Y)}
    return out
def byrow(z,rect,raw=False):
    if raw:x,y,g=z;l=0;t=0
    else:x,y,g,l,t,sx,sy=z
    left,right,u,b=rect;X=np.flatnonzero((x>=left)&(x<=right))
    need(len(X)>0 and y[0]<=u and y[-1]>=b,"行窗外")
    out={}
    for v in range(u,b+1):
        j=int(np.argmin(abs(y-v)))
        out[v]={"y":round(float(y[j]),2),"iy":int(y[j])if raw else t+j,**vectors(g[j,X],x[X],x[X]if raw else l+X)}
    return out
def spans(entry,typ="d"):
    return "、".join(f"{a:g}–{b:g}"for a,b,_,_ in entry[typ])
def run(create):
    inputs={};cams={}
    parent=R.parent/'eyes_audit/trial72-views'
    book=read(parent/'manifest.json')
    fp=parent/'open.jsonl'
    need(digest(fp)==book["outputs"]["open.jsonl"]=="45def908a5b34f2972fd01a7cf34dfb43d4facc9f358b51957f52ac1d4d0e66e","标注变动")
    requested={"portrait:"+k for k,*rest in LOC}
    issues=[q for q in records(fp) if q["id"]in requested]
    need({q['id']for q in issues}==requested and all(not q["closed"] for q in issues),"问题单")
    for n in PINS:cams[n],inputs[n]=signed_real(n)
    curr=cams[72]
    need(curr.identity["result.json"]=="e39957ae99c12fcd36af8dc7dd2d86dae523be6cc6123d8f1100b183899f3455","本批结果")
    for k in requested:
        for n in PINS:
            need(cams[n].ref[k]==curr.ref[k]and cams[n].rows[k]==curr.rows[k] and cams[n].profiles[k]["facial"]["eyes"]==curr.profiles[k]["facial"]["eyes"],"原画或锚点变化")
    details=[];compact=[["图号","位置","帧","图上x","原图暗笔y","闭眼供图暗笔y","69暗段y","70暗段y","71暗段y","72暗段y","72冷色浅段y","72近白段y","72实测源x","72屏幕x","72原行号"]]
    rows=[["图号","帧","源y","睁眼源x","闭眼源x","69实测","70实测","71实测","72实测","72屏幕y"]]
    with Native(curr)as arc:
        for name,s,where,rect,ff in LOC:
            k="portrait:"+name;ref=curr.ref[k]
            need(curr.rows[k]["size"]==curr.rows[ref]["size"],"坐标系")
            eye=next(i for i in range(2)if face_side(curr,k,i)==s)
            info=curr.profiles[k]["facial"]["eyes"][eye]
            source=sample(arc,k,rect);donor=sample(arc,ref,rect)
            chart={"id":k,"side":s,"region":where,"rect":rect,"reference":ref,"original":bycolumn(source,rect,True),"donor":bycolumn(donor,rect,True),"captures":{}}
            byarm={n:matrix(cams[n],k,eye,info)for n in PINS}
            for f in ff:
                chart["captures"][f]={}
                for n in PINS:
                    t=byarm[n][f-46]
                    need(np.array_equal(t[0],byarm[72][f-46][0])and np.array_equal(t[1],byarm[72][f-46][1]),"实采未对齐")
                    chart["captures"][f][n]={"line":cams[n].records[k][f][0],"columns":bycolumn(t,rect)}
            for item,v,places,focus,xx in SITE:
                if item!=name or s!=v or where not in places:continue
                for f in focus:
                    data=chart['captures'][f]
                    for x in xx:
                        live=data[72]["columns"][x];ink="thin"if where=="内眦斜笔"else"d"
                        compact.append([name,where,f,x,spans(chart["original"][x],ink),spans(chart["donor"][x],ink),
                                        *[spans(data[n]["columns"][x],ink)for n in PINS],spans(live,"cool"),spans(live,"white"),live["x"],live["ix"],data[72]["line"]])
            if where=="鼻侧下睫":
                a=byrow(source,rect,True);b=byrow(donor,rect,True)
                for f in ff:
                    data={n:byrow(byarm[n][f-46],rect)for n in PINS}
                    for y in range(449,487):
                        rows.append([name,f,y,spans(a[y]),spans(b[y]),*[spans(data[n][y])for n in PINS],data[72][y]["iy"]])
            details.append(chart)
        raw=arc.inputs
    files={"三图逐列.tsv":tsv(compact),"鼻侧下睫逐行.tsv":tsv(rows),"sites.jsonl":stream(details)}
    result={"inputs":inputs,"views":digest(fp),"native_sha256":raw,"images":sorted(requested),"regions":len(details),
            "notes":"逐列仅用审定试演原画及同幅闭眼供图和真实画面。列数可能多于实际屏幕像素数，以屏幕列去重。三图表明度=(2G+B)/3，常规暗墨<133，内眦斜笔<154。冷浅段要求B≥134、B-R≥−6、G≥119，包含灰蓝或中性白；近白三通道>228。完整列保留各段实际源坐标及屏幕端点；局部值不能确定图层归属。各帧首尾均包含。投影按当前眼锚，不作插值。",
            "scripts":pin(HERE,["target72.py","pen_delta.py","corner_delta66.py","line_capture.py","cheek_pairs.py","delta68.py"]),
            "hashes":{n:save(BASE/n,data,create)for n,data in files.items()}}
    print(save(BASE/'summary.json',encode(result,True)+"\n",create),len(compact)-1,len(rows)-1)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true")
    run(p.parse_args().create)
