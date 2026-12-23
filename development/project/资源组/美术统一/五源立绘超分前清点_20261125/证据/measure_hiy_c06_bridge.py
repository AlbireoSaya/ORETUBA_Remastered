"""Read the two native HIY C06 frames and register their shared body pixels."""
from argparse import ArgumentParser
from contextlib import ExitStack, closing
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import ImageFilter

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from measure_candidates import OriginalReader, DEFAULT_DB, original_db_asset, read_db

KEYS=(("NP","np-v101-bgi1539:data02100.arc:831"),("OTR","OTR:chr.lpk:hiy03e.elg"))
HASHES=("de9ae445a985d894e9338f5f73aaf2a3484dbd15e805318923df8be6bbe37578",
        "2e9875cdd932be5349333b0dea12b6041384b573147f089dee2fc95e581659d9")

def run(a):
    sys.path.insert(0,str(a.registration_tools))
    from verify_pairs import CHARACTER
    with ExitStack() as stack:
        db=stack.enter_context(closing(read_db(a.db)))
        assets={i:original_db_asset(db,key) for i,key in enumerate(KEYS)}
        reader=OriginalReader(stack,assets,a.np_native)
        first,second=(reader.get(i)[0] for i in range(2))
        assert tuple(sha256(image.tobytes()).hexdigest() for image in (first,second))==HASHES
        scale,tx,ty,error,_=CHARACTER.fit(first,second)
        premultiplied=second.convert("RGBa")
        projected=CHARACTER.affine_image(first.convert("RGBa"),scale,tx,ty,(0,0,*second.size),second.size)
        source_alpha=np.asarray(projected)[:,:,3]
        target_alpha=np.asarray(premultiplied)[:,:,3]
        y,x=np.ogrid[:second.height,:second.width]
        covered=(x+.5>=tx)&(x+.5<tx+scale*first.width)&(y+.5>=ty)&(y+.5<ty+scale*first.height)
        iou=np.minimum(source_alpha,target_alpha)[covered].sum()/np.maximum(source_alpha,target_alpha)[covered].sum()
        body=covered&(source_alpha>248)&(target_alpha>248)&(y>=.42*second.height)
        delta=np.abs(np.array(projected.filter(ImageFilter.GaussianBlur(.85)),dtype=np.int16)-
                     np.array(premultiplied.filter(ImageFilter.GaussianBlur(.85)),dtype=np.int16))
        body_difference=delta[body,:3].max(axis=1)
        assert iou>.99 and len(body_difference)>90_000 and body_difference.mean()<1.0
        measured={"first_rgba_sha256":HASHES[0],"second_rgba_sha256":HASHES[1],
                  "first_canvas":list(first.size),"second_canvas":list(second.size),
                  "native_registration_error":round(error,6),"alpha_iou_in_overlap":round(float(iou),8),
                  "opaque_lower_body_pixels":len(body_difference),
                  "blurred_lower_body_mean_rgb_max_delta":round(float(body_difference.mean()),6),
                  "blurred_lower_body_p95_rgb_max_delta":float(np.quantile(body_difference,.95)),
                  "purpose":"worklist_pose_ranking_only_preserve_native_ranges_and_anchors"}
    row={"kind":"merge_pose_groups","left":{"source":KEYS[0][0],"key":KEYS[0][1],"name":"hiy_c06s"},
         "right":{"source":KEYS[1][0],"key":KEYS[1][1],"name":"hiy03e.elg"},
         "left_to_right":{"scale":scale,"translation":[tx,ty]},
         "reason":"此前同画裁决中的实际NP/OTR原生网格桥，以共见衣身区域配准；保留两版完整原件。",
         "evidence":[{"path":str(Path(__file__)),"record":measured}]}
    a.output.write_text(json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n",encoding="utf8")

if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("registration_tools",type=Path)
    parser.add_argument("--output",type=Path,default=HERE/"HIY_C06跨源网格.jsonl")
    parser.add_argument("--db",type=Path,default=DEFAULT_DB)
    parser.add_argument("--np-native",type=Path)
    run(parser.parse_args())
