"""把本次实包、输入清单、签字采集分组和检视证据绑定。仅处理已闭合批次。"""
import argparse
from collections import Counter,defaultdict
from statistics import median
from course_capture import catalogue,LABELS,COUNTS,VERSION_SHA,BOOK_SHA,SEL,R,H,OUT,HERE,need,read,digest,pin
from line_capture import encode
from course_suite import validate
from line_pass import KUR,CONTROL,records
from wide_sequence import save
from course_screen import FR,ROOT
MASTER=SEL/"all-eyes.inputs.json"
STAGE=R/"build01/staged.json"
MASTER_SHA="d4e12cee8f11846cf9d831779a137669576e881048e42540545ac08fe674e3c0"
STAGE_SHA="51fe4abb8a99ff6d97a4825f24404cbe6e2332e5ba47bc95ea4dc2c70d662b54"
PACK="ddd6963293bdcf8175a59e4c5f228180835c3d272798fc1bf2b5451e54c32685"
MANDATORY=ROOT/"course-calibration01/mandatory.jsonl"
MANDATORY_SHA="273b047e3d23d1b850736be480a7083c0fc307d1819135e1b4dcd22a43f58ab9"
DEST=ROOT/"packed-audit01"

def batches():
    need(digest(MASTER)==MASTER_SHA and digest(STAGE)==STAGE_SHA and digest(MANDATORY)==MANDATORY_SHA,"实包基准")
    planned=catalogue()
    master=read(MASTER);stage=read(STAGE)
    need(master["frames"]==30 and master["basis"]==BOOK_SHA and master["includes_kur"] and
        set(master["courses"])==set(LABELS)and stage["pack"]==PACK and len(stage["source"])==345,"总清单")
    linked={}
    for tag,segs in LABELS.items():
        m=master["courses"][tag];keys=read(SEL/(tag+".json"))
        need(m["count"]==len(keys) and m["sha256"]==digest(SEL/(tag+".json")) and
             m["inputs"]==digest(SEL/(tag+".inputs.json")),"总清单批次 "+tag)
        need([s["name"]for s in m["segments"]]==list(segs),"切分名")
        cfg=read(SEL/(tag+".inputs.json"))
        need(cfg["selection"]==m["sha256"] and cfg["frames"]==30 and cfg["source"]==stage["source"],"采集预置")
        start=0
        for name,s in zip(segs,m["segments"],strict=True):
            p=SEL/(name+".inputs.json");seq=read(SEL/(name+".json"))
            need(digest(p)==master["signed"][name] and read(p)["selection"]==s["sha256"]==digest(SEL/(name+".json"))and
                 s["count"]==len(seq)and s["id0"]==start and s["line0"]==start*30 and keys[start:start+len(seq)]==seq,"段偏移 "+name)
            start+=len(seq)
        need(start==len(keys),"分段不完整")
        linked[tag]=(m,cfg)
    for row in records(MANDATORY):
        need(tuple(planned[row["label"]][row["number"]-1])==(row["id"],row["segment"],row["segment_number"]),"人工旧项回指")
    return linked,stage

def preflight(tag):
    linked,stage=batches()
    m,cfg=linked[tag]
    raw=R/tag
    matrix=R/"reports"/(tag+"-matrix.json")
    proof=read(raw/"pack-read.json")
    actual=read(raw/"actual.json")
    probe=read(raw/"probe.json")
    need("packed"in actual["case"].split(",") and probe["packed"] and
        proof["receipt"]==STAGE_SHA and proof["sha256"]==PACK and proof["assets"]==stage["assets"],"未使用该实包")
    launch=read(raw/"launch.json");res=read(raw/"result.json")
    need(cfg["source"]==launch["before"]==res["after"] and not res["errors"] and res["source_unchanged"],"运行文件变化")
    helpers=actual["helpers"]
    need(cfg["eyes"]==helpers["inspection/eyes/inspector.gd"] and cfg["viewer"]==helpers["tests/landmarks.gd"],"实机探针版本")
    mtx=read(matrix);trace=probe["details"]["naturaleyes"]
    need(mtx["tag"]==tag and mtx["selection"]==digest(raw/"target.json")==m["sha256"] and
         mtx["items"]==m["count"] and mtx["gpu"]==mtx["records"]==m["count"]*30 and
         trace["gpu_frames"]==mtx["records"] and len(mtx["phases"])==30 and
         all(abs(t-f/60)<1e-7 for f,t in zip(FR,mtx["phases"],strict=True)),"实机矩阵")
    return {"label":tag,"master":MASTER_SHA,"stage":STAGE_SHA,"pack":PACK,"candidate":VERSION_SHA,
            "assets":proof["assets"],"actual_pack_read":digest(raw/"pack-read.json"),"selection":m,
            "matrix":digest(matrix),"n":m["count"],"records":mtx["records"],"marks":mtx["marks"],"rgb":mtx["rgb"]}

