"""Batch audit of closed alternate visits. Matching events never approve picture/audio identity."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from catalog import HERE, read, digest
from supply import make_jobs, load_take, BASE, output, require

FIELDS={
    "action":("command","service","inline"),
    "dialogue":("source_voice","voice_path"),
    "dialogue_page":("page","pages"),
    "dialogue_fully_visible":("text_sha256","glyphs","page","pages"),
    "line_complete":("pages",),
    "choice_confirm":("row","option_id","text_sha256"),
    "age_confirm":("planned_resume","protected_voice_active"),
    "movie_begin":("movie_id",),
    "audio_start":("channel","lane","path"),
    "audio_end":("channel","lane","path"),
    "chapter_card":("automatic",),
}


def stamp(obj):
    return sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def evidence(take,node):
    folder,receipt,_=take
    rows=[s for s in receipt["terminal"]["segments"] if s["id"]==node]
    require(len(rows)==1,"未找到唯一场界 "+node)
    a,b=rows[0]["start_frame"],rows[0]["end_frame_exclusive"]
    timeline=folder/"timeline.jsonl"
    require(digest(timeline)==receipt["timeline_sha256"],"时间轴摘要变化")
    events=[]
    counts=Counter()
    with timeline.open("r",encoding="utf-8-sig") as f:
        for line in f:
            row=json.loads(line)
            typ=row["event"]
            if typ not in FIELDS or not a<=row["frame"]<b:
                continue
            ref=row.get("reference",{})
            source=[ref.get(k,"") for k in ("source","scene","step")]
            fields=[row.get(k) for k in FIELDS[typ]]
            events.append((row["frame"]-a,typ,source,fields))
            counts[typ]+=1
    require(events,"无可判读事件")
    return dict(take=str(folder),master=receipt["capture_sha256"],timeline=receipt["timeline_sha256"],
                start=a,end=b,count=counts,sequence=stamp([e[1:] for e in events]),timed=stamp([b-a,events])),events


def compare(a,b):
    if a[0]["sequence"]!=b[0]["sequence"]:
        reason="源事件不同，保留两次取件"
        timed=False
    elif a[0]["timed"]!=b[0]["timed"]:
        reason="源事件顺序一致，时序不同，需核对音画"
        timed=True
    else:
        return dict(reason="事件及时序一致，仍需核对音画")
    for i in range(max(len(a[1]),len(b[1]))):
        pair=[x[1][i] if i<len(x[1]) else None for x in (a,b)]
        if None in pair or (pair[0] if timed else pair[0][1:])!=(pair[1] if timed else pair[1][1:]):
            return dict(reason=reason,first_difference=i,frames=[x[0] if x else None for x in pair],
                        actions=[x[1:3] if x else None for x in pair])
    return dict(reason=reason,durations=[x[0]["end"]-x[0]["start"] for x in (a,b)])


def batch(inputs, out, *, cleared_batch=None):
    require(out.resolve()==out and out.is_relative_to(BASE) and out!=BASE,"报告目录须位于 J1")
    out.mkdir(exist_ok=True,parents=True)
    cat=read(HERE/"catalog.json")
    jobs=make_jobs(cat)
    if cleared_batch is not None:
        import cleared
        require(cleared_batch==cleared.BATCH,'Unknown cleared batch')
        jobs=cleared.reduce_jobs(jobs,cat)
        overlays=cleared.dialogue(cat)
    owners={d:j["id"] for j in jobs.values() for d in j["delivers"]}
    takes={}
    for item in inputs:
        k,v=load_take(Path(item),jobs,cat)
        require(k not in takes,"重复成功录次 "+k)
        if cleared_batch is not None:
            cleared.validate_take(Path(item),jobs[k],v,cat,overlays)
        takes[k]=v
    pairs=[]
    for job_id in sorted(takes):
        j=jobs[job_id]
        for pair in j["expected_scenes"]:
            n=":".join(pair)
            canonical=cat["nodes"][n]["id"]
            baseline=j.get("compare_with",owners.get(canonical))
            if baseline==job_id:
                continue
            record=dict(source=n,chapter=canonical,job=job_id,baseline=baseline,verified_identical=False)
            if not baseline:
                record["reason"]="个人线预卷，仅核前驱"
            elif baseline not in takes:
                record["reason"]="等待基准章同版录次"
            else:
                try:
                    a=evidence(takes[baseline],n)
                    b=evidence(takes[job_id],n)
                    record.update(compare(a,b),original=a[0],alternate=b[0])
                except (OSError,ValueError,KeyError) as exc:
                    record["reason"]="证据不足 "+str(exc)
            pairs.append(record)
    summary=Counter(x["reason"] for x in pairs)
    report=dict(review_only=True,scope="台词分页、语音标识、原动作、原菜单及相对时间。未比较最终像素及实际混音。",
                closed_takes=len(takes),counts=summary,pairs=pairs)
    return output(out,report),report


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--takes",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--cleared-batch")
    args=p.parse_args()
    name,report=batch(read(args.takes),args.out.absolute(),cleared_batch=args.cleared_batch)
    print(name,report["counts"])

