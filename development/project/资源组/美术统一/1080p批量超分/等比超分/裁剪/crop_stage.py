"""Render the selected source frame from a registered, full-frame proportional master."""
from pathlib import Path
from collections import Counter
import argparse
import hashlib
import json
import math
import os
import sys
from PIL import Image
from framing import HERE, PLAN, REVIEW, groups, read_rows

sys.path.insert(0,str(HERE.parent))
from size_prompt import target_size

WIDTH, HEIGHT = 1920, 1080
WINDOWS = HERE / "窗口清单.jsonl"
JOURNAL = HERE / "成品回执.jsonl"
MASTER_LIST = HERE.parent / "masters.jsonl"


def atomic_lines(path, rows):
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    os.replace(temp, path)


def line_data(name):
    return [line.split() for line in (REVIEW / name).read_text(encoding="utf-8-sig").splitlines()
            if line.strip() and not line.startswith("#")]


def core_note(idx, kind, keep):
    notes = {
        22:"保留手中的整张印刷图，同时保留图面与边缘标识。",
        61:"纵向坐姿，保留头部和下方座位。",
        64:"纵向仰拍活动画布，保留建筑招牌和上方天空。",
        69:"保住中央广告屏完整矩形及街口人行横道。",
        70:"保住中央广告屏完整矩形及过街行人。",
        87:"截取房屋立面、屋顶与街道，主要舍去高空电线区域。",
        108:"截取校门、建筑入口与相连的地面，主要舍去上层窗户。",
        114:"保留楼顶烟囱、沿街门面和下方人物。",
        115:"保留楼顶烟囱、沿街门面和下方人物。",
        116:"保留楼顶烟囱与关闭的沿街店面。",
        121:"上下分布的画框、洗手池与坐便器需同框。",
        136:"保留林地与村落交界，裁减高空和最近处屋顶。",
        137:"使高塔顶的建筑轮廓完整位于窗口内。",
        181:"两端均有角色，保留整排人物。",
        182:"两端均有角色，保留整排人物。",
        183:"两端均有角色，保留整排人物。",
        187:"兼顾伸手人物、对手和动作方向。",
        241:"保留左右并排的两幅画。",
        395:"保留画册人物和相连排版文字。",
        407:"保留纵向镜头里的人物和手上的点心。",
        432:"完整保留斜放的照片及人物。",
        453:"保留相框和四角的人物。",
        457:"保留纵向人物与手部。",
        509:"保留漫画版面以及手持读物的人物。",
        539:"两人有明显身高差；保全纵向镜头。",
        567:"人物从左下延伸到右上，保全两端角色。",
        591:"保留面部和正对镜头张开的手掌。",
        604:"保留手中封面、镜像与人物。",
        605:"保留印刷图及其边缘。",
        608:"保留笔记本屏幕和键盘。",
        609:"保留表格行列、文字和笔。",
        610:"保留红本和右页上的文字。",
    }
    if idx in notes:
        return notes[idx]
    if keep and 189 <= idx <= 241 or keep and 295 <= idx <= 325:
        return "保留道具或印刷面的轮廓与原有信息。"
    if keep and 242 <= idx <= 254:
        return "保留原画纸张范围与角色动作。"
    if keep and 255 <= idx <= 272:
        return "保留电视机外框与屏上节目。"
    if keep and 273 <= idx <= 293:
        return "竖条角色切入，保留头部与动作。"
    if keep and 326 <= idx <= 347:
        return "保留人物面部和靠近画面边缘的原有标识。"
    if keep:
        return "主体跨越多个画边，保留原幅。"
    if kind == "background" and 62 <= idx <= 163:
        return "按照建筑、通道或场景地标在联系表的位置选框。"
    if kind == "cutin" and 273 <= idx <= 294:
        return "横向动作条，优先保留人物眼睛或表情。"
    if idx in range(164,181) or 348 <= idx <= 363:
        return "保留特效的中心和运动方向。"
    return "按代表帧中人物表情与动作选框，同机位差分沿用。"


