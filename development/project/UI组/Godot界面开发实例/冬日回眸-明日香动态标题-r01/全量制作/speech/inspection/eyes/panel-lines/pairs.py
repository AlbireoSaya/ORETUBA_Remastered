"""将面板锚点带入双笔量化，记录 120 分母相邻时点和按键路径。"""
from check import Panel,Native,need,pin,digest,IDS,E,read,encode,save,OUT,argparse,PANEL
from line_pairs import detect,TOOLS
import json

def run(label,create=False):
    c=Panel(label);dest=OUT/"panel"/label
    receipt=read(dest/"receipt.json")
    need(receipt["identity"]==c.identity and receipt["inputs"]==pin(E,receipt["inputs"]),"面板原窗复验变化")
    series=[("natural",list(range(1,60)),[1,2,3,4,5,59]),
           ("resume_b",list(range(62,99)),[96,97,98]),("live_b",list(range(100,156)),[100,152,153,154,155])]
    body=[];high=[];fingerprints=[]
    with Native(c) as ar:
        for k in IDS:
            for branch,ts,op in series:
                for i in range(len(c.profiles[k]["facial"]["eyes"])):
                    row=detect(c,k,i,ar,ts,op)
                    for kind,d in row["stats"].items():
                        if not d["peak"]:continue
                        p=d["peak"];t=p["frame"]
                        p["input"],p["step"],p["tick120"]=c.timing[k][t]
                        p["frame60"]=p["tick120"]/2
                        if kind in ("new_lower","old_lower","extra_while_shut") and p["length"]>=6 and p["width_fraction"]>=.15:
                            high.append([k,i,branch,kind,p["step"],p["tick120"],p["length"],p["line"]])
                    body.append({"id":k,"path":branch,"samples":[c.timing[k][t] for t in ts],"detail":row})
            a=c.records[k]
            # Both B commands must produce a genuine closure within the
            # public input flow, independently of the reference eyelid curve.
            natural=[a[t][1]["blink"] for t in range(1,60)]
            resumed=[a[t][1]["blink"] for t in range(62,99)]
            manual=[a[t][1]["blink"] for t in range(100,156)]
            need(natural[0]==manual[0]==resumed[-1]==natural[-1]==manual[-1]==0.0,"睁眼起止")
            need(min(max(v) for v in [natural,resumed,manual])>.9999,"缺少真闭相")
            need(a[61][1]["eye_sha256"]==a[62][1]["eye_sha256"]!=a[60][1]["eye_sha256"],"暂停 B 无视觉响应")
            need(a[0][1]["original"] and a[0][1]["t"]==a[1][1]["t"] and not a[1][1]["original"],"F2 对照无效")
            for name,seq in [("natural",natural),("resume",resumed),("manual",manual)]:
                rising=[i for i in range(1,len(seq)) if seq[i-1]<.5<=seq[i]]
                falling=[i for i in range(1,len(seq)) if seq[i-1]>=.5>seq[i]]
                need(len(rising)==int(name!="resume") and len(falling)==1,"开合方向或次数")
                fingerprints.append([k,name,len(seq),rising,falling])
    need(len(body)==45 and len(fingerprints)==24,"面板眼数")
    p=save(dest/"pairs.jsonl","".join(encode(q)+"\n" for q in body),create)
    result={"label":label,"basis":digest(dest/"receipt.json"),"output":p,"screen_matches":16,"blinks":fingerprints,
         "checked":"natural, paused B hold and resume, unpaused B","candidates":high,
         "width_min_px":6,"min_fraction":.15,"scripts":pin(E,TOOLS+["panel-lines/pairs.py","panel-lines/check.py"])}
    sha=save(dest/"pairs.receipt.json",encode(result,True)+"\n",create)
    print(label,sha,len(high))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("label");p.add_argument("--create",action="store_true")
    a=p.parse_args();run(a.label,a.create)
