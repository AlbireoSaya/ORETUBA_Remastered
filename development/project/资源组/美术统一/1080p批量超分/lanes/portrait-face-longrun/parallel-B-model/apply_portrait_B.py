
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from pathlib import Path
from contextlib import redirect_stdout
import io,json,sys
from PIL import Image,ImageDraw
prod=Path(r'X:\ZCode Workspace\Galgame\工程\我们没有翅膀——格雷塔迦露德与柳木原\资源组\美术统一\1080p批量超分')
lane=Path(r'X:\ZCode Workspace\Galgame\工程\我们没有翅膀——格雷塔迦露德与柳木原\资源组\美术统一\1080p批量超分\lanes\portrait-face-longrun')
work=lane/"parallel-B-model"
attempts=work/"tool-attempts"
wave="parallel-B"
sys.path.insert(0,str(prod))
import produce_portrait_modules as module
from register_portrait_outputs import read_jsonl,file_sha
mod=module.work

def latest(path):
    return {r["job_id"]:r for r in (read_jsonl(path) if path.is_file() else [])}

def selected():
    entries=read_jsonl(module.manifest(wave))
    assert len(entries)==len({r["job_id"] for r in entries})==120
    return {r["job_id"]:r for r in entries}

def collect(path):
    sightings={}
    for f in sorted(path.glob("*.json")):
        try:
            row=json.loads(f.read_text(encoding="utf8"))
        except json.JSONDecodeError:
            continue
        assert f.stem==row["job_id"]
        sightings[row["job_id"]]=row
    return sightings

def apply(limit):
    module.configure(wave)
    expected=selected()
    results=collect(attempts)
    assert results.keys()<=expected.keys()
    errors=work/"application-errors"
    errors.mkdir(exist_ok=True)
    count=Counter()
    for job in expected:
        if job not in results:
            continue
        x=results[job]
        with mod.lane_write_lock(lane):
            if job in latest(module.RECEIPTS) or job in latest(module.BLOCKED):
                continue
            if (errors/(job+".json")).is_file():
                continue
            try:
                out=io.StringIO()
                with redirect_stdout(out):
                    module.apply([x])
                count["applied" if x["ok"] else "tool_no_media"]+=1
                print(job,out.getvalue().strip(),flush=True)
            except (AssertionError,OSError,ValueError) as exc:
                e=dict(job_id=job,stage="local_application",error_type=type(exc).__name__,error=str(exc),
                       source_delivery=str(attempts/(job+".json")),model_donor=x.get("native_return"))
                p=errors/(job+".json")
                with p.open("x",encoding="utf8") as stream:
                    json.dump(e,stream,ensure_ascii=False,indent=2)
                count["application_error"]+=1
                print(job,"application_error",str(exc),flush=True)
        if sum(count.values())==limit:
            break
    print(json.dumps(count,ensure_ascii=False))


def fallback():
    module.configure(wave)
    expected=selected()
    checkpoint=work/"interrupted-prior-cells.jsonl"
    interrupted=latest(checkpoint)
    assert interrupted.keys()<=expected.keys()
    completed=0
    for jid, history in interrupted.items():
        with mod.lane_write_lock(lane):
            if jid in latest(module.RECEIPTS) or jid in latest(module.BLOCKED):
                continue
            if (attempts/(jid+".json")).is_file():
                continue
            item=expected[jid]
            prompt="把原表情按真实补块矩形重采样至已验主图，以原源 Alpha 为准，框外保持不变。"
            record=mod.process_one(item, {"attempt":1,"ok":False,"prompt":prompt})
            master=mod.read_rgba(Path(item["master"]["output"]))
            patch, _, target=mod.component_from_source(item,master)
            box=item["stage_rect"]
            path=lane/"components"/f"{jid}-source-preserving.png"
            composite=lane/"composites"/f"{jid}-source-preserving.png"
            mod.png(path,patch)
            pasted=mod.paste_on_master(master,mod.read_rgba(path),box)
            pixels,bbox=mod.verify_composite(master,pasted,target,box)
            mod.png(composite,pasted)
            spec=mod.png_spec(path,patch)
            record.update(
                status="review", reason="旧生图波次中断，未找回可归属本工单的回图。该补块按原图保真尺寸适配。",
                output=str(path), output_sha256=spec["sha256"], output_spec=spec,
                tool="Pillow/NumPy 原图保真重采样和同位贴回", generation_attempted=None,
                actual_edit_inputs=[item["patch"],item["master"]["output"]], tool_receipt=None,
                native_output=None, native_candidate=None, native_candidate_spec=None,
                prior_generation_evidence=str(checkpoint), prior_generation_state=history["disposition"],
                delivery_mode="source_preserving_size_adaptation", ai_adopted=False,
                generated_texture_pixels=0, max_absolute_rgb_delta=0, registered_texture_tiles=0,
                visual_conclusion="保真尺寸适配，目视验收待写。",
                composite_verification=dict(
                    path=str(composite),sha256=file_sha(composite),rgba_sha256=mod.sha_pixels(pasted),
                    mode="replace_rgba_without_mask",original_target_pixel_exact_at_native_scale=True,
                    pixels_outside_rect_unchanged=True,full_target_resampled_alpha_matches=True,
                    patch_alpha_matches_source_target_rect=True,difference_bbox=bbox,changed_pixels=pixels,
                    edge_uses_resampled_original=True,
                ),
            )
            prior=read_jsonl(module.RECEIPTS)
            mod.atomic_text(module.RECEIPTS,[*prior,record])
            completed+=1
            print(jid,"source_preserving_review",flush=True)
    print(json.dumps({"source_preserving_review":completed}))

