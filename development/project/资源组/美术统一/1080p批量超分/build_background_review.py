"""Generate stable background review numbers and a local compare page."""
from collections import Counter
from html import escape
from pathlib import Path
from hashlib import sha256
from production_index import aggregate, atomic, jsonl, read_json, write_rows, write_json

HERE=Path(__file__).resolve().parent
PLAN=HERE.parent/"1080p超分试制_20261125"
LANES=HERE/"lanes"
LEDGER=HERE/"ledger"
GALLERY=Path(r"X:\ZCode Workspace\Galgame\工具\五源素材索引\图片总目录")
PRIOR=LANES/"background-prior-deliveries"/"verified-prior-widescreen.jsonl"
STATES={"ready":"本轮就绪","review":"待人工审阅","retry":"待处理","missing":"待分配","queued":"已送编辑","prior":"旧定稿参考","classification_review":"角色／事件素材待归口",
        "editor_refused":"工具明确拒绝","source_retained":"原图留存 · 未提交"}
MODE={"background_master":"背景","billboard_component":"广告补块"}

def file_ref(path,known):
    if not path:
        return None
    f=Path(path)
    if not f.is_file():
        return None
    result=known or sha256(f.read_bytes()).hexdigest()
    return {"path":str(f.resolve()),"url":f.resolve().as_uri(),"sha256":result}

def thumbnail(ref,label):
    if ref is None:
        return ""
    url=escape(ref["url"],quote=True)
    h=escape(ref["sha256"])
    p=escape(ref["path"])
    return f'<figure><a href="{url}" aria-label="{label}"><img loading="lazy" decoding="async" src="{url}" alt="{label}"></a><figcaption>{label}<br><code title="{p}">{h}</code></figcaption></figure>'

def source_name(r):
    row=r.get("target") or r["source"]
    return row["name"]

def source_address(r):
    row=r.get("target") or r["source"]
    return f'{row["source"]} · {row["key"]}'

def build():
    _,idx,errors=aggregate(HERE,PLAN,[])
    plans=[("BG",row) for row in jsonl(PLAN/"原画排单.jsonl") if row["queue_kind"]=="background"]
    plans.extend(("AD",row) for row in jsonl(PLAN/"组件排单.jsonl") if row.get("ad_family") or
                 (row.get("target",{}).get("key","").startswith(("OT:PIC.LPK/bg06","OT:PIC.LPK/bg07"))
                  and row.get("depends_on_master_job")))
    historical={r["job_id"]:r for r in jsonl(PRIOR)}
    source_roles={r["job_id"]:r for r in jsonl(LANES/"background-wave06/application-scope-review.jsonl")}
    event_handoff=LANES/"background-event-handoff/event-owner-handoff.jsonl"
    events={r["job_id"]:r for r in jsonl(event_handoff)} if event_handoff.is_file() else {}
    dispatched={job_id:receipt.parent.name
                for receipt in LANES.glob("background-wave*/dispatch.json")
                for job_id in read_json(receipt)["jobs"]}
    groups={"BG":0,"AD":0}
    result=[]
    for section,row in plans:
        groups[section]+=1
        job_id=row["job_id"]
        job=idx[job_id]
        r=job.get("receipt") or {}
        old=historical.get(job_id)
        status=job["status"]
        if status=="missing" and job_id in dispatched:
            status="queued"
        original_role=source_roles.get(job_id)
        if status=="missing" and original_role:
            status="classification_review"
        event=events.get(job_id)
        if event and event["status"]=="explicit_tool_refusal":
            status="editor_refused"
        elif event and event["status"].startswith("not_submitted"):
            status="source_retained"
        only_historical=r.get("asset_generation_scope")=="historic_reference_only"
        if only_historical:
            status="prior"
        new=None if only_historical else file_ref(r.get("output"),r.get("output_sha256"))
        prior=file_ref(old["historic_wide"],old["historic_wide_sha256"]) if old else None
        tool=r.get("tool") or {}
        rendered=tool.get("raw") if isinstance(tool,dict) else None
        raw_preview=file_ref(rendered.get("path"),rendered.get("raw_sha256")) if rendered and not new else None
        original_preview=None
        if section=="BG" and (new or prior or raw_preview) and row.get("preview"):
            ref=GALLERY/row["preview"]
            if ref.is_file():
                original_preview={"path":str(ref),"url":ref.as_uri(),"sha256":row["source"]["rgba_sha256"],
                                  "digest_scope":"original_archive_rgba8_not_preview_encoding"}
        result.append({"number":f"{section}-{groups[section]:04d}","job_id":job_id,
            "name":source_name(row),"source_addr":source_address(row),"status":status,
            "kind":"background_master" if section=="BG" else "billboard_component",
            "current_output":new,"historic_output":prior,"original_preview":original_preview,
            "unregistered_editor_response":raw_preview,
            "dispatch_lane":dispatched.get(job_id),
            "event_editor_disposition":event.get("status") if event else None,
            "asset_generation_scope":r.get("asset_generation_scope","current_widescreen" if new else None),
            "reason":(event.get("reason") if event else None) or job.get("reason") or r.get("reason") or
                     ("原用途：" + original_role["formal_category_detail"] + "，按角色／事件画面复核归口。"
                      if original_role else None),
            "source_art_roles":row.get("art_roles",[]),"stage_rect":r.get("stage_rect"),
            "base_job":r.get("base_job_id"),"base_output_sha256":r.get("base_output_sha256")})
    assert groups=={"BG":469,"AD":42},groups
    assert len({r["job_id"] for r in result})==len(result)
    counts=Counter(r["status"] for r in result)
    counts["two_outputs"]=sum(bool(r["historic_output"] and r["current_output"]) for r in result)
    write_rows(LEDGER/"background-review-index.jsonl",result)
    write_json(LEDGER/"background-review-summary.json",{"counts":counts,"groups":groups,"receipt_errors":len(errors),
        "numbering":"immutable worklist order within BG and AD, local card IDs unchanged",
        "input_index":str(LEDGER/"background-review-index.jsonl")})
    articles=[]
    for r in result:
        number,name,addr,jid=[escape(r[k]) for k in ("number","name","source_addr","job_id")]
        state=r["status"]
        fields=escape(f"{r['number']} {r['name']} {r['source_addr']} {r['job_id']}".lower(),quote=True)
        figures=thumbnail(r["original_preview"],"原画缩略图 · 源 RGBA 摘要")
        figures+=thumbnail(r["current_output"],"本轮成品或送审稿")+thumbnail(r["historic_output"],"旧定稿")
        figures+=thumbnail(r["unregistered_editor_response"],"工具回图 · 待几何校准")
        reason=escape(r["reason"] or "")
        articles.append(f'<article data-find="{fields}" data-status="{state}" data-kind="{r["kind"]}">'
            f'<h2>{number} <strong>{name}</strong> <span>{STATES[state]}</span></h2>'
            f'<p class="small">{addr}<br><code>{jid}</code></p><div class="pictures">{figures}</div><p>{reason}</p></article>')
    summary=" · ".join(f"{label} {counts[k]}" for k,label in STATES.items())+f" · 同号两版 {counts['two_outputs']}"
    page=HTML.replace("@@SUMMARY@@",summary).replace("@@ROWS@@","\n".join(articles))
    atomic(HERE/"背景编号终审.html",page)
    print(dict(counts))

