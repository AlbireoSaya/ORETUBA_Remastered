"""只读取实机眼部定位和 RGB。抽查闭眼时多出的脸颊白点，适用于 eyes05。"""
import numpy as np
from pathlib import Path
import argparse
from audit import H,OUT,read,write,digest,encode,need
from sequence import Series
from inspect_pixels import sample,rnd

# 先在人眼复看中钉住上、下两处，再精确定位。点位为画右眼 rect 的局部 (u,v)。
WITNESSES={
    "har01g":[.71,1.,.67,1.16],"har02g":[.71,1.,.67,1.16],"eri01f":[.8,.94,.76,1.12],
    "hiy07c":[.70,.90,.67,1.16],"extra_miy_002":[.74,.86,.69,1.17],
    "nar01f":[.75,1.12,.71,1.31],"nar02f":[.75,1.12,.71,1.31],
    "hiy_c07x":[.75,.93,.75,1.16],"hiy_c13x":[.75,.86,.75,1.15],
    "hiy_c22x":[.75,.93,.75,1.16],"asu_c08x":[.82,1.21,.80,1.41]}
SHADER_HASH="5a624c6fc1ec44119b1876d0db269eb41cd696d1c0d6fbbf19f4ff3003fc06f0"
FACE_HASH="956ecfc8abbe7a737f299b2634cf9689fc8b27eeec209409f6f0471673b45a7a"

def loc(c,k,i,u,v):
    eye=c.profiles[k]["facial"]["eyes"][i]["rect"]
    l,t,w,h=eye
    st=c.records[k][925][1]["eyes"]
    ax,ay=st["anchors"][i]
    sx,sy=st["scale"]
    rx,ry,rw,rh=st["roi"]
    cx=ax+sx*(u-.5)*w
    cy=ay+sy*(v-.5)*h
    xa=np.arange(max(rx,np.floor(cx-.045*w*sx)),min(rx+rw,np.ceil(cx+.045*w*sx)),dtype=int)
    ya=np.arange(max(ry,np.floor(cy-.052*h*sy)),min(ry+rh,np.ceil(cy+.052*h*sy)),dtype=int)
    X,Y=np.meshgrid(xa,ya)
    area=c.array(st)[Y-ry,X-rx]
    light=area.min(axis=-1)
    use=light>=max(205,light.max().item()-4)
    need(use.any(),"未准确圈到亮点 "+k)
    x=float(np.mean(X[use])+.5)
    y=float(np.mean(Y[use])+.5)
    return .5+(x-ax)/w/sx,.5+(y-ay)/h/sy,[rnd(x),rnd(y)]

def smooth(x):
    x=min(1.,max(0.,x))
    return x*x*(3-2*x)

def trace(k,data,x,y,cover):
    # 依据这次实采的 face.gd 和 portrait.gdshader 计算实际采样点，限定上表同一原幅、无泪校正的键。
    idx=np.arange(49)
    u=np.clip(idx*(1.24/48)-.12,0,1)
    values=np.array(data)/1000.
    fn=lambda a:float(np.interp((x+.12)*48/1.24,idx,a))
    guide=[fn(a) for a in values]
    offset=.212 if k in ("har01g","har02g") else .119 if k in ("hiy_c07x","hiy_c22x") else 0.
    down=fn(offset*(1.-((u-.5)*1.72)**2))
    stop=guide[3]+down
    floor=np.clip(max(guide[4],stop+.129),.64,1.79)
    reach=max(.028,guide[3]-.128-guide[0])
    if cover:need(y>guide[2]+.045,"采样位于额发混合处")
    skip=0. if cover else min(guide[2],.52*reach)
    untouched=np.clip((stop-.128-y)/(reach+down),0.,1.)
    tuck=1.-smooth((y-stop-.118)/(max(1.27,stop+.325)-stop-.118))
    shift=-down*tuck*(1.-untouched)+skip*untouched
    if down<.00001 and skip>0:shift*=smooth((y-guide[0]+.055)/.123)
    amount=1.-smooth((y-floor)/.096)
    return float(shift),float(floor),amount

def tone(c,k,i,t,x,y,w,h):
    # 附近皮肤的八个取样在同一原画坐标，圆心与环上颜色取 RGB 三分量的最小值。
    a=np.arange(8)*np.pi/4
    X=x+np.r_[0.,np.cos(a)*.083*w]
    Y=y+np.r_[0.,np.sin(a)*.080*h]
    pixels,valid=sample(c,k,t,i,X,Y)
    need(valid[0] and valid.sum()>=5,"邻域不足 "+k)
    intensity=pixels.min(axis=-1)[valid]
    contrast=intensity[0]-np.median(intensity[1:])
    return [rnd(intensity[0]),rnd(contrast)]

def run(check):
    c,ref=Series("eyes05",False),Series("parts02",False)
    root=H/"renderer/eyes/wide05"
    shas={n:digest(root/n) for n in ("face.gd","portrait.gdshader","joins.json","lids.json")}
    need(shas["face.gd"]==FACE_HASH and shas["portrait.gdshader"]==SHADER_HASH,"适用版本")
    need(all(c.runtime["motion/faces/"+n]==h for n,h in shas.items()),"实际版本")
    curves=read(root/"joins.json")
    lids=read(root/"lids.json")
    rows=[]
    for name,witness in WITNESSES.items():
        k="portrait:"+name
        eyes=c.profiles[k]["facial"]["eyes"]
        i=len(eyes)-1
        l,t,w,h=eyes[i]["rect"]
        ref_id=c.ref[k]
        need(lids[k][:4]==[ref_id,1.,0.,0.],k+" 非同原幅")
        g=curves[k]
        cover=isinstance(g,dict) and bool(g.get("cover"))
        if isinstance(g,dict):
            need(not g.get("tears"),k+" 含泪校正")
            g=g["guides"]
        j=len(ref.profiles[ref_id]["facial"]["eyes"])-1
        record={"id":k,"number":c.targets.index(k)+1,"eye":i,"donor":ref_id}
        for z,tag in enumerate(["added","original"]):
            u,v,screen=loc(c,k,i,*witness[2*z:2*z+2])
            shift,floor,weight=trace(name,g[i],u,v,cover)
            x,y=l+u*w,t+v*h
            to_y=y+h*shift
            live=[tone(c,k,i,m,x,y,w,h) for m in (520,850,925,1800,3700)]
            source=tone(ref,ref_id,j,520,x,to_y,w,h)
            record[tag]={"screen":screen,"point":[rnd(x),rnd(y)],"local":[rnd(u),rnd(v)],
                         "sample_in_donor":[rnd(x),rnd(to_y)],"start_fade":rnd(floor),
                         "closed_weight":rnd(weight),"observed":live,"donor":source}
        rows.append(record)
        print(name," | ".join(f"{a}: y={b['local'][1]} a={b['closed_weight']} c={b['observed'][2]} ref={b['donor']} op={b['observed'][0]}" for a in ("added","original") for b in (record[a],)))
    info={"rows":rows,"script":digest(Path(__file__)),"inputs":shas,"marks":{v.label:v.intact()["captured"] for v in (c,ref)}}
    print(write(OUT/"trials/eyes05/cheek.json",encode(info,True)+"\n",check))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    run(p.parse_args().check)
