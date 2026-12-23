"""Inspect redundant published MP4s. Default read-only. No OGV operations are supported."""
import argparse
from collections import Counter
from contextlib import ExitStack
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import re
import stat
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"r04"))
from recover_encoded import closed_encoder
from run import PROD, OUT, SPILL, G, dependencies, free, ident, read, require
from reclaim import checked_handle, kernel
from media_path import capture_path, _chain, _plain

BATCH = "ab24b7941c64"
FOLDERS = {v: p / ("批次-"+BATCH) for v,p in (("X", OUT), ("E", SPILL))}
ERRORS = (OSError, RuntimeError, KeyError, TypeError, ValueError, IndexError, AttributeError)
UNBOUND = object()


def plain(path):
    require(path.is_absolute() and path.resolve()==path and _chain(path.parent)
            and _plain(path,leaf=True), "缺失、重解析或多重链接 " + str(path))


def pinned(path, stack):
    """Deny replacement and writes during an offline decision. Never pin live files for dry runs."""
    plain(path)
    if stack is None:
        return path.open("rb")
    handle = kernel.CreateFileW(str(path),0x80000000,1,None,3,0x00200000,None)
    if handle == W.HANDLE(-1).value:
        raise C.WinError(C.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY|os.O_BINARY)
    except BaseException:
        kernel.CloseHandle(handle)
        raise
    stream = stack.enter_context(os.fdopen(fd,"rb"))
    info = os.fstat(fd)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and os.path.samestat(path.stat(),info),
            "文件身份变化")
    return stream


def verify(path, stack, sha=UNBOUND, size=None, *, binary=False):
    if sha is not UNBOUND:
        require(isinstance(sha,str) and re.fullmatch("[a-f0-9]{64}",sha), "缺失或非法 SHA-256")
    stream = pinned(path,stack)
    try:
        if size is not None:
            require(type(size) is int and os.fstat(stream.fileno()).st_size==size>0, "文件长度变化")
        if binary:
            require(sha and hashlib.file_digest(stream,"sha256").hexdigest()==sha, "媒体哈希变化")
            return
        data = stream.read()
        if sha is not UNBOUND:
            require(hashlib.sha256(data).hexdigest()==sha, "证据哈希变化 " + path.name)
        return json.loads(data)
    finally:
        if stack is None:
            stream.close()


def verified_state(root, stack=None):
    state = verify(root/"state.json",stack)
    require(state["batch"]==BATCH and state["version"]==1, "非指定批次或状态版本变化")
    return state


def owned(root,state,key):
    ident(key)
    row = state["jobs"][key]
    require(row.get("owner")==BATCH and not row.get("external"), "非本批内部录次")
    name = ident(row["take"])
    require(re.fullmatch(re.escape(key)+r"-[0-9a-f]{10}",name), "非受管录次名称")
    require(not any(other.get("take")==name for k,other in state["jobs"].items() if k!=key)
            and not any(x["row"].get("take")==name for x in state.get("history",[])), "录次重复或已归档")
    take = root/"takes"/name
    require(take.resolve()==take and _chain(take), "录次目录异常")
    require(not any(row.get(field) for field in ("running","seed_blocked","invalidated_by","release_error",
            "error","failed_stage","review_error")) and not os.path.lexists(take/"STOP"), "在用或有疑点")
    return row,take


def approval(root,state,key,stack):
    row = state["jobs"][key]
    require(row["phase"]=="accepted", "尚未独立验收通过")
    require(not state.get("runtime_errors") and not state.get("retry_sources"), "计划存在待核查录次")
    review = verify(root/"reviews"/(row["take"]+".json"),stack,row["review_sha256"])
    require(review["take"]==row["take"] and review["verdict"]=="pass" and review["reviewer"].strip()
            and review["reviewer"].strip().lower() not in ("/root/queue","queue")
            and review["evidence"].strip() and review["delivery_sha256"]==row["delivery_sha256"],
            "验收与本件交付未绑定")
    clip_flag = review.get("allow_duplicate_clip_cleanup",UNBOUND)
    require(clip_flag is True or (clip_flag is UNBOUND and row.get("allow_cleanup") is True
            and review.get("allow_cleanup") is True), "未明确许可处理临时 MP4")
    todo = set(row["depends"])
    seen = set()
    while todo:
        parent = todo.pop()
        ancestor = state["jobs"][parent]
        require(parent!=key and ancestor["phase"] in ("accepted","seed")
                and ancestor.get("recorded") and not any(ancestor.get(k) for k in
                ("running","invalidated_by","seed_blocked","error","review_error")), "前驱尚未通过或已失效")
        seen.add(parent)
        todo.update(set(ancestor["depends"])-seen)


