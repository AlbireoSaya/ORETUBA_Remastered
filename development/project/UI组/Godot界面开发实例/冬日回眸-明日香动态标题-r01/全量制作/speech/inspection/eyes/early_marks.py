"""原脸、供图和同次实采眼下亮点的逐帧定位，只记录像素和位置。"""
import argparse
from pathlib import Path
import numpy as np
from line_capture import Real,Native,H,OUT,HERE,encode,need,digest,pin,read
from wide_sequence import save
from cheek import tone
from eye_tips import face_side

OLD=OUT/"trials/eyes05/cheek.json"
PLAN=H/"renderer/eyes/wide34/extra.json"
TOOLS=["early_marks.py","cheek.py","line_capture.py","eye_tips.py","inspect_pixels.py","audit.py","wide_sequence.py","sequence.py"]
CANDIDATES={
 "hiy02c":(447.,305.5,444.7,319.4),
 "hiy_c07l":(1329.5,396.3,1329.5,425.2),
 "hiy_c07s":(1315.6,394.7,1315.6,414.7),
 "miy04":(520.1,264.3,523.8,270.2),
 "miy05g":(570.5,476.1,566.,486.3)
}
ALT={"har01g":(537.,274.2),"har02g":(536.6,282.2),"hiy_c07x":(1454.1,392.),"hiy_c22x":(1454.1,392.)}

def points(c,k,first):
    suffix=k[9:]
    if k in first:
        a=first[k]
        i=a["eye"]
        pts=a["added"]["point"]+a["original"]["point"]
        basis="eyes05"
    else:
        i=next(j for j in range(len(c.profiles[k]["facial"]["eyes"])) if face_side(c,k,j)==1)
        if suffix in CANDIDATES:
            pts=list(CANDIDATES[suffix])
            basis="wide34"
        else:
            need(suffix in ("hiy05g","hiy05","hiy06l","hiy_e08s"),"缺少对位 "+k)
            scale=c.lids[k][1]
            shift=np.array([-623.017,-88.983] if not .98<=scale<=1.12 else [0.,0.])
            pts=list((np.array([492.,245.5,490.,260.95])-np.tile(shift,2))/scale)
            basis="lens744"
    need(face_side(c,k,i)==1,"必须是画面右侧")
    return i,[float(q) for q in pts],basis

def source(pixels):
    v=pixels.min(axis=-1)
    return [round(float(v[0]),1),round(float(v[0]-np.median(v[1:])),1)]
def simple(A,k,point,w,h):
    x,y=point
    a=np.arange(8)*np.pi/4
    xx=x+np.r_[0.,np.cos(a)*.083*w]
    yy=y+np.r_[0.,np.sin(a)*.080*h]
    vals,r=A.sample(k,xx,yy)
    return source(vals) if r.all() else None
def peaks(c,k,i,t,mark,rect,original):
    # Intensities at the recorded centre follow the earlier witness.
    # A separate direct-pixel search allows a nearby glint to move.
    a,b,w,h=rect
    st=c.records[k][t][1]["eyes"]
    sx,sy=st["scale"];tx,ty=st["anchors"][i]
    l,r,ww,hh=st["roi"]
    px=tx+(mark[0]-a-.5*w)*sx;py=ty+(mark[1]-b-.5*h)*sy
    delta=abs(mark[1]-original[1])*sy
    radius=max(1.9,min(7.5,.36*delta,.067*w*sx))
    x=np.arange(max(l,int(np.floor(px-radius-1))),min(l+ww,int(np.ceil(px+radius+1))))
    y=np.arange(max(r,int(np.floor(py-radius-1))),min(r+hh,int(np.ceil(py+radius+1))))
    if len(x)==0 or len(y)==0:return None
    xx,yy=np.meshgrid(x,y)
    valid=(xx+.5-px)**2+(yy+.5-py)**2<=radius**2
    if not valid.any():return None
    v=c.array(st)[yy-r,xx-l].min(axis=-1).astype(float)
    high=v[valid].max()
    part=valid&(v>=high-4)&(v>=198)
    if part.any():q=np.array([np.mean(xx[part])+.5,np.mean(yy[part])+.5])
    else:q=np.array([px,py])
    try:
        center=tone(c,k,i,t,mark[0],mark[1],w,h)
    except (AssertionError,ValueError,RuntimeError):
        center=None
    rel=[a+.5*w+(q[0]-tx)/sx,b+.5*h+(q[1]-ty)/sy]
    rr=np.clip(int(round(radius*1.9)),3,17)
    angles=np.arange(16)*np.pi/8
    vx=np.floor(q[0]-l+np.cos(angles)*rr).astype(int)
    vy=np.floor(q[1]-r+np.sin(angles)*rr).astype(int)
    use=(vx>=0)&(vy>=0)&(vx<ww)&(vy<hh)
    contrast=round(float(high-np.median(c.array(st)[vy[use],vx[use]].min(axis=-1))),1) if use.sum()>=9 else None
    return {"center":center,"peak":int(high),"contrast":contrast,"bright_pixels":int(part.sum()),
      "source":[round(float(j),2) for j in rel],"screen":[round(float(j),2) for j in q]}
