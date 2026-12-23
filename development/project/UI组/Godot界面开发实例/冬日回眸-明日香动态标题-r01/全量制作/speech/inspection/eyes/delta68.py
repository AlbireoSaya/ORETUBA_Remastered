"""66→68 仅离线同图逐通道差量、旧意见和同相位明暗段，保留原判据。"""
from edge_delta66 import *
from cheek_pairs import matrix
from corner_delta66 import SITES,runs
from vertical_report import vertical_focus
DEST=STORE/"delta-68"
EXPECTED={66:("05e6bef8040ddc8ad2bf83f6db822f558bd08e352d16fabd14821f8ebe7a2b07","39faceed3768d0bf8f36470df90652184cc3dcab10f19e3fa448e08ba2e8f421","b3eee0485a9ff88d4cfde8ba1fe0c7dc9cf789ba42d54ba23eff95775a014b00"),
          68:("6c146205cd6bb6a714ce8ce219f4c3a5bdf6c488ab24f6aa30b12b46e94cacef","12f92300cee56b3b7a33a62ce70b9679c9cd878446b395996fa2ade8a72fe40d","fc9fb4a878610267379b9360f86f449ae4ab5ef4bfd9c06e0535db8152795b11")}
def inputs(n):
    tag=f"blinkwide{n}"
    r=R.parent/'renderer/eyes'/(tag+'-scope.json')
    c,pin0,m=signed(tag)
    sig=[digest(R/tag/"result.json"),m,digest(r)]
    need(tuple(sig)==EXPECTED[n],"实采身份")
    cfg=read(r)
    need(all(v["after"]==c.runtime[k] for k,v in cfg["candidate"].items()),"实测件")
    v=read(STORE/tag/"receipt.json")
    need(v['data']==digest(STORE/tag/'eyes.jsonl')and v["matrix"]==m,"窄线表")
    vmap={(q['id'],e['side']):e for q in records(STORE/tag/'eyes.jsonl') for e in q["eyes"]}
    return c,{"result":sig[0],"matrix":sig[1],"scope":sig[2],"rgb":c.identity["eyes.rgb"],"meta":c.identity["landmarks.jsonl"],"basis":pin0,"vertical":digest(STORE/tag/"receipt.json")},vmap
def boxmask(x,y,l,t,mask):
    r,c=np.where(mask)
    if not c.size:return None
    b=[int(c.min()),int(c.max()),int(r.min()),int(r.max())]
    return {"pixels":len(c),"source":[round(float(a),2)for a in (x[b[0]],x[b[1]],y[b[2]],y[b[3]])],
            "screen":[l+b[0],l+b[1],t+b[2],t+b[3]]}
def hit(b):
    return b["pixels"] if b else 0
def txt(b):
    return " ".join(map(str,b["source"]))if b else ""
def measure(a,c,k,i,t,old,new):
    x,y,g,l,w,sx,sy=old
    xx,yy,h,ll,ww,ssx,ssy=new
    need((x==xx).all()and(y==yy).all()and [l,w,sx,sy]==[ll,ww,ssx,ssy],"各帧坐标")
    o=c.profiles[k]["facial"]["eyes"]
    mid=sum(v["rect"][0]+v["rect"][2]/2 for v in o)/len(o)
    side=face_side(c,k,i)
    own=((x>=mid)==side)if len(o)>1 else np.ones(x.shape,bool)
    # Difference boxes are in projection/source coordinates and actual screen pixels, no interp.
    d=h.astype(int)-g
    z=(2*d[:,:,1]+d[:,:,2])/3
    b=lambda mask:boxmask(x,y,l,w,mask&own)
    return {"id":k,"eye":i,"side":side,"frame":t,"before_line":a.records[k][t][0],"after_line":c.records[k][t][0],
            "changed":b(np.any(d!=0,2)),"abs6":b(abs(z)>=6),"abs13":b(abs(z)>=13),
            "dark":b(z<=-19),"light":b(z>=19),
            "minimum":round(float(z[:,own].min()),2),"maximum":round(float(z[:,own].max()),2)}
