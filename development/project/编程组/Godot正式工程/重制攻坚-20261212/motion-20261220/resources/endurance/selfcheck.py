"""Synthetic data for the auditor only. Writes no measurement or fixture."""
from prior import need,read,HERE,I
from report import check_frames,cycle_trace,trend
from suite import identity
from copy import deepcopy
import ast, hashlib,struct

def reject(fn):
    try: fn()
    except (ValueError,KeyError,StopIteration,IndexError):return 1
    raise AssertionError("counterexample unexpectedly accepted")

def matter(case):
    intro=case=="intro-low"
    low=case!="pair-off"
    mode="low" if low else "static"
    rows=[(1,0,0,0,0,0,0,0)]
    result=dict(case=case,round=8,samples=[],actions=[],pending_refs=0,unclaimed_layers=0,releases=[])
    for n in range(1,9):
        def at(t):
            return n*10000000+t*100000
        def mark(tag,t,detail=""):
            result["actions"].append([at(t),n,0,tag,detail])
        def sample(tag,t,scene=""):
            body=tag=="body"
            title=bool(scene)
            b=dict(mode=mode,cache_bytes=0,active=dict(actors=2 if (body and low and not intro) else 0,
                title=int(title),events=0))
            art=dict(held_title=0,peak=0,worker_count=0,pending=0)
            line=("s01_01a.sob/line-13" if intro else "s01_02a.sob/line-938") if body else ""
            result["samples"].append(dict(round=n,t=at(t),unix=at(t)*1e-6,label=tag,window="(1920, 1080)",viewport="test",
                focus=True,fps_cap=60,vsync=1,nodes=42,textures=7,video=10,bridge=b,assets=art,visible=scene,
                line=line,unreleased=0,stage=["OT:CHR.LPK/asu08d.elg","OT:CHR.LPK/kaz01b.elg"] if body and not intro else [],
                actors=[["asu","asu08d","dynamic",True],["kaz","kaz01b","dynamic",True]] if body and low and not intro else []))
        def row(t,page,phase=3,playing=0,line=0,worker=0):
            rows.append((at(t),n,phase,page,playing,line,worker,worker))
        def retire(t,kind):
            result["releases"].append([at(t),at(t+1),n,"cancel" if kind in ("partial","job") else "page","t",kind])
        mark("begin",0)
        if intro:
            row(1,1)
            row(3,0)
            mark("close",4,"nar13")
            row(5,0,4,worker=1)
            job=[n,False,{"worker_count":1,"held_title":1}]
            mark("intercept",6,job)
            sample("before_cancel",9)
            mark("cancel",10,[n,job[2]])
            retire(10,"job")
            retire(10,"partial")
            sample("cancel_drained",12)
            sample("cancel_quiet",20)
            mark("close",21,"mis74a")
            row(23,3)
            mark("visibility",23,["","mis74a",n*10+1,0])
            row(25,0)
            mark("close",26,"asu21")
            row(27,1)
            mark("visibility",27,["","asu21",n*10+2,n*10+3])
            for _ in range(3):retire(30,"node")
            for _ in range(6):retire(30,"texture")
        else:row(1,0)
        mark("enter",35)
        row(40,0,6,1,1)
        if not intro:mark("duet_draw",40,at(40))
        sample("body",50)
        mark("home",60)
        row(65,0,7)
        mark("menu",67)
        if intro:
            row(70,1,2)
            mark("visibility",70,["","asu21",n*10+5,n*10+6])
        sample("rest",85,"asu21" if intro else "")
        mark("end",90)
    if intro:result["actions"].insert(0,[2,0,0,"visibility",["","asu21",1,2]])
    p=[[i*100000000,1,32,93,6,8,0] for i in range(940)]
    return rows,result,p

def run():
    for f in HERE.glob("*.py"):
        ast.parse(f.read_text("utf8"))
    probe=(HERE/"probe.gd").read_text("utf8")
    for bad in ("save_png(","get_image(","read_audio","Input.parse_input_event","OS.execute(","ResourceLoader.load(",".configure(",".request_title(",".cancel_title(",".reset(","FileAccess.READ","focus_entered.emit("):
        need(bad not in probe,bad)
    need(probe.count("FileAccess.open(")==3 and probe.count("FileAccess.WRITE")==3 and
         'for tex in resource._out.values()' in probe and 'RenderingServer.frame_post_draw.connect(draw)' in probe,"observer scope")
    count=0
    for case in ("pair-low","pair-off","intro-low"):
        rows,d,p=matter(case)
        packed=b"".join(struct.pack("<8q",*r) for r in rows)
        need(check_frames(list(struct.iter_unpack("<8q",packed)),8,case) and len(cycle_trace(rows,d,p))==8,"positive")
        count+=reject(lambda:check_frames(rows[:-2],8,case))
        count+=reject(lambda:check_frames(rows[:2]+[(rows[1][0]+1,1,2,2,1,1,0,0)]+rows[2:],8,case))
        count+=reject(lambda:cycle_trace(rows,d,p[:10]))
        e=deepcopy(d)
        e["unclaimed_layers"]=1
        count+=reject(lambda:cycle_trace(rows,e,p))
        if case!="intro-low":
            e=deepcopy(d)
            e["actions"].remove(next(x for x in e["actions"] if x[3]=="duet_draw"))
            count+=reject(lambda:cycle_trace(rows,e,p))
        if case=="pair-low":
            e=deepcopy(d)
            next(s for s in e["samples"] if s["label"]=="body")["actors"][0][2]="static"
            count+=reject(lambda:cycle_trace(rows,e,p))
        for change in ("overflow","stale","undrained","worker","scope","window","nodes"):
            e=deepcopy(d)
            item=next(s for s in e['samples'] if s['label']=='rest')
            if change=="overflow": item["assets"]["peak"]=9000000
            elif change=="stale":item["visible"]="nar13"
            elif change=="undrained":e["pending_refs"]=1
            elif change=="worker":item["assets"]["worker_count"]=1
            elif change=="scope":item["bridge"]["mode"]="high"
            elif change=="window":item["window"]="(1440, 1080)"
            elif change=="nodes":item["bridge"]["active"]["actors"]=1
            count+=reject(lambda:cycle_trace(rows,e,p))
        if case=="intro-low":
            for bad in ("partial","job","texture","node"):
                e=deepcopy(d)
                e['releases'].remove(next(s for s in e['releases'] if s[5]==bad))
                count+=reject(lambda:cycle_trace(rows,e,p))
            e=deepcopy(d)
            e['actions'][0][4][2]=11
            count+=reject(lambda:cycle_trace(rows,e,p))
    need(trend([0,0,1,2,3,4,5,6])["slope_per_loop"]==1 and trend([0,1,3,3,3,3,3,3])["slope_per_loop"]==0,"trend")
    rev="combined02"
    pin="db386d00557d5171588968603c8d21cf2b1281a7db18f9db33c74b6512cee693"
    delta="79805a56d17ee8c85d2d1101f27dae49fa4a41091346fcb7df79b0d08863075f"
    k,s,_=identity(rev,pin,delta,True)
    count+=reject(lambda:identity(rev,pin,delta,False))
    count+=reject(lambda:identity(rev,"0"*64,delta,True))
    count+=reject(lambda:identity(rev,pin,"0"*64,True))
    print("offline_only",len(s["runtime"]),"runtime pins",len(s["cases"]),"synthetic cases",count,"rejections",k)

if __name__=="__main__":run()
