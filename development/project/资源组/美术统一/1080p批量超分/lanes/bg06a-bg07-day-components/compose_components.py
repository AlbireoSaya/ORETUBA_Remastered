"""Build the BG07 day reuse and BG06A dusk component lanes and verify their real 1080p composites."""
from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
PRODUCTION=HERE.parent.parent
STUDY=Path(r"X:\E盘暂存\codex借用\临时\five-source-used-assets-20261122")
ORIGINALS=STUDY/"portrait-compaction/five-source-backgrounds/bg06-visual"
PLAN=PRODUCTION.parent/"1080p超分试制_20261125"
WAVE=PRODUCTION/"lanes/background-wave01"
NATIVE_SCREEN=(356,251,472,331)
STAGE_SCREEN=(881,452,1090,596)
DAY_RECT=(751,311,1229,710)
NATIVE_STAGE=(1920,1080)
sys.path.insert(0,str(PRODUCTION))
from production_index import aggregate, read_json, jsonl, write_json, write_rows
sys.path.insert(0,str(STUDY/"hd-registration-libs"))
import cv2
cv2.setNumThreads(2)

def bytes_sha(data):
    return sha256(data).hexdigest()

def path_sha(path):
    return bytes_sha(path.read_bytes())

def load_png(path,mode):
    with Image.open(path) as src:
        if src.format!="PNG":
            raise ValueError(path)
        return src.convert(mode)

def source_key(row):
    source=row["source"]
    return source["key"] if isinstance(source,dict) else source

def input_maps():
    rows={}
    for path in (ORIGINALS/"bg06-variant-map.jsonl",ORIGINALS/"bg07-variant-map.jsonl"):
        for item in jsonl(path):
            old=item["original"]
            if old["source"]=="OT":
                rows[old["key"]]=item
    return rows

def native_state(off,record):
    patch=record["component"]
    url=Path(patch["path"])
    assert path_sha(url)==patch["sha256"],url
    piece=load_png(url,"RGBA")
    box=record["rectangle_xyxy_half_open"]
    result=off.copy()
    result.paste(piece,tuple(box[:2]))
    assert bytes_sha(result.tobytes())==record["original"]["rgba_sha256"]
    return result,piece

def fit_model(reference, output):
    w,h=reference.size
    high=(w*4,h*4)
    first=np.asarray(reference.convert("RGB").resize(high,Image.Resampling.BICUBIC))
    second=np.asarray(output.convert("RGB").resize(high,Image.Resampling.LANCZOS))
    sift=cv2.SIFT_create(nfeatures=1000)
    pk,desc=sift.detectAndCompute(cv2.cvtColor(first,cv2.COLOR_RGB2GRAY),None)
    qk,other=sift.detectAndCompute(cv2.cvtColor(second,cv2.COLOR_RGB2GRAY),None)
    if desc is None or other is None:
        return None,{"registration":"no_features"}
    keep=[m for pair in cv2.BFMatcher().knnMatch(desc,other,k=2) if len(pair)==2
          for m,n in [pair] if m.distance<.73*n.distance]
    if len(keep)<10:
        return None,{"registration":"not_enough_matches","matches":len(keep)}
    mat,mask=cv2.estimateAffinePartial2D(np.float32([pk[m.queryIdx].pt for m in keep]),
                                       np.float32([qk[m.trainIdx].pt for m in keep]),ransacReprojThreshold=4)
    count=int(mask.sum()) if mask is not None else 0
    if mat is None or count<12 or not .91<=mat[0,0]<=1.09 or max(abs(mat[0,1]),abs(mat[1,0]))>.04:
        return None,{"registration":"geometry_not_verified","inliers":count}
    aligned=cv2.warpAffine(second,mat,high,flags=cv2.INTER_CUBIC|cv2.WARP_INVERSE_MAP,borderMode=cv2.BORDER_REPLICATE)
    return Image.fromarray(aligned),{"registration":"sift_original_crop_affine","inliers":count,
                                    "matrix_4x_native":mat.round(7).tolist()}

def true_source_stage_screen(target):
    # Reproduce the center grid of the already approved stage, without sampling its AI-painted wings.
    stage=target.convert("RGB").resize((1440,1080),Image.Resampling.LANCZOS)
    l,t,r,b=STAGE_SCREEN
    return stage.crop((l-240,t,r-240,b))

