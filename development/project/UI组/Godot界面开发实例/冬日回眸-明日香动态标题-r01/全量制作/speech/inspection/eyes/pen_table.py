from pen_delta import *
def run(create):
    r=read(ROOT64/"receipt.json")
    need(digest(ROOT64/"delta.jsonl")==r["data"]and pin(HERE,r["sources"])==r["sources"],"原笔签名")
    out=list(records(ROOT64/"delta.jsonl"))
    axes=(49,50,51,66,67,68)
    rows=[["图号","画面侧","原位隔缝63","原位隔缝64","原位暗笔63","原位暗笔64","双层灰63","双层灰64","被测原高","上段峰值63","上段峰值64","峰值起帧","实际源x","上段强起帧63","上段强起帧64","下段强起帧63","下段强起帧64","相对墨高最大差63","相对墨高最大差64","64差异起帧","51及67竖笔64","原位高光63","原位高光64"]]
    stats=Counter()
    def pick(s):return ",".join(map(str,s))
    def best(v):return max(v,key=lambda a:abs(a[0]),default=(0,None,None))
    for q in out:
        for e in q["eyes"]:
            if not e.get("active"):continue
            gaps=[pick(v['gap']['width']for v in a)for a in e["pen"]]
            dark=[pick(v['old']['width']for v in a)for a in e["pen"]]
            tint=[pick(v['px']for v in a['dual'])for a in e["transitions"]]
            top=[];height=[];phases={"upper":[],"lower":[]}
            for j,m in enumerate(e["motion"]):
                rows0=[s for s in m["steps"]if s["from"]in axes]
                top.append(best((s["upper"]["relative"],s["from"],s["upper"]["source_x"])for s in rows0 if s["upper"]))
                height.append(best((s["height_change"],s["from"])for s in rows0 if s["height_change"]is not None))
                for u in phases:
                    phases[u].append(pick(s["from"]for s in rows0 if s[u]and s[u]["strong"]))
                    stats[u+str(63+j)]+=int(bool(phases[u][-1]))
                stats["gap"+str(63+j)]+=int(max(v["gap"]["width"]for v in e["pen"][j])>=4)
            rows.append([q["id"],"右"if e["side"]else"左",*gaps,*dark,*tint,e["motion"][1]["h"],top[0][0],*top[1],
                         *phases["upper"],*phases["lower"],height[0][0],*height[1],e["vertical"],e["baseline"][1],e["white"]])
    need(len(rows)-1==r["active_eyes"]==61 and all(len(t)==len(rows[0])for t in rows),"活跃眼范围")
    content="\ufeff"+"\r\n".join("\t".join(map(str,v))for v in rows)+"\r\n"
    a=save(ROOT64/"原笔与孔径.tsv",content,create)
    sig={"table":a,"eyes":61,"frames":list(F),"critical":list(axes),"parent":digest(ROOT64/"receipt.json"),
         "script":digest(HERE/"pen_table.py"),"counts":dict(stats),"notes":"前六组依次为50、51、67、68，单位为屏幕列。两段位移和相邻墨高差对每列原高归一。向下或变高为正。强移动不能直接判成异常。"}
    print(save(ROOT64/"table.json",encode(sig,True)+"\n",create),stats)
if __name__=="__main__":
    a=argparse.ArgumentParser()
    a.add_argument("--create",action="store_true")
    run(a.parse_args().create)
