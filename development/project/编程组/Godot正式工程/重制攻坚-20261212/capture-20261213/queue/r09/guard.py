"""One local LANES governor for the specified, already-running r08 production controller."""
import argparse
from contextlib import contextmanager
import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
from datetime import datetime
import errno
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time
from uuid import uuid4

import psutil

sys.dont_write_bytecode = True
QUEUE = Path(__file__).resolve().parents[1]
ROOT = QUEUE.parents[6]
BASE = ROOT/"临时/翼重制攻坚-20261212/J1"
BATCH = "ab24b7941c64"
PROD = BASE/"production"
HOME = BASE/("adaptive-"+BATCH)
TARGET = QUEUE/"r08/resume_safe.py"
PY = Path("E:/Tools/Python/python.exe")
START = (31632,1797167934731)
COMMAND = [str(PY),"-B","-X","utf8",str(TARGET),"--lanes","9","--vsync","disable",
           "--encoder","gpu","--gpu-slots","2"]
INITIAL = COMMAND + ["--retry","common-surge-044-051"]
MUTEX = r"Local\Galgame-DevPipeline-Heavy-v2"
PINNED = {
    TARGET:"0727f6074eb10fb8ccfcddbbd4a5f46c4216f5a0b5080fc42740458850ef4b8d",
    QUEUE/"r06/resume.py":"3e6794d1957f5c3ae1355d8950807529b85b2e97ba31b1cdfd986cf2db8ba48b",
    QUEUE/"r05/run_primary.py":"044cfdc927d0c1c408f18b5bafbcf1523bd34fa76b777c3f8f68ac2adb31f695",
    QUEUE/"run.py":"a840278208a5b3b046a9fffe86b76f8025ef481be9c3a62fe7003fb03b7182c0",
    QUEUE.parent/"encode/gpu/render-r02.py":"1ce8cc79d804ffcfd1693f6ac53fc91bc3c6fb859dc0f45c058bb77af9c66df7",
}
G=1<<30
kernel=C.WinDLL("kernel32",use_last_error=True)
for name,args,out in (
    ("OpenProcess",[W.DWORD,W.BOOL,W.DWORD],W.HANDLE),
    ("OpenMutexW",[W.DWORD,W.BOOL,W.LPCWSTR],W.HANDLE),
    ("GetExitCodeProcess",[W.HANDLE,C.POINTER(W.DWORD)],W.BOOL),
    ("WaitForSingleObject",[W.HANDLE,W.DWORD],W.DWORD),
    ("ReleaseMutex",[W.HANDLE],W.BOOL),
    ("CloseHandle",[W.HANDLE],W.BOOL),
    ("CreateFileW",[W.LPCWSTR,W.DWORD,W.DWORD,C.c_void_p,W.DWORD,W.DWORD,W.HANDLE],W.HANDLE),
    ("SetFileTime",[W.HANDLE,C.c_void_p,C.c_void_p,C.c_void_p],W.BOOL),
):
    func=getattr(kernel,name)
    func.argtypes,func.restype=args,out


class Hold(Exception):
    pass


def need(ok,why):
    if not ok:
        raise Hold(why)


def plain(path):
    info=path.lstat()
    need(path.resolve()==path and not info.st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT
         and stat.S_ISREG(info.st_mode) and info.st_nlink==1, "路径或文件身份异常 "+path.name)
    return info


def read(path):
    for n in range(5):
        try:
            plain(path)
            return json.loads(path.read_bytes())
        except (PermissionError,json.JSONDecodeError):
            if n==4:
                raise
            time.sleep(.08*(n+1))


def check_version():
    for path,sha in PINNED.items():
        plain(path)
        need(hashlib.sha256(path.read_bytes()).hexdigest()==sha,"程序版本变化 "+path.name)


def check_markers():
    for path in (PROD/"STOP",PROD/"DRAIN",HOME/"STOP",HOME/"DRAIN"):
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        raise Hold("发现控制标记 "+str(path))


