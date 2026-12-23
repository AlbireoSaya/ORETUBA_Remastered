"""自然眨眼四相实拍。临时全员批与成品复用偏移均按原始标定和审签身份检查。"""
import json,re,argparse
from collections import defaultdict,Counter
import numpy as np
from audit import Capture, PROBE, H, P, OUT, digest, read, need, encode, active, askey
from sequence import NATURAL, FRAMES, Series, check_motion, validate, wrong_inputs
from wide_sequence import Group, save, pin, HERE
from transitions import HERE_SCRIPTS, DROPS
from eye_tips import QUAD, eye_row, summarize
from inspect_pixels import sample,rnd

SEL=H/"release/selections"
ALL="0048ce885822bacdfd71ef782cfce34030d4b5678390f94f994881e61ac06814"
PRIMARY="ff1b14fcb7d932ee8b69525b015871a826686bd1d396b21476e41c849ed3b3a1"
EXTRA="8dd90ab74165b503460fa9229e4e277e7d10a0c87fe291cf78372e0640fb6c39"
INPUTS={"marks":"landmarks.jsonl","rgb":"eyes.rgb","actual":"actual.json","launch":"launch.json","result":"result.json"}
SCRIPTS=[*HERE_SCRIPTS,"wide_sequence.py","eye_tips.py","sweep.py","blink_events.py","check_trajectories.py"]

def group(tag,peers=()):
    need(re.fullmatch(r"blink(?:wide)?(?:\d{2}[a-z]?|final[A-Za-z0-9_-]*)",tag),"自然组名")
    if tag=="blinkwide01":
        from wide_sequence import DEFAULT
        return Group(tag,H/"eyes_audit/natural-plan01/selection/check-01.json",DEFAULT,peers)
    opts={"blinkwide06":"8f74e81a7ea92703dbdd747760deff7e5dfc568ecac2eea6eeb90befd66e2ea1"}
    return Group(tag,SEL/(tag+".json"),opts.get(tag,EXTRA if tag.startswith("blinkwide") else PRIMARY),peers)

def population(profiles):
    keys=[k for k,p in profiles.items() if any(active(e) and e["blink"] for e in p["facial"]["eyes"])]
    eyes=sum(active(e) and e["blink"] for k in keys for e in profiles[k]["facial"]["eyes"])
    need(len(keys)==973 and eyes==1884,"预期眨眼范围变化")
    return set(keys)

