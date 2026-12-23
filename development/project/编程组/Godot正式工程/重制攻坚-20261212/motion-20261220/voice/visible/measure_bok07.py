"""No image output. Measure existing private full-frame samples against the old probe's pixel box."""
import re
from pathlib import Path
from hiy07 import I,WORK,PACK,read,sha,need,output
from bok07 import OLD
import numpy as np
from PIL import Image

def numeric(s):
    return [float(x) for x in re.findall(r'-?(?:\d+(?:\.\d*)?|\.\d+)',s)]

def raster(p):
    with Image.open(p) as frame:
        return np.asarray(frame)[:,:,:3].astype(np.int16)

def inside(m,rect):
    x,y,w,h=(int(v)for v in rect)
    need(min(x,y)>=0 and w>0 and h>0 and x+w<=m.shape[1] and y+h<=m.shape[0],'offscreen')
    return m[y:y+h,x:x+w]

def bracket(m,rect):
    window=inside(m,rect)
    return dict(rect=rect,sample_pixels=int(window.size),over8=int((window>8).sum()),
                over32=int((window>32).sum()),peak=int(window.max()),mean=round(float(window.mean()),4))

def report(label='bokview07'):
    root=WORK/label
    job=root/'bokview'
    r=read(job/'result.json')
    seal=read(WORK/(label+'-proof.json'))
    need(sha(root/'probe.gd')==seal['given']['probe'] and r['case']=='bokview' and r['pin']==PACK
         and r['all_ages'] and r['ok'] and r['checks']['frames-saved'],'target gate')
    shots=r['shots']
    need(set(shots)=={'open','rest','static'},'missing frame')
    origin=read(OLD/'talk/bok.json')
    old=next(x for x in origin['takes']['high']['samples'] if x.get('frame_file')=='bok_high_peak.png')
    old_png=OLD/'talk'/old['frame_file']
    need(sha(old_png)=='a81a586ef9943557b41e013dc3e5305a1744d8ba71321a285e1452e7a26f9929','original')
    images={}
    links={}
    for n,v in shots.items():
        p=job/(n+'.png')
        need(sha(p)==v['sha256'] and v['location']==['OT','s03_15a.sob','line-156'],'key')
        f=raster(p)
        need([f.shape[1],f.shape[0]]==v['texture_size'],'actual dimensions')
        images[n]=f
        links[n]=dict(sha256=v['sha256'],frame=v['frame'],size=v['texture_size'],mode=v['policy']['mode'],
                      mouth=next((x['mouth']for x in v['pose']['actors'] if x['id']=='portrait:bok01'),None),
                      exact_old_box=bool(np.array_equal(inside(f,old['region']),raster(old_png))))
    live=shots['open']
    rec=next(x for x in live['tree']['branch']if 'face_stretch' in x)
    win=numeric(live['window_position'])
    tr=numeric(live['window_screen'])
    def local(box):
        raw=numeric(rec[box+'_screen'])
        return [round(raw[0]-win[0]),round(raw[1]-win[1]),round(raw[2]),round(raw[3])]
    face=local('face')
    mouth=local('mouth')
    bands={'legacy':old['region'],'client_face':face,'client_mouth':mouth,
           'mouth_surround':[mouth[0]-9,mouth[1]-10,mouth[2]+18,mouth[3]+22]}
    comparisons={}
    for a,b in [('open','rest'),('open','static'),('rest','static')]:
        delta=np.max(np.abs(images[a]-images[b]),axis=2)
        comparisons[a+'-'+b]={k:bracket(delta,box) for k,box in bands.items()}
    return dict(analysis='Measured screen transforms and pixel differences only. No generated images.',
                capture=sha(job/'result.json'),probe=seal['given']['probe'],review=sha(Path(__file__)),
                references=links,window_position=win,window_screen=tr,final=live['final'],stretch=live['stretch'],
                slot={k:rec[k] for k in ('path','canvas','stretch_canvas','screen','face_stretch','mouth_stretch','mouth_screen')},
                delta= [face[0]-old['region'][0],face[1]-old['region'][1]],comparisons=comparisons)

if __name__=='__main__':print(output(WORK/'bokview07-measurements.json',report()))
