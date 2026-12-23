"""核验 PON01F 画左闭合红褶的来处，只读 wide26 实采、原始立绘和选用闭眼图。"""
import argparse
import json
import re
import numpy as np
from audit import H, OUT, read, encode, digest, need
from line_capture import Native, Real
from line_sensor import sample_frame
from wide_sequence import pin, save, HERE

TAG="blinkwide20"
KEY="portrait:pon01f"
PIN={"face.gd":"754e055b785de768724a41a4c6de5b4ea153db050a94a15e3112b9b4706fd751",
     "joins.json":"5addf51fa5525f194b3f11eb39b1dbaf84617d4074ac5913560436aa7e2159f4",
     "portrait.gdshader":"e2258edc01500248b8de2f0a6981a09df8fc8d4809e1d40a67d1ae7f80c63bed"}
def median(q):
    return round(float(np.median(q)),3)
def point(v):
    return np.rint(v).astype(int).tolist()
def run(create):
    c=Real(TAG)
    d=H/"renderer/eyes/wide26"
    binding=read(c.batch/"launch.json")["before"]
    for name,sig in PIN.items():
        need(digest(d/name)==sig and binding["motion/faces/"+name]==sig,"版本不同，不沿用旧取样公式")
    need(c.lids[KEY][:4]==["portrait:pon01i",1.,0.,0.],"所选闭眼画或对位发生改变")
    runtime=(d/"face.gd").read_text("utf8")
    low=json.loads(re.search(r"const LOW_PON := (\[.*?\n\])",runtime,re.S)[1].replace(",\n]","]"))[0]
    g=read(d/"joins.json")[KEY]
    records=g["guides"][0]
    cx,cy,rx,ry=g["tears"][0]
    rect=c.profiles[KEY]["facial"]["eyes"][0]["rect"]
    x0,y0,width,height=rect
    # 取完整闭合期间的实采。此处 iris_open=0，first=last=native_cut，
    # mapped=pixel.y。只逆算原图纹理的取样位置，不运行或改绘制逻辑。
    X,Y=np.meshgrid(np.arange(534,545),np.arange(227,257))
    qx=(X-x0)/width
    qy=(Y-y0)/height
    n=np.arange(49)
    u=np.clip(n*1.24/48-.12,0,1)
    end=np.interp(u,np.linspace(0,1,len(low)),low)*.001
    def column(vals):
        return np.interp((qx+.12)/1.24*48,n,vals)
    ceiling,_,safe,shut,lower=[column(np.array(v)*.001) for v in records[:5]]
    drop=column(end)
    target=shut+drop
    reach=np.maximum(.028,shut-.128-ceiling)
    skip=np.minimum(safe,.52*reach)
    progress=np.clip((target-.128-qy)/(reach+drop),0,1)
    t=np.clip((qy-target-.118)/(np.maximum(1.27,target+.325)-target-.118),0,1)
    tuck=1-t*t*(3-2*t)
    coord=Y+height*(-drop*tuck*(1-progress)+skip*progress)
    need(np.min(drop)>.00001 and np.min(np.hypot((X-cx)/rx,(Y-cy)/ry))>1.19,"所查窗口含泪区或特殊切换")
    out=[]
    with Native(c) as src:
        opened=src.sample(KEY,X,Y)[0]
        unshifted=src.sample(c.ref[KEY],X,Y)[0]
        closed=src.sample(c.ref[KEY],X,coord)[0]
        for t in range(53,64):
            state=c.records[KEY][t][1]["eyes"]
            need(float(state["blink"])>=.723,"只核闭合区间")
            screen=sample_frame(c,KEY,t,0,X,Y,rect)[0]
            refs={"original":opened,"nominal_closed":unshifted,"shifted_closed":closed}
            delta={k:median(np.abs(screen-a)) for k,a in refs.items()}
            need(delta["shifted_closed"]<20 and min(delta["original"],delta["nominal_closed"])>90,
                 "对位后的供图不足以解释窗口，需重新查验")
            probes=[]
            sx,sy=state["scale"]
            xx,yy=state["anchors"][0]
            for y in (235,241,249):
                ix=(y-227,5)
                probes.append({"source":[539,y],"screen":[round(xx+(539-x0-.5*width)*sx,2),round(yy+(y-y0-.5*height)*sy,2)],
                         "closed_y":round(float(coord[ix]),3),"sample":point(screen[ix]),**{k:point(a[ix]) for k,a in refs.items()}})
            out.append({"frame":t,"blink":state["blink"],"median_abs_channel":delta,"probes":probes})
        sources=src.inputs
    need(pin(c.batch,c.identity)==c.identity,"采集内容改变")
    report={"label":TAG,"id":KEY,"closed":c.ref[KEY],"eye":0,"side":"画面左","extent_source":[534,227,11,30],
            "tear_mask_rightmost":round(cx+rx*1.19,3),"frames":out,"selected":PIN,"records":c.identity,
            "source":sources,"scripts":pin(HERE,["pon_donor.py","line_capture.py","line_sensor.py","wide_sequence.py","sequence.py",
                                  "eye_tips.py","inspect_pixels.py","audit.py"]),
            "finding":"该窗口双笔与 PON01I 对位后的红褶和黑睫吻合。取样均在原泪区外，不能据双笔判为旧眼外露。",
            "limits":"本次按双线性采样的名义坐标复算，不宣称与 GPU 全部采样逐像素相同。仅限所查窗口和闭合时段。"}
    print(TAG,save(OUT/"lines"/TAG/"pon01f-closed.json",encode(report)+"\n",create),out[5]["median_abs_channel"])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create",action="store_true")
    run(p.parse_args().create)