class Sparse(Capture):
    def __init__(self,label,linked=False):
        need(re.fullmatch(r"parts\d{2}[a-z]?" if linked else r"blinksweep\d{2}[a-z]?",label),"批次名")
        self.label=label+("/intermediate" if linked else "")
        self.natural=True
        root=H/"release"/label
        self.batch=src=H/"release"/self.label
        self.index=probe=read(src/"probe.json")
        self.trace=track=probe["details"]["naturaleyes"]
        term,actual,launch=[read(root/(k+".json")) for k in ("result","actual","launch")]
        cases=set(actual["case"].split(","))
        if linked:
            need({"landmarks","intermediate"}<=cases and track==read(root/"probe.json")["details"]["intermediate"],"补拍与主记录不符")
        else:need({"landmarks","naturaleyes","target","critical"}==cases,"非独立四相")
        need(set(probe["details"])=={"naturaleyes"} and probe["window"]==[1440,1080] and
             not probe["errors"] and track["ok"] and not track["failures"] and not track["saved"],"探针或窗口")
        done=term["terminal"]
        need(not term["errors"] and done["returncode"]==0 and done["cleanup_ok"] and
             not done["timed_out"] and term["source_unchanged"] and launch["before"]==term["after"],"退出或写回")
        self.identity={**pin(src,("landmarks.jsonl","eyes.rgb","probe.json","target.json")),
                       **pin(root,("actual.json","result.json","launch.json"))}
        need(self.identity["landmarks.jsonl"]==track["marks"] and track.get("rgb",self.identity["eyes.rgb"])==self.identity["eyes.rgb"],"实拍摘要")
        if not linked:need(ALL==self.identity["target.json"]==digest(SEL/(label+".json")),"全员原始清单不匹配")
        self.runtime=assets=launch["before"]
        self.helpers={k:v for k,v in actual["helpers"].items() if k in ("tests/landmarks.gd","tests/opening.gd","inspection/eyes/inspector.gd")}
        need(self.helpers["inspection/eyes/inspector.gd"]==digest(PROBE),"眼部探针版本")
        need(all(assets[k]==v for k,v in actual["overlay"]["overlay"].items()),"实机覆盖对象")
        for k in ("motion/catalog/index.json","motion/portraits/index.json","motion.gd"):
            need(assets[k]==digest(P.parent/"project"/k),k+" 版本")
        need(assets["motion.gd"]=="f2f8d5781d270f0e912e0f28fb4e1adc167afd010c96841cf69debdba1237c31","时序版本")
        self.rows=rows=askey(read(P.parent/"project/motion/catalog/index.json")["portraits"])
        self.profiles=profiles=askey(read(P.parent/"project/motion/portraits/index.json")["portraits"])
        self.targets=order=read(src/"target.json")
        need(rows.keys()==profiles.keys() and len(rows)==1667 and len(order)==len(set(order))==track["count"],"入选范围")
        self.required=population(profiles)
        skip=set(read(src/"reuse.json")) if linked else set()
        need(set(order)==self.required-skip and len(order)==(958 if linked else 973),"眨眼清单与原始标定不一致")
        self.calibration=assets["motion/portraits/index.json"]
        validate(QUAD,track["phases"],True)
        self.rgb=src/"eyes.rgb";self.marks=src/"landmarks.jsonl"
        self.images=np.memmap(self.rgb,mode="r",dtype=np.uint8)
        self.bytes=self.rgb.stat().st_size
        self.records=records=defaultdict(dict)
        self.ref={}
        self.n_frames=self.n_screens=off=0
        with self.marks.open(encoding="utf8") as handle:
            for j,line in enumerate(handle):
                n,i=divmod(j,len(QUAD))
                need(n<len(order),"意外的额外取样")
                k=order[n];r=json.loads(line);a=r["eyes"];f=r["face"];t=QUAD[i]
                row=rows[k];profile=profiles[k]
                need(k==r["id"]==a["id"] and row["eligible"] is True and profile["eligible"] is True,"立绘资格或次序")
                need(a["ready"] and a["available"] and a["ok"] and r["mode"]=="dynamic" and r["ready"],"眼窗状态")
                need(abs(r["t"]-t/60)<1e-7 and a["phase"]=="t%04d"%round(t*1000/60) and t not in records[k],"相位")
                need(all(r[q]==a[q]==row.get(q,"") for q in ("sha256","recipe_id")) and
                     [p["sha256"] for p in row.get("parts",[])]==a["parts"]==r["parts"] and
                     bool(a["sha256"])!=bool(a["recipe_id"]) and bool(a["parts"])==bool(a["recipe_id"]),"画面身份")
                need(a["source_size"]==r["size"]==row["size"]==profile["body"]["size"],"原始画幅")
                eyes=profile["facial"]["eyes"]
                nb=sum(bool(e["blink"]) for e in eyes if active(e))
                ng=sum(bool(e["gaze"]) for e in eyes if active(e))
                need((a["blink_eyes"],a["gaze_eyes"])==(f.get("blink_eyes",0),f.get("gaze_eyes",0))==(nb,ng) and nb>0,"眼部开关")
                need(not f.get("mouth",0) and not f.get("speech",0) and abs(a["blink"]-f.get("blink",0))<1e-6,"非独立眨眼")
                check_motion(a["blink"],nb,r["t"])
                if not ng:need(not any(a["gaze"]),"视线须保持")
                ref=f.get("closed_source","")
                need(ref==self.ref.setdefault(k,ref),"段内换源")
                if ref:
                    need(ref in rows and rows[ref]["eligible"] and rows[ref]["actor_id"]==row["actor_id"] and
                         not any(active(e) for e in profiles[ref]["facial"]["eyes"]),"闭眼原件")
                x,y,w,h=a["roi"]
                need(a["landmarks"]==len(eyes)==len(a["anchors"]) and all(0<s<3 for s in a["scale"]) and
                     0<=x<=1440-w and 0<=y<=1080-h and w==a["w"]>0 and h==a["h"]>0,"取景矩形或锚点")
                need(a["offset"]==off and a["bytes"]==w*h*3 and off+a["bytes"]<=self.bytes,"像素范围")
                off+=a["bytes"];self.n_frames+=1;self.n_screens+=1
                records[k][t]=(j+1,r)
        need(off==self.bytes and self.n_screens==track["gpu_frames"]==4*len(order) and list(records)==order and
             all(tuple(d)==QUAD for d in records.values()),"画面覆盖")

