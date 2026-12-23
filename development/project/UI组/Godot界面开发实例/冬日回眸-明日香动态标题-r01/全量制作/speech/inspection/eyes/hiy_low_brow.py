"""日和子 C 型画右低眉。单列原图证据，不改动通用警报与实拍。"""
import argparse
import numpy as np
from line_capture import Real,Native,OUT,HERE,encode,pin,need
from line_sensor import luma,sample_frame
from wide_sequence import save

KEY="portrait:hiy_c13x"
CONTROL=["portrait:hiy_c07x","portrait:hiy_c22x"]
DONOR="portrait:hiy_c02x"
KNOTS=[[1276,329],[1312,313],[1336,300],[1384,277],[1408,266],[1432,256],[1456,247]]
# 只估测原稿上的暗笔经过何处。保留每一列是否出界、变浅，没有对图像画线。
XS=np.arange(1276,1457,dtype=float)
Y0=np.rint(np.polyval(np.polyfit(*np.array(KNOTS).T,2),XS))
X=np.tile(XS,(3,1))
Y=Y0+np.arange(-1,2)[:,None]
FLANK=(XS>=1396)
NOSE=(XS<1292)

def report(q):
    pixels,ok=q
    t=luma(pixels)
    valid=ok.all(0)
    v=np.min(t,axis=0)
    dark=valid&(v<120)
    return {"sampled":int(valid.sum()),"dark":int(dark.sum()),
            "outer":int((FLANK&dark).sum()),"nasal":int((NOSE&dark).sum()),
            "strong":int((valid&(v<90)).sum()),
            "miss_x":[int(x) for x in XS[~dark]]}

def run(label,create):
    c=Real(label)
    need(KEY in c.targets and c.ref[KEY]==DONOR and list(c.frames)==list(range(46,76)),"本批需 C13X 和原闭睫")
    eye=c.profiles[KEY]["facial"]["eyes"][1]
    with Native(c) as native:
        base={key:{str(d):report(native.sample(key,X,Y+d))for d in [0,-11]}
              for key in [KEY,*CONTROL,DONOR]}
        sources=native.inputs.copy()
    need(base[KEY]["0"]["dark"]==181 and all(base[k]["-11"]["dark"]==181 for k in CONTROL),
         "同姿原画斜线发生变化")
    need(base[KEY]["-11"]["outer"]<=3 and base[DONOR]["0"]["outer"]<=3,"对照区失去区分力")
    frames=[]
    for t in c.frames:
        rec=report(sample_frame(c,KEY,t,1,X,Y,eye["rect"]))
        rec["t"]=t
        frames.append(rec)
    result={"label":label,"id":KEY,"side":"画面右侧","reference":DONOR,
            "anchors_native":KNOTS,"x":[1276,1456],"y0":Y0.astype(int).tolist(),
            "measures":"同列预测高度上下各 1px，最暗亮度 <120。外侧取 x1396–1456，内侧取 x1276–1291。strong 另用 <90 复核。",
            "limits":"同态 C07X 和 C22X 的斜眉向上 11px。依据原画连贯走向及外眉和眼线分离处判读。标定眉矩形不能覆盖这条低眉。中段和发丝、睫线重叠，不用单列暗色认定线条归属。",
            "profile_brow":eye["brow"],"original":base,"frames":frames,
            "sources":sources,"capture":c.identity,
            "scripts":pin(HERE,["hiy_low_brow.py","line_capture.py","line_sensor.py","inspect_pixels.py","audit.py","wide_sequence.py"])}
    print(label,save(OUT/"lines"/label/"hiy-c13x-brow.json",encode(result,True)+"\n",create),
          min(t["dark"]for t in frames),min(t["outer"]for t in frames),min(t["strong"]for t in frames))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for label in a.labels:run(label,a.create)
