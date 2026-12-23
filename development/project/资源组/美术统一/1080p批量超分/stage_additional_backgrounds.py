"""Compose exact native field-of-view with image-edited missing stage regions."""
from pathlib import Path
from hashlib import sha256
from collections import Counter
import json
import sys

from PIL import Image, ImageDraw
import numpy as np
from production_index import jsonl, read_json, write_json, write_rows
from build_guided_backgrounds import cv2, guided_and_photometric_wing, color_join

PROD=Path(__file__).resolve().parent
H,W=1080,1920
cv2.setNumThreads(1)

def sha(data):
    return sha256(data).hexdigest()

def image(path):
    with Image.open(path) as source:
        return source.convert("RGBA")

def affine(original, raw, box):
    h,w=raw.shape[:2]
    original=original[:,:,:3].copy()
    raw=raw[:,:,:3].copy()
    first=cv2.cvtColor(cv2.resize(original,(original.shape[1]//2,original.shape[0]//2)),cv2.COLOR_RGB2GRAY)
    second=cv2.cvtColor(cv2.resize(raw,(w//2,h//2)),cv2.COLOR_RGB2GRAY)
    sift=cv2.SIFT_create(nfeatures=1550)
    points,x=sift.detectAndCompute(first,None)
    q,y=sift.detectAndCompute(second,None)
    if x is None or y is None:
        return None,{"alignment":"no_matchable_features"}
    good=[m for pair in cv2.BFMatcher().knnMatch(x,y,k=2) if len(pair)==2 for m,n in [pair] if m.distance <.77*n.distance]
    if len(good)<12:
        return None,{"alignment":"not_enough_correspondences","candidates":len(good)}
    origin_x,origin_y=box[:2]
    a=np.float32([(points[g.queryIdx].pt[0]+origin_x/2,points[g.queryIdx].pt[1]+origin_y/2) for g in good])
    b=np.float32([q[g.trainIdx].pt for g in good])
    fitted,accept=cv2.estimateAffine2D(a,b,ransacReprojThreshold=3)
    n=int(accept.sum()) if accept is not None else 0
    if fitted is None or n<max(16,int(len(a)*.27)):
        return None,{"alignment":"no_coherent_original_geometry","inliers":n}
    if not .73<fitted[0,0]<1.33 or not .73<fitted[1,1]<1.33 or max(abs(fitted[0,1]),abs(fitted[1,0]))>.16:
        return None,{"alignment":"large_perspective_change","inliers":n,"affine":fitted.round(7).tolist()}
    fitted[:,2]*=2
    return fitted,{"alignment":"sift_middle_geometry","inliers":n,"affine":fitted.round(7).tolist()}

def make_donor(raw, mat, box):
    y=np.arange(H,dtype=np.float32)[:,None]
    x=np.arange(W,dtype=np.float32)[None,:]
    l,t,r,b=box
    mx=mat[0,0]*x+mat[0,1]*y+mat[0,2]
    my=mat[1,0]*x+mat[1,1]*y+mat[1,2]
    # Apply monotonically changing horizontal and vertical end constraints when
    # the fitted generation falls beyond the available remote output.
    end_l=np.minimum(mx[:,:1],0)
    end_r=np.maximum(mx[:,-1:]-(W-1),0)
    end_t=np.minimum(my[:1,:],0)
    end_b=np.maximum(my[-1:,:]-(H-1),0)
    mx-=end_l*np.clip(1-x/max(1,l),0,1)**1.3+end_r*np.clip((x-r+1)/max(1,W-r),0,1)**1.3
    my-=end_t*np.clip(1-y/max(1,t),0,1)**1.3+end_b*np.clip((y-b+1)/max(1,H-b),0,1)**1.3
    return cv2.remap(raw,mx.astype(np.float32),my.astype(np.float32),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)

def extend(donor,actual,bounds):
    l,r=bounds
    full=np.empty_like(donor)
    full[:,l:r,:]=actual
    for side in (0,1):
        size=l if side==0 else donor.shape[1]-r
        if size==0:
            continue
        edge=l if side==0 else r-1
        direction=-1 if side==0 else 1
        origin=actual[:,0 if side==0 else -1,:]
        observed=donor[:,edge,:]
        delta=origin.astype(np.float32)-observed.astype(np.float32)
        delta=cv2.GaussianBlur(delta[:,None,:],(1,19 if size>20 else 5),4.5)[:,0,:]
        opaque=bool((actual[:,:,3]==255).all())
        for n in range(1,size+1):
            col=edge+direction*n
            fade=max(0,1-n/max(25,min(125,size)))**1.6
            rgb=donor[:,col,:3].astype(np.float32)+delta[:,:3]*fade
            full[:,col,:3]=np.clip(rgb,0,255).astype(np.uint8)
            if opaque:
                full[:,col,3]=255
            else:
                # Continue transparency only where a foreground touches the
                # source boundary. Existing native alpha always survives.
                alpha=donor[:,col,3].astype(np.float32)+delta[:,3]*fade
                alpha=np.minimum(np.clip(alpha,0,255),origin[:,3])
                full[:,col,3]=alpha.astype(np.uint8)
    return full

def fit_an_image(original,remote,box):
    l,t,r,b=box
    assert l==0 or t==0
    assert r==W or b==H
    core=np.asarray(original.resize((r-l,b-t),Image.Resampling.LANCZOS))
    p=np.asarray(remote.resize((W,H),Image.Resampling.LANCZOS))
    m,proof=affine(core,p,box)
    if m is None:
        return None,proof
    donor=make_donor(p,m,box)
    if box==[240,0,1680,1080] and bool((core[:,:,3]==255).all()):
        rgb=core[:,:,:3].copy()
        candidate=donor[:,:,:3].copy()
        left,nleft=guided_and_photometric_wing(rgb,candidate,0)
        right,nright=guided_and_photometric_wing(rgb,candidate,1)
        assembled=np.concatenate((color_join(left,rgb,0),rgb,color_join(right,rgb,1)),axis=1)
        staged=np.asarray(Image.fromarray(assembled).convert("RGBA"))
        proof["native_landmark_seam_anchors"]=[nleft,nright]
    elif (l,r)==(0,W):
        staged=extend(donor.transpose(1,0,2),core.transpose(1,0,2),(t,b)).transpose(1,0,2)
    else:
        staged=extend(donor,core,(l,r))
    assert np.array_equal(staged[t:b,l:r,:],core)
    proof.update({
        "source_content_box":box,"source_content_protected_rgba":True,
        "source_content_stage_sha256":sha(core.tobytes()),
        "generated_regions_only":True,
    })
    return Image.fromarray(staged),proof

def main(lane):
    rows=read_json(lane/"work.json")
    preview=Image.new("RGB",(1080,220*((len(rows)+2)//3)),"#191D25")
    draw=ImageDraw.Draw(preview)
    raw_path=lane/"imagegen-results.json"
    previous={r["job_id"]:r for r in jsonl(lane/"candidate-receipts.jsonl")} if (lane/"candidate-receipts.jsonl").is_file() else {}
    results={r["name"]:r for r in read_json(raw_path)} if raw_path.is_file() else {}
    prompt=(lane/"prompt.txt").read_text(encoding="utf-8-sig")
    out=[]
    for index,row in enumerate(rows):
        name=row["name"]
        native=image(row["input"])
        assert sha(native.tobytes())==row["source_rgba_sha256"]
        assert list(native.size)==row["native_canvas"]
        x,y=360*(index%3),220*(index//3)
        draw.text((x+3,y+4),name,fill="white")
        if row["job_id"] in previous and previous[row["job_id"]]["output"] is not None:
            old=previous[row["job_id"]]
            if old["output"]:
                preview.paste(image(old["output"]).convert("RGB").resize((354,199)),(x+3,y+19))
            out.append(old)
            continue
        raw=results.get(name)
        actual_prompt=raw.get("geometry_prompt",prompt) if raw else prompt
        stage=lane/"stage"/f"{name}.png"
        uniform=native.getextrema()
        filled=all(l==r for l,r in uniform)
        if filled:
            result=Image.new("RGBA",(W,H),tuple(n[0] for n in uniform))
            proof={"method":"uniform_full_frame_original_color","source_content_box":row["geometry"],
                   "uniform_rgba":list(result.getpixel((0,0))),"generated_regions_only":False}
            tool={"reported_tool":"Exact native constant RGBA continuation","new_ai_request":False}
        elif raw and raw.get("path"):
            remote=image(raw["path"])
            result,proof=fit_an_image(native,remote,row["geometry"])
            tool={"reported_tool":"Codex image_gen.imagegen; protected original scene and registered outpainting",
                  "new_ai_request":True,"raw":raw,"confirmed_model":None,
                  "editor_input":row.get("generation_input",row["input"]),
                  "editor_input_sha256":row.get("generation_input_sha256"),
                  "placed_reference_guide_sha256":row.get("guide_sha256"),
                  "editor_input_type":row.get("generation_input_type","exact_original")}
        else:
            continue
        if result is None:
            out.append({"job_id":row["job_id"],"name":name,"source":row["source_addr"],"status":"review","output":None,
                        "prompt":actual_prompt,"tool":tool,"reason":"当前原画和扩绘几何未稳定对齐。","verification":proof})
            continue
        stage.parent.mkdir(exist_ok=True)
        result.save(stage,compress_level=6)
        checks=image(stage)
        assert checks.tobytes()==result.tobytes()
        l,t,r,b=row["geometry"]
        assert checks.crop((l,t,r,b)).tobytes()==native.resize((r-l,b-t),Image.Resampling.LANCZOS).tobytes()
        preview.paste(result.convert("RGB").resize((354,199)),(x+3,y+19))
        out.append({"job_id":row["job_id"],"name":name,"source":row["source_addr"],"status":"review","output":str(stage),
                    "output_sha256":sha(stage.read_bytes()),"output_rgba_sha256":sha(checks.tobytes()),
                    "prompt":actual_prompt,"tool":tool,"verification":proof,
                    "asset_generation_scope":"current_source_resampling" if filled else "current_new_widescreen"})
    preview.save(lane/"whole-stage-preview.jpg",quality=89)
    write_rows(lane/"candidate-receipts.jsonl",out)
    print(len(out),sum(r["output"] is not None for r in out))

if __name__=="__main__":
    main(PROD/"lanes"/sys.argv[1])

