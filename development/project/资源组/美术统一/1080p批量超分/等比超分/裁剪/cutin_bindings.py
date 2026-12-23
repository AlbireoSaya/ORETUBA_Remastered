"""Admit separately proven fullscreen uses. Layer texture ownership stays in the cut-in lane."""
import hashlib
from pathlib import Path
from framing import HERE, REVIEW, read_rows
from PIL import Image

GEOMETRY = HERE.parent / "切入/geometry.jsonl"
BINDING_JOURNAL = HERE / "切入全屏成品回执.jsonl"


def render_fullscreen_bindings(masters,problems,render_frame,archive_stale,atomic_lines):
    references={r["job_id"]:r for r in read_rows(REVIEW/"切入旧构图参考_停用.jsonl")}
    old={r["delivery_id"]:r for r in read_rows(BINDING_JOURNAL)} if BINDING_JOURNAL.exists() else {}
    active={}
    if GEOMETRY.exists():
        by_id={r["job_id"]:r for r in read_rows(GEOMETRY)}
    else:
        by_id={}
    for job_id, row in by_id.items():
        if job_id not in references or job_id not in masters:
            continue
        geometry=row.get("geometry",row)
        if geometry.get("display_role") not in ("fullscreen","multi"):
            continue
        frame=references[job_id]
        for binding in geometry.get("bindings",[]):
            if binding.get("display_role")!="fullscreen" or not binding.get("crop_authorized"):
                continue
            try:
                use=binding["binding_id"]
                if not use or not binding.get("source_key") or not binding.get("evidence") or not binding.get("native_stage_size") or not binding.get("native_rect"):
                    raise ValueError("全屏绑定尚缺来源、舞台矩形或原作用途证据")
                record=masters[job_id]
                if geometry["display_role"]=="multi":
                    path=Path(binding["fullscreen_master_path"])
                    identity=binding["fullscreen_master_sha256"]
                    with Image.open(path) as image:
                        size=list(image.size)
                    record=dict(record,master_path=str(path),master_sha256=identity,master_size=size)
                uid=job_id+"__use-"+hashlib.sha256((str(use)+"|"+binding["source_key"]).encode()).hexdigest()[:16]
                viewport=binding.get("source_viewport")
                if viewport and list(viewport)!=[0,0,*frame["source_size"]]:
                    raise ValueError("实际原作子视口需按该镜头单独选框")
                active[uid]=(frame,record,binding)
            except (ValueError,OSError,KeyError,TypeError) as err:
                problems.append(dict(job_id=job_id,binding_id=binding.get("binding_id"),reason=str(err)))
    removed=[r for key,r in old.items() if key not in active or not Path(r["master_path"]).is_file()]
    archive_stale(old,removed,"切入用途绑定撤回",BINDING_JOURNAL)
    for uid,(frame,record,binding) in active.items():
        try:
            result=render_frame(uid,frame,record,old.get(uid,{}))
            if result:
                old[uid]=dict(result,binding_id=binding["binding_id"],binding_source_key=binding["source_key"],
                              native_stage_size=binding["native_stage_size"],native_rect=binding["native_rect"],
                              binding_evidence=binding["evidence"],display_role="fullscreen")
                atomic_lines(BINDING_JOURNAL,old.values())
        except (ValueError,OSError,KeyError,TypeError) as err:
            problems.append(dict(job_id=frame["job_id"],binding_id=binding["binding_id"],reason=str(err)))
    if not BINDING_JOURNAL.exists():
        atomic_lines(BINDING_JOURNAL,[])