def verified_clips(root,folders,state,key,stack=None):
    """Only canonical temporary clip files enter the returned list. Hold every surviving copy on apply."""
    row,take = owned(root,state,key)
    require(row["phase"] in ("review","accepted") and row.get("recorded") is True, "未完成交付")
    require(re.fullmatch("[0-9a-f]{64}",row["sha"]), "原始工单摘要缺失")
    assignment = verify(root/"inputs"/(row["sha"]+".json"), stack,row["sha"])
    require(assignment==verify(take/"assignment.json",stack)
            and assignment["id"]==assignment["job_id"]==key and dependencies(assignment)==row["depends"]
            and assignment["delivers"], "原始工单不符或为纯前置")
    receipt = verify(take/"receipt.json",stack,row["receipt_sha256"])
    require(receipt["status"]=="recorded_review_pending" and receipt["job_id"]==key and receipt["closed"] is True
            and receipt["managed"] is True and receipt["terminal"]["all_ages"] is True
            and receipt["terminal"]["code"]==0 and not receipt.get("forced_stop"), "未封闭成功录次")
    master = capture_path(take,receipt)
    require(str(master)==row["capture_path"] and receipt.get("capture_volume","X")==row["capture_volume"],
            "母带路径变化")
    verify(master,stack,receipt["capture_sha256"],receipt["capture_bytes"],binary=True)
    report = verify(take/"encode.json",stack,row["encode_sha256"])
    proof = verify(take/"production.json",stack,report["production_sha256"])
    require(report["ok"] is True and not report.get("failures") and proof["closed"] is True
            and report["pck"]==assignment["release_pck_sha256"]==receipt["package"]["Wingless.pck"]
            and proof["runtime_receipt_sha256"]==row["receipt_sha256"]
            and proof["capture_sha256"]==report["master_sha256"]==receipt["capture_sha256"],"编码凭证不符")
    require(verify(take/"job.json",stack,proof["job_sha256"])["job_id"]==key, "实际任务不符")
    require(verify(take/"terminal.json",stack,receipt["terminal_sha256"])==receipt["terminal"], "终点变化")
    verify(take/"desktop.json",stack,receipt["desktop_sha256"])
    verify(take/"timeline.jsonl",stack,receipt["timeline_sha256"],binary=True)
    verify(take/"engine.log",stack,proof["engine_log_sha256"],binary=True)
    folder = folders[row["volume"]]
    marker = pinned(folder/"batch.id",stack)
    try:
        require(marker.read()==BATCH.encode(), "交付批次标记不符")
    finally:
        if stack is None:
            marker.close()
    dest = folder/take.name
    delivery = verify(dest/"delivery.json",stack,row["delivery_sha256"])
    require(delivery==row["delivery"] and delivery["take"]==take.name
            and delivery["encode_sha256"]==row["encode_sha256"], "交付目录或回执不符")
    ids = [ident(x["id"]) for x in report["segments"]]
    require(len(ids)==len(set(ids)) and sorted(ids)==sorted(assignment["delivers"])
            and len(ids)==len(delivery["segments"])==len(proof["segments"])
            and row["size"]==sum(x["bytes"] for x in report["segments"]), "章节集合不符")
    index = verify(root/"delivery-index.json",stack)
    matches = [entry for entry in index if entry.get("take")==take.name or entry.get("job")==key]
    require(len(matches)==len(ids), "交付索引缺项或存在重复引用")
    clips = []
    for seg,output,part in zip(report["segments"],delivery["segments"],proof["segments"]):
        name,sha,size = seg["id"],seg["sha256"],seg["bytes"]
        directory = take/"segments"/name
        clip = directory/"clip.mp4"
        require(seg["path"]==clip.relative_to(take).as_posix()
                and all(v==output[k] for k,v in seg.items() if k!="path")
                and seg["audio_samples"]==seg["frames"]*800>0, "章节哈希或帧数变化")
        filename = output["path"]
        require(Path(filename).name==filename and filename.endswith(".mp4") and not os.path.isreserved(filename)
                and filename.startswith(name+" "), "交付文件名异常")
        require(any(m["job"]==key and m["take"]==take.name and m["id"]==name
                    and m["path"]==str(dest/filename) and m["sha256"]==sha and m["bytes"]==size
                    and (row["phase"]=="review" or m["state"]=="通过") for m in matches),
                "交付索引未确认现有成片")
        verify(dest/filename,stack,sha,size,binary=True)
        qa = verify(directory/"qa.json",stack,seg["qa_sha256"])
        detail = verify(directory/"encode.json",stack)
        require(qa["qualified"] is True and qa["clip_sha256"]==sha and detail["ok"] is True
                and detail["sha256"]==sha and detail["qa_sha256"]==seg["qa_sha256"]
                and detail["production_sha256"]==report["production_sha256"] and detail["path"]==seg["path"]
                and all(part[k]==detail["segment"][k]==seg[k] for k in ("id","kind","start_frame","end_frame_exclusive")),
                "章节验片证据不符")
        if os.path.lexists(clip):
            plain(clip)
            if stack is None:
                verify(clip,None,sha,size,binary=True)
            clips.append((clip,sha,size))
    return clips


