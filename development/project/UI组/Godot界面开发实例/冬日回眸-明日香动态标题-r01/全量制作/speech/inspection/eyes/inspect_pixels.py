"""读取现场 RGB 做数值抽测。不会保存任何图像或调用游戏。阈值只触发目视，不自动声称画风合格。"""
from audit import Capture, PHASES, NATIVE, CUT, PROBE, OUT, digest, active, glasses, encode, write, need
from collections import Counter
from pathlib import Path
import numpy as np
import argparse

def rnd(x):
    return round(float(x),4)

def bilin(frame,x,y):
    """以实机像素中心取样，多相位共用同一张原稿上的坐标。越出截图的采样点不作画质统计。"""
    m,n=frame.shape[:2]
    x,y=np.broadcast_arrays(x-.5,y-.5)
    ok=(x>=0)&(y>=0)&(x<n-1)&(y<m-1)
    x0=x.astype(np.int32).clip(0,n-2)
    y0=y.astype(np.int32).clip(0,m-2)
    dx=(x-x0).astype(np.float32)[...,None]
    dy=(y-y0).astype(np.float32)[...,None]
    top=frame[y0,x0]*(1-dx)+frame[y0,x0+1]*dx
    bottom=frame[y0+1,x0]*(1-dx)+frame[y0+1,x0+1]*dx
    return top+(bottom-top)*dy,ok

def sample(c,key,phase,index,x,y):
    state=c.records[key][phase][1]["eyes"]
    roi=state["roi"]
    if index is None:
        left,top,w,h=state["source_roi"]
        tx,ty=state["center"]
    else:
        left,top,w,h=c.profiles[key]["facial"]["eyes"][index]["rect"]
        tx,ty=state["anchors"][index]
    x=tx-roi[0]+(x-left-.5*w)*state["scale"][0]
    y=ty-roi[1]+(y-top-.5*h)*state["scale"][1]
    return bilin(c.array(state),x,y)

def observed(c,key,idx,x,y):
    q,ok=zip(*(sample(c,key,t,idx,x,y) for t in PHASES[:5]))
    return np.stack(q),np.all(ok,axis=0)

def mean(a,mask):
    return rnd(np.mean(a[mask])) if mask.any() else None

def weighted_displacement(a,b,mask,dx,dy):
    # 近似小位移光流，只作排序。条件过弱不报告数值，不以近似量宣称真实眼球运动。
    gy,gx=np.gradient((a+b)*.5,dy,dx)
    good=(gx**2+gy**2>81)&mask
    if good.sum()<20:return None
    gx=gx[good];gy=gy[good];d=(a-b)[good]
    xx=np.sum(gx*gx)
    xy=np.sum(gx*gy)
    yy=np.sum(gy*gy)
    q=xx*yy-xy*xy
    if q < 0.08*xx*yy or q<1e-2:return None
    tx=np.sum(gx*d);ty=np.sum(gy*d)
    return (float((tx*yy-ty*xy)/q),float((ty*xx-tx*xy)/q))

def lens(c,key):
    """复用 faces/check_glasses.py 的 HIY05 母版镜片轨迹，按本次动作和缩放重新取样。"""
    row=c.profiles[key]
    scale,left,top=row.get("registration",{}).get("transform") or (1.,row["body"]["pivot"][0]-600.,0.)
    x0,y0=np.meshgrid(np.arange(395,422)+.5,np.arange(241,257)+.5)
    lefts=np.arange(355,377)
    inside=np.arange(429,446)
    outside=np.arange(459,498)
    arcs=[(lefts,287.5-(lefts-351)*.47),(inside,253.5+(inside-429)*.37),(outside,260.8-.0062*(outside-460)**2)]
    checks=[]
    for ph in PHASES[:5]:
        def at(x,y,idx):
            rgb,ok=sample(c,key,ph,idx,(x+152)*scale+left,y*scale+top)
            if not ok.all():return None
            return rgb
        area=at(x0,y0,None)
        if area is None:return None
        values=[int((area[...,2]-area[...,0]>8).sum())]
        for i,(xx,yy) in enumerate(arcs):
            grid=yy+np.array([-4,*np.linspace(-1.60,1.60,9),4])[:,None]
            samples=at(xx,grid,0 if i==0 else 1)
            if samples is None:return None
            gr=samples[...,1]
            values.append(rnd(np.median(np.maximum(gr[0],gr[-1])-np.min(gr[1:-1],axis=0))))
        checks.append(values)
    return checks

def eyelid_pair(c,key,idx,x,y,rgb,valid,core):
    peer,scale,dx,dy,_,_=c.lids[key]
    if peer not in c.records:return None
    eyes=c.profiles[peer]["facial"]["eyes"]
    if not eyes:return None
    mapped_x=x*scale+dx
    mapped_y=y*scale+dy
    def distance(i):
        a,b,w,h=eyes[i]["rect"]
        return (mapped_x.mean()-a-.5*w)**2+(mapped_y.mean()-b-.5*h)**2
    nearest=min(range(len(eyes)),key=distance)
    donor,ok=sample(c,peer,520,nearest,mapped_x,mapped_y)
    ok &= valid & core
    d1=np.abs(rgb[2]-donor).mean(axis=-1)
    d0=np.abs(rgb[0]-donor).mean(axis=-1)
    return {"valid":rnd(ok.sum()/core.sum()),"closed_mae":mean(d1,ok),"open_mae":mean(d0,ok),"index":nearest}