def family(s):
    if "收窄" in s or "虹膜" in s:return "眼睛开合时机"
    if "镜片"in s or "瞳底"in s:return "镜片与瞳孔边界"
    if "上边"in s or "下边"in s:return "上下沿位移"
    if "下笔"in s or "副笔"in s or "睫"in s or "暗笔"in s:return "眼睫重线及分段"
    if "暗针"in s or "亮隙"in s or "孤立"in s:return "亮暗碎点"
    if "角"in s or "发缘"in s:return "眼角或发梢变色"
    return "明暗直边与色带"
def rate(row,sig):
    if row["scope"]["control"]:return "静态对照"
    kind,side=sig["type"],sig["side"];a=set(sig["frames"])
    if row["id"]=="portrait:hiy_c13x"and side==1 and kind in ("合眼副笔","新增下笔"):
        return "原眉对照"
    def also(others):
        return any(t["type"]in others and side==t["side"] and a.intersection(t["frames"])for t in row["items"])
    if kind=="提前收窄" or kind=="闭合仍见原虹膜" or (kind=="早段虹膜骤失" and also({"提前收窄"})):
        return "开合异常候选"
    if kind in ("新增下笔","旧下睫","合眼副笔"):
        early=a&{49,50,51,69,70,71}
        if sig["unit"]>=.21 or any(f+1 in early for f in early):
            return "实线间隙候选"
    if kind=="中央下边突跳"and sig["unit"]>=.45 and sig["px"]>=5 and ({52,53}<=a or {64,65}<=a):
        return "下缘时序候选"
    if kind in ("镜片前发亮碎点","镜片上方瞬亮") and sig["score"]>=1:return "前发亮隙候选"
    if kind=="睫线分叉" and also({"分离副笔","新增下笔","旧下睫"}) and sig["score"]>=1:return "睫线分叉候选"
    return "分层取样"

def run(tag,create):
    receipt=preflight(tag);raw=R/tag;folder=ROOT/tag
    screen=read(folder/"screening.receipt.json")
    layer=validate(tag)
    need(layer["packed"] and screen["capture"]==layer["signature"] and
         screen["basis"]==pin(folder,screen["basis"]) and pin(HERE,screen["scripts"])==screen["scripts"]and
         screen["output"]==digest(folder/"screening.jsonl") and screen["marks"]==receipt["marks"] and
         screen["rgb"]==receipt["rgb"]and screen["n"]==receipt["n"],"实包、测量和筛查不一致")
    rows=list(records(folder/"screening.jsonl"));eyes=list(records(folder/"events.jsonl"))
    mandatory=defaultdict(list)
    for t in records(MANDATORY):
        if t["label"]==tag:mandatory[t["id"]].append(t)
    groups=defaultdict(list);explicit=[];hits=Counter()
    danger=set()
    for i,(r,ev,key) in enumerate(zip(rows,eyes,read(raw/"target.json"),strict=True),1):
        need(r["id"]==ev["id"]==key and i==r["number"]==ev["number"] and
             r["source"]==list(range((i-1)*30+1,i*30+1))and r["scope"]["frames"]==FR and
             r["scope"]["control"]==(key==CONTROL)and r["scope"]["kur"]==(key in KUR),"实包图号及采样顺序")
        stem={"label":tag,"number":i,"id":key,"actor":ev["actor"],"priority":r["priority"]}
        if key in mandatory:
            explicit.extend([{**stem,"side":q["side"],"frames":q["frames"],"prior":q["prior"]}for q in mandatory[key]])
        for t in r["items"]:
            status=rate(r,t);hot=t["score"]>=1
            special=status.endswith("候选")
            if special:danger.add(key)
            name=family(t["type"])
            row={**stem,"group":name,"selection":status,"hot":hot,"evidence":t["source"],
                 "type":t["type"],"side":t["side"],"frames":t["frames"],"peak":t["peak"],
                 "score":t["score"],"px":t["px"],"relative":t["unit"],"screen":t["screen"]}
            groups[(name,status)].append(row)
            if hot:hits[t["type"]]+=1
    report=[]
    for (name,status),events in sorted(groups.items()):
        events.sort(key=lambda e:(-e["score"],e["number"],e["side"]))
        distinct={(r["id"],r["side"],f)for r in events for f in r["frames"]}
        report.append({"group":name,"selection":status,"signals":len(events),"n":len({r["id"]for r in events}),
          "ids":sorted({r["id"]for r in events}),"eye_steps":len(distinct),"hot":len({r["id"]for r in events if r["hot"]}),
          "by_frame":dict(Counter(f for _,_,f in sorted(distinct))),"strongest":events[0]})
    need({r["id"]for r in explicit}==set(mandatory),"定向复查遗漏")
    receipt.update(numeric=digest(folder/"course.receipt.json"),screen=digest(folder/"screening.receipt.json"),
       script=digest(HERE/"course_packed.py"),prior=MANDATORY_SHA,priority=screen["counts"],coverage=screen["coverage"],
       count_specific=len(danger),specific_ids=sorted(danger),hot_types=dict(hits),mandatory_ids=sorted(mandatory),
       definition="仅按测量部位、时相及证据类型分组。跨类别和眼侧允许同图重复。候选表示复看优先级，不给自动定错或放行。")
    receipt["outputs"]={}
    for name,output in [("groups",report),("signals",[v for g in sorted(groups)for v in groups[g]]),("mandatory",explicit)]:
        path=DEST/tag/(name+".jsonl")
        receipt["outputs"][path.name]=save(path,"".join(encode(item)+"\n" for item in output),create)
    print(tag,save(DEST/tag/"receipt.json",encode(receipt,True)+"\n",create),len(danger),len(mandatory),flush=True)
