"""Audit one production-candidate private-seat batch. No human profile or game image access."""
from prior import need,read,sha,jitters,emit,OUT,HERE,tick_summary
import argparse,hashlib,json,itertools,statistics,struct,re

REQUIRED=("inputs.json","result.json","process.json","seat.json","game.log","frames.bin")
MED=statistics.median

def trend(series):
    """Two priming cycles excluded. Theil-Sen slopes are descriptive, not a certification threshold."""
    warm=series[2:]
    slopes=[(y-x)/(j-i) for (i,x),(j,y) in itertools.combinations(enumerate(warm),2)]
    return dict(series=series,range_warm=[min(warm),max(warm)],warm_tail_minus_head=MED(warm[-3:])-MED(warm[:3]),
                slope_per_loop=round(MED(slopes),3),every_warm_step_increased=all(a<b for a,b in zip(warm,warm[1:])))

def numbers(ranges,t,period=0.90):
    # In-game and private runner use the same Windows wall clock. Pick a short stationary interval.
    rows=[r for r in ranges if 0<=(t-r[0]*1e-9)<=period]
    need(len(rows)>=2 and t-rows[-1][0]*1e-9<.6,"insufficient process coverage")
    return dict(zip(("threads","handles","rss_B","private_B"),[MED([r[i] for r in rows]) for i in (2,3,4,5)]))

def check_frames(rows,cycles,which):
    intro=which=="intro-low"
    need(rows and all(len(r)==8 and r[1] in range(cycles+1) and 0<=r[2]<9 and 0<=r[3]<=3 and
        all(x in (0,1) for x in r[4:]) and not(r[3] and r[4]) and (intro or not(r[3] or r[6] or r[7])) and
        (not r[5] or r[4]) for r in rows),"bad or stale frame")
    need(all(b[0]>a[0] and a[1]<=b[1]<=a[1]+1 for a,b in zip(rows,rows[1:])),"time or loop sequence")
    need(set(r[1] for r in rows)==set(range(cycles+1)),"incomplete rounds")
    seqs=[]
    for n in range(1,cycles+1):
        rr=[r for r in rows if r[1]==n]
        pages=[k for k,_ in itertools.groupby(r[3] for r in rr)]
        if intro:
            # The last frame before the new round can carry the previous selection.
            need(pages in ([1,0,3,0,1,0,1],[0,3,0,1,0,1]),"stale, missing or duplicate page "+str(pages))
            need(any(r[6] and r[7] and r[2] in (3,4) for r in rr),"missing pending decode")
        else:
            need(pages==[0],"unexpected title")
        need([k for k,_ in itertools.groupby(r[4] for r in rr)]==[0,1,0],"title to story cycle")
        need(any(r[5] for r in rr),"no drawn line")
        need(not any(r[6] or r[7] for r in rr if r[2] in (2,6) and r[5]),"worker in stable story")
        seqs.append(pages)
    return seqs

