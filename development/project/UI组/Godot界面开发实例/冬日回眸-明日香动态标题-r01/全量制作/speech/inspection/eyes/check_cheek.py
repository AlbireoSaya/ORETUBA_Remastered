"""把同一批脸颊重影的两点映射到后续实拍。只报告亮度变化，不从阈值推断整张图合格。"""
from pathlib import Path
import argparse
from sequence import Series
from audit import read,digest,need,encode,write,OUT
from inspect_pixels import rnd
from cheek import tone

def run(label,check):
    old=OUT/"trials/eyes05/cheek.json"
    need(digest(old)=="1adf7af5bb77920c72cfef018579621f6e17b5bf2e48671fd3493d3692647f5c","测点版本")
    ref=read(old)
    c=Series(label,False)
    final=[]
    missing=[]
    for r in ref["rows"]:
        k,i=r["id"],r["eye"]
        if k not in c.records:
            missing.append(k)
            continue
        _,_,w,h=c.profiles[k]["facial"]["eyes"][i]["rect"]
        entry={"id":k,"number":c.targets.index(k)+1,"eye":i,"donor":c.ref[k]}
        for what in ("added","original"):
            x,y=r[what]["point"]
            values=[tone(c,k,i,t,x,y,w,h) for t in (520,850,925,1800,3700)]
            first=r[what]["observed"]
            entry[what]={"values":values,"closed_change":rnd(values[2][0]-first[2][0]),
                     "max_open_change":rnd(max(abs(values[j][0]-first[j][0]) for j in (0,3,4)))}
        final.append(entry)
        print(k,"新增点及原点亮度变化",entry["added"]["closed_change"],entry["original"]["closed_change"],
              "新位置三通道最低亮度和邻域对比",entry["added"]["values"][2])
    need(bool(final),"本轮无共同测点")
    info={"ref":digest(old),"label":label,"script":digest(Path(__file__)),"support":digest(Path(__file__).with_name("cheek.py")),
          "captured":c.intact()["captured"],"missing":missing,"rows":final}
    print(write(OUT/"trials"/label/"check_cheek.json",encode(info,True)+"\n",check))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("label")
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    run(a.label,a.check)