def dusk_patch(target,raw_crop,native_rect,new):
    clean=true_source_stage_screen(target)
    donor,fit=fit_model(raw_crop,new)
    src=np.asarray(clean,dtype=np.int16)
    if donor is None:
        return clean.convert("RGBA"),{"ai_pixels":0,"policy":"keep_exact_source_resampling",**fit}
    l,t,r,b=NATIVE_SCREEN
    x,y=native_rect[:2]
    pred=donor.crop(((l-x)*4,(t-y)*4,(r-x)*4,(b-y)*4)).resize(clean.size,Image.Resampling.LANCZOS)
    first=np.asarray(clean.convert("L"),dtype=np.float32)
    second=np.asarray(pred.convert("L"),dtype=np.float32)
    base_lp=cv2.GaussianBlur(first,(0,0),1.15)
    donor_lp=cv2.GaussianBlur(second,(0,0),1.15)
    base_hp=first-base_lp
    donor_hp=second-donor_lp
    agree=(base_hp*donor_hp>0)&(np.abs(base_hp)>.7)
    agree[[0,1,-2,-1],:]=False
    agree[:,[0,1,-2,-1]]=False
    # Accept small amounts of luminance texture at existing source edges. A common
    # integer offset on R,G,B preserves the source chroma, including the dusk tint.
    context=np.clip(1-np.abs((donor_lp-np.median(donor_lp))-(base_lp-np.median(base_lp)))/28,0,1)
    inc=np.rint(np.clip(donor_hp-base_hp,-5.0,5.0)*context*.88*agree).astype(np.int16)
    inc=np.minimum(np.maximum(inc,-src.min(axis=2)),255-src.max(axis=2))
    dst=src+inc[:,:,None]
    assert np.array_equal(dst[:,:,:2]-dst[:,:,2:3],src[:,:,:2]-src[:,:,2:3])
    assert np.abs(inc).max()<=5
    changed=int(np.count_nonzero(inc))
    result=Image.fromarray(dst.astype(np.uint8)).convert("RGBA")
    return result,{"ai_pixels":changed,"screen_pixels":int(inc.size),"max_abs_luminance_delta":int(np.abs(inc).max()),
                    "source_chroma_exact":True,"policy":"source_geometry_and_color_with_bounded_ai_luminance_detail",**fit}

def save_png(im,path):
    tmp=BytesIO()
    im.save(tmp,format="PNG",compress_level=6)
    blob=tmp.getvalue()
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_file() and path.read_bytes()!=blob:
        raise ValueError(f"保留既有不同产物 {path}")
    if not path.is_file():
        path.write_bytes(blob)
    return bytes_sha(blob)

def inspect_composite(base,patch,rect):
    x,y,r,b=rect
    assert patch.size==(r-x,b-y)
    support=patch.getchannel("A").getbbox()
    assert support is not None
    extent=tuple(v+(x if i%2==0 else y) for i,v in enumerate(support))
    assert STAGE_SCREEN[0]<=extent[0]<extent[2]<=STAGE_SCREEN[2]
    assert STAGE_SCREEN[1]<=extent[1]<extent[3]<=STAGE_SCREEN[3]
    out=base.copy()
    out.paste(patch,(x,y),patch.getchannel("A"))
    left,top,right,bottom=STAGE_SCREEN
    o,c=np.asarray(base),np.asarray(out)
    delta=np.any(o!=c,axis=2)
    changed=int(delta.sum())
    outside=changed-int(delta[top:bottom,left:right].sum())
    if outside!=0 or changed==0:
        raise ValueError("屏外发生变化或未激活广告")
    return out,{"stage_alpha_support_half_open":list(extent),"stage_screen_half_open":list(STAGE_SCREEN),
                "changed_stage_pixels":changed,"changed_stage_pixels_outside_original_screen":outside,
                "actual_composite_rgba_sha256":bytes_sha(out.tobytes()),"operation":"alpha_masked_paste"}

