"""四批首尾校验及整批实测入口。只读已关闭的检查批，不启动游戏，不导出图。"""
import argparse,contextlib,json,time
from pathlib import Path
from course_capture import Course,LABELS,VERSION,VERSION_SHA,COUNTS,BOOK_SHA,KUR_SHA,catalogue
from line_capture import Real,HERE,OUT,R,SEL,pin,need,read,digest,encode
from line_pass import CONTROL,KUR,records
from wide_sequence import save
import batch_eyes as batch, optical_scan, screening
ROOT=OUT/"lines"
DEPEND=["course_capture.py","course_suite.py","line_capture.py","batch_eyes.py","line_pass.py","phase_check.py",
        "trace_lines.py","line_pairs.py","motion_edges.py","motion_bands.py","edge_review.py","line_evidence.py","optical_scan.py"]
TEST="blinkwide43"

@contextlib.contextmanager
def one_capture(c):
    # The old constructors accept only original tags. This process owns no
    # game state. Share one strictly validated immutable reading with the
    # existing numeric passes, including their own independent controls.
    cache={c.label:c}
    def current(label,expected=None):
        if label not in cache:cache[label]=Real(label,expected)
        if expected is not None:need(cache[label].identity["target.json"]==expected,"复用名单不符")
        return cache[label]
    modules=(batch,batch.line_pairs,batch.motion_edges,batch.motion_bands,batch.trace_lines,
             batch.corner_fade,batch.edge_skin,batch.early_marks,batch.mark_audit,batch.lens_audit,
             batch.lens_flash,batch.lens_curve,batch.hiy_low_brow,batch.outer_sweep,batch.kob_inner,
             optical_scan,screening)
    old={m:m.Real for m in modules if hasattr(m,"Real")}
    need(all(v is Real for v in old.values()),"测量入口改变")
    try:
        for m in old:m.Real=current
        yield
    finally:
        for m,v in old.items():m.Real=v
        need(pin(c.batch,c.identity)==c.identity,"复测时样本发生变化")

def measure(c,create):
    start=time.perf_counter()
    tag=c.label;folder=ROOT/tag
    batch.core(tag,create)
    batch.supplement(tag,create)
    batch.brief(optical_scan.run,tag,create)
    files=["receipt.json","pulse.receipt.json","extra.receipt.json","optical.receipt.json","edges.receipt.json",
           "bands.receipt.json","pairs.receipt.json","compare.receipt.json","native.json","focus.jsonl",
           "events.jsonl","pairs.jsonl","pulse.jsonl","motion_edges.jsonl","edge_bands.jsonl","optical.jsonl"]
    extras=read(folder/"extra.receipt.json")
    need(extras["capture"]==c.identity and pin(folder,extras["outputs"])==extras["outputs"],"专项测量源有变")
    files+=list(extras["outputs"])
    need(pin(c.batch,c.identity)==c.identity,"实采摘要已变")
    meta={"label":tag,"frames":list(c.frames),"signature":c.identity,"sources":pin(folder,files),
          "scripts":pin(HERE,DEPEND),"items":len(c.targets),"selection":c.segments,"candidate":VERSION_SHA,
          "plan":[BOOK_SHA,KUR_SHA],"calibration":tag==TEST,"packed":c.packed,
          "runtime":c.runtime,"eye_keys":[k for k in c.targets if k in KUR]}
    print(tag,"numeric",save(folder/"course.receipt.json",encode(meta,True)+"\n",create),
          round(time.perf_counter()-start,1),"s",flush=True)
def validate(tag):
    folder=ROOT/tag
    meta=read(folder/"course.receipt.json")
    need(meta["label"]==tag and meta["calibration"]==(tag==TEST) and
         meta["signature"]==pin(R/tag,meta["signature"]) and meta["candidate"]==digest(VERSION)==VERSION_SHA and
         meta["sources"]==pin(folder,meta["sources"]) and meta["scripts"]==pin(HERE,DEPEND),"批次输入或输出已变")
    return meta

def summary(create):
    groups=catalogue()
    total={};joined=[];runtime=None
    for tag in LABELS:
        meta=validate(tag)
        need(meta["selection"]==[list(e)for e in groups[tag]],"原始子批顺序")
        if runtime is None:runtime=meta["runtime"]
        need(meta["runtime"]==runtime and len(runtime)==345,"跨批资源有变")
        folder=ROOT/tag
        q=read(folder/"screening.receipt.json")
        need(q["capture"]==meta["signature"] and q["basis"]==pin(folder,q["basis"]) and
             q["scripts"]==pin(HERE,q["scripts"]) and q["output"]==digest(folder/"screening.jsonl"),"筛查版本不符")
        rows=list(records(folder/"screening.jsonl"))
        need([x["id"]for x in rows]==[s[0]for s in groups[tag]] and len(rows)==q["n"] and
           all(x["scope"]["frames"]==list(range(46,76)) and x["number"]==i and x["label"]==tag and
               x["scope"]["control"]==(x["id"]==CONTROL) and x["scope"]["kur"]==(x["id"]in KUR)
               for i,x in enumerate(rows,1)),"筛查缺行或无效帧")
        joined.extend(rows)
        total[tag]={"input":digest(folder/"course.receipt.json"),"screen":digest(folder/"screening.receipt.json"),
                    "output":q["output"],"number":len(rows),"priorities":q["counts"],"packed":meta["packed"],
                    "coverage":q["coverage"]}
    need(len(joined)==len({r["id"]for r in joined})==983 and sum(r["scope"]["control"]for r in joined)==1,"合批重复或缺漏")
    receipt={"groups":total,"candidate":VERSION_SHA,"runtime":runtime,"active":982,"static":1,"windows":len(joined)*30,
             "unique":len(joined),"scripts":pin(HERE,DEPEND),"summary":"逐帧数值筛查，不代表全部目视或成品通过。"}
    print("aggregate",save(ROOT/"course-full02"/"receipt.json",encode(receipt,True)+"\n",create))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("labels",nargs="*")
    p.add_argument("--create",action="store_true",help="只新增，已有文件必须逐字节相同")
    p.add_argument("--mode",choices=("plan","numeric","screen","run","summary"),default="run")
    a=p.parse_args()
    if a.mode=="plan":
        print([(k,len(items),(SEL/(k+".json")).is_file(),(R/k/"result.json").is_file())for k,items in catalogue().items()])
    elif a.mode=="summary":summary(a.create)
    else:
        need(a.labels and len(a.labels)==len(set(a.labels)) and set(a.labels)<=set(LABELS)|{TEST},"请指定已闭合的四批标签或 43 号校准组")
        for tag in a.labels:
            c=Course(tag)
            with one_capture(c):
                if a.mode in ("run","numeric"):measure(c,a.create)
                if a.mode in ("run","screen"):
                    from course_screen import final
                    final(c,validate(tag),a.create)
            del c
