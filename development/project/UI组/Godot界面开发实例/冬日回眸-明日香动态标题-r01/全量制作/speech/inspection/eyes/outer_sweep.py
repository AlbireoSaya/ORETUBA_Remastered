"""按实机同一列及头部跟随坐标双重核对初筛信号。仅记录原生屏幕亮度和行数。"""
import argparse
import json
import numpy as np
from line_capture import Real,OUT,HERE,Native,pin,digest,need,encode
from line_sensor import luma
from wide_sequence import save

BASE="blinkwide36"
# Anchor coordinates in the #36 trial. They locate ink on the open side,
# not an assumption that a specific shape or destination is correct.
WITNESSES={
    "kob04j": [(0,640,371),(1,805,359)],"kob04b":[(0,640,371),(1,805,359)],
    "kob04h":[(0,640,371),(1,805,359)],
    "kob04": [(1,796,356)],"kob04d":[(1,796,354)],"kob04f":[(1,795,358)],
    "kob04i":[(1,796,356)],"kob04l":[(1,807,369)],
    "kob04g":[(0,640,371),(1,807,368)],"kob04n":[(0,639,369),(1,805,359)]}
FRAMES=list(range(46,76))
def convert(c,key,i,f,x,y,source):
    eye=c.profiles[key]["facial"]["eyes"][i]
    x0,y0,w,h=eye["rect"]
    st=c.records[key][f][1]["eyes"]
    anchor=st["anchors"][i]
    scale=st["scale"]
    if source:
        return ((x+.5-anchor[0])/scale[0]+x0+w/2,
                (y+.5-anchor[1])/scale[1]+y0+h/2)
    return (int(np.floor((x-x0-w/2)*scale[0]+anchor[0])),
            int(np.floor((y-y0-h/2)*scale[1]+anchor[1])))
def tube(c,k,f,left,top,w,h):
    st=c.records[k][f][1]["eyes"]
    im=c.array(st)
    l,t,r,b=st["roi"]
    x,y=left-l,top-t
    need(x>=0 and y>=0 and x+w<=r and y+h<=b,"只收真实画面内位置")
    return luma(im[y:y+h,x:x+w].astype(float))
def bins(ink,start):
    rows=np.flatnonzero(ink)+start
    if not len(rows):return []
    vals=np.split(rows,np.flatnonzero(np.diff(rows)>1)+1)
    return [[int(v[0]),int(v[-1])]for v in vals]
def patch(c,k,f,x,y):
    spot=tube(c,k,f,x-2,y-2,5,15)
    col=tube(c,k,f,x,y-4,1,36)
    return {"screen":[x,y],"mean":round(float(spot.mean()),2),
            "level":[int((spot<t).sum())for t in [105,135,165]],
            "dark_runs":bins(col[:,0]<135,y-4)}
def measure(c,baseline,src,k,i,x,y):
    sx,sy=convert(baseline,k,i,49,float(x),float(y),True)
    X,Y=np.meshgrid(np.arange(x-2,x+3),np.arange(y-2,y+13))
    U,V=convert(baseline,k,i,49,X,Y,True)
    face,valid=src.sample(k,U,V)
    need(valid.all(),"原图证据不完整")
    origin=np.around(luma(face)).astype(int)
    all_events=[]
    for t in FRAMES:
        x1,y1=convert(c,k,i,t,sx,sy,False)
        all_events.append({"frame":t,"fixed":patch(c,k,t,x,y),
                           "tracked":patch(c,k,t,x1,y1)})
    actual=all_events[3]["tracked"]["screen"]
    need(max(abs(x-actual[0]),abs(y-actual[1]))<=1,"画面位置差异，不能作同窗差量")
    return {"id":k,"side":i,"source":[round(sx,3),round(sy,3)],"native_dark":int((origin<135).sum()),
            "focus":[x-2,y-2,5,15],"anchor":[x,y],"series":all_events}
def run(tag,create):
    b=Real(BASE)
    c=Real(tag)if tag!=BASE else b
    rows=[]
    with Native(c) as src:
        for key,items in WITNESSES.items():
            k="portrait:"+key
            if k not in c.targets: continue
            need(all(b.rows[k].get(t)==c.rows[k].get(t) for t in ("id","sha256","size","parts")) and
                 [e["rect"] for e in b.profiles[k]["facial"]["eyes"]]==
                 [e["rect"] for e in c.profiles[k]["facial"]["eyes"]],"原画或标定变化")
            for i,x,y in items:rows.append(measure(c,b,src,k,i,x,y))
        sources=src.inputs.copy()
    need(rows,"没有边角样本")
    header={"label":tag,"capture":c.identity,"base":b.identity,"code":digest(HERE/"outer_sweep.py"),
            "dependencies":pin(HERE,["line_capture.py","line_sensor.py","wide_sequence.py"]),
            "sources":sources,"rows":len(rows),
            "scope":"原批第49帧外眼角墨笔坐标。对比固定屏幕位置和逐帧头部跟随坐标。5×15屏幕像素内的亮度低于105、135、165的数量，另附中央列低于135的原画面连续高度。视线、镜片和前发可能叠入。暗像素减少不能单独判定为错误。"}
    folder=OUT/"lines"/tag
    header["data"]=save(folder/"corner.jsonl","".join(encode(r)+"\n"for r in rows),create)
    print(tag,save(folder/"corner.receipt.json",encode(header,True)+"\n",create),len(rows))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("tags",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for t in a.tags:run(t,a.create)