def single_eye(c,key,idx,eye,flags):
    a,b,w,h=eye["rect"]
    moving=bool(active(eye) and eye["blink"])
    gaze=bool(active(eye) and eye["gaze"])
    u,v=np.meshgrid(np.linspace(-.22,1.22,55),np.linspace(-.35,1.35,39))
    x=a+w*u; y=b+h*v
    rgb,valid=observed(c,key,idx,x,y)
    center=(u>.14)&(u<.86)&(v>.10)&(v<.98)
    eye_mask=valid&center
    rim=valid&((u<-.172)|(u>1.172)|(v<-.19)|(v>1.28))
    log={"blink":moving,"gaze":gaze,"condition":eye["condition"],"usable":rnd(eye_mask.sum()/center.sum())}
    if eye_mask.sum()<.98*center.sum():
        flags.add("眼区越屏")
    if not eye_mask.any():return log
    d=np.abs(rgb[1:]-rgb[0]).mean(axis=-1)
    log["mad"]=[mean(z,eye_mask) for z in d]
    log["rim_mad"]=[mean(z,rim) for z in d]
    log["open_closed_pixels"]=mean(d[1]>32,eye_mask)
    luma=rgb[...,0]*.3+rgb[...,1]*.59+rgb[...,2]*.11
    if moving:
        # 中部列的第二条黑带、明显残留的冷色虹膜或白光，以及真实原闭眼的对应性。
        crop=valid&(u>.23)&(u<.77)&(v>.03)&(v<1.05)
        dark=(luma[2]<95)&crop
        rows=np.count_nonzero(dark,axis=0)
        cols=(crop.sum(axis=0)>14)
        double=(np.diff(dark.astype(np.int8),axis=0)==1).sum(axis=0)
        log["double"]=mean(double>=2,cols)
        log["thick"]=mean(rows/np.maximum(crop.sum(axis=0),1)>.48,cols)
        log["ink"]=mean(dark,crop)
        log["white"]=mean(rgb[2].min(axis=-1)>225,crop)
        log["cool"]=mean((rgb[2,...,2]-rgb[2,...,0]>15)&(luma[2]>55),crop)
        if log["mad"][1]<9 or log["open_closed_pixels"]<.06:flags.add("闭眼变化弱")
        if (log["double"] or 0)>.43:flags.add("闭眼多道深线")
        if (log["thick"] or 0)>.50:flags.add("闭眼深色带宽")
        if (log["cool"] or 0)>.115:flags.add("闭眼冷色残留")
        if key in c.lids:
            pair=eyelid_pair(c,key,idx,x,y,rgb,valid,center & (v>.30))
            log["donor"]=pair
            if pair and pair["valid"]<.95:flags.add("原闭眼映射部分不可见")
            if pair and pair["closed_mae"] is not None and (pair["closed_mae"]>18 or pair["closed_mae"]>=pair["open_mae"]*.70):
                flags.add("原闭眼对应弱")
    elif max(log["mad"])>16:flags.add("静止眼异常变化")
    # 眉框只核查不属于动态眼睑的部分。
    bx,by,bw,bh=eye["brow"]
    xx,yy=np.meshgrid(np.linspace(bx,bx+bw,37),np.linspace(by,by+bh,15))
    eyebrow,ok=observed(c,key,idx,xx,yy)
    ok&=yy < b-.18*h
    log["brow_coverage"]=rnd(ok.mean())
    log["brow_mad"]=[mean(np.abs(t-eyebrow[0]).mean(axis=-1),ok) for t in eyebrow[1:]]
    if ok.sum()>50 and log["brow_mad"][1]>max(11,max(log["brow_mad"][2:])*1.65):flags.add("眉区闭眼漂移")
    if rim.any() and log["rim_mad"][1]>max(12,max(log["rim_mad"][2:])*1.7):flags.add("眼外变化")
    if gaze:
        ix,iy,rx,ry=eye["iris"]
        lensmask=valid&(((x-ix)/rx)**2+((y-iy)/ry)**2<1.1)&(v>.1)&(v<.92)
        log["iris_count"]=int(lensmask.sum())
        if not (.0<=(ix-a)/w<=1.0 and .0<=(iy-b)/h<=1.0 and rx>1 and ry>1):
            flags.add("标定瞳心偏离")
        # t1800 到 t3700，检查实际瞳区相对于外侧稳定区域的位移与方向。
        scale_x,scale_y=c.records[key][1800][1]["eyes"]["scale"]
        delta=[1.44*w*scale_x/(u.shape[1]-1),1.70*h*scale_y/(u.shape[0]-1)]
        iris_flow=weighted_displacement(luma[3],luma[4],lensmask,*delta)
        rim_flow=weighted_displacement(luma[3],luma[4],rim,*delta)
        log["relative_flow_px"]=([rnd(z-r) for z,r in zip(iris_flow,rim_flow)] if iris_flow and rim_flow else None)
        if log["relative_flow_px"] and (log["relative_flow_px"][0]<-1 or abs(log["relative_flow_px"][1])>1.35):
            flags.add("瞳区位移方向异常")
    return log

