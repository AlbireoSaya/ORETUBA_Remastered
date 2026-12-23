"""复查眼部候选一至五的输入身份、屏幕窗口和数值。默认只核对存量，--recompute 重新计算。"""
from pathlib import Path
import json,argparse,contextlib,io
from statistics import median
from audit import H,OUT,PROBE,read,encode,need,digest
from transitions import run as readings
from check_trajectories import test
import guide,fringe,cheek
HERE=PROBE.parent
PROOF=HERE/"samples01-05.freeze.json"
TABLE={"parts02":(1667,29,0,0),"eyes01":(24,24,6,18),"eyes02":(48,48,48,144),
       "eyes03":(110,110,110,260),"eyes04":(129,129,129,287),"eyes05":(147,147,68,157)}
LOCAL=("verify_samples.py","check_trajectories.py","sequence.py","transitions.py","guide.py","fringe.py","cheek.py",
       "inspector.gd","audit.py","inspect_pixels.py","tears.json","parts02.freeze.json","阶段抽查一至五.md")

def receipt(label):
    folder=OUT/"trials"/label
    proof=read(folder/"receipt.json")
    n,total,seen,windows=TABLE[label]
    need(proof["batch"]==label and proof["portraits"]==n and proof["selected"]==total,"样本数")
    need(proof["frames"]==5*n and proof["states"]==6*n and proof["window"]==[1440,1080],"实机相位")
    need(all(digest(H/"release"/label/k)==v for k,v in proof["captured"].items()),"实测文件变化 "+label)
    need(all(digest(HERE/k)==v for k,v in proof["sources"].items()),"计算器变化 "+label)
    need(digest(folder/"series.jsonl")==proof["rows_sha256"],"数据表变化 "+label)
    records=list(map(json.loads,(folder/"series.jsonl").read_bytes().splitlines()))
    by_id={r["id"]:r for r in records}
    need(len(by_id)==len(records)==total,"重复 ID "+label)
    files=["receipt.json","series.jsonl"]
    if seen:
        visit=read(folder/"viewed.json")
        need(visit["landmarks_sha256"]==proof["captured"]["landmarks.jsonl"] and visit["label"]==label,"目视索引")
        need(len(visit["states"])==visit["directly_viewed"]==seen and
             sum(map(len,visit["states"].values()))==visit["individual_windows"]==windows,"画面数")
        for k,v in visit["states"].items():
            need(k in by_id and v and sorted(set(v))==v and set(v)<=set(by_id[k]["phases"]),"不存在的眼带 "+k)
        files.append("viewed.json")
    if label in ("eyes04","eyes05"):
        g=read(folder/"guide.json")
        need(g["script"]==digest(HERE/"guide.py") and g["marks"]==proof["captured"]["landmarks.jsonl"],"引导数据")
        for k,v in g["inputs"].items():
            need(v==proof["runtime"]["motion/faces/"+k]==digest(H/"renderer/eyes"/g["version"]/k),"引导输入 "+k)
        files.append("guide.json")
    if label=="eyes05":
        f=read(folder/"fringe.json")
        need(f["coverage"]=={"ids":25,"unique_sources":11,"compare_eyes":38,"common_points":42465},"额发分母")
        need(all({"t0850","t0925"}<=set(visit["states"].get(r["id"],())) for r in f["rows"]),"遗漏额发直接查看")
        for k,v in f["inputs"].items():
            need(v==proof["runtime"]["motion/faces/"+k]==digest(H/"renderer/eyes"/f["version"]/k),"额发输入 "+k)
        spots=read(folder/"cheek.json")
        need(len(spots["rows"])==11 and all(r["id"] in visit["states"] and
             r["added"]["closed_weight"]==1 and r["original"]["closed_weight"]<=.0245 and
             abs(r["added"]["observed"][2][0]-r["added"]["donor"][0])<5 for r in spots["rows"]),"颊部双点复核")
        files.extend(["fringe.json","cheek.json"])
    values=[e["tears"]["bright"][2] for r in records for e in r["eyes"] if e["tears"]]
    return {"portraits":n,"screen_windows":5*n,"detailed":total,"viewed_ids":seen,"viewed_windows":windows,
            "tear_zones":len(values),"tear_median":round(median(values),5) if values else None,
            "landmarks":proof["captured"]["landmarks.jsonl"],"rgb":proof["captured"]["eyes.rgb"],
            "outputs":{k:digest(folder/k) for k in files}}

def run(freeze,recompute):
    if recompute:
        with contextlib.redirect_stdout(io.StringIO()):
            for label in TABLE:readings(label,False,True)
            guide.run("eyes04","wide04",True)
            guide.run("eyes05","wide05",True)
            fringe.run("eyes05","wide05",True)
            cheek.run(True)
    summary={"covered":"parts02 representatives and eyes01–05 only","formulas":test(),
       "sources":{k:digest(HERE/k) for k in LOCAL},"steps":{k:receipt(k) for k in TABLE}}
    data=encode(summary,True)+"\n"
    if freeze:
        with PROOF.open("xb") as f:f.write(data.encode("utf8"))
    need(PROOF.read_bytes()==data.encode("utf8"),"取样清单漂移")
    print("已对照",len(TABLE),"批。重算",recompute,"清单 SHA256",digest(PROOF))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--recompute",action="store_true")
    p.add_argument("--freeze",action="store_true")
    args=p.parse_args()
    run(args.freeze,args.recompute)