def columns(a,c,k,i,side,frames,region,xx,y1,y2,old,new):
    rows=[]
    for t in frames:
        j=t-46
        x,y,g,l,w,sx,sy=old[j]
        Y=np.flatnonzero((y>=y1)&(y<=y2))
        need(Y.size!=0,"指定列无采集")
        for nom in xx:
            col=int(np.argmin(abs(x-nom)))
            need(abs(x[col]-nom)<=.52/sx,"列出窗")
            row={"id":k,"side":side,"frame":t,"region":region,"x":nom,"screen_x":int(l+col),
              "source_x":round(float(x[col]),2),"source_y":[round(float(y[Y[0]]),2),round(float(y[Y[-1]]),2)]}
            for zz,stage in ((g,'before'),(new[j][2],'after')):
                crop=zz[Y,col]
                v=(2*crop[:,1].astype(float)+crop[:,2])/3
                row[stage]={"dark":runs(v<133,y[Y],Y+w),"white":runs(crop.min(1)>228,y[Y],Y+w)}
            rows.append(row)
    return rows
def tsv(rows):
    return "\ufeff"+"\r\n".join("\t".join(map(str,row))for row in rows)+"\r\n"
def run(create):
    a,sig0,va=inputs(66);c,sig1,vc=inputs(68)
    need(len(c.targets)==75 and len(a.targets)==74 and set(c.targets)-set(a.targets)=={"portrait:hiy_c01x"},"名单")
    source=R.parent/"eye_natural_sight/fix/trial66.json"
    proof=read(source)
    need(proof["confirmed"]and proof['pin']==digest(R.parent/'eyes_audit/scope-trial66r/manifest.json'),"旧意见")
    oldfix={f["id"]:f for p in proof["pages"]for f in p["findings"]if f["severity"]=="fix"}
    need(len(oldfix)==8 and sum(len(v['frames'])for v in oldfix.values())==16,"旧8图16相")
    timeline={k:paired(a,c,k)for k in a.targets}
    views=[];dots=[];vs=[]
    for k in a.targets:
        short=k[9:]
        for i,e in enumerate(c.profiles[k]["facial"]["eyes"]):
            side=face_side(c,k,i)
            q0=va[k,side];q1=vc[k,side]
            if 'strong'in (q0['status'],q1['status'])or q0["status"]!=q1["status"]:
                vs.append({"id":k,"side":side,"old":q0["status"],"new":q1["status"],"was":vertical_focus(q0),"now":vertical_focus(q1)})
            z=matrix(a,k,i,e);w=matrix(c,k,i,e)
            frames=(set(timeline[k]) | {64,65,66,67} | set(oldfix.get(k,{}).get("frames",[])))
            for f in sorted(frames):
                views.append(measure(a,c,k,i,f,z[f-46],w[f-46]))
            def keep(loc,x,t0,t1,ts):
                dots.extend(columns(a,c,k,i,side,ts,loc,x,t0,t1,z,w))
            if short in ("hiy_c05l","hiy_c11l","hiy_c20l"):
                for loc,which,x,t0,t1 in SITES[:3]:
                    if which==side:keep(loc,x,t0,t1,[46,50,51,67,68])
            if short in ("hiy_c05x","hiy_c08x")and side==0:
                keep("左外眦原采",[961,968,978,983,991,*SITES[3][2]],365,473,[46,49,50,51,52,65,66,67,68])
            if short=="kan01b"and side==0:keep("左外眼线",[266,267,268,269,270,271,272,273],220,277,[46,50,51,52,56,65,66,67,68,75])
            if short=="hiy_c11x"and side==1:keep("右刘海边缘",[1472,1474,1475,1477,1478,1480,1482],305,405,[46,50,51,52,56,65,66,67,68,75])
            if short=="asu_b16x"and side==0:keep("左下缘",[1058,1061,1065,1070,1136,1140,1142,1143,1148,1152],465,549,[46,51,52,56,64,65,66,67])
            if short in ("asu_c05x","asu_d05x","asu_c07x","asu_d07x","asu_d08x","asu_c10x","asu_d10x","asu_d03x")and side==1:
                keep("右外眼缘",list(range(1467,1542,4)),405,516,[46,52,56,64,65,66,67])
    fixed=[["图号","时点","画面侧","旧意见","变化像素","明暗差至少13的范围 x起 x止 y起 y止","变暗至少19","变亮至少19","原行","新行"]]
    same=[["图号","画面侧","第65帧暗","第66帧暗","第67帧暗","第66帧亮","第66帧变化像素","第66帧最暗差","第66帧最亮差","第66帧亮度差至少6范围","第66帧暗区范围","第66帧亮区范围"]]
    ix={(v["id"],v["side"],v["frame"]):v for v in views}
    for v in views:
        k=v["id"];s=v["side"];t=v["frame"]
        if t in oldfix.get(k,{}).get("frames",[]) or (k=="portrait:hiy_c05x"and t==50):
            fixed.append([k,t,"右"if s else"左","另核"if k=="portrait:hiy_c05x"and t==50 else"旧修",hit(v["changed"]),txt(v["abs13"]),hit(v["dark"]),hit(v["light"]),v["before_line"],v["after_line"]])
        if t==66:
            same.append([k,"右"if s else"左",*[hit(ix[k,s,f]["dark"])for f in (65,66,67)],hit(v["light"]),hit(v["changed"]),v["minimum"],v["maximum"],txt(v["abs6"]),txt(v["dark"]),txt(v["light"])])
    original=read(DEST/"points.receipt.json")
    now=read(DEST/"moves.receipt.json")
    need(pin(DEST,original["outputs"])==original["outputs"] and pin(DEST,now["hashes"])==now["hashes"],"亮点表")
    out={"同相第66帧.tsv":tsv(same),"旧8图及补点.tsv":tsv(fixed),"delta.jsonl":stream(views),"columns.jsonl":stream(dots),"vertical.jsonl":stream(vs)}
    loc=next((OUTDIR/'cohorts-01'/'comparisons'/c.label).glob('from*'))
    r=read(loc/'receipt.json')
    need(pin(loc,r["outputs"])==r["outputs"],"差量表")
    summary={"before":sig0,"after":sig1,"proof":digest(source),"images":len(c.targets),"common":len(a.targets),"new":sorted(set(c.targets)-set(a.targets)),
             "changed":sum(bool(q)for q in timeline.values()),"changed_frames":sum(map(len,timeline.values())),"comparable_frames":len(T)*len(a.targets),"issues":len(oldfix),
             "marked":sum(len(v["frames"])for v in oldfix.values()),"measured_issues":sum(any(hit(v["changed"])>0 for v in views if v["id"]==k and v["frame"]==f)for k,rec in oldfix.items()for f in rec["frames"]),
             "timeline":timeline,"all66":len(same)-1,"columns":len(dots),"risks":digest(loc/"receipt.json"),"moves":digest(DEST/"moves.receipt.json"),"points":digest(DEST/"points.receipt.json"),
             "notes":"每个共同ID原图、供体、眼锚、取景、时点与开度逐项相同才比较。画面左0右1，同侧以左右眼中心的中点分界。坐标按屏幕像素中心反投到原画。明暗为(2G+B)/3，下降或升高19用以定位，非放行阈值。列中暗笔小于133、近白三通道均大于228。所有短表均为数测定位，仍需画面判定。",
             "scripts":pin(HERE,["delta68.py","glint_shift68.py","anchor_delta68.py","edge_delta66.py","corner_delta66.py","pen_delta.py","cheek_pairs.py","vertical_probe.py","vertical_report.py"]),
             "hashes":{n:save(DEST/n,v,create)for n,v in out.items()}}
    print(save(DEST/"summary.json",encode(summary,True)+"\n",create),summary["changed_frames"],summary["columns"],summary["measured_issues"],summary["all66"])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--create",action="store_true")
    run(p.parse_args().create)
