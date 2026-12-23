"""Trace NAR16's disputed left-edge pixels through both render paths and all dense samples."""
from pathlib import Path
from PIL import Image
import numpy as np
import argparse,sys,json
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
import face
from observe import W,need,base,read,digest
from phases import LEVELS
def measure(label):
    case=W/base.leaf(label)
    face.audit(label)
    folder=case/'lids'
    sample=next(iter(read(folder/'result.json')['samples'].values()))
    box=sample['eyes'][0]['box']
    x,y,w,h=box
    left,top=515-x,420-y
    need(0<=left<=w-9 and 0<=top<=h-5,'outside sheet')
    first=np.array(Image.open(folder/'full/NAR16-open.png'),dtype=np.int16)
    bare=np.array(Image.open(folder/'full/NAR16-bare.png'),dtype=np.int16)
    hair=first[420:425,515:524,:3]
    need(np.array_equal(hair,bare[420:425,515:524,:3]),'raw/open disagreement')
    frames={}
    for n in face.views:
        view=np.array(Image.open(folder/'full'/('NAR16-'+n+'.png')),dtype=np.int16)
        diff=abs(view[:,:,:3]-first[:,:,:3]).max(axis=2)
        lines={}
        for v in range(398,432):
            changed=np.where(diff[v,470:558]>=15)[0]
            if len(changed):lines[str(v)]=int(changed[0]+470)
        frames[n]=dict(rgb=view[422,521,:3].tolist(),max_9x5=int(diff[420:425,515:524].max()),first_delta_ge_15_by_row=lines)
    sheet=np.array(Image.open(folder/(('NAR16_43645'if'uid'in sample else'NAR16')+'-eye01.png')),dtype=np.int16)
    need(sheet.shape[:2]==(5*h,6*w),'grid')
    phases=[]
    for n,f in enumerate(LEVELS[:-1]):
        a=w*(n%6)+left;b=h*(n//6)+top
        pixels=sheet[b:b+5,a:a+9,:3]
        phases.append(dict(percent=f,point=pixels[2,6].tolist(),max_9x5=int(abs(pixels-hair).max())))
    need(len(phases)==30 and all(phases[i]['point']==phases[30-i]['point']for i in range(1,15)),'symmetry')
    return dict(case=label,source=sample['source'],box=box,full=digest(case/'full.json'),phases=phases,frames=frames,
                peak_in_30=max(p['max_9x5']for p in phases),peak_in_11=max(f['max_9x5']for f in frames.values()))
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('new')
    args=a.parse_args()
    rows=[measure(scope+v)for scope in ('face','plotface')for v in ('19',args.new)]
    need(all(rows[n]['source']==rows[n+1]['source'] and rows[n]['box']==rows[n+1]['box']for n in (0,2)),'geometry changed')
    out=W/(base.leaf('nar16-'+args.new)+'.json')
    report=dict(region_inclusive=[515,420,523,424],point=[521,422],scope='Screen pixel check on a disputed hair region only. See full frames for visual review.',records=rows)
    if out.exists():need(read(out)==report,'prior result')
    else:base.emit(out,report)
    print(out,digest(out),[(r['case'],r['peak_in_30'],r['peak_in_11'])for r in rows])
