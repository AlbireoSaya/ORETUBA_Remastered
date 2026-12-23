"""Reassemble selected existing stage wings with original scene anchors."""
from pathlib import Path
from hashlib import sha256
import json,sys
import numpy as np
from PIL import Image
sys.path.insert(0,r"X:\E盘暂存\codex借用\临时\five-source-used-assets-20261122\hd-registration-libs")
import cv2
cv2.setNumThreads(1)
HOME=Path(__file__).resolve().parent
H,W=1080,1920
SEAMS=(240,1680)
NAMES=("bg06b_0","bg07a_0","bg07b_0","bg57","bg35","bg57a","bg28","bg33","bg36")
def read(path):
 with Image.open(path) as img:
  return np.asarray(img.convert("RGB")).copy()
def digest(blob):
 return sha256(blob).hexdigest()
def sc(path):
 return digest(path.read_bytes())
def original(name):
 return cv2.resize(read(HOME/"sources"/(name+".png")),(1440,1080),interpolation=cv2.INTER_LANCZOS4)
def gray(arr):
 return cv2.cvtColor(arr,cv2.COLOR_RGB2GRAY)
def global_alignment(src,model):
 a=gray(cv2.resize(src,(720,540)))
 b=gray(cv2.resize(model,(960,540)))
 sift=cv2.SIFT_create(nfeatures=1800)
 kp,x=sift.detectAndCompute(a,None)
 qk,y=sift.detectAndCompute(b,None)
 good=[m for pair in cv2.BFMatcher().knnMatch(x,y,k=2) if len(pair)==2 for m,n in [pair] if m.distance<.75*n.distance]
 if len(good)<10:
  raise ValueError("not enough original anchors")
 samples=np.float32([[kp[m.queryIdx].pt[0]+120,kp[m.queryIdx].pt[1]] for m in good])
 seen=np.float32([qk[m.trainIdx].pt for m in good])
 fitted,mask=cv2.estimateAffine2D(samples,seen,ransacReprojThreshold=2.8)
 if fitted is None or int(mask.sum())<25:
  raise ValueError("no coherent original geometry")
 fitted[:,2]*=2
 return cv2.warpAffine(model,fitted,(W,H),flags=cv2.INTER_CUBIC|cv2.WARP_INVERSE_MAP,
                       borderMode=cv2.BORDER_REFLECT_101),int(mask.sum())
def gradients(rgb):
 f=gray(rgb)
 return cv2.Laplacian(cv2.GaussianBlur(f,(0,0),1.0),cv2.CV_32F)
def guided_and_photometric_wing(src,registered,side):
 # Fit slowly varying offsets from interior features bordering the central join.
 seam=SEAMS[side]
 center_x=24 if side==0 else src.shape[1]-24-36
 anchor_x=center_x+240
 wanted=gradients(src)
 found=gradients(registered)
 y_points=[]
 delta=[]
 matches=[]
 for y in range(20,H-65,45):
  wanted_roi=wanted[y:y+46,center_x:center_x+36]
  s=found[y-16:y+62,anchor_x-24:anchor_x+60]
  scores=cv2.matchTemplate(s,wanted_roi,cv2.TM_CCOEFF_NORMED)
  _,match,_,offset=cv2.minMaxLoc(scores)
  if match>=.32 and np.std(wanted_roi)>1.0:
   dx,dy=offset[0]-24,offset[1]-16
   if abs(dx)<=20 and abs(dy)<=13:
    y_points.append(y+23);delta.append((dx,dy));matches.append(match)
 yy=np.arange(H,dtype=np.float32)
 short=len(delta)
 if short>=3:
  centers=np.asarray(y_points)
  offsets=np.asarray(delta,dtype=np.float32)
  # Median-smooth the sparse correspondences and limit the absolute displacement.
  smooth=[]
  for i in range(len(offsets)):
   center=int(centers[i])
   a=offsets[np.abs(centers-center)<=150]
   smooth.append(np.median(a,axis=0))
  ax=np.interp(yy,y_points,[min(13,max(-13,p[0])) for p in smooth]).astype(np.float32)
  ay=np.interp(yy,y_points,[min(10,max(-10,p[1])) for p in smooth]).astype(np.float32)
  ax=cv2.GaussianBlur(ax[:,None],(1,0+131),29).ravel()
  ay=cv2.GaussianBlur(ay[:,None],(1,0+131),29).ravel()
 else:
  ax=ay=np.zeros(H,np.float32)
 # Read the seam column alongside the wing so its original-color anchor is shared.
 q=np.arange(0,241,dtype=np.float32)
 xx=seam-q if side==0 else seam-1+q
 pull=(1-q/240) ** 1.6
 px=xx[None,:]+ax[:,None]*pull
 py=yy[:,None]+ay[:,None]*pull
 donor=cv2.remap(registered,px.astype(np.float32),py.astype(np.float32),cv2.INTER_CUBIC,
               borderMode=cv2.BORDER_REFLECT_101)
 return donor,short