def near_crop(image_path,rect,margin):
    with Image.open(image_path) as im:
        a,b,c,d=rect
        roi=(max(0,a-margin),max(0,b-margin),min(im.width,c+margin),min(im.height,d+margin))
    return mod.view_panel(image_path,(125,153),roi)

def sheets(append):
    module.configure(wave)
    ids=selected()
    entries=[r for r in latest(module.RECEIPTS).values() if r["job_id"] in ids]
    expected=[j for j in ids if j in {r["job_id"] for r in entries}]
    by={r["job_id"]:r for r in entries}
    out=work/"qa"
    out.mkdir(exist_ok=True)
    name=out/"visual-sheets.jsonl"
    mapping=list(latest(name).values()) if append else []
    proven={r["job_id"]:r["output_sha256"] for r in mapping}
    expected=[jid for jid in expected if proven.get(jid)!=by[jid]["output_sha256"]]
    count=(len(mapping)+8)//9 if append else 0
    for pg,lo in enumerate(range(0,len(expected),9),count+1):
        c=Image.new("RGB",(1215,658),"#e8edf4")
        draw=ImageDraw.Draw(c)
        group=expected[lo:lo+9]
        for i,jid in enumerate(group):
            r=by[jid]
            src=ids[jid]
            x=i%3*405;y=i//3*215
            rect=r["stage_rect"]
            draw.text((x+4,y+5),src["job"]["target"]["name"]+" / "+jid[-8:],fill="#16202c")
            draw.text((x+4,y+20),str(rect)+" · "+str(r.get("generated_texture_pixels",0))+" donor px",fill="#273d54")
            for k,(tag,path) in enumerate((("Original",src["patch"]),("Final patch",r["output"]),("Placed",r["composite_verification"]["path"]))):
                draw.text((x+4+k*132,y+39),tag,fill="#16202c")
                pic=near_crop(path,rect,18) if tag=="Placed" else mod.view_panel(path,(125,153))
                c.paste(pic,(x+4+k*132,y+56))
        target=out/f"parallel-B-{pg:02}.jpg"
        version=target
        if target.is_file():
            p=1
            while target.with_name(target.stem+f"-{p}.jpg").exists():
                p+=1
            version=target.with_name(target.stem+f"-{p}.jpg")
        c.save(version,quality=94)
        for jid in group:
            mapping.append({"job_id":jid,"visual_check_sheet":str(version),"output_sha256":by[jid]["output_sha256"]})
        print(version,len(group))
    mod.atomic_text(name,mapping)

def main():
    p=ArgumentParser()
    p.add_argument("operation",choices=("apply","sheets","fallback"))
    p.add_argument("--limit",type=int,default=120)
    p.add_argument("--append",action="store_true")
    o=p.parse_args()
    if o.operation=="apply":
        apply(o.limit)
    elif o.operation=="sheets":
        sheets(o.append)
    else:
        fallback()
if __name__=="__main__":main()