HTML="""<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>背景编号终审</title><style>
body{margin:0;background:#151820;color:#e8ecf3;font:16px system-ui}
header{padding:20px 26px;background:#222833;position:sticky;top:0;z-index:2}
h1{margin:0;font-size:24px}p{color:#bac4d3;overflow-wrap:anywhere}
input,select{padding:8px 12px;font:inherit;color:inherit;background:#151820;border:1px solid #556174;border-radius:5px;margin-right:6px}
main{padding:20px 24px;display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:16px}
article{padding:12px;background:#212733;border:1px solid #384456;border-radius:8px}
h2{margin:0;color:#f3f4f7;font-size:16px}strong{color:#9de3f1}span{font-weight:400;font-size:14px;color:#f2d896}
.small{font-size:12px}.pictures{display:flex;gap:12px}figure{min-width:0;flex:1;margin:0}img{max-width:100%;max-height:240px;object-fit:contain;background:#17191d}
figcaption{color:#c5ceda;font-size:12px}figcaption code{font-size:10px;word-break:break-all}
</style><header><h1>背景编号终审</h1><p>@@SUMMARY@@</p>
<input id="search" placeholder="编号、原名或原址" type="search" autofocus>
<select id="status"><option value="">所有状态</option><option value="ready">本轮就绪</option><option value="review">待人工审阅</option><option value="prior">旧定稿参考</option><option value="queued">已送编辑</option><option value="missing">待分配</option><option value="classification_review">角色／事件素材待归口</option><option value="editor_refused">工具明确拒绝</option><option value="source_retained">原图留存 · 未提交</option></select>
<select id="kind"><option value="">背景和广告补块</option><option value="background_master">背景</option><option value="billboard_component">广告补块</option></select>
</header><main>@@ROWS@@</main><script>
const input=document.querySelector('#search'), status=document.querySelector('#status'), kind=document.querySelector('#kind');
const items=[...document.querySelectorAll('article')];
function filter() { const q=input.value.trim().toLowerCase(); for(const item of items) { const v=item.dataset; item.hidden=(q&&!v.find.includes(q))||(status.value&&status.value!==v.status)||(kind.value&&kind.value!==v.kind); } }
input.oninput=status.onchange=kind.onchange=filter;
</script></html>"""
if __name__=="__main__":
    build()