def make_windows():
    decisions = [v for line in line_data("构图决定.txt") for v in line]
    cameras = {}
    for indices in line_data("跨编号锁框.txt"):
        lead, *others = map(int, indices)
        for i in others:
            cameras[i] = lead
    adjustments = json.loads((REVIEW / "逐帧调整.json").read_text(encoding="utf8"))
    bag = groups()
    assert len(bag) == len(decisions)
    out = []
    for idx,(key, rows) in enumerate(bag.items(),1):
        lock = cameras.get(idx,idx)
        for row in rows:
            camera_id = lock
            token,note = adjustments["groups"].get(str(lock), [decisions[lock-1],None])
            if row["job_id"] in adjustments["jobs"]:
                camera_id,token,note = adjustments["jobs"][row["job_id"]]
            w,h = row["source"]["native_canvas"]
            frac = .5 if token in ("F","N") else int(token)/10
            fit = token == "F" and w*HEIGHT != h*WIDTH
            scale = min(WIDTH/w,HEIGHT/h) if fit else max(WIDTH/w,HEIGHT/h)
            if fit:
                source = [0.,0.,float(w),float(h)]
                dw,dh = round(w*scale),round(h*scale)
                px,py = (WIDTH-dw)//2,(HEIGHT-dh)//2
                stage = [px,py,px+dw,py+dh]
            else:
                cw,ch = min(w,WIDTH/scale),min(h,HEIGHT/scale)
                x,y = frac*(w-cw),frac*(h-ch)
                source = [x,y,x+cw,y+ch]
                stage = [0,0,WIDTH,HEIGHT]
            out.append(dict(job_id=row["job_id"], source_name=row["source"]["name"],
                            source_key=row["source"]["key"],source_rgba_sha256=row["source"]["rgba_sha256"],
                            kind=row["queue_kind"],roles=row["art_roles"],group=key,group_id=idx,lock_id=str(camera_id),
                            source_size=[w,h],source_box=[round(a,8) for a in source],
                            stage_box=stage,source_to_stage_scale=scale,
                            mode="contain" if fit else "native_16x9" if w*HEIGHT==h*WIDTH else "crop",
                            offset_fraction=frac,core=note or core_note(idx,row["queue_kind"],fit),
                            legacy_local_handoff=row["legacy_local"]))
    # Cut-ins have per-use stage semantics. An old 16:9 proposal only records a historical preview.
    cutin_candidates=[r for r in out if r["kind"]=="cutin"]
    atomic_lines(REVIEW/"切入旧构图参考_停用.jsonl",cutin_candidates)
    out=[r for r in out if r["kind"]!="cutin"]
    atomic_lines(WINDOWS,out)
    atomic_lines(HERE / "完整保留例外.jsonl",[r for r in out if r["mode"]=="contain"])
    # Keep BG state patches on precisely the same stage transform as their base.
    index = {r["job_id"]:r for r in out}
    mapped = []
    for patch in read_rows(PLAN / "组件排单.jsonl"):
        if patch["art_roles"] != ["background"]:
            continue
        win = index.get(patch.get("depends_on_master_job"))
        if not win:
            continue
        rect = patch["geometry"]["native_rect"]
        sx,sy,ex,ey = win["source_box"]
        if not (sx <= rect[0] <= rect[2] <= ex and sy <= rect[1] <= rect[3] <= ey):
            raise ValueError((patch["job_id"],rect,win["source_box"]))
        scale = win["source_to_stage_scale"]
        px,py = win["stage_box"][:2]
        actual = [(v - (sx,sy)[n%2])*scale + (px,py)[n%2] for n,v in enumerate(rect)]
        mapped.append(dict(job_id=patch["job_id"],base_job_id=win["job_id"],source_box=rect,
                           stage_box_float=actual,stage_box_enclosing=[math.floor(actual[0]),math.floor(actual[1]),
                           math.ceil(actual[2]),math.ceil(actual[3])]))
    atomic_lines(HERE / "广告补块坐标.jsonl",mapped)
    print(len(out), Counter(r["mode"] for r in out), "ads",len(mapped))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()



def archive_stale(old,stale,label,journal=JOURNAL):
    if stale:
        archive = HERE / "历史裁片" / label
        archive.mkdir(parents=True,exist_ok=True)
        history = archive / "原回执.jsonl"
        archived = {r["output_sha256"]:r for r in read_rows(history)} if history.exists() else {}
        for item in stale:
            srcfile=Path(item["output_path"]).resolve()
            srcfile.relative_to((HERE/"成品").resolve())
            dst=archive / (srcfile.stem+"__"+item["output_sha256"][:12]+".png")
            if srcfile.exists() and digest(srcfile)==item["output_sha256"]:
                os.replace(srcfile,dst)
            archived[item["output_sha256"]]=dict(item,history_path=str(dst))
            old.pop(item.get("delivery_id",item["job_id"]))
        atomic_lines(history,archived.values())
        atomic_lines(journal,old.values())

