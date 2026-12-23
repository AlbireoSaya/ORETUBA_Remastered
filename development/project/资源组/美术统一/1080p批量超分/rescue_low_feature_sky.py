"""Resolve a textureless sunset with color correlation and the existing remote edit."""
from pathlib import Path
import sys
from hashlib import sha256

import numpy as np
from PIL import Image
from production_index import jsonl,read_json,write_rows
from stage_additional_backgrounds import cv2,image,make_donor,extend

ROOT=Path(__file__).resolve().parent
names={"bg72a":"background-wave10","bg72b":"background-wave11"}
name=sys.argv[1] if len(sys.argv)>1 else "bg72a"
lane=ROOT/"lanes"/names[name]
task=next(r for r in read_json(lane/"work.json") if r["name"]==name)
raw=next(r for r in read_json(lane/"imagegen-results.json") if r["name"]==name)
native=image(task["input"])
expected=task["source_rgba_sha256"]
assert sha256(native.tobytes()).hexdigest()==expected
source=native.resize((1440,1080),Image.Resampling.LANCZOS)
render=image(raw["path"]).resize((1920,1080),Image.Resampling.LANCZOS)
dest=lane/"stage"/(name+".png")
source_flat=np.asarray(source)
raw_flat=np.asarray(render)
def feature(arr):
    a=arr.astype(np.float32)
    c=a[:,:,2]-a[:,:,0]
    return cv2.GaussianBlur(c,(0,0),1.5)
a=feature(np.asarray(source.resize((360,270),Image.Resampling.LANCZOS)))
b=feature(np.asarray(render.resize((480,270),Image.Resampling.LANCZOS)))
b=b[:,60:420].copy()
init=np.eye(2,3,dtype=np.float32)
criteria=cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT,90,1e-5
correlation,m=cv2.findTransformECC(a,b,init,cv2.MOTION_AFFINE,criteria,None,5)
m[:,2]*=4
m[:,2]+=np.array([240,0])-m[:,:2].dot(np.array([240,0]))
print(float(correlation),m.tolist())
assert correlation>.86
assert .79<m[0,0]<1.25 and .79<m[1,1]<1.25
assert max(abs(m[0,1]),abs(m[1,0]))<.09
donor=make_donor(raw_flat,m,task["geometry"])
final=extend(donor,source_flat,(240,1680))
assert np.array_equal(final[:,240:1680],source_flat)
Image.fromarray(final).save(dest,compress_level=6)
decoded=image(dest)
assert decoded.tobytes()==final.tobytes()
checker=lane/"candidate-receipts.jsonl"
records=list(jsonl(checker))
for item in records:
    if item["name"]==name:
        item.update(output=str(dest),output_sha256=sha256(dest.read_bytes()).hexdigest(),
                    output_rgba_sha256=sha256(decoded.tobytes()).hexdigest(),
                    asset_generation_scope="current_new_widescreen",
                    verification={"alignment":"low_feature_cloud_color_affine","ecc":round(float(correlation),6),
                                  "affine":m.tolist(),"source_content_box":task["geometry"],
                                  "source_content_protected_rgba":True,
                                  "source_content_stage_sha256":sha256(source.tobytes()).hexdigest(),
                                  "generated_regions_only":True})
write_rows(checker,records)

