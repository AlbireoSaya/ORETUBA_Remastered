"""Inspect 04's normal scene readbacks without creating new image files."""
from pathlib import Path
import json,hashlib,sys
from PIL import Image
import numpy as np
root=next(r for r in Path(__file__).resolve().parents if(r/'Galgame.md').is_file())
T=root/'临时/Wingless-Stage210-20261220'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
r={}
for folder,version in [('stage01/scene','preview02'),('tone01/personal','preview04')]:
    d=T/'qa'/folder
    out=d/'result.json'
    z=json.loads(out.read_bytes())
    assert z['all_ages'] and z['ok'] and not z['errors'] and z['pin']==json.loads((T/'release'/version/'delta.json').read_bytes())['pck']
    report={'pin':z['pin'],'result':sha(out),'screens':{}}
    for tag,info in z['screens'].items():
        if tag!='load'and not tag.startswith(('live-','reload-','static-')):continue
        path=d/(tag+'.png')
        assert info['visible']=='line-154' and sha(path)==info['sha256']
        rgb=np.asarray(Image.open(path))[:,:,:3]
        assert rgb.shape==(1080,1920,3)
        eyes=np.ptp(rgb[285:361,840:1081],axis=2)
        face=np.ptp(rgb[220:490,815:1116],axis=2)
        report['screens'][tag]={'eye_non_grayscale':int(np.count_nonzero(eyes)),'face_non_grayscale':int(np.count_nonzero(face)),'face_peak':int(face.max())}
        if version=='preview02':assert face.max()==187 and np.count_nonzero(eyes)==10744
        else:assert face.max()==eyes.max()==0
    if version=='preview04':
        c=z['colors']
        for label in ('live','reload'):
            v=c[label]
            assert v['character']=='portrait:asu04f' and v['face']and v['live']
            assert v['alpha']==v['pc_word']==v['camera_word']==0 and v['source_tag']==v['shader_word']==1
            assert [a['blink'] for a in v['stages']]==[0,1,0,1]
            assert all(a['colored']==a['max_chroma']==0 for a in v['stages'])
            assert len(set(a['eye_sha']for a in v['stages']))==4
        assert not c['static']['live']and c['static']['alpha']==1 and c['static']['stages'][0]['max_chroma']==0
        assert c['return-auto']['shader_word']==5 and c['return-auto']['source_tag']==5
        assert all(c[k]['stages'][0]['colored']==18316 for k in ['return-auto','return-off'])
        report['phases']=c
    r[version]=report
b=(json.dumps(r,sort_keys=True,indent=1)+'\n').encode()
out=T/'firstframe/tone-screens-r01.json'
if '--save'in sys.argv:
    with out.open('xb')as f:f.write(b)
assert out.read_bytes()==b
print(sha(out),len(r['preview04']['screens']))