def bind(table,by_source,expected):
    need(tuple(table["frames"])==QUAD and set(table["source"])==set(by_source),"补拍索引")
    result={}
    for tag,c in by_source.items():
        for key,name in INPUTS.items():need(table["source"][tag][key]==c.identity[name],"补拍来源指纹 "+tag+" "+key)
    for d in table["items"]:
        k=d["id"];tag=d["tag"];c=by_source[tag]
        need(k in expected and k in c.records and k not in result,"复用 ID")
        rows=[]
        for t in QUAD:
            number,r=c.records[k][t];a=r["eyes"]
            rows.append([t,number-1,a["offset"],a["bytes"]])
        need(rows==d["rows"],"相位、偏移或字节数不符 "+k)
        result[k]=c
    need(result.keys()==expected and len(result)==973,"四相总数")
    return result

def overlap(c,other):
    change={k:[other.runtime.get(k),c.runtime.get(k)] for k in set(c.runtime)|set(other.runtime) if c.runtime.get(k)!=other.runtime.get(k)}
    if change:
        need(c.label=="blinksweep01" and other.label in ("blink13","blinkwide06") and
             change=={"motion/gateway/sheet.gd":["36ac45ff1b3081188592a9add8b970b5725e08db989783d5d8a0a9813c70ce66",
             "572dca4b4e7f92701cfce20ed2df3049c19a04500833aaa59f2c2c9d049bc4f2"]},"资材或启动文件变化")
    unequal=[];diffmeta=[];n=0
    for k in other.targets:
        if k not in c.required:continue
        need(k in c.records and c.ref[k]==other.ref[k],"清单或闭眼原件差异")
        for t in QUAD:
            a=c.records[k][t][1]["eyes"];b=other.records[k][t][1]["eyes"]
            if any(a[z]!=b[z] for z in a if z not in ("offset",)):diffmeta.append([k,t])
            if not np.array_equal(c.array(a),other.array(b)):unequal.append([k,t])
            n+=1
    need(n>0,"对照无交集")
    return {"count":n,"different_pixels":unequal,"different_metadata":diffmeta,"other_runtime_delta":change}

def controls(c,k,i,ref,rf):
    # 用原图归一化坐标把眼线末端对到同一眼睛，约 1.8% 眼宽。所有值均来自实际拍到的画面。
    e=c.profiles[k]["facial"]["eyes"][i]
    l,t,w,h=e["rect"]
    u,v=np.meshgrid(np.linspace(-.12,1.12,69),np.linspace(.14,1.25,57))
    def at(cam,f):
        a,valid=sample(cam,k,f,i,l+u*w,t+v*h)
        return .3*a[...,0]+.6*a[...,1]+.1*a[...,2],valid
    first,m1=at(ref,rf[0]);last,m2=at(ref,rf[1])
    mask=m1&m2&(v>=.51)&((u<.23)|(u>.77))
    out=[]
    for f in QUAD:
        a,m=at(c,f);valid=mask&m
        need(valid.sum()>.95*mask.size*.31,(k,i,"内外眼角有效面积不足"))
        out.append({"f":f,"both_light_now_dark":int((valid&(first>173)&(last>173)&(a<111)).sum()),
                    "both_dark_now_light":int((valid&(first<111)&(last<111)&(a>173)).sum()),
                    "mad_half":rnd(np.mean(np.abs(a-first)[valid])),"mad_closed":rnd(np.mean(np.abs(a-last)[valid]))})
    return {"reference":ref.label,"phases":list(rf),"indices":[ref.records[k][f][0] for f in rf],"observed":out}

def build(records,ref):
    rows=[]
    for n,(k,c) in enumerate(records.items(),1):
        item={"number":n,"id":k,"source":c.label,"closed_source":c.ref[k],"lines":[c.records[k][f][0] for f in QUAD],"eyes":[]}
        for i,e in enumerate(c.profiles[k]["facial"]["eyes"]):
            if not (active(e) and e["blink"]):continue
            data=eye_row(c,k,i)
            if k in ref:
                other,rf=ref[k]
                need(c.ref[k]==other.ref[k],k+" 参照原件不同")
                data["comparison"]=controls(c,k,i,other,rf)
            item["eyes"].append(data)
        rows.append(item)
    return rows

