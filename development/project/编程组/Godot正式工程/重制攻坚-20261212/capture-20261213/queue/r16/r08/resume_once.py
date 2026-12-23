"""One non-recursive disk-wait relay, bound to the live r16.7 controller and governor."""
from pathlib import Path
import ctypes as C
from ctypes import wintypes as W
from datetime import datetime
import json
import os
import subprocess
import sys
import threading
import time

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
PREV=HERE.parent/"r07"
sys.path.insert(0,str(PREV))
import manage
g=manage.guard
need=g.need
G=g.G
PID,BIRTH=23664,1797229437040
GOV,BORN=1376,1797229508020
START="2026-12-14T14:25:03.059+08:00"
REPAIRS=["common-"+n for n in
         "033 002 010 surge-175-176 032 surge-153-163 198 198-alt-555 205 206 207 022 023 190 191 192 193 surge-210-222 surge-210-225".split()]
TAG=f"space-{PID}-{BIRTH}"
CANCEL=TAG+".cancel"
GL="e2957d326b5c472ab3d4269822066e86.jsonl"
WAIT="等待前驱或资源，保留进度"
REASONS={"等待编码空间或内存":"encode","等待母带空间、X 盘编码空间或内存":"capture","等待交付空间":"publish"}
MARGIN=128<<20
STOP=threading.Event()


def configure():
    manage.install(PID,BIRTH,True,REPAIRS)
    g.PINNED[PREV/"manage.py"]="e9397170cb9ac3ca859522e9feee0ce19b6a111a884dc42d122f7766d19f4cc8"
    g.check_version()
    import headroom
    headroom.install()
    need(g.INITIAL==g.COMMAND and "--retry" not in g.COMMAND,"接续命令异常")
    return [*g.COMMAND[:4],str(PREV/"manage.py"),"--pid",str(PID),"--expect","5","--manage",
            *g.COMMAND[g.COMMAND.index("--continue-main"):]]


def log(event,**kw):
    print(json.dumps(dict(time=datetime.now().astimezone().isoformat(),event=event,**kw),
                     ensure_ascii=False),flush=True)


def clear():
    g.check_markers()
    need(not STOP.is_set() and not os.path.lexists(g.HOME/CANCEL),"接续已取消或控制目录监视中断")


def watch(root,ready):
    # Latch a short-lived STOP/DRAIN even between samples. Fail closed on overflow.
    changed=g.kernel.ReadDirectoryChangesW
    changed.argtypes=[W.HANDLE,C.c_void_p,W.DWORD,W.BOOL,W.DWORD,C.POINTER(W.DWORD),C.c_void_p,C.c_void_p]
    changed.restype=W.BOOL
    handle=g.kernel.CreateFileW(str(root),1,7,None,3,0x02000000,None)
    try:
        need(handle!=W.HANDLE(-1).value,"不能监视控制目录")
        buf=C.create_string_buffer(32768)
        n=W.DWORD()
        ready.set()
        while changed(handle,buf,len(buf),False,3,C.byref(n),None,None) and n.value:
            pos=0
            while True:
                more=int.from_bytes(buf.raw[pos:pos+4],"little")
                length=int.from_bytes(buf.raw[pos+8:pos+12],"little")
                name=buf.raw[pos+12:pos+12+length].decode("utf-16-le").casefold()
                if name in ("stop","drain",CANCEL):
                    return
                if not more:
                    break
                pos+=more
    finally:
        STOP.set()
        ready.set()
        if handle!=W.HANDLE(-1).value:
            g.kernel.CloseHandle(handle)


def arm():
    clear()
    for path in (g.PROD,g.HOME):
        need(path.resolve()==path,"目录已重定向")
        ready=threading.Event()
        threading.Thread(target=watch,args=(path,ready),daemon=True).start()
        need(ready.wait(5),"无法监视控制标记")
        clear()


def active(pid=PID):
    clear()
    g.unique(pid)
    status,metric=g.identity(pid)
    need(status["status"]==metric["status"]=="运行中" and not g.seat_free()
         and g.read(g.PROD/"state.json")["batch"]==g.BATCH,"主控未运行")
    latest=next(r for r in reversed(g.records(g.PROD/"events.jsonl")) if r["event"]=="controller-start")
    need(latest["pid"]==pid and (pid!=PID or latest["time"]==START),"主控启动记录不符")