def cycle_trace(rows,result,proc):
    intro=result["case"]=="intro-low"
    mode="static" if result["case"]=="pair-off" else "low"
    samples=result["samples"]
    cycles=result["round"]
    need(all(s["window"]=="(1920, 1080)" and s["focus"] for s in samples if s["label"] in ("body","rest")),"window or focus")
    need(len({(s["fps_cap"],s["vsync"],s["viewport"]) for s in samples if s["label"] in ("body","rest")})==1,"display drift")
    a=result["actions"]
    releases=result['releases']
    need(not result["pending_refs"] and not result["unclaimed_layers"] and all(0<=r[1]-r[0]<=3500000 for r in releases),"pending references")
    need(all(s["assets"].get("peak",0)<=8388608 and not s["assets"].get("failures",0)
             and not s["assets"].get("rejected",0) for s in samples),"resource issue")
    ids=[x[4][2] for x in a if x[3]=="visibility" and x[4][1]]
    non_native=[x[4][3] for x in a if x[3]=="visibility" and x[4][1]=="asu21"]
    need(len(set(ids))==len(ids) and len(set(non_native))==len(non_native),"old instance returned")
    if intro:
        need(len(non_native)==2*cycles+1 and len(ids)==3*cycles+1,"title count")
    data=[]
    for n in range(1,cycles+1):
        marks=[r for r in a if r[1]==n]
        frame=[r for r in rows if r[1]==n]
        def one(tag):
            sub=[m for m in marks if m[3]==tag]
            need(len(sub)==1,tag)
            return sub[0][0]
        def sample(tag):
            sub=[s for s in samples if s["round"]==n and s["label"]==tag]
            need(len(sub)==1,tag)
            return sub[0]
        def state(s):
            return dict(nodes=s["nodes"],textures_B=s["textures"],video_B=s["video"],
                cache_B=s["assets"].get("bytes",0),**numbers(proc,s["unix"]))
        b=sample("body")
        t=sample("rest")
        need(all(s["bridge"]["mode"]==mode and not s["visible"]=="nar13" and not s["unreleased"] and
                 all(s["assets"].get(k,0)==0 for k in ("worker_count","held_title","pending")) for s in (b,t)),"bad steady state")
        need(b["line"]==("s01_01a.sob/line-13" if intro else "s01_02a.sob/line-938") and
             not b["visible"] and not t["line"] and t["visible"]==("asu21" if intro else ""),"wrong scene")
        if not intro:
            need(sorted(x.lower() for x in b.get("stage",[]))==["ot:chr.lpk/asu08d.elg","ot:chr.lpk/kaz01b.elg"],"wrong pair")
            need(b["bridge"]["active"]["actors"]==(2 if mode=="low" else 0),"actor count")
        need(not t["bridge"]["cache_bytes"] and not t["assets"].get("entries",0) and
             t["bridge"]["active"]["actors"]==0 and t["bridge"]["active"]["title"]==int(intro),"title residue")
        first=next(r[0] for r in frame if r[5])
        first_home=next(r[0] for r in frame if r[0]>one("home") and not r[4] and (not intro or r[3]==1))
        need(one("begin")<one("enter")<=first<=b["t"]<one("home")<first_home<t["t"]<=one("end"),"phase ordering")
        item=dict(round=n,body=state(b),rest=state(t),enter_to_visible_ms=(first-one("enter"))/1000,
                  home_to_render_ms=(first_home-one("home"))/1000,home_to_menu_ms=(one("menu")-one("home"))/1000)
        if not intro:
            one("duet_draw")
            both=next(m[4] for m in marks if m[3]=="duet_draw")
            need(first<=both<=b["t"],"undrawn pair")
            item.update(enter_to_duet_ms=(both-one("enter"))/1000,actor_states=b.get("actors",[]))
            if mode=="low":
                need(len(item["actor_states"])==2 and all(row[2]=="dynamic" and row[3] for row in item["actor_states"]),"unready actors")
        if intro:
            canc=one("cancel")
            meet=one("intercept")
            count=[x for x in releases if x[2]==n and x[3]=="cancel" and x[5]=="job"]
            need(len(count)==1 and meet<=canc<=count[0][1],"cancel release")
            need(len([x for x in releases if x[2]==n and x[5]=="node"])==3 and
                 len([x for x in releases if x[2]==n and x[5]=="texture"])==6,"retired layer and textures")
            pick=[(m[4],m[0]) for m in marks if m[3]=="close"]
            need([k for k,_ in pick]==["nar13","mis74a","asu21"],"settings order")
            for (key,start),id in zip(pick[1:],[3,1]):
                first_view=next(r[0] for r in frame if r[0]>=start and r[3]==id)
                item[key+"_close_to_visible_ms"]=(first_view-start)/1000
            before=sample("before_cancel")
            drain=sample("cancel_drained")
            quiet=sample("cancel_quiet")
            need(not drain["unreleased"] and drain["assets"]["worker_count"]==0 and
                 not drain["assets"]["pending"] and not quiet["assets"]["held_title"],"cancel residue")
            cancelled=next(m for m in marks if m[3]=="intercept")
            x=next(m for m in marks if m[3]=="cancel")
            need(x[4][0]==cancelled[4][0] and x[4][1]["worker_count"]==1,"wrong ticket")
            partial=[r for r in releases if r[2]==n and r[3]=="cancel" and r[5]=="partial"]
            need(len(partial)==x[4][1]["held_title"] and (n%2 or partial),"partial texture release")
            recycle=max(r[1] for r in count+partial)
            need(recycle<=quiet["t"],"worker or partial texture still live")
            prior=numbers(proc,before["unix"],.65)
            later=numbers(proc,quiet["unix"],.68)
            item.update(job_complete_at_intercept=cancelled[4][1],cancel_to_weak_release_ms=(count[0][1]-canc)/1000,
                        cancel_to_quiet_ms=(quiet["t"]-canc)/1000,job_ticket=x[4][0],
                        held_at_cancel=len(partial),cancel_to_all_refs_ms=(recycle-canc)/1000,
                        textures_at_cancel_B=before['textures'],textures_after_cancel_B=quiet["textures"],
                        private_before_cancel_B=prior["private_B"],private_after_cancel_B=later["private_B"],
                        quiet=state(quiet))
            item["cancel_to_visible_ms"]=(next(r[0] for r in frame if r[0]>canc and r[3]==3)-canc)/1000
        data.append(item)
    return data

