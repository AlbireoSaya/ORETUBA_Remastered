"""对指定的已完成批次接续原始逐帧测量。一区一项独立脚本和逐字节回验，原始实拍只读。"""
import argparse
import contextlib
import io
import time
from line_capture import Real,read,OUT,HERE,R,pin,digest,encode,need
from wide_sequence import save
import line_pairs,motion_edges,motion_bands,trace_lines,line_evidence,edge_review,phase_check
import corner_fade,edge_skin,early_marks,mark_audit,lens_audit,lens_flash,lens_curve,hiy_low_brow,outer_sweep,kob_inner

def brief(fn,*args):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*args)

def core(label,create):
    for fn in (line_pairs.run,motion_edges.run,motion_bands.run,trace_lines.run,line_evidence.classify,edge_review.analyze):
        brief(fn,label,create)
    r,_=phase_check.collect(label)
    print(label,"core",r["receipt"],r["items"],r["eyes"],r["observed"],flush=True)

def options(c):
    keys=set(c.targets)
    lenses=keys&set(read(R/lens_audit.MASTER/"target.json")[:lens_audit.TAGLEN])
    guide=set(read(early_marks.PLAN))
    work=[(corner_fade.run,"fade.receipt.json"),(edge_skin.run,"skin.receipt.json")]
    if keys&guide:
        work.extend([(early_marks.run,"cheek_motion.json"),(mark_audit.run,"mark.receipt.json")])
    if lenses:
        work.extend([(lens_audit.run,"lens.receipt.json"),(lens_flash.output,"lens.flash.receipt.json")])
        if any(k.startswith(("portrait:hiy05","portrait:hiy06")) and 460<=c.profiles[k]["facial"]["eyes"][1]["iris"][0]<474 and
               225<=c.profiles[k]["facial"]["eyes"][1]["iris"][1]<229 for k in lenses):
            work.append((lens_curve.run,"lens.curve.receipt.json"))
    if hiy_low_brow.KEY in keys:work.append((hiy_low_brow.run,"hiy-c13x-brow.json"))
    if keys&{"portrait:"+k for k in outer_sweep.WITNESSES}:work.append((outer_sweep.run,"corner.receipt.json"))
    if "portrait:kob04j" in keys:work.append((kob_inner.run,"inner.receipt.json"))
    return work

def supplement(label,create):
    capture=Real(label)
    jobs=options(capture)
    path=OUT/"lines"/label
    for fn,_ in jobs:brief(fn,label,create)
    receipt={"label":label,"capture":capture.identity,"outputs":pin(path,[p for _,p in jobs]),
             "script":digest(HERE/"batch_eyes.py"),
             "scope":"同批次数值复测。每项按真实适用范围发出专门回执，保留其自身缺测分母和限制。"}
    print(label,"extra",save(path/"extra.receipt.json",encode(receipt,True)+"\n",create),len(jobs),flush=True)

def run(label,mode,create):
    need(label.startswith("blink"),"自然采集标签")
    start=time.perf_counter()
    if mode in ("all","core"):core(label,create)
    if mode in ("all","extra"):supplement(label,create)
    if mode=="plan":
        c=Real(label)
        print(label,len(c.targets),[p for fn,p in options(c)])
    print(label,"seconds",round(time.perf_counter()-start,1),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+")
    p.add_argument("--mode",choices=["all","core","extra","plan"],default="all")
    p.add_argument("--create",action="store_true")
    a=p.parse_args()
    for n in a.labels:run(n,a.mode,a.create)