def color_join(donor,center,side):
 # Keep the verified central pixels and bring only the outer colors across the seam.
 near=center[:,0 if side==0 else -1].astype(np.float32)
 predicted=donor[:,0].astype(np.float32)
 delta=cv2.GaussianBlur((near-predicted)[:,None,:],(1,19),4.5)[:,0,:]
 length=125
 y=np.arange(1,241,dtype=np.float32)
 falloff=np.maximum(0,1-y/length)**1.6
 corrected=np.clip(donor[:,1:].astype(np.float32)+delta[:,None,:]*falloff[None,:,None],0,255).astype(np.uint8)
 return corrected[:,::-1] if side==0 else corrected
def source_wing(sibling,side):
 stage=read(HOME/"stage"/(sibling+".png"))
 return stage[:,240::-1] if side==0 else stage[:,1679:]
def output_candidate(name, left, right, center, scheme):
 out=np.concatenate((left,center,right),axis=1)
 assert out.shape==(H,W,3)
 d=HOME/"repair-candidates"/f"{name}-{scheme}.png"
 d.parent.mkdir(exist_ok=True)
 Image.fromarray(out).save(d)
 assert np.array_equal(out[:,240:1680],center)
 seam=np.abs(out[:,1:].astype(np.int16)-out[:,:-1].astype(np.int16)).mean(axis=2)
 return {"name":name,"path":str(d),"scheme":scheme,"sha256":sc(d),
         "seam_mean":[round(float(seam[:,x].mean()),3) for x in (239,1679)]}
def run():
 report=[]
 for n in NAMES:
  old=read(HOME/"stage"/(n+".png"))
  center=old[:,240:1680].copy()
  src=original(n)
  raw=cv2.resize(read(HOME/"raw"/(n+".png")),(1920,1080),interpolation=cv2.INTER_LANCZOS4)
  fit,anchors=global_alignment(src,raw)
  del raw
  lhs,l_count=guided_and_photometric_wing(src,fit,0)
  rhs,r_count=guided_and_photometric_wing(src,fit,1)
  corrected=(color_join(lhs,center,0),color_join(rhs,center,1))
  report.append({**output_candidate(n,*corrected,center,"guided"),
                 "original_alignment_inliers":anchors,"local_verified_anchors":[l_count,r_count]})
  if n=="bg07a_0":
   source="bg06a_0"
   a,b=source_wing(source,0),source_wing(source,1)
   ready=(color_join(a,center,0),color_join(b,center,1))
   report.append({**output_candidate(n,*ready,center,"ready-sibling"),
                  "sibling":source,"method":"same-camera-same-time original fitted seam and prior approved wings"})
  if n in {"bg06b_0","bg07b_0"}:
   # The previous proof found the BG07B left wing usable and the BG06B right wing needed new registration.
   lhs=source_wing("bg07b_0",0)
   mixed=(color_join(lhs,center,0),corrected[1])
   report.append({**output_candidate(n,*mixed,center,"night-wing-mix"),
                  "same_time_left_donor":"bg07b_0","right":"re-registered raw without dense optical flow"})
  del fit,old,center,src,lhs,rhs,corrected
 path=HOME/"repair-candidates/candidates.json"
 path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
 print([(r["name"],r["scheme"],r["seam_mean"]) for r in report])
if __name__=="__main__":
 run()