def audit_case(folder,spec,case):
    files={name:sha(folder/name) for name in REQUIRED}
    d=read(folder/"result.json")
    seat=read(folder/"seat.json")
    proc=read(folder/"process.json")
    src=read(folder/"inputs.json")
    e=seat["terminal"]
    expected=spec["cases"][case][0]
    need(src["fixture"]==expected and src["hashes"]==spec["pins"][expected] and src["case"]==case and
         src["files"]=={k:v for k,v in spec["files"].items() if k!="override.cfg"},"host/fixture")
    need(not proc["errors"] and proc["samples"] and not seat["faults"] and seat["samples"]
         and e["returncode"]==0 and e["desktop_mode"]=="private" and e["cleanup_ok"] and e["desktop_closed"]
         and not e["timed_out"] and not e["errors"] and not e["observer_errors"] and d["pid"]==e["pid"],"seat proof")
    need(not any("ERROR:" in l for l in (folder/"game.log").read_text("utf8",errors="replace").splitlines()),"engine log")
    birth=e["creation_time"]/1e7-11644473600
    pr=proc["samples"]
    need(all(r[1]==e["pid"] and abs(r[6]*1e-9-birth)<.02 for r in pr),"process identity")
    need(all(0<y[0]-x[0]<2000000000 for x,y in zip(pr,pr[1:])),"sampling gap")
    need(abs((d["end_us"]-d["start_us"])*1e-6-(d["end_unix"]-d["start_unix"]))<.15,"clock drift")
    need(d["ok"] and d["case"]==case and d["round"]==spec["loops"]==8 and d["pins"]==spec["runtime"],"case")
    rows=list(struct.iter_unpack("<8q",(folder/"frames.bin").read_bytes()))
    need(len(rows)==d["frames"] and d["cols"]==8,"frames")
    pages=check_frames(rows,d["round"],case)
    cycles=cycle_trace(rows,d,pr)
    phases={}
    for a,b in zip(rows,rows[1:]):
        if a[1]>0:
            key=d["phases"][a[2]] if a[2]==b[2] else "boundary"
            phases.setdefault(key,[]).append((b[0]-a[0])/1000)
    states=["body","rest"]+(["quiet"] if case=="intro-low" else [])
    trends={s:{k:trend([v[s][k] for v in cycles]) for k in cycles[0][s]} for s in states}
    st=d["samples"]
    signature=next(s for s in st if s["label"]=="body")
    head={k:signature[k] for k in ("window","viewport","vsync","fps_cap")}
    refs={kind:jitters([(r[1]-r[0])/1000 for r in d["releases"] if r[5]==kind]) for kind in ("job","node","texture","partial")}
    latencies={k:jitters([r[k] for r in cycles]) for k in cycles[0] if k.endswith("_ms")}
    return dict(case=case,files=files,device=head,frames=len(rows),process_samples=len(pr),elapsed_s=seat["samples"][-1][0],latencies=latencies,
        peaks=dict(**tick_summary(seat),threads=max(r[2] for r in pr),handles=max(r[3] for r in pr),
                   resource_B=max(s["assets"].get("peak",0) for s in st),nodes_sampled=max(s["nodes"] for s in st)),
        cycles=cycles,trends=trends,page_sequence=pages,phase_ms={k:jitters(v) for k,v in phases.items()},
        release_ms=refs,observer_us_per_frame=d["hook_us"]/len(rows))

def audit(batch,write=False):
    need(batch.resolve(strict=True)==batch and batch.parent==OUT,"batch folder")
    header=read(batch/"suite.json")
    spec=header["spec"]
    need(not spec["diagnostic"] and hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()==header["handoff"],"suite pin")
    need(all(sha(HERE/name)==v for name,v in spec["tools"].items()),"probe or evaluator drift")
    records={case:audit_case(batch/case,spec,case) for case in header["cases"]}
    if {"pair-low","pair-off"}<=records.keys():
        need(records["pair-low"]["device"]==records["pair-off"]["device"],"incomparable display")
    receipt={"spec":sha(batch/"suite.json"),"records":records}
    if write:emit(batch/"report.json",receipt)
    need(read(batch/"report.json")==receipt,"frozen report drift")
    print(batch.name,"cases",list(records),"sha256",sha(batch/"report.json"))

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("batch")
    args=cli.parse_args()
    need(re.fullmatch("[a-z][a-z0-9_-]{1,30}",args.batch),"batch label")
    audit(OUT/args.batch)
