"""Make protected-center background candidates from an existing wide render."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import json
import sys

import numpy as np
from PIL import Image, ImageDraw

from production_index import aggregate, jsonl, read_json, write_rows, write_json

PROD=Path(__file__).resolve().parent
LANES=PROD/"lanes"
PRIOR=LANES/"background-prior-deliveries"
PLAN=PROD.parent/"1080p超分试制_20261125"
sys.path.insert(0,str(LANES/"background-wave01"))
from repair_existing_wings import cv2, guided_and_photometric_wing, color_join

cv2.setNumThreads(1)
H,W=1080,1920

def hashpath(path):
    return sha256(path.read_bytes()).hexdigest()

def pixels(path, size):
    with Image.open(path) as img:
        return np.asarray(img.convert("RGB").resize(size,Image.Resampling.LANCZOS))

def fit_core(core,render):
    ref=cv2.cvtColor(cv2.resize(core,(720,540)),cv2.COLOR_RGB2GRAY)
    img=cv2.cvtColor(cv2.resize(render,(960,540)),cv2.COLOR_RGB2GRAY)
    sift=cv2.SIFT_create(nfeatures=1800)
    kp,a=sift.detectAndCompute(ref,None)
    seen,b=sift.detectAndCompute(img,None)
    if a is None or b is None:
        return None,0
    match=[m for pair in cv2.BFMatcher().knnMatch(a,b,k=2) if len(pair)==2
           for m,n in [pair] if m.distance<.76*n.distance]
    if len(match)<8:
        return None,0
    first=np.float32([(kp[m.queryIdx].pt[0]+120,kp[m.queryIdx].pt[1]) for m in match])
    second=np.float32([seen[m.trainIdx].pt for m in match])
    affine,inliers=cv2.estimateAffine2D(first,second,ransacReprojThreshold=3)
    count=int(inliers.sum()) if inliers is not None else 0
    if affine is None or count<18 or not .80<affine[0,0]<1.25 or not .80<affine[1,1]<1.25 or max(abs(affine[0,1]),abs(affine[1,0]))>.13:
        return None,count
    affine[:,2]*=2
    return affine,count

def register(render,m):
    y,x=np.indices((H,W),dtype=np.float32)
    mx=m[0,0]*x+m[0,1]*y+m[0,2]
    my=m[1,0]*x+m[1,1]*y+m[1,2]
    # Ease only off-canvas samples back to the frame limits. This removes the
    # mirrored poles and tiles that a reflect border would put in the wings.
    left=np.minimum(mx[:,:1],0)
    right=np.maximum(mx[:,-1:]-(W-1),0)
    top=np.minimum(my[:1,:],0)
    bottom=np.maximum(my[-1:,:]-(H-1),0)
    mx-=left*np.clip(1-x/240,0,1)**1.4+right*np.clip((x-1679)/240,0,1)**1.4
    my-=top*np.clip(1-y/125,0,1)**1.25+bottom*np.clip((y-(H-126))/125,0,1)**1.25
    return cv2.remap(render,mx.astype(np.float32),my.astype(np.float32),cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE)

def build_case(path, render_path, output, prior_center=None):
    source=pixels(path,(1440,1080))
    center=pixels(prior_center,(1920,1080))[:,240:1680].copy() if prior_center else source
    render=pixels(render_path,(W,H))
    m,inliers=fit_core(source,render)
    if m is None:
        return {"eligible":False,"affine_inliers":inliers,"reason":"original_geometry_could_not_align"}
    aligned=register(render,m)
    del render
    a,left=guided_and_photometric_wing(source,aligned,0)
    b,right=guided_and_photometric_wing(source,aligned,1)
    combined=np.concatenate((color_join(a,center,0),center,color_join(b,center,1)),axis=1)
    assert np.array_equal(combined[:,240:1680],center)
    output.parent.mkdir(parents=True,exist_ok=True)
    Image.fromarray(combined).save(output)
    return {"eligible":True,"affine_inliers":inliers,"seam_anchors":[left,right],
            "matrix_native_box_to_render":m.round(7).tolist(),"path":str(output),
            "output_sha256":hashpath(output),
            "source_content_box":[240,0,1680,1080],
            "protected_stage_center_rgba_sha256":sha256(Image.fromarray(center).convert("RGBA").tobytes()).hexdigest()}

def build(lane_name):
    lane=LANES/lane_name
    if lane==PRIOR:
        rows=list(jsonl(lane/"verified-prior-widescreen.jsonl"))
        claimed={r["job_id"] for path in LANES.glob("background-wave*/work.json") for r in read_json(path)}
        _,idx,_=aggregate(PROD,PLAN,[])
        mode=[(r["name"],Path(r["original"]),Path(r["historic_wide"]),None,r)
              for r in rows if r["job_id"] not in claimed and idx[r["job_id"]]["status"] in {"missing","review"}]
    else:
        rows=read_json(lane/"work.json")
        raw_names=read_json(lane/"guided-names.json")
        mode=[(r["name"],Path(r["input"]),lane/"raw"/f'{r["name"]}.png',lane/"stage"/f'{r["name"]}.png',r)
              for r in rows if r["name"] in raw_names]
    trials=[]
    for name,original,donor,base,row in mode:
        if not donor.is_file():
            continue
        result=build_case(original,donor,lane/"guided"/f"{name}.png",base)
        trials.append({"name":name,"job_id":row["job_id"],"source":row.get("source_addr",row["source"]),
             "original":str(original),"donor":str(donor),"donor_sha256":hashpath(donor),**result})
    write_json(lane/"guided-manifest.json",trials)
    print(lane_name,len(trials),Counter(r["eligible"] for r in trials))

if __name__=="__main__":
    build(sys.argv[1])