def run(args):
    final=bool(args.final)
    c=Sparse(args.label,final)
    refs={};evidence={};overlaps={};extra={}
    if c.label=="blinksweep01":
        f=SEL/"blinksweep01.inputs.json"
        need(digest(f)=="c4da01fca16440271d3a0c7b74dbfa2840b70639d854cfba1a6cdef16e80a44e","试采预注册表")
        cfg=read(f)
        need(cfg["source"]==c.runtime and cfg["selection"]==ALL and tuple(cfg["frames"])==QUAD,"试采版本或范围")
        extra[f.name]=digest(f)
    if final:
        need(not args.link,"成品四相使用指定索引")
        base=Series(args.label,False);peer=group(args.final)
        need(c.runtime==peer.runtime==read(base.batch/"launch.json")["before"],"成品启动版本不一致")
        need(set(base.targets)==set(c.rows) and set(peer.targets)&c.required==c.required-set(c.targets),"最终补拍 ID")
        need(c.calibration==base.calibration==peer.calibration,"标定不匹配")
        table=read(c.batch/"index.json")
        records=bind(table,{c.label:c,peer.label:peer},c.required)
        refs={k:(base,(850,925)) for k in c.required}
        evidence={base.label:base.identity,peer.label:peer.identity}
        extra=pin(c.batch,("reuse.json","index.json"))
    else:
        records={k:c for k in c.targets}
        for tag in args.link:
            peer=group(tag)
            overlaps[tag]=overlap(c,peer)
            diff={k for name in ("different_pixels","different_metadata") for k,t in overlaps[tag][name]}
            refs.update({k:(peer,(51,56)) for k in peer.targets if k in c.required and k not in diff})
            evidence[tag]=peer.identity
    rows=build(records,refs)
    metrics=summarize(rows)
    need(metrics["moving_eyes"]==1884 and len(rows)==973,"四相眼数")
    checked=[(k,e) for k in rows for e in k["eyes"] if "comparison" in e]
    if checked:
        def strongest(t):
            return sorted(([d[t],k["id"],e["side"],d["f"]] for k,e in checked for d in e["comparison"]["observed"]),reverse=True)[:15]
        metrics.update({"strongest_extra_ink":strongest("both_light_now_dark"),"strongest_missing_ink":strongest("both_dark_now_light")})
    metrics.update({"shots":len(rows)*4,"references":len(refs),"reference_eyes":len(checked),
        "sources":dict(Counter(r["source"] for r in rows)),"actors":len({c.rows[k]["actor_id"] for k in records}),
        "tear_pairs":sum(k in DROPS for k in records),"clipped":[k for k,cam in records.items() if any(cam.records[k][f][1]["eyes"]["clipped"] for f in QUAD)]})
    need(pin(c.batch,("landmarks.jsonl","eyes.rgb"))=={k:c.identity[k] for k in ("landmarks.jsonl","eyes.rgb")},"读取中源变化")
    folder=OUT/"four"/args.label
    sha=save(folder/"per-id.jsonl","".join(encode(x)+"\n" for x in rows),args.create)
    rec={"batch":args.label,"final_index":final,"shots":list(QUAD),"summary":metrics,"inputs":c.identity,"comparisons":evidence,
         "other":extra,"overlap":overlaps,"scripts":pin(HERE,SCRIPTS),"comparison_frames":["t0850","t0925"] if final else [51,56],
         "negative_time_checks":wrong_inputs(),"per_id":sha}
    value=save(folder/"receipt.json",encode(rec,True)+"\n",args.create)
    print(encode({k:v for k,v in metrics.items() if not k.startswith("strongest")}));print("receipt",value)
    if args.freeze or args.review:
        proof={"batch":args.label,"receipt":value,"series":sha,"protocol":digest(HERE/("自然四相-"+args.label+".md"))}
        print("freeze",save(HERE/(args.label+".four.freeze.json"),encode(proof,True)+"\n",args.freeze))
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("label");ap.add_argument("--link",nargs="*",default=[]);ap.add_argument("--final")
    mode=ap.add_mutually_exclusive_group()
    for k in ("create","freeze","review"):mode.add_argument("--"+k,action="store_true")
    run(ap.parse_args())