def compile_lane(lane):
    _,ledger,_=aggregate(PRODUCTION,PLAN,[])
    native=input_maps()
    models=read_json(lane/"imagegen-results.json")
    jobs={r["target"]["key"]:r for r in jsonl(PLAN/"组件排单.jsonl") if r["target"]["source"]=="OT"}
    base_files={
        "bg06":ORIGINALS/"bases/ot-bg06_0.png",
        "bg07":WAVE/"sources/bg07_0.png",
        "bg06a":WAVE/"sources/bg06a_0.png"
    }
    off={k:load_png(v,"RGBA") for k,v in base_files.items()}
    for tag,img in off.items():
        assert img.size==(800,600)
        assert bytes_sha(img.tobytes())==native[f"OT:PIC.LPK/{tag}_0.elg"]["original"]["rgba_sha256"]
    assert off["bg06"].crop(NATIVE_SCREEN).tobytes()==off["bg07"].crop(NATIVE_SCREEN).tobytes()
    out=[]
    for group,printed in (("bg07","BG07"),("bg06a","BG06A")):
        for n in range(1,8):
            data=jobs[f"OT:PIC.LPK/{group}_{n}.elg"]
            raw=data["target"]
            j=data["job_id"]
            base=ledger[data["depends_on_master_job"]]
            assert base["status"]=="ready",base
            master=Path(base["receipt"]["output"])
            assert path_sha(master)==base["output_check"]["sha256"]
            plate=load_png(master,"RGBA")
            assert plate.size==NATIVE_STAGE
            target,raw_crop=native_state(off[group],native[raw["key"]])
            assert raw["rgba_sha256"]==bytes_sha(target.tobytes())
            if group=="bg07":
                donor_key=f"OT:PIC.LPK/bg06_{n}.elg"
                donor,_=native_state(off["bg06"],native[donor_key])
                exact=donor.crop(NATIVE_SCREEN).tobytes()==target.crop(NATIVE_SCREEN).tobytes()
                assert exact
                donor_job=ledger[jobs[donor_key]["job_id"]]
                assert donor_job["status"]=="ready"
                donor_receipt=donor_job["receipt"]
                donor_file=Path(donor_receipt["output"])
                result_sha=path_sha(donor_file)
                assert result_sha==donor_job["output_check"]["sha256"]
                rect=tuple(donor_receipt["stage_rect"])
                assert rect==DAY_RECT
                component=load_png(donor_file,"RGBA")
                assert component.getchannel("A").getextrema()==(0,255)
                source_method={"method":"byte_for_byte_day_stock_reuse","donor_job":donor_job["job_id"],
                    "original_screen_exact_equal":True,"emissive_rect_equal":True,"donor_reported_tool":donor_receipt["tool"],
                    "new_ai_call":False,"reused_component_ai_content":n==1}
                prompt={"operation":"使用 BG06 白天对应成品块，在 BG07 白天同一已核屏位覆盖",
                        "preserve":"原屏外像素与本组 ready 底图相同"}
                rendered=donor_file
                tool={"reported_tool":"existing PNG reuse and verified alpha_matte composition",**source_method}
            else:
                model=models[str(n)]
                path=Path(model["path"])
                assert path_sha(path)==model["sha256"]
                component,contribution=dusk_patch(target,raw_crop,native[raw["key"]]["rectangle_xyxy_half_open"],load_png(path,"RGB"))
                assert contribution["ai_pixels"]>0,(raw["name"],contribution)
                rect=STAGE_SCREEN
                rendered=lane/"components"/f"{printed}_{n}-ad.png"
                result_sha=save_png(component,rendered)
                source_method={"method":"bounded_aligned_model_luminance_over_original_dusk",
                    "imagegen_raw":str(path),"imagegen_raw_sha256":model["sha256"],**contribution}
                prompt=model["prompt"]
                tool={"reported_tool":"Codex image_gen.imagegen built-in edit; OpenCV registration and Pillow alpha composition",
                      "confirmed_model":None,"new_ai_call":True,**source_method}
            made,checks=inspect_composite(plate,component,rect)
            stage_path=lane/"composite"/f"{printed}_{n}-1920x1080.png"
            stage_sha=save_png(made,stage_path)
            assert bytes_sha(load_png(stage_path,"RGBA").tobytes())==checks["actual_composite_rgba_sha256"]
            out.append({"job_id":j,"status":"ready","output":str(rendered.resolve()),"output_sha256":result_sha,
                "source":{"source":raw["source"],"key":raw["key"],"rgba_sha256":raw["rgba_sha256"],
                  "native_screen_half_open":list(NATIVE_SCREEN),"verified_original_component":native[raw["key"]]["component"]},
                "prompt":prompt,"tool":tool,"stage_rect":list(rect),"base_output_sha256":base["output_check"]["sha256"],
                "base_job_id":base["job_id"],"base_output":str(master),"verification":checks,
                "composite":{"path":str(stage_path),"sha256":stage_sha,"pixel_canvas":list(NATIVE_STAGE)}})
    assert len(out)==len({r["job_id"] for r in out})==14
    write_rows(lane/"receipts.jsonl",out)
    summary={"schema":"bg06a-bg07-day-components/1","jobs":len(out),"completed":14,"new_builtin_image_edits":7,
              "bg07_day_component_reuses":7,"bg07_day_donors_with_prior_ai_contribution":1,
              "bg06a_dusk_components_with_ai_contribution":7,"all_composites_exact_outside_original_screen":True,
              "native_confirmation_scope":"OT BG06A dusk and BG07 day original archive states 1–7",
              "stage_screen_half_open":list(STAGE_SCREEN),"receipts_sha256":path_sha(lane/"receipts.jsonl"),
              "results":{r["source"]["key"]:{"new_ai_pixels":r["tool"].get("ai_pixels",0),
                         "file":r["output"],"checked_screen_only":r["verification"]["changed_stage_pixels_outside_original_screen"]==0} for r in out}}
    write_json(lane/"summary.json",summary)
    print([(r["source"]["key"],r["tool"].get("ai_pixels",0),r["verification"]["changed_stage_pixels"]) for r in out])

if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--lane",type=Path,default=HERE)
    compile_lane(parser.parse_args().lane)