def locked(path):
    plain(path)
    with path.open("rb") as f:
        try:
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError as exc:
            if exc.errno in (errno.EACCES,errno.EAGAIN,errno.EDEADLK):
                return True
            raise
        msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
        return False


def seat_free(name=MUTEX):
    handle=kernel.OpenMutexW(0x100001,False,name)
    if not handle:
        if C.get_last_error()==2:
            return True
        raise C.WinError(C.get_last_error())
    try:
        result=kernel.WaitForSingleObject(handle,0)
        if result in (0,128):
            need(kernel.ReleaseMutex(handle),"不能释放探测用互斥")
        need(result in (0,258),"互斥状态异常")
        return result==0
    finally:
        kernel.CloseHandle(handle)


def unique(pid=None):
    found=[]
    for proc in psutil.process_iter(["name"]):
        name=(proc.info["name"] or "").lower()
        media=pid is None and (name in ("ffmpeg.exe","ffprobe.exe","wingless.exe") or name.startswith("godot"))
        if not media and name not in ("python.exe","pythonw.exe"):
            continue
        try:
            command=proc.cmdline()
        except psutil.NoSuchProcess:
            continue
        if media:
            prefix=str(BASE).lower().replace("\\","/")+"/"
            need(not any(prefix in arg.lower().replace("\\","/") for arg in command),
                 "存在未退出的本轮游戏或媒体进程")
            continue
        for arg in command[1:]:
            if arg.lower().replace("\\","/").split("/")[-1] not in (
                    "resume_safe.py","resume.py","run_primary.py","run_next.py","run.py",
                    "surge.py","refill.py","encode_surge.py","worker.py","render.py","render-r02.py"):
                continue
            path=Path(arg)
            if not path.is_absolute():
                path=Path(proc.cwd())/path
            if path.resolve().is_relative_to(QUEUE.parent):
                if path.resolve().is_relative_to(QUEUE):
                    found.append(proc.pid)
                elif pid is None:
                    raise Hold("存在同项目录制或编码子进程")
                break
    need(found==([] if pid is None else [pid]),"存在其他控制器或身份不符")


@dataclass(frozen=True)
class Claim:
    dev:int
    inode:int
    mtime:int
    value:int


def inspect_bytes(info,data):
    need(info.st_nlink==1 and data in [str(n).encode() for n in range(1,10)],"LANES 非预期单字节整数")
    return Claim(info.st_dev,info.st_ino,info.st_mtime_ns,int(data))


def claim(path):
    before=plain(path)
    data=path.read_bytes()
    after=plain(path)
    need(os.path.samestat(before,after) and before.st_mtime_ns==after.st_mtime_ns,"LANES 正在变更")
    return inspect_bytes(after,data)


def change(path,expected,value,recheck):
    """Deny other writes, compare identity, time and bytes under the same open handle."""
    need(1<=value<=9,"LANES 越界")
    plain(path)
    h=kernel.CreateFileW(str(path),0xc0000000,1,None,3,0x00200000,None)
    if h==W.HANDLE(-1).value:
        raise C.WinError(C.get_last_error())
    try:
        fd=msvcrt.open_osfhandle(h,os.O_RDWR|os.O_BINARY)
    except BaseException:
        kernel.CloseHandle(h)
        raise
    with os.fdopen(fd,"r+b",buffering=0) as f:
        info=os.fstat(fd)
        need(os.path.samestat(plain(path),info) and inspect_bytes(info,f.read(3))==expected,"LANES 已被人工修改")
        recheck()
        if value==expected.value:
            return expected
        f.seek(0)
        need(f.write(str(value).encode())==1,"LANES 写入失败")
        os.fsync(fd)
        stamp=time.time_ns()//100
        ticks=C.c_uint64(stamp+116444736000000000)
        need(kernel.SetFileTime(h,None,None,C.byref(ticks)),"LANES 时间戳不可核验")
    result=claim(path)
    need(result==Claim(expected.dev,expected.inode,stamp*100,value),"LANES 在交接时变化")
    return result


