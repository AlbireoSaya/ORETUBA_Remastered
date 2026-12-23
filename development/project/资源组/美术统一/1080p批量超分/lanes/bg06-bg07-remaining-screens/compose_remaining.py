"""Verify and compose the remaining OT-PC BG06/BG07 billboard variants."""
from pathlib import Path
import sys
import numpy as np
from PIL import Image, ImageDraw

HERE=Path(__file__).resolve().parent
PROD=HERE.parent.parent
sys.path.insert(0,str(HERE.parent/"bg06a-bg07-day-components"))
from compose_components import (
    NATIVE_SCREEN, STAGE_SCREEN, NATIVE_STAGE, WAVE, PLAN,
    aggregate, input_maps, jsonl, load_png, native_state, path_sha,
    bytes_sha, true_source_stage_screen, inspect_composite, save_png,
    write_rows, write_json, cv2,
)

cv2.setNumThreads(1)

def stage_detail(night, dusk, enhanced):
    src=np.asarray(night,dtype=np.int16)
    reference=np.asarray(dusk,dtype=np.int16)
    detail=np.asarray(enhanced.convert("RGB"),dtype=np.int16)-reference
    assert np.all(detail==detail[:,:,:1])
    first=np.asarray(night.convert("L"),dtype=np.float32)
    second=np.asarray(dusk.convert("L"),dtype=np.float32)
    hp=first-cv2.GaussianBlur(first,(0,0),1.15)
    dp=second-cv2.GaussianBlur(second,(0,0),1.15)
    corr=float(np.corrcoef(hp.ravel(),dp.ravel())[0,1])
    agree=(hp*dp>0)&(abs(hp)>.7)
    agree[[0,1,-2,-1],:]=False
    agree[:,[0,1,-2,-1]]=False
    inc=np.where(agree,np.clip(detail[:,:,0],-4,4),0)
    if corr<.78:
        inc[:]=0
    inc=np.maximum(np.minimum(inc,255-src.max(2)),-src.min(2))
    rgb=src+inc[:,:,None]
    assert np.all(rgb[:,:,:2]-rgb[:,:,2:]==src[:,:,:2]-src[:,:,2:])
    return Image.fromarray(rgb.astype(np.uint8)).convert("RGBA"),{
        "registered_edge_correlation":round(corr,6),
        "reused_ai_luminance_pixels":int(np.count_nonzero(inc)),
        "max_shared_luminance_delta":int(np.abs(inc).max()),
        "source_chroma_exact":True,
    }

def matching(rows,group,n):
    return rows[f"OT:PIC.LPK/{group}_{n}.elg"]

def get_target(maps,off,group,n):
    record=matching(maps,group,n)
    return native_state(off[group],record)[0]

