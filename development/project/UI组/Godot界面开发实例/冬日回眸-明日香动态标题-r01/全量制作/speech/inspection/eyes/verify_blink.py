"""核实自然眨眼的渲染记录、逐帧读数、直接查看登记和结论属于同一批。"""
import argparse,re
from pathlib import Path
import contextlib,io
from audit import PROBE,H,OUT,need,read,digest,encode
from sequence import NATURAL,FRAMES
import blink_events,natural_data,check_trajectories

HERE=PROBE.parent

def review(label):
    need(re.fullmatch(r"blink[0-9]{2}[a-z]?",label),"自然批次")
    folder=OUT/"natural"/label
    src=H/"release"/label
    evidence=read(folder/"receipt.json")
    need(evidence["batch"]==label and evidence["mode"]=="natural","阶段不匹配")
    need(evidence["frames"]==evidence["states"]==480 and evidence["moving_eyes"]==30,"实拍数")
    need(evidence["fixed"]==["portrait:aki01k"] and tuple(read(src/"target.json"))==NATURAL,"代表项或固定表情")
    need(all(digest(src/p)==h for p,h in evidence["captured"].items()),"实拍内容变化")
    need(all(digest(HERE/p)==h for p,h in evidence["sources"].items()),"脚本变化")
    need(evidence["rows_sha256"]==digest(folder/"series.jsonl") and evidence["trajectory_sha256"]==digest(folder/"逐帧.tsv"),"逐项测量表变化")
    need(len((folder/"逐帧.tsv").read_bytes().splitlines())==961,"逐眼表行数")
    events=read(folder/"events.json")
    need(events["receipt"]==digest(folder/"receipt.json") and events["script"]==digest(HERE/"blink_events.py"),"事件摘要")
    need([k["id"] for k in events["pairs"]]==list(NATURAL),"事件 ID 不符")
    views=read(folder/"viewed.json")
    seen={k:set() for k in NATURAL}
    for x in views:
        need(x["label"]==label and x["metadataSHA256"]==evidence["captured"]["landmarks.jsonl"],"查看批次")
        need(x["id"] in seen and x["zoom"] in (1,2,3) and re.fullmatch("[a-fA-F0-9]{64}",x["pngSHA256"]),"查看页登记")
        seen[x["id"]].update(x["frames"])
    need(all(v==set(FRAMES) for v in seen.values()),"有未登记时刻")
    report=HERE/("自然眨眼-"+label+".md")
    doc=report.read_text("utf8")
    need(all(k in doc for k in NATURAL),"结论需覆盖每项原 ID")
    reference={}
    if label=="blink01":
        other=H/"release/parts03/launch.json"
        launch=read(src/"launch.json")["before"]
        need(digest(other)=="98a97142a685ecd88705b33a12d857623f663c22817c9a044336a13c078e68a1"
             and read(other)["before"]==launch and len(launch)==345,"全员运行版本已变")
        reference={"other":"parts03","launch":digest(other),"common":len(launch)}
    scripts=(*evidence["sources"],"verify_blink.py","natural_data.py","blink_events.py","check_trajectories.py",report.name)
    files=("events.json","series.jsonl","receipt.json","逐帧.tsv","viewed.json")
    return {"batch":label,"phase":list(FRAMES),"actual":evidence["captured"],"helpers":evidence["helpers"],"reference":reference,
            "capture_files":{p:digest(folder/p) for p in files},
            "local_files":{p:digest(HERE/p) for p in scripts},"tests":check_trajectories.test(),
            "directly_observed":sum(len(t) for t in seen.values()),"runtime":evidence["runtime"]}

def compare(data,label):
    need(re.fullmatch(r"parts[0-9]{2}[a-z]?",label),"对照批次")
    actual=read(H/"release"/label/"launch.json")["before"]
    diff=[k for k,h in data["runtime"].items() if actual.get(k)!=h]
    print(label,"所列运行时差异",diff)
    return diff

def run(label,freeze,recompute,other):
    info=review(label)
    path=HERE/(label+".freeze.json")
    if recompute:
        with contextlib.redirect_stdout(io.StringIO()):
            natural_data.data(label,True)
            blink_events.run(label,True)
        need(review(label)==info,"重算时资料变化")
    b=(encode(info,True)+"\n").encode("utf8")
    if freeze:
        with path.open("xb") as out:out.write(b)
    need(path.read_bytes()==b,"签名与实物不合")
    print(label,"签名",digest(path),"重算",recompute)
    if other:compare(info,other)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("label")
    p.add_argument("--freeze",action="store_true")
    p.add_argument("--recompute",action="store_true")
    p.add_argument("--compare")
    args=p.parse_args()
    run(args.label,args.freeze,args.recompute,args.compare)
