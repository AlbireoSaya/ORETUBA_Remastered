"""J1 GPU r05. Only explicit, batch-bound story jobs. The MP4 is staged and sealed on E."""
from pathlib import Path
import os,sys,json,hashlib,stat,re,runpy
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve()
J=HERE.parents[2]
JOBS=HERE.parents[8]/"临时/翼重制攻坚-20261212/J1"
GPU=J/"encode/gpu/render-r04.py"
PIN="e45b809458dfcc80dd80432fd9d441c7fbc8dd89a49e14469df168228a3c8a1e"
E=Path("E:/我们没有翅膀 重制版 - 全年龄分章录制/临时编码")
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def read(p):return json.loads(p.read_bytes())
SELF=sha(HERE)
def plain(path,leaf=False):
    try:q=path.lstat()
    except FileNotFoundError:return False
    need(not q.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT and
         (stat.S_ISREG(q.st_mode) and q.st_nlink==1 if leaf else stat.S_ISDIR(q.st_mode)),"redirected or linked file "+str(path))
    return True
def tree(path):
    return all(plain(p) for p in (*reversed(path.parents),path))
def checked_take(take):
    take=Path(take)
    need(take.is_absolute() and take.is_relative_to(JOBS) and take!=JOBS and ".." not in take.parts
         and os.path.abspath(take)==str(take) and all(not os.path.isreserved(s) for s in take.relative_to(JOBS).parts)
         and re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]{0,127}",take.name) and tree(take) and take.resolve()==take,"unsafe take")
    return take
def ident(s):
    need(isinstance(s,str) and re.fullmatch("[a-z0-9][a-z0-9_-]{1,100}",s) and not os.path.isreserved(s),"unsafe segment")
    return s
BATCH="ab24b7941c64"
# (frozen queue input, frozen receipt if already closed).
ALLOWED={
 "common-surge-139-141":("2c69979604b2c6d3f63e6db609a71510c448dd913a775c524b55599a5d7978da","c87fbe3ac799fce7ba0b2c2941cfedae85162d56f491d59286c27b662699f8c6"),
 "common-surge-084-090":("9c8ba1ede6232f3115f16a210dbcaac75c21018350e2eb369711b33f322a7607","b9f022b48ea5b39af2858c546cca4b2f3af10c0f88f02fee43782d612cc66303"),
 "repair-common-193":("578adfd607717b94f9b2792241a63da9f38c243a1fa9bb732e422b03ece88129","e3d1889211c3ce04056fd08c5270eeaaea4d97e9093240d7fd6602f71e52ff19"),
 "repair-common-surge-210-225":("ef236644f47bfadf008a9ece4069492499001ee96fe815afab5a756be097ad0a","1e6cdbb7747d303788b77ab2975075d45f069f3f184bac1d42842536402d6b5b"),
 "repair-common-198":("6449f585c02de43440d9adb3537809db03e716f1ad8acfa6baefe9752dc507e9","730b9e5bbc7d7c80036a657041c5feb6d689ead7e2e62c99357311046cedd46e"),
 "repair-common-198-alt-555":("253d2cb3ce6086fcc364fb65f291ea1bd103ac66a4e46a15e77da4aa37d1e83e","65222d77e0ba20bb4cd20859aafc3606e4ef2a9b5a9e461ab0a0e8ccebd32302"),
 "common-017":("6c8b2bf78a1482eab0d950bc268e32ae85a20279c210fe01333ee6ba7d2c2552",None),
 "common-036":("ebbd2120517e67f0f5ae067fda115520a6752f6ec5fd73e3768b16cf53dfd037",None),
 "common-surge-210-231":("55fc5b46933f337a92610b11e435853afba69dd6374ab7e15d2a6917fe7fee75",None),
 "common-169-lead-9":("508a589bb2374a68eb4e55c0cceb19024330651c367b512655a1b44275d2e60a",None),
}
def admission(take):
    """Read-only. No creation of encoder locks, partial directories or queue records."""
    take=checked_take(take)
    ext=take.parent==JOBS/("refill-"+BATCH)
    if ext:
        key=take.name
        need(key=="common-surge-139-141","unknown external take")
    else:
        key,_,suffix=take.name.rpartition("-")
        need(take.parent==JOBS/"production/takes" and re.fullmatch("[a-f0-9]{10}",suffix)
             and key!="common-surge-139-141","wrong batch root")
    need(key in ALLOWED,"out-of-scope job")
    source,known=ALLOWED[key]
    plan=JOBS/"production/inputs"/(source+".json")
    need(tree(plan.parent) and plain(plan,True) and sha(plan)==source,"changed assignment plan")
    need(all(plain(take/n,True) for n in ("receipt.json","job.json","assignment.json","timeline.jsonl","terminal.json","engine.log","desktop.json")),"missing evidence")
    spec=read(take/"job.json");r=read(take/"receipt.json")
    expected=read(plan)
    clean=lambda obj:{k:v for k,v in obj.items() if k not in ("max_wall_seconds","max_bytes")}
    need(read(take/"assignment.json")==expected and clean(expected)==clean(spec) and
         expected["id"]==expected["job_id"]==r["job_id"]==key.removeprefix("repair-"),"wrong take job")
    need(expected["delivers"] and expected["delivers"]==[ident(s["id"]) for s in expected["output_segments"]]
         and all(s["kind"]=="story" and s["capture_mbps"]==4 for s in expected["output_segments"]),"only planned stories")
    need(r["status"]=="recorded_review_pending" and r["closed"] is True and r["managed"] is True and
         r["package"]["Wingless.pck"].lower()==spec["release_pck_sha256"] and r["terminal"]==read(take/"terminal.json") and
         sha(take/"timeline.jsonl")==r["timeline_sha256"] and sha(take/"terminal.json")==r["terminal_sha256"] and
         not any(r.get(k) for k in ("forced_stop","storage_notice","stop_notice")) and not os.path.lexists(take/"STOP"),"unsealed or stopped take")
    state=read(JOBS/"production/state.json")
    row=state["r16_repairs" if key.startswith("repair-") else "jobs"][key]
    receipt=sha(take/"receipt.json")
    need(state["batch"]==BATCH and row["sha"]==source and row["take"]==take.name and
         (row.get("external")==str(take) if ext else row.get("owner")==BATCH and not row.get("external"))
         and (not key.startswith("repair-") or row["repair_of"]==r["job_id"])
         and not row.get("invalidated_by") and (known is None or known==receipt)
         and row.get("phase")=="encode" and row.get("recorded") is True and row.get("receipt_sha256")==receipt,"current take mismatch")
    return key

