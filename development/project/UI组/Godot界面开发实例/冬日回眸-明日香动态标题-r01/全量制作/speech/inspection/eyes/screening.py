"""按单眼尺寸合并连续实拍的复看线索，保留原始测量和盲区。"""
import json
import argparse
from pathlib import Path
from collections import Counter
from line_capture import Real,HERE,OUT,pin,need,encode,read,digest
from line_pass import records
from wide_sequence import save
FR=list(range(46,76))
ROOT=OUT/"lines"
# Width and area gates are calibrated to detection sensitivity, not approval.
OP_GATE={"瞬时亮隙":1.62,"孤立眼角":1.25,"单帧暗针":18.5,"分离副笔":1.93,
         "睫线分叉":1.22,"横直边":3.10,"竖直边":1.55,"发缘变浅":.96}
def get_rows(p):
    if not p.is_file():return {}
    return {r['id']:r for r in records(p)}
def compact(r,eyes,idx,key):
    ids=[e['side']for e in eyes]
    items=[];blind=[];evidence=[]
    moved=r["moving"]
    def add(label,side,frames,px,unit,score,measure,screen=None,ref="",peak=None):
        frames=sorted(set(frames))
        if not frames:return
        need(all(t in FR for t in frames)and side in ids,"未知帧或眼侧")
        items.append({"type":label,"side":side,"frames":frames,"px":round(float(px),3),
           "unit":round(float(unit),5),"score":round(float(score),4),"measure":measure,
           "screen":screen or [],"source":ref,"peak":peak})
    def prior(what):return idx.get(what,{}).get(key)
    eyebrow=key=="portrait:hiy_c13x"and idx.get("brow_ok")
    if eyebrow:evidence.append("hiy-c13x-brow.json")
    if len(eyes)<2:blind.append("仅有单眼标定，遮挡侧无可测眼位")
    if not moved:blind.append("静态对照不统计开合")
    if r["occlusion"]=="glasses":blind.append("镜片、镜梁与原发丝共色，数值无法判定归属")
    for ee,os,p,raw in zip(r["eyes"],eyes,idx["pulse"][key],idx["pair"][key]["eyes"],strict=True):
        side=ee["side"]
        need(side==os["side"]==p["side"]==raw["side"],"眼位错配")
        width=os["width"];h=os["height"];area=width*h
        if os["covered"]<.92:blind.append(str(side)+" 扫描边缘不全")
        if not raw.get("donor_registered"):blind.append(str(side)+" 缺同坐标闭睫参照")
        for z,y in p["zones"].items():
            if y["measured"]<29:blind.append(f"{side} {z} 可测 {y['measured']}/29")
            for cat,m in [("突跳","sudden"),("单帧折返","one_frame")]:
                pts=y[m]
                for edge in ("upper","lower"):
                    vals=[q for q in pts if q[1]==edge]
                    if not vals:continue
                    t,_,u,px=max(vals,key=lambda q:abs(q[2]))
                    hot=abs(u)/(.33 if z=="center" else .45) if abs(px)>=4 else .50
                    add({"center":"中央","inner":"眼内","outer":"眼外"}[z]+("上边"if edge=="upper"else"下边")+cat,
                        side,[n for v in vals for n in [v[0],v[0]+1]],abs(px),abs(u),hot,
                        "相邻帧位移/原墨高",ref="pulse.jsonl",peak=t+1)
        for kind,name in (("new_lower","新增下笔"),("old_lower","旧下睫"),("extra_while_shut","合眼副笔")):
            ev=p["pairs"][kind]
            if not ev:continue
            val=raw["stats"][kind]["peak"]
            frac=val["width_fraction"]
            hot=max(.6,min(2.,frac/.21))
            if eyebrow and side==1 and kind!="old_lower":hot=.38
            t,n=max(ev,key=lambda q:q[1])
            add(name,side,[x[0]for x in ev],n,frac,hot,"两道深线隔亮隙/眼宽",ref="pairs.jsonl",peak=t)
        for event in os["events"]:
            typ=event["type"];threshold=OP_GATE[typ];seq=event["series"]
            is_twin=typ in ("睫线分叉","分离副笔")
            baseline=max(seq[:3]+seq[28:]) if is_twin else 0
            score=event["score"]*max(0,1-baseline/max(seq))/threshold
            if score<.45:continue
            frames=[f for f,v in zip(FR,seq)if v>baseline and v-baseline>=.76*(max(seq)-baseline)]
            add(typ,side,frames,event["px"],event["unit"],score,event["measure"],
                event["screen"],"optical.jsonl",event["peak"])
        sk=prior("skin")
        if sk:
            val=sk["eyes"][ee["eye"]]
            q=val["peak"]
            if q and val["max_span"]>=max(7,.11*width):
                v=val["max_span"];ratio=v/width
                frames=[FR[i]for i,x in enumerate(val["including_lash_edge"])if x>=.83*v]
                frames.append(q["frame"])
                add("颊部色带",side,frames,v,ratio,ratio/.45,"同色交界宽/眼宽",
                    [t["screen"]for t in q["position"]],"skin.jsonl",q["frame"])
    lens=prior("lens")
    if lens:
        evidence.append("lens.receipt.json")
        if lens["mark_right"]:
            q=min((q for q in lens["frames"] if q["t"]in lens["mark_right"]),key=lambda q:q["right"]["rms"])
            v=q["right"]
            add("右瞳底近直",1,lens["mark_right"],v["span"],v["ratio"],1.25,
               "连续列/原瞳测宽，离直线"+str(v["rms"])+"px",
               [[v["x"][0],v["last"][0]],[v["x"][1],v["last"][-1]]],"lens.jsonl",q["t"])
        flashes=prior("flash")
        if flashes:
            vals=flashes["witness"]
            top=max(vals,key=lambda q:q["flashes"])
            norm=eyes[0]["width"]*eyes[0]["height"]
            score=top["flashes"]/max(7,.0026*norm)
            if score>=.4:
                add("镜片上方瞬亮",0,[q["t"]for q in vals if q["flashes"]>=.67*top["flashes"]],
                     top["flashes"],top["flashes"]/norm,score,"比双邻帧亮至少45的像素/单眼面积",
                     [top["peak"][:2]],"lens.flash.jsonl",top["t"])
    if key in idx["marks"]:
        row=idx["marks"][key]
        if row["added_at_centres"]:add("双颊光",1,row["added_at_centres"],0,0,1.1,"原脸和供图亮点同时出现",ref="cheek_motion.json")
    items.sort(key=lambda t:(-t["score"],t["side"],t["type"]))
    peak=items[0]["score"] if items else 0.
    priority="hot"if peak>=1. else ("look" if peak>=.6 else "normal")
    selected=[q for q in items if q["score"]>=1.] if priority=="hot" else items[:1]
    return {"id":key,"number":r["number"],"label":r["label"],"source":r["marks"],
       "priority":priority,"score":peak,"frames":sorted({f for q in selected for f in q["frames"]}),
       "hint":"、".join(dict.fromkeys(t["type"]for t in selected)) or "未达定向筛选值",
       "items":items,"evidence":evidence,"blind":blind,
       "scope":{"frames":FR,"eyes":ids,"moving":moved,"occlusion":r["occlusion"],"control":not moved,
                "reference":r["closure"],"open_frames":r["eyes"][0]["open_frames"] if r["eyes"]else [],
                "native":all(t["direct_open"]for t in idx["pair"][key]["eyes"])}}
