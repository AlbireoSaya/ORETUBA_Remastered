"""全员复测批次的固定证据复验。检查已记录文件，按需从只读实机采集重算。"""
import re,argparse,contextlib,io,json
from audit import H,OUT,PROBE,read,encode,need,digest,PHASES
from transitions import DROPS
from cheek import WITNESSES
from pathlib import Path
import revisit,phase06,fringe,guide,transitions,check_cheek

HERE=PROBE.parent
INITIAL="8356a7366ba968a8a0e95aad4f1b56ae4b5c82bea30654bfbdd04640687cce79"
STEPS="6efd4acf009d2a8169bb32b837e3fffcb382a6fddb0667ec56614a3a056868e1"

def hashset(root,names):
    for s in names:
        need((root/s).resolve().is_relative_to(root.resolve()),"应为目录内部文件")
    return {s:digest(root/s) for s in names}

def proof(label):
    need(re.fullmatch(r"parts[0-9]{2}[a-z]?",label),"批次名")
    base=OUT/"revisit"/label
    trial=OUT/"trials"
    orig=OUT/"parts02"
    summary=read(base/"summary.json")
    sources=summary["sources"]
    need(digest(HERE/"parts02.freeze.json")==INITIAL and digest(HERE/"samples01-05.freeze.json")==STEPS,"引用批次不同")
    need(sources==hashset(HERE,sources),"脚本摘要")
    need(summary["batch"]==label and summary["portraits"]==1667 and summary["frames"]==8335 and summary["states"]==10002,"全员覆盖")
    need(summary["signals"]["闭眼多道深线"]["before"]==391,"初次多道深线基数")
    need(summary["rows"]==hashset(base,summary["rows"]),"对照表摘要")
    need(summary["side"]["early_sha256"]==digest(base/"controls.json"),"控制项摘要")
    need(summary["inputs"]==hashset(orig,summary["inputs"]),"初轮原表摘要")
    initial=read(HERE/"parts02.freeze.json")["work"]
    for name,value in summary["inputs"].items():
        need([h for p,h in initial.items() if p.endswith("/parts02/"+name)]==[value],"初轮表对应")
    f=summary["version"]
    need(re.fullmatch(r"wide[0-9]{2}[a-z]?|project",f),"版本名称")
    candidate=H/"renderer/eyes"/f if f!="project" else HERE.parents[1]/"project/motion/faces"
    need(summary["admission"]==hashset(candidate,summary["admission"]),"实机候选文件变化")
    for a in ("eyes06",label):
        rec=read(trial/a/"receipt.json") if a=="eyes06" else summary
        captured=rec["captured"]
        need(captured==hashset(H/"release"/a,captured),"实拍文件变化 "+a)
        view=read(trial/a/"viewed.json")
        need(view["label"]==a and view["landmarks_sha256"]==captured["landmarks.jsonl"],"目视摘要 "+a)
        need(len(view["states"])==view["directly_viewed"] and
             sum(map(len,view["states"].values()))==view["individual_windows"],"登记计数 "+a)
        if a=="eyes06":
            need(rec["rows_sha256"]==digest(trial/a/"series.jsonl") and
                 read(trial/a/"delta.json")["difference_counts"]=={"850":30,"925":115},"候选六版本")
            continue
        records=revisit.load(base/"measurements.jsonl")
        need(len(records)==1667 and view["states"].keys()<=records.keys(),"完整 ID")
        for k,phases in view["states"].items():
            need(phases and sorted(set(phases))==phases and set(phases)<={"t%04d"%t for t in PHASES[:5]},"时点")
        covered=set(DROPS)|{"portrait:"+k for k in WITNESSES}
        need(all("t0925" in view["states"].get(k,[]) for k in covered),"未直接查看泪或颊部")
    return {"batch":label,"candidate":f,"source":hashset(HERE,[*sources,"verify_revisit.py","phase06.py","check_cheek.py",
             "parts02.freeze.json","samples01-05.freeze.json","全员复测-"+label+".md"]),
        "baseline":summary["inputs"],"earlier":hashset(trial/"eyes06",["receipt.json","series.jsonl","viewed.json",
             "delta.json","guide.json","fringe.json","check_cheek.json"]),
        "present":hashset(base,["summary.json","controls.json",*summary["rows"]]),
        "direct_view":digest(trial/label/"viewed.json"),"original":summary["captured"],
        "viewed":view["directly_viewed"],"windows":view["individual_windows"]}

def run(label,freeze,compute):
    data=proof(label)
    saved=HERE/(label+".freeze.json")
    if compute:
        with contextlib.redirect_stdout(io.StringIO()):
            transitions.run("eyes06",False,True)
            guide.run("eyes06","wide06",True)
            fringe.run("eyes06","wide06",True)
            check_cheek.run("eyes06",True)
            phase06.run(True)
            revisit.run(label,data["candidate"],True)
        need(proof(label)==data,"复查期间输入变化")
    s=(encode(data,True)+"\n").encode("utf8")
    if freeze:
        with saved.open("xb") as f:f.write(s)
    need(saved.read_bytes()==s,"摘要漂移")
    print(label,"复算",compute,"清单",digest(saved),"直接查看",data["viewed"],data["windows"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("label")
    p.add_argument("--freeze",action="store_true")
    p.add_argument("--recompute",action="store_true")
    a=p.parse_args()
    run(a.label,a.freeze,a.recompute)