def summary(root,folders):
    state = verified_state(root)
    entries,ignored = [],Counter()
    any_running = any(row.get("running") for row in state["jobs"].values())
    for key,row in state["jobs"].items():
        if not row.get("take"):
            ignored["尚无录次"] += 1
            continue
        if row.get("external") or row.get("owner")!=BATCH:
            ignored["外部或非本批"] += 1
            continue
        if row.get("running"):
            ignored["在途"] += 1
            continue
        item = dict(job=key,take=row["take"],phase=row["phase"],duplicate_bytes=0,approved_bytes=0)
        entries.append(item)
        try:
            if row["phase"]=="seed":
                _,take = owned(root,state,key)
                receipt = verify(take/"receipt.json",None,row["receipt_sha256"])
                item["retained_master_bytes"] = capture_path(take,receipt).stat().st_size
                item["reason"] = "纯前置缺独立同内容成片，保留母带和档案"
                continue
            if row.get("released_bytes"):
                item["reason"] = "原队列已回收"
                continue
            clips = verified_clips(root,folders,state,key)
            require(verified_state(root)["jobs"].get(key)==row, "核验期间任务变化")
            item.update(duplicate_bytes=sum(size for _,_,size in clips),delivery_sha256=row["delivery_sha256"],
                        clips=[str(path) for path,_,_ in clips])
            if not clips:
                item["reason"] = "无剩余重复片"
                continue
            approval(root,state,key,None)
            item.update(approved_bytes=item["duplicate_bytes"],reason="复核通过，仍需停机独占")
        except ERRORS as exc:
            item["reason"] = str(exc)
    pending = [row for row in state["jobs"].values() if row["phase"]=="capture"
               and not row.get("running") and not row.get("invalidated_by")]
    # Next-task gross thresholds only. Other controllers, encoders and reservations are not free space.
    scratch = max((7*G + row["seconds"]*1_200_000 for row in pending), default=0)
    overflow = max((max(12*G, row["cap"]+6*G) for row in pending), default=0)
    return dict(batch=BATCH,mode="dry-run",running=any_running,ignored=dict(ignored),
                queued_worst_case_spill_gib=dict(X=round(scratch/G,3),E=round(overflow/G,3)),
                execution="须停机并重新独占核对。仅限通过验收的临时 MP4，母带一律保留",
                duplicate_bytes=sum(x["duplicate_bytes"] for x in entries),
                approved_bytes=sum(x["approved_bytes"] for x in entries),released_bytes=0,
                retained_seed_bytes=sum(x.get("retained_master_bytes",0) for x in entries),
                free_gib={v:round(free(path)/G,2) for v,path in folders.items()},jobs=entries)


def locked_plan(stack,root,folders,key,delivery_sha):
    """Acquire existing controller and encoder locks; never create files or edit queue state."""
    control = root/"controller.lock"
    plain(control)
    handle = stack.enter_context(control.open("rb"))
    msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
    state = verified_state(root,stack)
    require(not any(row.get("running") for row in state["jobs"].values()),"主队列仍有未结录次")
    row,take = owned(root,state,key)
    require(row["delivery_sha256"]==delivery_sha,"指定的交付摘要已变化")
    approval(root,state,key,stack)
    plain(take/"encode.lock")
    stack.enter_context(closed_encoder(take))
    clips = verified_clips(root,folders,state,key,stack)
    ready = []
    for path,sha,size in clips:
        require(path.name=="clip.mp4" and path.parents[2]==take and path.parent.parent.name=="segments",
                "只允许本录次章节临时片")
        handle = checked_handle(stack,path,sha,size)
        require(handle is not None,"候选片已被移走")
        ready.append((path,handle,size))
    require(not os.path.lexists(take/"STOP"), "本录次被标记停止")
    return ready


def release(key,delivery_sha):
    # This is the sole disposition call. No caller-supplied root, filename or master path.
    with ExitStack() as stack:
        ready = locked_plan(stack,PROD,FOLDERS,key,delivery_sha)
        for _,handle,_ in ready:
            flag = W.BOOL(1)
            if not kernel.SetFileInformationByHandle(handle,4,C.byref(flag),C.sizeof(flag)):
                raise C.WinError(C.get_last_error())
    require(not any(os.path.lexists(path) for path,_,_ in ready), "临时片仍存在，需重新核对")
    return dict(mode="apply",batch=BATCH,job=key,delivery_sha256=delivery_sha,
                released_bytes=sum(size for _,_,size in ready),clips=[str(p) for p,_,_ in ready])


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--apply",action="store_true")
    parser.add_argument("--batch",choices=[BATCH])
    parser.add_argument("--job")
    parser.add_argument("--delivery-sha256")
    args = parser.parse_args()
    if args.apply:
        require(args.batch==BATCH and args.job and re.fullmatch("[0-9a-f]{64}",args.delivery_sha256 or ""),
                "需显式指定批次、任务及交付摘要")
        result = release(ident(args.job),args.delivery_sha256)
    else:
        require(not (args.job or args.batch or args.delivery_sha256), "只读核算无需额外参数")
        result = summary(PROD,FOLDERS)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=="__main__":
    try:
        main()
    except ERRORS as exc:
        print("暂停，复核后重跑只读核算："+str(exc),file=sys.stderr)
        sys.exit(2)