def run(tag,create=False,trial=False):
    c=Real(tag);folder=ROOT/tag
    m=read(folder/"receipt.json")
    op=read(folder/"optical.receipt.json")
    need(m["identity"]==op["signature"]==c.identity and
        op["data"]==digest(folder/"optical.jsonl") and
        pin(HERE,op["scripts"])==op["scripts"],"实拍版本")
    idx={}
    basis=["receipt.json","optical.receipt.json","pulse.receipt.json","pairs.receipt.json"]
    for k,name in [("pair","pairs"),("optical","optical"),("events","events"),("skin","skin"),("lens","lens"),("flash","lens.flash")]:
        p=folder/(name+".jsonl")
        idx[k]=get_rows(p)
        if p.is_file():basis.append(p.name)
    idx["pulse"]={k:[]for k in c.targets}
    for s in records(folder/"pulse.jsonl"):idx["pulse"][s["id"]].append(s)
    basis.append("pulse.jsonl")
    idx["marks"]={}
    if (folder/"cheek_motion.json").is_file():
        idx["marks"]={q["id"]:q for q in read(folder/"cheek_motion.json")["items"]};basis.append("cheek_motion.json")
    b=folder/"hiy-c13x-brow.json"
    if b.is_file():
        q=read(b);basis.append(b.name)
        idx["brow_ok"]=q["capture"]==c.identity and all(v["dark"]==181 for v in q["frames"])
    rows=[compact(idx["events"][k],idx["optical"][k]["eyes"],idx,k)for k in c.targets]
    need([q["number"]for q in rows]==list(range(1,len(rows)+1)),"顺序有误")
    meta={"label":tag,"n":len(rows),"frames":FR,"capture":c.identity,"marks":c.identity["landmarks.jsonl"],
          "rgb":c.identity["eyes.rgb"],"basis":pin(folder,basis),"scripts":pin(HERE,["screening.py","optical_scan.py"]),
          "counts":dict(Counter(q["priority"]for q in rows)),
          "scope":"单眼测量。侧0在画左。长度单位为真实屏幕像素，面积项为屏幕样点数。unit 为相对原眼高、宽或面积的比例。screen 为该项峰值所在的代表点。空坐标按原表行号回查。hot 是异常候选，look 为分层优先，normal 也可能漏检。只给风险时相，不扩帧。"}
    if not trial:
        meta["output"]=save(folder/"screening.jsonl","".join(encode(z)+"\n"for z in rows),create)
        print(tag,save(folder/"screening.receipt.json",encode(meta,True)+"\n",create),meta["counts"])
    else:
        print(tag,meta["counts"],dict(Counter(t["type"] for r in rows for t in r["items"]if t["score"]>=1)))
    return rows
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+");p.add_argument("--create",action="store_true");p.add_argument("--trial",action="store_true")
    a=p.parse_args()
    for s in a.labels:run(s,a.create,a.trial)