def preflight(take,retry=False):
    """Current queue row, closed receipt and storage conflicts. No heavy media I/O or writes."""
    take=Path(take);key=admission(take)
    need(type(retry) is bool and tree(E.parent) and E.parent.resolve()==E.parent,"E unavailable")
    if os.path.lexists(E):need(plain(E),"bad E folder")
    need(not os.path.lexists(take/"encode.lock") or plain(take/"encode.lock",True),"unsafe lock")
    if retry:
        need(plain(take/"encode.json",True) and read(take/"encode.json").get("script_sha256")==SELF,"foreign retry")
        media_root(take)
    else:
        need(not os.path.lexists(E/take.name) and not any(os.path.lexists(take/n) for n in ("segments","production.json","encode.json"))
             and not any(take.glob("encode-*")),"occupied take")
    return key

def owner(take):
    names=("job.json","receipt.json")
    need(all(plain(take/n,True) for n in names),"missing take metadata")
    return dict(take=str(take),job_sha256=sha(take/names[0]),receipt_sha256=sha(take/names[1]),adapter_sha256=SELF)
def media_root(take,create=False):
    p=E/checked_take(take).name
    need(tree(E.parent) and E.parent.resolve()==E.parent,"E unavailable")
    if create:
        if not plain(E):E.mkdir()
        need(tree(E) and not os.path.lexists(p),"existing E take")
        p.mkdir()
        with (p/"owner.json").open("x",encoding="utf-8") as fp:json.dump(owner(take),fp,ensure_ascii=False)
        (p/"segments").mkdir()
    need(tree(p) and p.resolve()==p and plain(p/"owner.json",True) and read(p/"owner.json")==owner(take),"E ownership mismatch")
    return p
def clip_path(take,segment,allow_missing=False):
    """Both top-level segment and child encode.json accepted. Missing bytes allowed only after publication."""
    take=checked_take(take)
    key=ident(segment["id"] if "id" in segment else segment["segment"]["id"])
    if "segment" in segment:need(key==segment["segment"]["id"],"conflicting segment")
    rel=Path("segments")/key/"clip.mp4"
    need(segment["path"]==rel.as_posix(),"incorrect logical path")
    local=take/rel
    exists=tree(local.parent) and plain(local,True)
    if "clip_volume" in segment or "clip_path" in segment:
        need(segment.get("clip_volume")=="E" and not exists,"ambiguous clip volume")
        path=media_root(take)/rel
        need(segment.get("clip_path")==str(path),"wrong E file")
        exists=tree(path.parent) and plain(path,True)
    else:
        path=local
        # A legacy row is never a fallback for this take's E media.
        if os.path.lexists(E/take.name/"owner.json"):raise ValueError("missing E binding")
    need(type(allow_missing) is bool and (exists or allow_missing),"missing clip")
    if exists:need(path.stat().st_size==segment["bytes"]>0,"wrong clip size")
    return path
def stage(take,item,create=False):
    root=media_root(take)
    need(item.parent.parent==take and tree(item) and re.fullmatch("encode-[0-9a-f]{12}",item.parent.name),"bad work")
    folder=root/item.parent.name/ident(item.name)
    if create:
        if not plain(folder.parent):folder.parent.mkdir()
        need(tree(folder.parent),"redirected work")
        folder.mkdir()
    need(tree(folder) and folder.resolve()==folder,"bad E stage")
    p=folder/"sealed.mp4"
    need(plain(p,True)!=create,"wrong media state")
    return p
