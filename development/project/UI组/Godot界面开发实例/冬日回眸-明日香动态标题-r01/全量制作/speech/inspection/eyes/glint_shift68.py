"""第68批旧峰衰减与旁侧新峰的补充量测。仅按原候选位置读原生 RGB，不改双峰规则。"""
from edge_delta66 import *
from cheek_pairs import matrix,REF
DEST=STORE/"delta-68"
def seek(m,origin,iris):
    x,y,g,l,t,sx,sy=m
    cx,cy,w,h,_=origin
    # Match the original patch, track compact maxima above/below separately,
    # then use a fixed position from the closed segment to test all phases.
    dx=(x-cx)*sx;dy=(y-cy)*sy
    ix=np.flatnonzero(abs(dx)<=max(2,w*.85))
    iy=np.flatnonzero(abs(dy)<=max(1.6,h*.67))
    if not ix.size or not iy.size:return None
    z=g[iy[:,None],ix].min(2).astype(int)
    v,u=np.unravel_index(z.argmax(),z.shape)
    return [int(z[v,u]),round(float(x[ix[u]]),2),round(float(y[iy[v]]),2),int(ix[u]+l),int(iy[v]+t)]
def capture(p,origin,iris):
    direct=[seek(m,origin,iris) for m in p]
    if None in direct:return {"state":"原点出窗"}
    vals=[q[0]for q in direct];middle=float(np.median(vals[7:19]))
    prior=float(np.median([vals[j]for j in REF]))
    if prior-middle<17:return {"state":"原点保留或弱变","ref":prior,"median":middle}
    x0,y0,w,h,_=origin
    iy=iris[3]
    radi=max(5,h*1.15)
    spots=[]
    for j in range(7,19):
        x,y,g,l,t,sx,sy=p[j]
        # The original bright patch has dimmed. In the closed pose only, check
        # for a displaced source-sized light, excluding areas near the old core.
        fy=(y-y0)*sy
        rx=np.flatnonzero(abs((x-x0)*sx)<=max(w*1.3,5))
        ry=np.flatnonzero((abs(fy)>=radi)&(abs(fy)<=max(7,iy*.82*sy)))
        if not rx.size or not ry.size:continue
        z=g[ry[:,None],rx].min(2)
        yy,xx=np.where(z>=234)
        if len(xx)<2:continue
        if np.ptp(xx)>max(6,w*2.5)or np.ptp(ry[yy])>max(5,h*2.5):continue
        spots.append([float(np.mean(x[rx[xx]])),float(np.mean(y[ry[yy]]))])
    state={"state":"原点减弱，未定位同侧亮点","ref":prior,"median":middle}
    if len(spots)<9:return state
    ox,oy=map(float,np.median(spots,axis=0))
    other=[ox,oy,w,h,0]
    second=[seek(m,other,iris)for m in p]
    if None in second:return {**state,"state":"新点出窗"}
    # Exclude bright eye whites present in the same area before the blink.
    hb=np.median([second[j][0]for j in REF])
    active=[t for t in T if second[t-46][0]>=230 and direct[t-46][0]<230]
    if hb>225 or len(active)<9:return state
    return {**state,"state":"原点减弱且另有亮峰","source":[round(ox,2),round(oy,2)],"ref_shift":float(hb),
            "frames":active,"main":direct,"shift":second}
def run(create):
    c,_,sig=signed("blinkwide68")
    a,_,old=signed("blinkwide66")
    B=STORE/'bilateral'/c.label
    proof=read(B/'receipt.json')
    need(pin(B,proof['outputs'])==proof['outputs'],"双颊采集表")
    results=[];summary=Counter();prior={q["id"] for q in records(DEST/'points.jsonl')}
    for r in records(B/'readings.jsonl'):
        k=r['id'];idx=r['eye']
        if not r.get("candidates"):continue
        geom=c.profiles[k]["facial"]["eyes"][idx]
        m=matrix(c,k,idx,geom)
        for q in r["candidates"]:
            o=q["origin"];st=capture(m,o,r['iris'])
            row={"id":k,"side":r["side"],"donor":r["donor"],"origin":o,"original_status":r["status"],"in_old_faces":k in prior,**st}
            if st.get("main")and k in a.targets:
                paired(a,c,k)
                ref=matrix(a,k,idx,geom)
                row["before"]=capture(ref,o,r["iris"])
                x1,x2=sorted([o[0],st["source"][0]])
                y1,y2=sorted([o[1],st["source"][1]])
                cells=[]
                for (x,y,H,l,t,sx,sy),(_,_,F,*rest) in zip(m,ref):
                    xi=np.flatnonzero((x>=x1-o[2]/sx)&(x<=x2+o[2]/sx))
                    yi=np.flatnonzero((y>=y1-o[3]/sy)&(y<=y2+o[3]/sy))
                    cells.append(int(np.count_nonzero(np.any(H[yi[:,None],xi]!=F[yi[:,None],xi],2))))
                row["changed_cells"]=cells
            results.append(row);summary[row['state']]+=1
    names=["立绘","侧","闭眼供图","原位置","移至","时点","原位RGB最低通道峰值","新位RGB最低通道峰值","本版与66同位差异像素"]
    text=[names]
    for r in results:
        if not r.get("main"):continue
        for t in T:
            j=t-46
            text.append([r["id"],"右"if r["side"]else"左",r["donor"],r["origin"][:2],r["source"],t,r["main"][j][0],r["shift"][j][0],r.get("changed_cells",[""]*30)[j]])
    files={"移位与淡印.tsv":"\ufeff"+"\r\n".join("\t".join(map(str,x)) for x in text)+"\r\n","moves.jsonl":stream(results)}
    out={"matrices":[old,sig],"ref":digest(B/"receipt.json"),"scripts":pin(HERE,["glint_shift68.py","cheek_pairs.py","vertical_probe.py","pen_delta.py"]),
         "count":len(results),"eyes":len({(r["id"],r["side"])for r in results}),"classes":dict(summary),
         "notes":"同一实采源坐标按每帧原窗映射。原位与其他位置各取小区间内RGB三通道最小值的峰值。原位减弱至少17，闭合53–64中至少9帧定位到另一亮峰，并核睁眼对照。原位仍可见与否须结合画面。未采点不推断。",
         "hashes":{n:save(DEST/n,s,create)for n,s in files.items()}}
    print(save(DEST/'moves.receipt.json',encode(out,True)+"\n",create),out['count'],out['eyes'],summary)
    for r in results:
        if r["state"]!="原点保留或弱变":print(r["id"][9:],r["side"],r['ref'],r['median'],r.get("source"),(min(r["frames"]),max(r["frames"]))if r.get("frames")else'',sum(r.get("changed_cells",[])))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true")
    run(p.parse_args().create)
