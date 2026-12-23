"""Read-only viewing evidence. Stdout only. Does not sign, queue, publish or clean."""
import argparse
import json
import sys
from collections import ChainMap
import deferred as d
from deferred import t,run,require,v,previous
from rename import open_view

PFX=v.PREFIX


def load():
    v.install()
    q=open_view()
    q.plan=v.scope()
    q.rows=ChainMap(q.rows,q.state.get("r16_repairs",{}))
    q.deferred_clips=d.list_jobs()
    q.historical=set(q.plan["jobs"])|set(q.deferred_clips)|v.p.EXTRA_HOLD
    return q


def inspect(q,key):
    row=q.rows[key]
    job=key.removeprefix(PFX)
    if key in q.deferred_clips:
        d.original(q,key,q.deferred_clips[key])
    if key.startswith(PFX):
        v.VisualQueue.check_identity(q,key,row)
        require(key in q.state["r16_repairs"] and row["repair_of"]==job,"Wrong repair registry")
    take=q.take(row)
    paths=previous.bound(q,job,row,full=True)
    receipt=t.document(take/"receipt.json",row["receipt_sha256"])
    require(receipt["job_id"]==job and receipt["status"]=="recorded_review_pending"
            and receipt["closed"] and receipt["terminal"]["all_ages"] is True
            and t.document(take/"terminal.json",receipt["terminal_sha256"])==receipt["terminal"]
            and run.digest(t.plain(take/"timeline.jsonl"))==receipt["timeline_sha256"]
            and t.document(take/"assignment.json")==t.document(q.root/"inputs"/(row["sha"]+".json"),row["sha"]),
            "Changed recording or assignment")
    if key.startswith(PFX) or row.get("clock_worker"):
        v.verify_clock(q,row)
    master=run.capture_path(take,receipt,allow_missing=True)
    if master.exists():
        require(master.stat().st_size==receipt["capture_bytes"],"Wrong retained master size")
    result=dict(batch=t.BATCH,job=job,registry_key=key,phase=row["phase"],take=str(take),
                receipt_sha256=row["receipt_sha256"],delivery_sha256=row["delivery_sha256"],
                review_sha256=row.get("review_sha256"),deferred=key in q.historical,
                retained_master=str(master) if master.exists() else None,
                reference_master_sha256=receipt["capture_sha256"],
                clock=receipt.get("capture_clock",{}).get("id"),
                events=str(take/"clock-events.jsonl") if row.get("clock_worker") else None,
                visual_hits=receipt.get("visual_events",{}).get("hits",[]),
                timeline=str(take/"timeline.jsonl"),clips=[])
    for part in row["delivery"]["segments"]:
        result["clips"].append(dict(id=part["id"],title=part["title"],path=str(paths[part["id"]]),
            sha256=part["sha256"],frames=part["frames"],start_frame=part["start_frame"],
            end_frame_exclusive=part["end_frame_exclusive"],fps=60))
    return result


def playlist(q):
    # Derive only from the current index. Never publish a pending item by inference
    # and never reuse a stale path, review, clip or duplicate segment.
    movies=t.document(q.root/"delivery-index.json")
    lines=["#EXTM3U"]
    seen=set()
    cache={}
    for m in movies:
        key=m.get("repair",m["job"])
        if key in q.historical:
            continue
        row=q.rows[key]
        if row["phase"]!="accepted":
            continue
        if key not in cache:
            cache[key]=inspect(q,key)
        record=cache[key]
        part=next(x for x in record["clips"] if x["id"]==m["id"])
        require(record["job"]==m["job"] and row["take"]==m["take"]
                and part["sha256"]==m["sha256"] and part["path"]==m["path"] and part["id"] not in seen,
                "Index and physical delivery disagree")
        seen.add(part["id"])
        title=part["title"].replace("\n"," ").replace("\r"," ")
        lines.extend([f'#EXTINF:{round(part["frames"]/60)},{title}',part["path"]])
    return "\n".join(lines)


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--job",action="append",default=[])
    group.add_argument("--playlist",action="store_true")
    args=parser.parse_args()
    q=load()
    if args.playlist:
        print(playlist(q))
    else:
        names=args.job or list(q.deferred_clips)
        require(len(set(names))==len(names),"Repeated key")
        data=[inspect(q,k) for k in names]
        print(json.dumps(dict(batch=t.BATCH,scope="evidence_only",records=data),indent=2,ensure_ascii=False))


if __name__=="__main__":
    main()

