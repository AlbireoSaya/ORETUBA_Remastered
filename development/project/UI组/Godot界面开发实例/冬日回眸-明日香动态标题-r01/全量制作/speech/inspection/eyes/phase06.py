"""核对 05→06 实拍差异。只比较同一目标、视口、取景和正片中的眼带。"""
from pathlib import Path
from collections import Counter
import numpy as np
from audit import read,write,encode,digest,need,OUT,PHASES
from sequence import Series
from revisit import glints
import argparse

def run(check):
    older=Series("eyes05",False)
    c=Series("eyes06",False)
    folder=OUT/"trials/eyes06"
    visit=read(folder/"viewed.json")
    need(c.identity["landmarks.jsonl"]==visit["landmarks_sha256"] and visit["label"]==c.label,"目视登记")
    extra=set(c.records)-set(older.records)
    need(extra<=visit["states"].keys() and len(extra)==9 and len(c.records)==156,"增量")
    entries=[]
    changes=Counter()
    for i,k in enumerate(c.records,1):
        states=visit["states"].get(k,[])
        need(all(s in {"t%04d"%f for f in PHASES[:5]} for s in states),"登记无实拍")
        item={"id":k,"number":i,"directly_viewed":states}
        if k in older.records:
            fields={}
            for t in PHASES[:5]:
                a=older.records[k][t][1]["eyes"]
                b=c.records[k][t][1]["eyes"]
                need(all(a[z]==b[z] for z in ("sha256","parts","recipe_id","center","scale","roi","anchors","blink","gaze")),k+" 原件、定位或相位")
                p=older.array(a)
                q=c.array(b)
                if np.array_equal(p,q):continue
                delta=np.max(np.abs(p.astype(np.int16)-q.astype(np.int16)),axis=-1)
                fields[t]=[int(np.sum(delta>0)),int(np.sum(delta>14)),int(delta.max())]
                changes[t]+=1
            item["differences"]=fields
            if 850 in fields:
                need("t0850" in states and "t0925" in states,k+" 未目视重要增量")
        else:
            need("t0850" in states and "t0925" in states,k+" 未看新增姿势")
        entries.append(item)
    need(set(visit["states"])<=c.records.keys(),"登记不在现场")
    need(not set(changes)-{850,925},"非眨眼时刻变化")
    need(visit["directly_viewed"]==sum(bool(r["directly_viewed"]) for r in entries) and
         visit["individual_windows"]==sum(len(r["directly_viewed"]) for r in entries),"登记数不符")
    info={"script":digest(Path(__file__)),"marks":{s.label:s.intact()["captured"] for s in (c,older)},
          "viewer":digest(folder/"viewed.json"),"difference_counts":dict(changes),"entries":entries,"glints":glints(c)}
    print(dict(changes),visit["directly_viewed"],visit["individual_windows"])
    print(write(folder/"delta.json",encode(info,True)+"\n",check))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    run(p.parse_args().check)