def render_frame(job_id,frame,record,prev):
    master=Path(record["master_path"])
    if not master.is_absolute():
        master=MASTER_LIST.parent/master
    src=record["source_size"]
    if list(src)!=frame["source_size"]:
        raise ValueError((job_id,src,frame["source_size"]))
    if tuple(record["master_size"])!=target_size(*src):
        return None
    path = HERE / "成品" / {"cg":"事件CG","background":"背景","cutin":"角色切入"}[frame["kind"]]
    path.mkdir(parents=True,exist_ok=True)
    dest=path / (Path(frame["source_name"]).stem+"__"+job_id+".png")
    signature=hashlib.sha256(json.dumps([frame["source_box"],frame["stage_box"],"lanczos-v1"]).encode()).hexdigest()
    incoming=master.stat()
    if (prev.get("framing_sha256")==signature and prev.get("master_path")==str(master)
        and prev.get("master_file_bytes")==incoming.st_size and prev.get("master_mtime_ns")==incoming.st_mtime_ns
        and dest.exists() and dest.stat().st_size==prev.get("output_file_bytes")
        and dest.stat().st_mtime_ns==prev.get("output_mtime_ns")
        and record.get("master_sha256",prev["master_sha256"])==prev["master_sha256"]):
        return None
    identity=digest(master)
    if record.get("master_sha256") and record["master_sha256"]!=identity:
        raise ValueError(f"{job_id}: incoming master hash changed")
    with Image.open(master) as raw:
        mw,mh=raw.size
        if raw.size!=target_size(*src) or list(raw.size)!=record["master_size"]:
            raise ValueError((job_id,src,raw.size,record.get("master_size")))
        transparent = ("A" in raw.getbands() or "transparency" in raw.info) and raw.convert("RGBA").getchannel("A").getextrema()[0]<255
        raw=raw.convert("RGBA" if transparent else "RGB")
        x0,y0,x1,y1=frame["stage_box"]
        box=[max(0,min((mw,mh)[n%2], (val/src[n%2])*(mw,mh)[n%2])) for n,val in enumerate(frame["source_box"])]
        scaled=raw.resize((x1-x0,y1-y0),Image.Resampling.LANCZOS,box=box)
        if scaled.size!=(WIDTH,HEIGHT):
            image=Image.new(raw.mode,(WIDTH,HEIGHT),(0,0,0,0) if transparent else (0,0,0))
            image.paste(scaled,(x0,y0))
        else:
            image=scaled
        temporary=dest.with_suffix(".tmp")
        image.save(temporary,"PNG",compress_level=4)
    with Image.open(temporary) as check:
        check.load()
        assert check.size==(WIDTH,HEIGHT)
        extrema=check.getchannel("A").getextrema() if "A" in check.getbands() else [255,255]
    os.replace(temporary,dest)
    return dict(job_id=frame["job_id"],delivery_id=job_id,master_path=str(master),master_size=[mw,mh],master_sha256=identity,
                     framing_sha256=signature,master_box=box,source_box=frame["source_box"],stage_box=frame["stage_box"],
                     output_path=str(dest),output_sha256=digest(dest),output_size=[WIDTH,HEIGHT],
                     master_file_bytes=incoming.st_size,master_mtime_ns=incoming.st_mtime_ns,
                     output_file_bytes=dest.stat().st_size,output_mtime_ns=dest.stat().st_mtime_ns,
                     alpha_extrema=extrema,mode=frame["mode"],lock_id=frame["lock_id"],
                     legacy_local_handoff=frame["legacy_local_handoff"])


def render_locked():
    windows = {r["job_id"]:r for r in read_rows(WINDOWS)}
    if not MASTER_LIST.is_file():
        print("No master receipt yet")
        return
    old = {r["job_id"]:r for r in read_rows(JOURNAL)} if JOURNAL.exists() else {}
    # Read only complete lines if the upstream writer is currently appending.
    content = MASTER_LIST.read_bytes().decode("utf-8-sig")
    lines = content.splitlines()
    if lines and not content.endswith(("\n","\r")):
        try:
            json.loads(lines[-1])
        except json.JSONDecodeError:
            lines.pop()
    masters = {r["job_id"]:r for r in (json.loads(s) for s in lines if s.strip())}
    retired=[r for r in old.values() if r["job_id"] not in windows]
    archive_stale(old,retired,"切入全幅默认规则停用")
    bad_size=[r for r in old.values() if tuple(r["master_size"])!=target_size(*windows[r["job_id"]]["source_size"])]
    archive_stale(old,bad_size,"旧母版尺寸")
    withdrawn=[r for r in old.values() if r["job_id"] not in masters or not Path(r["master_path"]).is_file()]
    archive_stale(old,withdrawn,"母版撤回")
    problems=[]
    for job_id,record in masters.items():
        if job_id not in windows:
            continue
        try:
            current=render_frame(job_id,windows[job_id],record,old.get(job_id,{}))
            if current is None:
                continue
            old[job_id]=current
            atomic_lines(JOURNAL,old.values())
        except (OSError,ValueError,KeyError,TypeError) as problem:
            problems.append({"job_id":job_id,"reason":str(problem)})
    from cutin_bindings import render_fullscreen_bindings
    render_fullscreen_bindings(masters,problems,render_frame,archive_stale,atomic_lines)
    atomic_lines(HERE/"母版待核.jsonl",problems)
    print("verified deliveries",len(old))

def render():
    # Shared batch only runs on Windows. OS lock is released on normal exit or crash.
    import msvcrt
    with (HERE/"render.lock").open("a+b") as control:
        if control.tell()==0:
            control.write(b"1")
            control.flush()
        control.seek(0)
        try:
            msvcrt.locking(control.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            print("Another crop writer is active")
            return
        render_locked()



if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("command",choices=["plan","render"])
    args=parser.parse_args()
    (make_windows if args.command=="plan" else render)()