def build():
    _,ledger,_=aggregate(PROD,PLAN,[])
    jobs={job["target"]["key"]:job for job in jsonl(PLAN/"组件排单.jsonl") if job["target"]["source"]=="OT"}
    maps=input_maps()
    off={}
    for group in ("bg06a","bg07a","bg06b","bg07b"):
        image=load_png(WAVE/"sources"/f"{group}_0.png","RGBA")
        assert image.size==(800,600)
        assert bytes_sha(image.tobytes())==matching(maps,group,0)["original"]["rgba_sha256"]
        off[group]=image
    rows=[]
    dusk={}
    night={}
    screen=(320,220,520,380)
    contact=Image.new("RGB",(1302,770),"#12141A")
    ink=ImageDraw.Draw(contact)
    for index,group in enumerate(("bg07a","bg06b","bg07b")):
        for n in range(1,8):
            record=matching(maps,group,n)
            data=jobs[record["original"]["key"]]
            raw=data["target"]
            assert data["job_id"] not in {row["job_id"] for row in rows}
            target=get_target(maps,off,group,n)
            assert bytes_sha(target.tobytes())==raw["rgba_sha256"]
            base=ledger[data["depends_on_master_job"]]
            assert base["status"]=="ready"
            base_path=Path(base["receipt"]["output"])
            assert path_sha(base_path)==base["output_check"]["sha256"]
            plate=load_png(base_path,"RGBA")
            assert plate.size==NATIVE_STAGE
            if n not in dusk:
                source_job=matching(jobs,"bg06a",n)
                stock=ledger[source_job["job_id"]]
                assert stock["status"]=="ready"
                stock_path=Path(stock["receipt"]["output"])
                assert path_sha(stock_path)==stock["output_check"]["sha256"]
                assert tuple(stock["receipt"]["stage_rect"])==STAGE_SCREEN
                source=get_target(maps,off,"bg06a",n)
                dusk[n]=(stock,stock_path,source)
            stock,stock_path,donor=dusk[n]
            enhanced=load_png(stock_path,"RGBA")
            truth=true_source_stage_screen(target)
            donor_true=true_source_stage_screen(donor)
            # Reuse a finished component only when the original remap of every
            # pixel (including Lanczos taps beyond the original screen) agrees.
            phase=bytearray(truth.tobytes())==donor_true.tobytes()
            proof={"identical_original_screen_to_donor":target.crop(NATIVE_SCREEN).tobytes()==donor.crop(NATIVE_SCREEN).tobytes(),
                   "stage_resampled_pixels_equal_to_donor":phase,"new_ai_call":False,
                   "prior_dusk_donor_job":stock["job_id"],"prior_dusk_donor_sha256":stock["output_check"]["sha256"]}
            if phase:
                result,rendered=enhanced,stock_path
                proof.update({"method":"exact_dusk_stock_reuse","reused_ai_luminance_pixels":stock["receipt"]["tool"]["ai_pixels"]})
            else:
                reused=night.get(n) if group=="bg07b" else None
                if reused and truth.tobytes()==reused[0]:
                    rendered,result,count=reused[1:]
                    proof.update({"method":"exact_night_stock_reuse","reused_ai_luminance_pixels":count})
                else:
                    result,checks=stage_detail(truth,donor_true,enhanced)
                    rendered=HERE/"components"/f"{group}_{n}.png"
                    save_png(result,rendered)
                    proof.update({"method":"native_night_with_aligned_dusk_luminance" if group.endswith("b")
                       else "native_dusk_with_aligned_dusk_luminance",**checks})
                    if group=="bg06b":
                        night[n]=truth.tobytes(),rendered,result,checks["reused_ai_luminance_pixels"]
            assert rendered.is_file() and result.tobytes()==load_png(rendered,"RGBA").tobytes()
            composite,checks=inspect_composite(plate,result,STAGE_SCREEN)
            assert checks["changed_stage_pixels_outside_original_screen"]==0
            x,y=186*(n-1),249*index
            contact.paste(result.convert("RGB").resize((171,118),Image.Resampling.LANCZOS),(x+3,y+24))
            contact.paste(composite.convert("RGB").resize((171,96),Image.Resampling.LANCZOS),(x+3,y+146))
            ink.text((x+3,y+3),f"{group.upper()}_{n}   AI:{proof['reused_ai_luminance_pixels']}",fill="white")
            rows.append({"job_id":data["job_id"],"status":"review","output":str(rendered.resolve()),
                "output_sha256":path_sha(rendered),"source":{"source":"OT","key":raw["key"],
                    "rgba_sha256":raw["rgba_sha256"],"verified_original_component":record["component"],
                    "native_screen_half_open":list(NATIVE_SCREEN)},
                "prompt":"保持原时段与画面；仅在原屏内替换正确编号广告。在原边缘一致处可沿用已验成品的少量亮度细节。",
                "tool":{"reported_tool":"Pillow original-screen resampling; optional previously generated bounded luminance in verified geometry",**proof},
                "stage_rect":list(STAGE_SCREEN),"base_output_sha256":base["output_check"]["sha256"],
                "base_job_id":base["job_id"],"base_output":str(base_path),"verification":checks})
    assert len(rows)==21
    write_rows(HERE/"candidate-receipts.jsonl",rows)
    contact.save(HERE/"screen-and-frame-preview.jpg",quality=91)
    write_json(HERE/"summary.json",{
        "jobs":len(rows),"status":"preview_for_review","new_ai_requests":0,
        "distinct_output_pngs":len({r["output_sha256"] for r in rows}),
        "changed_pixels_outside_original_screen":0,
        "checks_by_source":{r["source"]["key"]:r["tool"] for r in rows},
    })
    print([(r["source"]["key"],r["tool"]["method"],r["tool"]["reused_ai_luminance_pixels"]) for r in rows])

if __name__=="__main__":
    build()