def marked(p):
    return bool(p and p["peak"]>=216 and p["contrast"] is not None and p["contrast"]>=13 and p["bright_pixels"]>=1)
def middle(p):
    return bool(marked(p) and p["center"] is not None and p["center"][0]>=206 and p["center"][1]>=11)
def case(c,A,k,first):
    i,ref,basis=points(c,k,first)
    rect=c.profiles[k]["facial"]["eyes"][i]["rect"]
    a,b,w,h=rect
    pt0=ref[:2];pt1=ref[2:]
    slots=[pt0,pt1]+([list(ALT[k[9:]])] if k[9:] in ALT else [])
    original=[simple(A,k,p,w,h) for p in slots]
    donor=[]
    if c.ref[k]:
        ratio,xoff,yoff=c.lids[k][1:4]
        donor=[simple(A,c.ref[k],[ratio*p[0]+xoff,ratio*p[1]+yoff],w*ratio,h*ratio) for p in slots]
    seq=[]
    for t in c.frames:
        r=[peaks(c,k,i,t,p,rect,pt1 if p!=pt1 else pt0) for p in slots]
        dup=[]
        if marked(r[1]):
            for idx in ([0,2] if len(slots)>2 else [0]):
                if not marked(r[idx]):continue
                # A second bright patch must be separated by a visibly
                # darker local valley, not the edge of the same white dot.
                start=np.array(r[idx]["screen"]);end=np.array(r[1]["screen"])
                dist=np.linalg.norm(start-end)
                if dist<3.2:continue
                st=c.records[k][t][1]["eyes"]
                xy=np.floor(np.linspace(start,end,int(np.ceil(dist))+1)[1:-1]).astype(int)
                ix=xy[:,0]-st["roi"][0];iy=xy[:,1]-st["roi"][1]
                low=int(c.array(st)[iy,ix].min(axis=-1).min())
                if min(r[idx]["peak"],r[1]["peak"])-low>=15:
                    dup.append([idx,round(float(dist),2),low])
        seq.append({"frame":int(t),"sites":r,"two_separate":dup})
    # For the strict panel only: reject a bright original sclera close
    # to a probe. Require the centre itself to become a separate glint.
    gained=[]
    for v in seq:
        for idx,dist,low in v["two_separate"]:
            if not (middle(v["sites"][idx]) and middle(v["sites"][1])):continue
            if not original[idx] or original[idx][0]>205 and original[idx][1]>=9:continue
            initial=[z["sites"][idx]["center"] for z in seq if z["frame"] in (46,47,48,74,75) and
                     z["sites"][idx] and z["sites"][idx]["center"] is not None]
            if len(initial)<3:continue
            difference=np.median(initial,axis=0)
            if v["sites"][idx]["center"][0]>=difference[0]+10 and v["sites"][idx]["center"][1]>=difference[1]+7:
                gained.append(v["frame"])
                break
    return {"id":k,"number":c.targets.index(k)+1,"eye":i,"basis":basis,"ref":c.ref[k],
      "slots":slots,"source":original,"donor":donor,"series":seq,
      "doubles":[v["frame"] for v in seq if v["two_separate"]],"added_at_centres":gained,
      "original_glint":[v["frame"] for v in seq if marked(v["sites"][1])],
      "partial":[v["frame"] for v in seq if any(not q or q["center"] is None for q in v["sites"])]}
def run(tag,create):
    c=Real(tag)
    need(digest(OLD)=="1adf7af5bb77920c72cfef018579621f6e17b5bf2e48671fd3493d3692647f5c","旧锚点")
    first={v["id"]:v for v in read(OLD)["rows"]}
    keys=[k for k in c.targets if k in read(PLAN)]
    need(keys and len(set(keys))==len(keys),"无相交键或重号")
    with Native(c) as ar:
        rows=[case(c,ar,k,first) for k in keys]
        src=ar.inputs
    need(c.identity==pin(c.batch,c.identity),"采样来源变化")
    meta={"label":tag,"ids":keys,"frames":list(c.frames),"evidence":c.identity,"source":src,"basis":digest(OLD),
          "plan":digest(PLAN),"inputs":pin(HERE,TOOLS),"items":rows,
          "slot_order":["旧闭睫亮点","原脸亮点","后补对位点，若有"],
          "limit":"只读画右测点。亮度高且有暗隙为双点线索，亮眼白、眉线和镜面反光均可混入。"}
    print(tag,save(OUT/"lines"/tag/"cheek_motion.json",encode(meta)+"\n",create),len(keys),
          sum(bool(v["added_at_centres"]) for v in rows),sum(bool(v["partial"]) for v in rows))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true")
    args=p.parse_args()
    for tag in args.labels:run(tag,args.create)