class Policy:
    def __init__(self):
        self.samples=[]
        self.lowered=-1e9
        self.ramp=None

    def next(self,t,value,active,ram,cpu,ready,disks):
        if self.samples and t-self.samples[-1][0]>12:
            self.samples.clear()
            self.ramp=None
        self.samples=[item for item in self.samples if t-item[0]<=95]
        self.samples.append((t,ram,cpu))
        if self.ramp is None:
            self.ramp=t
        if ram<6 or not disks:
            self.ramp=self.lowered=t
            return 1
        window=t-self.samples[0][0]>=90
        mean_cpu=sum(x[2] for x in self.samples)/len(self.samples)
        sustained=window and mean_cpu>=92
        if ram<8 or sustained:
            self.ramp=t
            if t-self.lowered>=(45 if ram<8 else 90):
                self.lowered=t
                return max(1,min(active,value)-1) if ram<8 else max(1,value-1)
            return min(value,max(1,active)) if ram<8 else value
        if (value<9 and active==value and ready and window and mean_cpu<=78
                and ram>=8.5 and min(x[1] for x in self.samples)>=8.25
                and sum(x[1] for x in self.samples)/len(self.samples)>=9 and t-self.ramp>=180):
            self.ramp=t
            return value+1
        return value


@contextmanager
def observe(pid,birth,command):
    h=kernel.OpenProcess(0x101000,False,pid)
    if not h:
        raise C.WinError(C.get_last_error())
    try:
        proc=psutil.Process(pid)
        need(round(proc.create_time()*1000)==birth and proc.cmdline()==command and
             Path(proc.exe())==PY,"控制器标识、程序或原始命令不符")
        def code():
            result=kernel.WaitForSingleObject(h,0)
            if result==258:
                return None
            out=W.DWORD()
            need(result==0 and kernel.GetExitCodeProcess(h,C.byref(out)),"无法核验实际退出码")
            return out.value
        yield code
    finally:
        kernel.CloseHandle(h)



def disks():
    return tuple(shutil.disk_usage(v).free/G for v in ("X:/","E:/"))


def room_ok(space):
    # Conservative headroom for encoder work, ongoing masters and delivery.
    return space[0]>=24 and space[1]>=16


def identity(pid):
    check_markers()
    status,metrics=read(PROD/"status.json"),read(PROD/"throughput.json")
    need(status["pid"]==metrics["pid"]==pid and metrics["batch"]==BATCH,"快照身份不符")
    need(locked(PROD/"controller.lock"),"主控锁已释放")
    return status,metrics


def records(path):
    plain(path)
    with path.open(encoding="utf8") as f:
        return [json.loads(line) for line in f if line.strip()]


def confirmed_memory_exit(pid,code,status,state,events,metrics):
    need(code==2 and status["pid"]==pid and status["status"]=="资源保护","非本次资源保护正常退场")
    need(state["batch"]==BATCH and not state.get("runtime_errors") and not state.get("retry_sources")
         and not state.get("blocked"),"批次或路线错误")
    need(not any(r.get("running") or r["phase"] in ("failed","rejected") or r.get("seed_blocked")
                 or r.get("invalidated_by") or r.get("review_error") or r.get("release_error")
                 for r in state["jobs"].values()),"存在未结录次或待核查失败")
    start=next(row for row in reversed(events) if row["event"]=="controller-start")
    need(start["pid"]==pid and events[-1]["event"]=="controller-end"
         and events[-1]["status"]=="资源保护","没有同会话退出证据")
    tail=events[events.index(start)+1:]
    need(not any(x["event"] in ("controller-error","launch-failure","planner-hold","invalid-review","drain-requested",
                                "delivery-index-error") for x in tail),"存在非资源故障")
    requests=[x for x in tail if x["event"]=="stop-request"]
    need(requests and all(x["reason"]=="资源保护" for x in requests),"退出原因混杂或无保护请求")
    after=[x for x in metrics if x["pid"]==pid and x["batch"]==BATCH and x["time"]>=start["time"]
           and x["status"]=="资源保护"]
    need(after and after[0]["ram_gib"]<1 and all(x["x_gib"]>=8 and x["e_gib"]>=8 for x in after),
         "没有低内存证据或可能触发磁盘保护")