def session(code,gov_code,events,governor,status,metric,state,lanes):
    need(code==2 and gov_code==0,"主控或守卫非预期退出")
    need(governor[0]["event"]=="attached" and governor[0]["pid"]==PID and governor[0]["lanes"]==5
         and governor[-2]["event"]=="exit" and governor[-2]["pid"]==PID and governor[-2]["code"]==2
         and governor[-1]["event"]=="r16-detached" and governor[-1]["code"]==2,"守卫未正常交还")
    value=5
    for r in governor[1:-2]:
        need(r["event"]=="lanes" and r["before"]==value,"守卫异常退出或限额变化")
        value=r["after"]
    need(value==lanes==metric["requested"],"人工改限或命令未生效")
    anchor=max(i for i,r in enumerate(events) if r["event"]=="controller-start")
    need(events[anchor]["pid"]==PID and events[anchor]["time"]==START
         and events[-1]["event"]=="controller-end" and events[-1]["status"]==WAIT,"缺少本轮自然结束记录")
    for r in events[anchor+1:]:
        name=r["event"].lower()
        need(not any(t in name for t in ("drain","stop","interrupt","cancel","controller-error",
                 "launch-failure","planner-hold","invalid-review","replacement-held","index-error"))
             and not r.get("interruption") and not (name=="lane-limit" and r.get("error")),
             "本轮发生中止或控制异常")
    need(status["pid"]==metric["pid"]==PID and status["status"]==metric["status"]==WAIT
         and events[-1]["time"]<=status["time"]<=metric["time"] and state["batch"]==metric["batch"]==g.BATCH
         and not metric["active"] and metric["recording"]==0 and not metric.get("cpu_hold")
         and min(metric["ram_gib"],status["free_gib"]["ram"])>=5,"不是空闲磁盘等待")
    need(not any(state.get(field) or status.get(field) for field in ("runtime_errors","retry_sources","blocked"))
         and not any(r.get("running") or r.get("seed_blocked") or r.get("invalidated_by")
                     for r in state["jobs"].values()),"仍有在途、回执或供料问题")
    need(status["holds"] and set(status["holds"].values())<=set(REASONS)|{"等待前驱或新计划"},
         "未知等待原因")
    for key,reason in status["holds"].items():
        row=state["jobs"][key]
        need(reason not in REASONS or REASONS[reason]==row["phase"],"等待阶段变化")


def thresholds(state,status):
    from headroom import HeadroomQueue,b
    from reserve import scratch
    q=HeadroomQueue.__new__(HeadroomQueue)
    q.root=g.PROD
    q.state=state
    q.rows=state["jobs"]
    q.plan=b.s.scope()
    q.historical=set(q.plan["jobs"])|b.s.p.EXTRA_HOLD|set(b.s.legacy024.HOLDS)
    q.spill=b.run.SPILL
    q.normal=True
    q.selected_keys={"repair-"+key for key in REPAIRS}
    q.foreign={}
    q.plan_error=q.pending_plan=q.bridge_wait=False
    q.ready=set(status["holds"])
    required={}
    for key,reason in status["holds"].items():
        r=q.rows[key]
        if reason not in REASONS or not q.permitted(key) or any(r.get(field) for field in
                ("error","failed_stage","seed_repair","review_error","release_error","encoding_started")):
            continue
        q.check_identity(key,r)
        x=e=8*G
        if r["phase"]=="capture":
            if not b.verified(q,key,r):
                continue
            x+=b.METADATA
            e=max(12*G,r["cap"]+6*G)
        else:
            if not r.get("recorded") or (q.take(r)/"STOP").exists():
                continue
            if r["phase"]=="encode":
                x=max(x,scratch(q,key,r)+5*G)
            elif r["phase"]=="publish":
                if r.get("volume")=="X":
                    x=max(x,r["size"]+5*G)
                else:
                    e=max(e,r["size"]+6*G)
        free=status["free_gib"]
        # Require proof that at least one actual disk gate was below threshold.
        if free["X"]+.005<x/G or free["E"]+.005<e/G:
            required[key]=(x+MARGIN,e+MARGIN)
    need(required,"未证明具体等待项因空间不足而退出")
    return required


def pause(seconds):
    STOP.wait(seconds)
    clear()


def await_exit(main,guard,pause_fn=pause):
    while main() is None:
        clear()
        need(guard() is None or main() is not None,"旧守卫先于主控退出")
        pause_fn(10)
    need(main()==2,"退出码不是等待")
    for _ in range(10):
        if guard() is not None:
            break
        pause_fn(1)
    clear()
    need(guard()==0,"旧守卫未正常退出")
    return main(),guard()


def fingerprint():
    paths=[g.PROD/n for n in ("events.jsonl","state.json","status.json","throughput.json")]+[g.HOME/GL]
    return [(s.st_dev,s.st_ino,s.st_mtime_ns,s.st_size) for s in map(g.plain,paths)]