def final(take,segment):
    return media_root(take)/"segments"/ident(segment["id"])/"clip.mp4"
def seal(take,item,summary):
    src=stage(take,item);dst=final(take,summary["segment"])
    need(tree(dst.parent.parent) and summary["clip_path"]==str(dst) and summary["clip_volume"]=="E" and not os.path.lexists(dst.parent),"existing or changed E destination")
    dst.parent.mkdir()
    need(tree(dst.parent) and not os.path.lexists(dst),"E conflict")
    src.rename(dst) # same-volume Windows no-replace. X success receipt follows this rename.
    need(clip_path(take,summary)==dst and sha(dst)==summary["sha256"],"E seal mismatch")
def physical(take,row,enc):
    p=clip_path(take,row)
    need(p==clip_path(take,enc) and enc.get("clip_volume")=="E","receipt discrepancy")
    return p
def once(text,old,new):
    need(text.count(old)==1,"unexpected frozen baseline "+old)
    return text.replace(old,new)
def setup():
    need(sha(GPU)==PIN and sha(HERE)==SELF,"changed adapter or r04")
    # Keep the original r04 dispatch, rate, retry and per-segment verification. Only bind its MP4 reads.
    code=GPU.read_text(encoding="utf-8")
    code=once(code,'enc["bytes"]==clip.stat().st_size','enc["bytes"]==physical(job,row,enc).stat().st_size')
    code=once(code,'==sha(clip)','==sha(physical(job,row,enc))')
    space=dict(__file__=str(GPU),__name__="spill_gpu",physical=physical)
    exec(compile(code,str(GPU),"exec"),space)
    space.update(HERE=HERE,SELF=SELF)
    r03=space["baseline"]["setup"].__globals__
    r02=r03["old"]["setup"].__globals__
    native_source,native_loader,native_bind=r02["source"],r02["load"],r03["bind"]
    def bind(data):
        text=native_bind(data).decode()
        return once(text,'staged=out/"sealed.mp4"','staged=spill_stage(JOB,out,True)').encode()
    def files(name):
        text=native_source(name)
        if name=="render.py":
            text=once(text,'clip = work / "sealed.mp4"','clip = stage(job,work)')
            text=once(text,'info["format"]["filename"] = str(final)',
                'summary.update(clip_volume="E",clip_path=str(spill_final(job,segment)))\n    info["format"]["filename"] = summary["clip_path"]')
        if name=="chapter.py":
            text=once(text,'sha(local(folder/"clip.mp4"))','sha(physical(job,row,enc))')
            text=once(text,'and sha(clip)==summary["sha256"]','and sha(clip_path(job,summary))==summary["sha256"]')
            text=once(text,'staged = item/"sealed.mp4"','staged = stage(job,item)')
            text=once(text,'staged.rename(ready/"clip.mp4")','seal(job,item,summary)')
            text=once(text,'"video_avg_bps","audio_avg_bps","audio_samples"','"video_avg_bps","audio_avg_bps","audio_samples","clip_volume","clip_path"')
        return text
    def load(name,text):
        mod=native_loader(name,text)
        mod.stage=stage;mod.spill_final=final;mod.physical=physical;mod.clip_path=clip_path;mod.seal=seal
        return mod
    r03.update(bind=bind);r02.update(source=files,load=load)
    core=space["setup"]();engine,render=core.engine,core.render
    def worker(job):
        lib=engine(job);lib.spill_stage=stage;return lib
    core.engine=worker
    def dispatch(job,args):
        preflight(job,args.retry)
        checked_take(job);core.stopped(job)
        spec=read(job/"job.json")
        need(spec["output_segments"] and all(s["kind"]=="story" for s in spec["output_segments"]),"story only")
        old=job/"encode.json"
        if args.retry:
            need(plain(old,True) and read(old).get("script_sha256")==SELF,"retry requires this adapter's receipt")
            root=media_root(job);r=read(old)
            need(tree(root/"segments") and {p.name for p in (root/"segments").iterdir()}=={v["id"] for v in r["segments"]},"orphaned E seal")
        else:
            need(not os.path.lexists(old) and not os.path.lexists(job/"segments") and not os.path.lexists(job/"production.json") and not any(job.glob("encode-*")) and not args.only,"new take required")
            media_root(job,True)
        return render(job,args)
    core.render=dispatch
    return core
if __name__=="__main__":
    need(sys.argv.count("--spill")==1,"explicit --spill required")
    sys.argv.remove("--spill")
    import argparse
    ap=argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("take",type=Path)
    ap.add_argument("--threads",type=int,choices=range(1,7),default=3)
    ap.add_argument("--retry",action="store_true")
    ap.add_argument("--only")
    parsed=ap.parse_args()
    preflight(parsed.take,parsed.retry)
    setup().main()