def summary(create):
    batches()
    bound=ROOT/"course-full02/receipt.json";main=read(bound)
    union=set();specific=set();reserved=set();profiles=Counter();terms=defaultdict(set);selects=defaultdict(set)
    seen=Counter();totals=Counter();raw=Counter();all_rows=[];verified={}
    for tag in LABELS:
        d=DEST/tag
        a=read(d/"receipt.json");probe=preflight(tag)
        need(all(a[k]==v for k,v in probe.items()) and a["outputs"]==pin(d,a["outputs"])and
             a["script"]==digest(HERE/"course_packed.py") and a["screen"]==main["groups"][tag]["screen"] and
             a["numeric"]==main["groups"][tag]["input"]and a["candidate"]==main["candidate"],"四批复查证据")
        verified[tag]=digest(d/"receipt.json")
        keys=set(read(R/tag/"target.json"));need(not keys&union,"跨批重号");union.update(keys)
        specific.update(a["specific_ids"]);reserved.update(a["mandatory_ids"]);profiles.update(a["priority"])
        seen.update(a["coverage"]["steps"]);totals.update({k:v for k,v in a["coverage"].items()if k!="steps"})
        for s in records(d/"signals.jsonl"):
            if s["hot"]:terms[s["type"]].add(s["id"])
            if s["selection"].endswith("候选"):
                selects[s["selection"]].add(s["id"]);all_rows.append(s)
    need(len(union)==983 and len(union&KUR)==9 and CONTROL in union and totals["windows"]==29490 and
         totals["moving"]==982 and totals["control"]==1 and totals["kur"]==9 and reserved=={a["id"]for a in records(MANDATORY)},
         "合并分母不一致")
    all_rows.sort(key=lambda r:(r["selection"],-r["score"],r["label"],r["number"],r["side"]))
    joined={"script":digest(HERE/"course_packed.py"),"candidate":VERSION_SHA,"master":MASTER_SHA,
            "stage":STAGE_SHA,"package":PACK,"summary":digest(bound),"groups":verified,
            "coverage":dict(totals),"observed":dict(seen),"priority":dict(profiles),"unique":len(union),
            "strong_candidates":len(specific),"mandatory":len(reserved),"overlap":len(specific&reserved),
            "specific_by_class":{k:len(v)for k,v in selects.items()},"hot_by_type":{k:len(v)for k,v in terms.items()},
            "limits":"按图号去重统计，分组可交叠。未把数值和缺测直接转换为目视结论。"}
    joined["individual"]=save(DEST/"specific.jsonl","".join(encode(q)+"\n"for q in all_rows),create)
    print("combined",save(DEST/"receipt.json",encode(joined,True)+"\n",create),joined["priority"],
          joined["specific_by_class"],len(specific),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("labels",nargs="*");p.add_argument("--summary",action="store_true");p.add_argument("--create",action="store_true")
    a=p.parse_args()
    if a.summary:summary(a.create)
    else:
        need(a.labels and set(a.labels)<=set(LABELS),"指定已完成正式批号")
        for tag in a.labels:run(tag,a.create)