def observe(c,key):
    profile=c.profiles[key]
    face=profile["facial"]
    row=c.rows[key]
    nb,ng,src=c.expected(key)
    alerts=set(c.state_flags(key))
    clipped=any(r["eyes"].get("clipped",False) for _,r in c.records[key].values())
    levels=[r["eyes"]["blink"] for _,r in c.records[key].values()]
    offsets=[r["eyes"]["offset"] for _,r in c.records[key].values()]
    src_type=("旧教室" if key in CUT else "原眼睑映射" if key in NATIVE else "同人原闭眼" if key in c.lids else "轮廓" if nb else "原表情")
    d={"id":key,"actor":row["actor"],"actor_id":row["actor_id"],"face":row["face"],"group":row["group"],
       "sha256":row.get("sha256"),"recipe_id":row.get("recipe_id"),"parts":[i["sha256"] for i in row.get("parts",[])],
       "source":src,"mode":src_type,"glasses":glasses(profile),"occlusion":face.get("occlusion",""),"guard":face.get("eye_guard",""),
       "eye_count":len(face["eyes"]),"blink_eyes":nb,"gaze_eyes":ng,"clipped":clipped,"blink":[rnd(v) for v in levels],"offsets":offsets,
       "lines":[v[0] for v in c.records[key].values()],"source_scale":c.lids[key][1] if key in c.lids else None}
    d["eyes"]=[single_eye(c,key,i,z,alerts) for i,z in enumerate(face["eyes"])]
    if nb==2:
        change=[x["open_closed_pixels"] for x in d["eyes"] if "open_closed_pixels" in x]
        if len(change)==2 and min(change)<max(change)*.20:alerts.add("双眼闭合不均")
    if d["glasses"] and d["actor_id"]=="hiy" and (nb or d["guard"]=="glasses_alignment"):
        values=lens(c,key)
        d["lens"]=values
        if not values:alerts.add("镜框坐标越屏")
        elif min(values[0][1:])<10 or any(v[0] < .71*values[0][0] or any(t < max(9,.45*r) for t,r in zip(v[1:],values[0][1:])) for v in values[1:]):
            alerts.add("镜片或镜框变化")
    d["flags"]=sorted(alerts)
    return d

def summarize(c,reports):
    summary=c.describe()
    measures=Counter()
    donors=set()
    for row in reports:
        if row["source"]:donors.add(row["source"])
        measures.update({"blink":int(row["blink_eyes"]>0),"glasses":int(row["glasses"]),"single_blink":int(row["blink_eyes"]==1),
                         "gaze":int(row["gaze_eyes"]>0),"clipped":int(row["clipped"]),"guard":int(bool(row["guard"])),
                         "alarms":int(bool(row["flags"])),"blink_eyes":row["blink_eyes"],"gaze_eyes":row["gaze_eyes"],
                         "eyes":row["eye_count"],"no_landmarks":int(not row["eye_count"]),"lens_reference":int("lens" in row),
                         "no_blink":int(not row["blink_eyes"]),"components":int(bool(row["parts"]))})
        for eye in row["eyes"]:
            measures.update({"donor_matches":int(bool(eye.get("donor"))),"flow_measured":int(bool(eye.get("relative_flow_px"))),
                   "flow_positive":int(bool(eye.get("relative_flow_px")) and eye["relative_flow_px"][0]>0),
                   "brow_sampled":int(bool(eye.get("brow_coverage")))})
    summary.update({"columns_ms":list(PHASES),"measured":dict(measures),"unique_source_ids":len(donors),
        "mode":dict(Counter(x["mode"] for x in reports)),"actors":dict(Counter(x["actor"] for x in reports)),
        "alarm_types":dict(Counter(e for x in reports for e in x["flags"]))})
    return summary

def run(args):
    c=Capture(args.batch,args.full)
    reports=[observe(c,key) for key in c.records]
    base=OUT/args.batch
    summary=summarize(c,reports)
    summary["sources"]={k.name:digest(k) for k in (PROBE,Path(__file__),Path(__file__).with_name("audit.py"))}
    summary["outputs"]={}
    for name,rows in [("eyes.jsonl",reports),("alarms.jsonl",[r for r in reports if r["flags"]])]:
        summary["outputs"][name]=write(base/name,"".join(encode(r)+"\n" for r in rows),args.check)
    signature=write(base/"summary.json",encode(summary,True)+"\n",args.check)
    print(encode({k:summary[k] for k in ("batch","measured","screen_crosschecks","alarm_types","mode")},True))
    print("summary sha256",signature)
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    parser.add_argument("--full",action="store_true")
    parser.add_argument("--check",action="store_true")
    run(parser.parse_args())
