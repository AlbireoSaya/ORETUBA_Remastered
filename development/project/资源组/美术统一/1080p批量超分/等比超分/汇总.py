"""Refresh the shared handoff and the user-facing gallery from successful lane receipts."""
import json
import os
import sys
from collections import Counter
from html import escape
from pathlib import Path
from PIL import Image
from size_prompt import target_size

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import build_review_gallery as gallery
from production_index import TRIAL, atomic, jsonl

LANES = ("背景", "事件甲", "事件乙", "切入", "立绘")
STATES = {"ready": "就绪", "review": "待审", "pending": "待处理", "skip": "原图交接"}

def read_records(path):
    if not path.exists():
        return []
    data = path.read_bytes().splitlines(keepends=True)
    rows = []
    for i, line in enumerate(data):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line.decode("utf-8-sig")))
        except ValueError:
            if i != len(data)-1 or line.endswith(b"\n"):
                raise
    return rows

def write_rows(path, rows):
    atomic(path, "".join(json.dumps(r, ensure_ascii=False)+"\n" for r in rows))

def collect(jobs):
    passed, failed, warnings = {}, {}, []
    for lane in LANES:
        for r in read_records(HERE / lane / "failures.jsonl"):
            if lane == "切入" and r.get("reason_code") in {
                "native_size_below_floor_shared_tool_limit", "native_size_stalled_on_second_pass"
            }:
                continue
            if r.get("job_id") in jobs:
                failed[r["job_id"]] = r
        latest = {r["job_id"]:r for r in read_records(HERE / lane / "receipts.jsonl")}
        for r in latest.values():
            jid = r.get("job_id")
            if jid not in jobs:
                continue
            try:
                geo = r.get("geometry") or {}
                if jid.startswith("P-MODULE-") and geo.get("runtime_texture_path") and geo.get("runtime_rect"):
                    left,top,right,bottom = geo["runtime_rect"]
                    r = dict(r,master_path=geo["runtime_texture_path"],master_size=[right-left,bottom-top],
                             master_sha256=geo.get("runtime_texture_sha256"))
                p = Path(r["master_path"])
                with Image.open(p) as image:
                    w,h = image.size
                sw,sh = r["source_size"]
                job = jobs[jid]
                if "source_patch" not in job and [sw,sh] != job["source"]["native_canvas"]:
                    raise ValueError("母版对应的原尺寸与冻结工单不同")
                if [w,h] != r["master_size"] or min(sw,sh) <= 0:
                    raise ValueError("交付文件实际尺寸与回执不符")
                if "source_patch" in job:
                    rect = (r.get("geometry") or {}).get("runtime_rect") or r.get("stage_rect")
                    if not rect or len(rect)!=4 or (w,h)!=(rect[2]-rect[0],rect[3]-rect[1]):
                        raise ValueError("补块须按实际贴图框宽高交付")
                elif job.get("queue_kind") == "cutin":
                    geo = r.get("geometry") or {}
                    role = geo.get("display_role")
                    if role not in ("fullscreen", "layer", "multi") or not geo.get("bindings"):
                        raise ValueError("切入图须先登记原作舞台和演出用法")
                    expected = target_size(sw,sh) if role == "fullscreen" else tuple(geo.get("texture_size") or ())
                    if (w,h) != expected:
                        raise ValueError("切入图尺寸与实际用途不匹配")
                elif (w,h) != target_size(sw,sh):
                    raise ValueError("母版尺寸与本张最小等比目标不一致")
                if jid in passed and passed[jid]["lane"]!=lane:
                    raise ValueError("跨执行目录重复交接")
                passed[jid] = dict(r,lane=lane,master_path=str(p.resolve()))
            except (KeyError, ValueError, OSError, TypeError) as exc:
                warnings.append({"job_id":jid,"reason":str(exc),"lane":lane})
    return passed,failed,warnings

def refresh():
    jobs = {j["job_id"]:j for name in ("原画排单.jsonl","组件排单.jsonl") for j in jsonl(TRIAL/name)}
    order = [i for b in jsonl(TRIAL/"批次计划.jsonl") for i in b["items"]]
    jobs = {i:jobs[i] for i in order}
    bases = {r["technical_base_id"]:r for r in jsonl(TRIAL/"原技术基图.jsonl")}
    passed,failed,warnings=collect({**jobs,**bases})
    write_rows(HERE/"masters.jsonl",passed.values())
    write_rows(HERE/"母版待修.jsonl",warnings)
    crops={r["job_id"]:r for r in read_records(HERE/"裁剪/成品回执.jsonl")}
    originals=gallery.source_previews()
    gallery.STATES.update(STATES)
    groups={k:[] for k in gallery.CATEGORIES}
    counts=Counter()
    for jid,j in jobs.items():
        receipt=passed.get(jid)
        crop=crops.get(jid) if receipt else None
        accepted_crop=False
        if crop and crop.get("master_path")==receipt["master_path"] and crop.get("output_size")==[1920,1080]:
            p=Path(crop["output_path"])
            accepted_crop=p.is_file() and p.stat().st_mtime_ns>=Path(receipt["master_path"]).stat().st_mtime_ns
        if accepted_crop:
            state,media,note="review",crop["output_path"],"1920×1080 游戏画面已裁好，待人工审阅。"
        elif receipt:
            state,media,note="review",receipt["master_path"],("实际补块 " if "source_patch" in j else "完整等比母版 ")+ "×".join(map(str,receipt["master_size"]))
        elif jid in failed:
            state,media,note="skip",None,failed[jid].get("reason","已登记")
        else:
            state,media,note="pending",None,""
        counts[state]+=1
        source=j.get("source") or j["target"]
        item=dict(j,status=state,source=source,receipt={"output":media},reason=note)
        _,card=gallery.result_card(item,originals)
        for k in (["component"] if "source_patch" in j else j["art_roles"]):
            groups[k].append(card)
    def options(items):
        return "".join(f'<option value="{k}">{escape(v)}</option>' for k,v in items.items())
    parts={"COMPARE_STYLE":gallery.COMPARE_STYLE,"COMPARE_DIALOG":gallery.COMPARE_DIALOG,
           "COMPARE_SCRIPT":gallery.COMPARE_SCRIPT,"CATEGORIES":options(gallery.CATEGORIES),
           "STATES":options(STATES),"SUMMARY":"等比超分 · 母版 "+str(len(passed.keys() & jobs.keys()))+" / "+str(len(jobs))+" · 含重复用途的图卡沿用原编号",
           "GALLERY":"\n".join(f'<section class="category" data-category="{k}"><h2>{gallery.CATEGORIES[k]}</h2><div class="grid">{"".join(cards)}</div></section>' for k,cards in groups.items())}
    page=gallery.PAGE
    for k,v in parts.items():
        page=page.replace("@@"+k+"@@",v)
    atomic(ROOT/"批量成果.html",page)
    report=dict(total=len(jobs),verified_masters=len(passed.keys() & jobs.keys()),technical_bases=len(passed.keys() & bases.keys()),lane_counts=dict(Counter(x["lane"] for x in passed.values())),registration_errors=len(warnings),states=dict(counts))
    atomic(HERE/"当前进展.json",json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps(report,ensure_ascii=False))

if __name__=="__main__":
    refresh()
