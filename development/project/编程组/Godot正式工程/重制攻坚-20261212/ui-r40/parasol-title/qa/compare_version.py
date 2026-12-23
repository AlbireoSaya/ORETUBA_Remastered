"""Determine whether the version label is missing, displaced or filtered."""
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from assess import digest,read,viewport

HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
QA=ROOT/'临时/Wingless-Parasol-20261219/qa'
REF=HERE.parents[5]/'UI组/六套界面体验稿-r01/风中的阳伞-初始标题-r05/风中的阳伞.png'
V=HERE.parent/'project/r40/parasol/version.png'

def analyze(tag):
    r=QA/tag
    assert r.parent==QA and r.resolve()==r
    reference=viewport(REF).astype(float)
    shot=viewport(r/'ready.png').astype(float)
    manifest=read(HERE.parent/'art/manifest.json')
    img=manifest['files']['version']
    assert digest(V)==img['sha256'] and digest(REF)==manifest['reference']
    with Image.open(V) as ver:
        alpha=np.array(ver)[:,:,3]
    y,x=np.where(alpha!=0)
    ox,oy=img['box'][:2]
    bounds=[int(x.min()+ox),int(y.min()+oy),int(x.max()+ox)+1,int(y.max()+oy)+1]
    xx,yy=82,1020
    w,h=92,35
    roi=shot[yy:yy+h,xx:xx+w]
    def fit(dx,dy):return reference[yy+dy:yy+h+dy,xx+dx:xx+w+dx]
    shifts=[(round(float(np.abs(roi-fit(i,j)).mean()),6),i,j) for i in range(-3,4) for j in range(-3,4)]
    neighbors=[(i,j) for j in range(-1,2) for i in range(-1,2)]
    X=np.array([fit(i,j).ravel() for i,j in neighbors]).T
    weights=np.linalg.lstsq(X,roi.ravel(),rcond=None)[0]
    residual=np.abs(roi.ravel()-X@weights)
    # Geometric integrity via the near-white letter interiors. Neither the sky nor
    # the meadow below the label is near-white in the approved and actual ROI.
    def bright(frame):
        y,x=np.where(frame.min(axis=2)>205.)
        return {'center_xy':[round(float(x.mean())+xx,3),round(float(y.mean())+yy,3)],
                'bounds':[int(x.min()+xx),int(y.min()+yy),int(x.max()+xx)+1,int(y.max()+yy)+1],
                'pixels':int(x.size)}
    data={'ref':digest(REF),'version_texture':digest(V),'screenshot':digest(r/'ready.png'),'alpha_bounds':bounds,
          'ref_letter':bright(fit(0,0)),'actual_letter':bright(roi),'best_integer_translations_mae_dx_dy':sorted(shifts)[:4],
          'local_fitted_3x3_kernel':weights.round(6).reshape(3,3).tolist(),'fitted_mae':round(float(residual.mean()),6),
          'original_mae':round(float(np.abs(roi-fit(0,0)).mean()),6),'fitted_over_8':int((residual>8).sum()),
          'unfitted_over_8':int((np.abs(roi-fit(0,0))>8).sum())}
    out=r/'version-measurement.json'
    with out.open('x',encoding='utf8') as f:json.dump(data,f,indent=2)
    print(tag,json.dumps(data))
if __name__=='__main__':
    for label in sys.argv[1:]:analyze(label)
