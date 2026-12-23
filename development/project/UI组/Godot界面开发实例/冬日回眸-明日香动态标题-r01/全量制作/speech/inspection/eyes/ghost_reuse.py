"""按同一采集窗口与眼位复用已签测量。仅在全部 30 个真实窗口相同且对应标定不变时跳过计算。"""
from ghost_scan import *
from ghost_strands import track_extra
from ghost_transition import transitions
from hashlib import sha256
def identity(c,k):
    frames=[]
    for t in T:
        a=c.records[k][t][1]["eyes"]
        frames.append([{n:v for n,v in a.items()if n!="offset"},sha256(c.array(a).tobytes()).hexdigest()])
    fields=[k,c.ref[k],c.profiles[k]["facial"]["eyes"],c.runtime["motion/portraits/index.json"],
            c.runtime["motion/asset_map.json"],frames]
    return sha256(encode(fields).encode("utf-8")).hexdigest()
def prior(tag,stash):
    c=Real(tag);d=OUTDIR/tag
    m=read(d/"receipt.json")
    need(c.identity==m["capture"]and pin(HERE,m["scripts"])==m["scripts"]and m["sha"]==digest(d/"readings.jsonl"),"主测身份")
    pins=pin(d,["receipt.json","strands.receipt.json","transitions.receipt.json"])
    for kind,script in [("strands","ghost_strands.py"),("transitions","ghost_transition.py")]:
        sig=read(d/(kind+".receipt.json"))
        need(sig["prior"]==pins["receipt.json"]and sig["data"]==digest(d/(kind+".jsonl"))and sig["script"]==digest(HERE/script),"补测身份")
    for k,a,b,z in zip(c.targets,records(d/"readings.jsonl"),records(d/"strands.jsonl"),records(d/"transitions.jsonl"),strict=True):
        need(k==a["id"]==b["id"]==z["id"],"原测图号")
        stash[identity(c,k)]=(tag,a["number"],a["eyes"],b["eyes"],z["eyes"])
    return pins
def measure(tag,stash,links,create):
    c=Real(tag);d=OUTDIR/tag;results=[];extra=[];trans=[];reuse=[]
    need(read(R/tag/"target.json")==c.targets and list(c.frames)==T,"时间码")
    with Native(c)as archive:
        for n,k in enumerate(c.targets,1):
            key=identity(c,k)
            if key in stash:
                base,old,eyes,b,z=stash[key]
            else:
                base=None;old=None;eyes=[];b=[];z=[]
                for j,e in enumerate(c.profiles[k]["facial"]["eyes"]):
                    v=inspect(c,k,j,probe(c,archive,k,j))
                    eyes.append(v);b.append(track_extra(c,k,j,v));z.append(transitions(c,k,j,v))
            head={"id":k,"number":n,"label":tag}
            results.append({**head,"actor":c.rows[k]["actor"],"donor":c.ref[k],"eyes":eyes,
                     "frames":T,"moving":bool(c.records[k][46][1]["eyes"]["blink_eyes"])})
            extra.append({**head,"eyes":b});trans.append({**head,"eyes":z})
            reuse.append({**head,"key":key,"from_label":base,"from_number":old})
            stash[key]=(tag,n,eyes,b,z)
        origin=archive.inputs
    need(pin(c.batch,c.identity)==c.identity,"输入变更")
    def output(path,data):
        return save(d/path,"".join(encode(v)+"\n"for v in data),create)
    body={"label":tag,"capture":c.identity,"basis":{"native":origin,"prior":links,
          "reuse":output("reuse.jsonl",reuse)},"scripts":pin(HERE,(*TAGS,"ghost_reuse.py","ghost_strands.py","ghost_transition.py")),
          "n":len(results),"screens":c.n_screens,"eyes":sum(len(v["eyes"])for v in results),
          "unknown":sum(not e["valid"]for q in results for e in q["eyes"]),"packed":c.packed,
          "scope":"与原主测同口径。仅同图号、供体、眼标定、原画档索引与30帧眼窗元数据（偏移除外）、RGB 全部相同，才复用同一量测结果。每行在 reuse.jsonl 标来源。",
          "sha":output("readings.jsonl",results)}
    primary=save(d/"receipt.json",encode(body,True)+"\n",create)
    for kind,script,rows in [("strands","ghost_strands.py",extra),("transitions","ghost_transition.py",trans)]:
        m=read(OUTDIR/"blinkwide54"/(kind+".receipt.json"))
        meta={k:v for k,v in m.items()if k in ("definition","frames","corners")}
        meta.update({"prior":primary,"script":digest(HERE/script),"n":len(rows),"data":output(kind+".jsonl",rows)})
        save(d/(kind+".receipt.json"),encode(meta,True)+"\n",create)
    print(tag,len(results),sum(bool(v["from_label"])for v in reuse),primary,flush=True)
    return pin(d,["receipt.json","strands.receipt.json","transitions.receipt.json"])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("labels",nargs="+")
    p.add_argument("--prior",nargs="+",required=True);p.add_argument("--create",action="store_true")
    a=p.parse_args()
    need(all(re.fullmatch(r"blinkwide\d{2}[a-z]?",t)for t in a.labels+a.prior)and len(set(a.labels+a.prior))==len(a.labels+a.prior),"批次名")
    stash={};links={t:prior(t,stash)for t in a.prior}
    for t in a.labels:links[t]=measure(t,stash,dict(links),a.create)