def evidence(code,guard_code,claim):
    status=g.read(g.PROD/"status.json")
    state=g.read(g.PROD/"state.json")
    session(code,guard_code,g.records(g.PROD/"events.jsonl"),g.records(g.HOME/GL),status,
            g.read(g.PROD/"throughput.json"),state,claim.value)
    return thresholds(state,status)


def offline(claim,files,deep=False):
    clear()
    need(fingerprint()==files and g.claim(g.PROD/"LANES")==claim,"历史、主控或限额已变化")
    if deep:
        g.check_version()
        g.unique()
        need(not g.locked(g.PROD/"controller.lock") and not g.locked(g.HOME/"governor.lock")
             and g.seat_free(),"主控、守卫或共享互斥已被占用")
        clear()


def capacity(required):
    ram=g.psutil.virtual_memory().available
    x,e=(g.shutil.disk_usage(d).free for d in ("X:/","E:/"))
    return {k for k,(a,b) in required.items() if x>=a and e>=b and ram>=8*G}


def wait_for_room(required,validate,sample=capacity,sleep=pause,clock=time.monotonic):
    deadline=clock()+24*3600
    previous=set()
    last=None
    # Two measurements one minute apart. Never restart during a short-lived spike.
    while True:
        sleep(60)
        validate()
        now=clock()
        need(now<deadline,"24 小时无可用空间，取消接续")
        ready=sample(required)
        if last is not None and 59<=now-last<=90 and ready & previous:
            return sorted(ready & previous)[0]
        previous,last=ready,now


def resume(claim,check):
    with (g.HOME/(TAG+".out")).open("xb") as out,(g.HOME/(TAG+".err")).open("xb") as err:
        check()
        proc=subprocess.Popen(g.COMMAND,cwd=g.ROOT,stdin=subprocess.DEVNULL,stdout=out,stderr=err,
                              creationflags=subprocess.CREATE_NO_WINDOW)
    log("started-once",pid=proc.pid)
    birth=round(g.psutil.Process(proc.pid).create_time()*1000)
    with g.observe(proc.pid,birth,g.COMMAND) as ended:
        for _ in range(300):
            need(ended() is None,"主控提前退出，不再接续")
            if g.read(g.PROD/"status.json")["pid"]==g.read(g.PROD/"throughput.json")["pid"]==proc.pid:
                active(proc.pid)
                need(g.claim(g.PROD/"LANES")==claim,"人工改限，不附加守卫")
                # r16's Governor.recover only detaches. This relay never re-arms.
                g.START=proc.pid,birth
                log("ordinary-r07-governor",pid=proc.pid)
                g.Governor(claim.value).run(True)
                return
            time.sleep(1)
            clear()
    raise g.Hold("恢复 300 秒未确认主控，不再接续")


def after(code,guard_code,launch=resume,wait=wait_for_room):
    claim=g.claim(g.PROD/"LANES")
    files=fingerprint()
    offline(claim,files,True)
    required=evidence(code,guard_code,claim)
    log("disk-wait",threshold_bytes=required,lanes=claim.value)
    key=wait(required,lambda:offline(claim,files))
    def check():
        offline(claim,files,True)
        need(evidence(code,guard_code,claim)==required and key in capacity(required),"接续条件再次变化")
        offline(claim,files,True)
    check()
    launch(claim,check)


def main(argv):
    need(argv in (["--check"],["--arm-once"]),"请显式传 --check 或 --arm-once")
    cmd=configure()
    need(not os.getenv("WINGLESS_CAPTURE_MANAGED") and Path(sys.executable)==g.PY,"运行环境异常")
    with g.observe(PID,BIRTH,g.COMMAND) as main_exit,g.observe(GOV,BORN,cmd) as gov_exit:
        active()
        need(main_exit() is None and gov_exit() is None and g.locked(g.HOME/"governor.lock")
             and g.records(g.HOME/GL)[0]["pid"]==PID,"无法核对旧守卫")
        ticket=g.HOME/(TAG+".armed")
        need(not os.path.lexists(ticket),"本轮接续机会已领用")
        if argv==["--check"]:
            log("read-only-check",controller=PID,governor=GOV,cancel=str(g.HOME/CANCEL))
            return
        arm()
        with ticket.open("x",encoding="utf8") as f:
            f.write(str(os.getpid()))
        log("armed",pid=os.getpid(),cancel=str(g.HOME/CANCEL))
        result=await_exit(main_exit,gov_exit)
    after(*result)


if __name__=="__main__":
    try:
        main(sys.argv[1:])
    except Exception as exc:
        log("stopped",reason=str(exc))
        raise SystemExit(2)