def historical_retry(key,row,events):
    # One earlier CPU-to-GPU transfer left a stale display error after the explicit retry.
    take=PROD/"takes"/"common-003-e4d342b8c1"
    if not (key=="common-003" and row["phase"]=="encode" and row.get("take")==take.name
            and row.get("owner")==BATCH and row.get("recorded") and not row.get("external")
            and row.get("receipt_sha256")=="b236adfc8023fb429185e70593b934c7ae746c89d0240016645d47f0ddd87440"
            and row.get("error")=="Local STOP active: "+str(take)):
        return False
    linked=[x for x in events if x.get("job")==key and x.get("stage")=="encode"]
    if not (len(linked)>=2 and linked[-2]["event"]=="launch-failure"
            and linked[-2]["error"]==row["error"] and linked[-1]["event"]=="retry"):
        return False
    try:
        (take/"STOP").lstat()
    except FileNotFoundError:
        return True
    return False


def validate_exit(pid,code):
    check_markers()
    status=read(PROD/"status.json")
    state=read(PROD/"state.json")
    events=records(PROD/"events.jsonl")
    confirmed_memory_exit(pid,code,status,state,events,records(PROD/"throughput.jsonl"))
    for key,row in state["jobs"].items():
        if row.get("error") and not historical_retry(key,row,events):
            need(row["phase"] in ("capture","encode","publish") and
                 any(x["event"]=="end" and x.get("job")==key and x.get("take")==row.get("take") and
                     x.get("interruption")=="资源保护" and x.get("error")==row["error"]
                     for x in events), "未识别的任务错误")


class Stable:
    def __init__(self):
        self.start=self.previous=None

    def ready(self,t,ram,cpu):
        if self.previous is not None and t-self.previous>12:
            self.start=None
        self.previous=t
        if ram<10 or cpu>65:
            self.start=None
            return False
        if self.start is None:
            self.start=t
        return t-self.start>=180


