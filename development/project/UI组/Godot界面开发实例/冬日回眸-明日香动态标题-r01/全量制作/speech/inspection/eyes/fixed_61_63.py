"""本轮 63 与 61 同名眼窗直接定位。离线只读原实像素。"""
from vertical_probe import *
from ghost_cohorts import stream
OLD="blinkwide61"
NOW="blinkwide63"
def crop(c,k,i,f):
    s=c.records[k][f][1]['eyes']
    a,b,w,h=c.profiles[k]['facial']['eyes'][i]['rect']
    ax,ay=s['anchors'][i]
    sx,sy=s['scale']
    l,t,W,H=s['roi']
    return (a+w*.5+(np.arange(W)+l+.5-ax)/sx,
            b+h*.5+(np.arange(H)+t+.5-ay)/sy,
            c.array(s))

def run(create):
    old,_,oldm=signed(OLD)
    new,_,newm=signed(NOW)
    out=[]
    for name in ("hiy_c01x","hiy_c05x","hiy_c07x","hiy_c08x","aki01c","aki02c"):
        k="portrait:"+name
        need(old.ref[k]==new.ref[k],"供体有变")
        for i,x0,x1,y0,y1 in ([(0,997,1025,300,475),(1,1278,1310,300,475),(1,1468,1488,210,475)]if name.startswith("hiy")else [(1,466,490,254,258)]):
            need(face_side(old,k,i)==face_side(new,k,i)==i,"眼侧")
            for f in range(46,76):
                x,y,g=crop(old,k,i,f);a,b,h=crop(new,k,i,f)
                need(np.array_equal(x,a)and np.array_equal(y,b),"屏幕映射不同")
                m=(x>=x0)&(x<=x1)&(y[:,None]>=y0)&(y[:,None]<=y1)
                diff=abs(g[m].astype(int)-h[m]).max(1)
                need(diff.size>0,"窗口不覆盖")
                v=(g[:,:,1].astype(float)*2+g[:,:,2])/3
                u=(h[:,:,1].astype(float)*2+h[:,:,2])/3
                def span(q):return int((q&m).any(0).sum())
                out.append({"id":k,"frame":f,"side":i,"box":[x0,x1,y0,y1],"pixels":len(diff),"changed":int(np.sum(diff>0)),"changed_gt8":int(np.sum(diff>8)),
                            "peak":int(diff.max()),"old_dark":span(v<100),"new_dark":span(u<100),
                            "faded_cols":span((v<100)&(u>145)),"added_cols":span((v>145)&(u<100))})
    fixed=[p for p in out if p['box'][0]==1468]
    need(len(fixed)==120 and not any(e["changed"]for e in fixed),"前发对照变化")
    base=STORE/"fixed-61-63"
    r={"script":digest(HERE/"fixed_61_63.py"),"matrices":{OLD:oldm,NOW:newm},"rows":len(out),
       "zero_reference":len(fixed),"scope":"仅实拍眼窗与列数，未把前发的固定竖笔判为新拉长。两批相同像素坐标直接比较，暗转亮按 (2G+B)/3 从低于100到高于145。列数非实体睫线长度。",
       "readings":save(base/"readings.jsonl",stream(out),create)}
    print(save(base/"receipt.json",encode(r,True)+"\n",create))
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--create",action="store_true")
    run(parser.parse_args().create)
