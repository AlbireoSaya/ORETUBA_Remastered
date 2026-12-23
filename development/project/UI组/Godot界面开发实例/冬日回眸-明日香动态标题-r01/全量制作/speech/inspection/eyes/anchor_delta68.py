"""相邻峰退场后核原实采亮点保留情况，实际取样与旧峰注册位置分别保留。"""
from edge_delta66 import *
DEST=STORE/"delta-68"
from cheek_pairs import matrix
def old_map():
    B=STORE/'bilateral'
    new=STORE/'bilateral'/'blinkwide68'
    table={};links={}
    for tag in (*LABELS,'blinkwide63','blinkwide68'):
        folder=B/tag;receipt=read(folder/'receipt.json')
        need(pin(folder,receipt["outputs"])==receipt["outputs"] and pin(HERE,receipt["scripts"])==receipt["scripts"],"颊光复算签名")
        links[tag]=digest(folder/'receipt.json')
        for r in records(folder/'readings.jsonl'):
            table[tag,r['id'],r['side']]=r
    tested=set(read(R/'blinkwide63'/'target.json'))
    prior={(k,i):(tag,q)for (tag,k,i),q in table.items()if tag!='blinkwide68'and q["status"]=='compact_pair'and (tag=='blinkwide63'or k not in tested)}
    return links,prior,table
def sample(m,origin,fit):
    x,y,g,l,t,sx,sy=m
    ox,oy,w,h,points=origin;px,py=fit
    half_x=min(4.0,max(1.5,w*.47))
    half_y=min(3.0,max(1.35,h*.47))
    def sub(cx,cy):
        dx=(x-cx)*sx;dy=(y-cy)*sy
        xx=np.where(abs(dx)<=half_x)[0];yy=np.where(abs(dy)<=half_y)[0]
        if not xx.size or not yy.size:return None
        window=g[yy[:,None],xx].min(2)
        lowest=int(window.max())
        loc=np.where(window>=lowest-4)
        return {"peak":lowest,"n":int((window>=230).sum()),"bright_220":int((window>=220).sum()),"cells":int(window.size),
                "center":[round(float(np.mean(x[xx[loc[1]]])),2),round(float(np.mean(y[yy[loc[0]]])),2)]}
    return [sub(ox,oy),sub(px,py)]
def measurements():
    c,_,sig=signed("blinkwide68")
    src=R.parent/"renderer/eyes/blinkwide68-scope.json"
    scope=read(src)["cheek_contour"]
    links,prior,table=old_map()
    out=[]
    for (k,i),(tag,rec) in prior.items():
        if k not in scope:continue
        donor,anchors=scope[k];spot=anchors[i*2:i*2+2]
        new=table['blinkwide68',k,i];idx=new['eye']
        need(new["donor"]==donor==rec["donor"]==c.ref[k]and spot!=[0,0],"供体错配")
        old=min(rec["pairs"],key=lambda d:np.linalg.norm(np.array(spot)-d["peak"]["source"]))
        p=matrix(c,k,idx,c.profiles[k]['facial']['eyes'][idx])
        phases={t:sample(m,old['origin'],spot)for t,m in enumerate(p,46)}
        def values(pos,key,frames):
            return [phases[t][pos][key] for t in frames if phases[t][pos]is not None]
        op=values(0,"peak",(46,47,48,74,75));ne=values(0,"peak",range(53,65));bl=values(1,"peak",range(53,65))
        need(len(op)==5 and len(ne)==len(bl)==12,"原点缺窗")
        summary={"id":k,"side":i,"donor":donor,"old_label":tag,"previous":old["origin"],"former":spot,
             "old_second":old["peak"]["levels"][1],"old_level":old["peak"]["levels"][3],"old_point":old["peak"]["source"],
             "ref_peak":int(np.median(op)),"min0":min(ne),"mean0":round(float(np.mean(ne)),1),"min1":min(bl),"mean1":round(float(np.mean(bl)),1),
             "margin":int(np.median(ne)-np.median(op)),"low_frames":[t for t in range(53,65)if phases[t][0]["peak"]<220],
             "nominal":new["status"],"data":phases}
        out.append(summary)
    need(len(out)==49 and len({r["id"]for r in out})==len(scope)==43,"待核双峰范围")
    return out,links,sig,digest(src)
def report(create):
    out,links,sig,reference=measurements()
    names=["图号","画面侧","对应供体","初次实测","原先亮点源X","原先亮点源Y","消重源X","消重源Y","原睁峰值中位","实闭峰值最低","实闭峰中位变化","新峰原亮度","该处本次均值","次峰重检"]
    rows=[names];count=Counter()
    for q in out:
        rows.append([q["id"],"右"if q['side']else"左",q['donor'],q['old_label'],*q["previous"][:2],*q["former"],q['ref_peak'],q['min0'],q['margin'],q["old_second"],q["mean1"],{"absent":"未检出","trace":"弱","diffuse_or_edge":"边缘"}.get(q['nominal'],q['nominal'])])
        count[q["nominal"]]+=1
    tsv="\ufeff"+"\r\n".join("\t".join(map(str,row))for row in rows)+"\r\n"
    meta={"number":len(out),"sites":12*len(out),"images":len(set(q["id"]for q in out)),
        "minimum":min(q["min0"]for q in out),"largest_loss":min(q["margin"]for q in out),
        "results":dict(count),"tables":links,"matrix":sig,"scope":reference,"script":digest(HERE/"anchor_delta68.py"),
        "scope_notes":"画面眼侧登记。源位置按原取景中的实测亮点和本次已匹配的次峰分开，在相同源坐标旁小范围搜索 RGB 最低通道的区域峰值。闭合段53至64。未判定亮点形状、归属或细小边缘。",
        "outputs":{"双颊原位.tsv":save(DEST/"双颊原位.tsv",tsv,create),"points.jsonl":save(DEST/"points.jsonl",stream(out),create)}}
    print(save(DEST/"points.receipt.json",encode(meta,True)+"\n",create),count)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true")
    report(p.parse_args().create)