class Governor:
    def __init__(self,expected):
        self.path=PROD/"LANES"
        self.token=claim(self.path)
        need(self.token.value==expected,"与显式初始值不同")
        self.log=HOME/(uuid4().hex+".jsonl")
        self.once=HOME/("recovery-"+str(START[0])+".claim")

    def record(self,event,**kwargs):
        line=dict(event=event,time=datetime.now().astimezone().isoformat(),**kwargs)
        with self.log.open("a",encoding="utf8") as f:
            f.write(json.dumps(line,ensure_ascii=False)+"\n")

    def unchanged(self):
        check_markers()
        need(claim(self.path)==self.token,"用户已更改 LANES，交还管理")

    def attach(self,pid):
        self.unchanged()
        check_version()
        unique(pid)
        status,metric=identity(pid)
        need(read(PROD/"state.json")["batch"]==BATCH and not seat_free(),"批次或共享互斥不符")
        need(status["status"]==metric["status"]=="运行中","当前不处于运行状态")
        anchor=next(x for x in reversed(records(PROD/"events.jsonl")) if x["event"]=="controller-start")
        need(anchor["pid"]==pid,"最近主控启动记录不符")

    def monitor(self,pid,exit_code):
        self.attach(pid)
        policy=Policy()
        self.record("attached",pid=pid,lanes=self.token.value)
        psutil.cpu_percent(None)
        stopping=False
        while True:
            self.unchanged()
            code=exit_code()
            if code is not None:
                self.record("exit",pid=pid,code=code)
                return code
            time.sleep(3)
            self.unchanged()
            if exit_code() is not None:
                continue
            if stopping:
                continue
            try:
                status,metrics=identity(pid)
            except Hold:
                check_markers()
                if exit_code() is not None:
                    continue
                # The lock can drop a fraction before process exit. Never write in this interval.
                time.sleep(1)
                if exit_code() is not None:
                    continue
                raise
            if status["status"]=="资源保护":
                stopping=True
                continue
            need(status["status"]==metrics["status"]=="运行中","主控已暂停或退出")
            age=time.time()-datetime.fromisoformat(metrics["time"]).timestamp()
            need(-2<=age<=75,"主控心跳过期")
            cpu=psutil.cpu_percent(None)
            ram=psutil.virtual_memory().available/G
            space=disks()
            value=policy.next(time.monotonic(),self.token.value,metrics["recording"],ram,cpu,
                              metrics["ready"]>0 and not metrics.get("cpu_hold"),room_ok(space))
            if value!=self.token.value:
                def recheck():
                    unique(pid)
                    current,_=identity(pid)
                    need(exit_code() is None and current["status"]=="运行中" and not seat_free(),
                         "主控制器或互斥已变更")
                    check_markers()
                previous=self.token.value
                self.token=change(self.path,self.token,value,recheck)
                self.record("lanes",before=previous,after=value,ram=round(ram,2),cpu=cpu,free=space)

    def offline(self):
        self.unchanged()
        need(not locked(PROD/"controller.lock") and seat_free(),"主控或共享互斥仍被占用")
        need(room_ok(disks()),"磁盘余量不足")
        need(read(PROD/"status.json")["pid"]==START[0],"已出现其他控制器")

    def recover(self,code):
        pid=START[0]
        self.offline()
        validate_exit(pid,code)
        need(not os.path.lexists(self.once),"本次恢复额度已使用")
        unique()
        self.record("cooldown",pid=pid)
        steady=Stable()
        psutil.cpu_percent(None)
        deadline=time.monotonic()+900
        while True:
            time.sleep(3)
            self.offline()
            need(time.monotonic()<deadline,"压力持续，停止恢复")
            if steady.ready(time.monotonic(),psutil.virtual_memory().available/G,psutil.cpu_percent(None)):
                break
        def launch_ready():
            self.offline()
            unique()
            check_version()
            validate_exit(pid,code)
            need(psutil.virtual_memory().available>=10*G,"重新出现内存压力")
        launch_ready()
        self.token=change(self.path,self.token,1,launch_ready)
        with self.once.open("x",encoding="utf8") as claim_file:
            claim_file.write(self.log.name)
        launch_ready()
        with self.log.with_suffix(".out").open("xb") as stdout,self.log.with_suffix(".err").open("xb") as stderr:
            self.unchanged()
            need(not locked(PROD/"controller.lock") and seat_free(),"锁已变化")
            check_markers()
            proc=subprocess.Popen(COMMAND,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
        self.record("resumed-once",pid=proc.pid,lanes=1)
        birth=round(psutil.Process(proc.pid).create_time()*1000)
        with observe(proc.pid,birth,COMMAND) as exited:
            for _ in range(120):
                self.unchanged()
                need(exited() is None,"恢复进程提前退出，不再自动重试")
                if (read(PROD/"status.json")["pid"]==proc.pid and read(PROD/"throughput.json")["pid"]==proc.pid):
                    self.monitor(proc.pid,exited)
                    return
                time.sleep(1)
            raise Hold("恢复后尚未确认同一主控制器，不再自动重试")

    def run(self,manage):
        pid,birth=START
        with observe(pid,birth,INITIAL) as exited:
            if not manage:
                self.attach(pid)
                print("控制器、批次、互斥和初始 LANES 核对通过，未开始管理。")
                return
            need(HOME.resolve()==HOME and not os.getenv("WINGLESS_CAPTURE_MANAGED"),"管理环境异常")
            HOME.mkdir(exist_ok=True)
            lock=HOME/"governor.lock"
            if os.path.lexists(lock):
                plain(lock)
            with lock.open("a+b") as handle:
                handle.seek(0)
                msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
                try:
                    code=self.monitor(pid,exited)
                    self.recover(code)
                except Exception as exc:
                    self.record("stopped",reason=str(exc))
                    raise


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--expect",type=int,choices=range(1,10),required=True)
    parser.add_argument("--manage",action="store_true",help="Control this single production session")
    args=parser.parse_args()
    Governor(args.expect).run(args.manage)


if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print("停止管理："+str(exc),file=sys.stderr,flush=True)
        sys.exit(2)

