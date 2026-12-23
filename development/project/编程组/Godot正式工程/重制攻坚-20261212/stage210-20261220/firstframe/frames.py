"""Check only 04's normal 160 captures, no image write or external service."""
from pathlib import Path
import sys,json,hashlib
root=next(q for q in Path(__file__).resolve().parents if(q/'Galgame.md').is_file())
T=root/'临时/Wingless-Stage210-20261220'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
import numpy as np
from PIL import Image

boxes={'clip':[1079,159,1154,258],'collar':[883,484,1036,588],'neckline':[951,416,995,481],'nose':[935,355,961,383],'left_eye':[870,302,931,354],'right_eye':[978,295,1041,353],'ribbon':[1102,469,1221,604],'fringe':[817,158,915,274]}
def marks(va,vb,R=12):
 out={}
 for name,(x,y,u,v) in boxes.items():
  ref=va[y:v,x:u].astype('f')
  ref-=ref.mean()
  W=np.lib.stride_tricks.sliding_window_view(vb[y-R:v+R,x-R:u+R],(v-y,u-x))
  norm=np.sqrt(np.maximum(1,np.sum(W*W,axis=(-1,-2),dtype=np.float64)-np.sum(W,axis=(-1,-2),dtype=np.float64)**2/ref.size))*np.sqrt((ref*ref).sum())
  corr=np.einsum("ijkl,kl->ij",W,ref)/norm
  i,j=np.unravel_index(np.argmax(corr),corr.shape)
  out[name]=[int(j)-R,int(i)-R,round(float(corr[i,j]),4)]
 return out

def detail(img):
    a=img[150:705,856:1010]
    return round(float(np.abs(4*a[1:-1,1:-1]-a[1:-1,:-2]-a[1:-1,2:]-a[2:,1:-1]-a[:-2,1:-1]).mean()),4)
result={}
for name,pin in [('portrait01','f483d94b663512c9415f2f26e34bdab879681396f5d1ac634d66f0d487f88221'),('portrait02','e830c92993e6b22ae93a4c1a35198ba0f32c151c553a4777dfbb340a9e52eb8a')]:
    q=T/'qa'/name/'wider'
    z=json.loads((q/'result.json').read_bytes())
    assert z['pin']==pin and z['all_ages'] and z['ok']and not z['errors']
    result[name]={'qa_sha256':sha(q/'result.json'),'pin':z['pin']}
    for line,pc,old,new in [('66',9671,'portrait:asu_b10l','portrait:asu02m'),('70',10106,'portrait:asu02m','portrait:asu_b10l')]:
        target='auto-line-'+line
        views=[r for r in z['traces']if r['interval']==target and r['pass']=='post']
        frames=[r for r in views if r.get('pc')==pc]
        assert frames and all(len(r['surfaces'])==2 and r['ms']==300 for r in frames)
        hand=next(r for r in views if r.get('saved')==target+'-handover')
        live=hand['layers'][0]['parts'][0]
        assert live['actor']['id']==new and live['actor']['mode']=='dynamic'
        for r in frames:
            a,b=[p['layers'][0]for p in r['surfaces']]
            if name=='portrait01':
                assert a['alpha']==b['alpha']==1 and not a['parts'] and not b['parts']
            else:
                assert a['alpha']==b['alpha']==0 and len(a['parts'])==len(b['parts'])==1
                active,mirror=a['parts'][0],b['parts'][0]
                assert active['name']=='MotionPortrait' and active['uid']==live['uid'] and a['uid']==mirror['echo']['donor']
                assert mirror['name']=='_PortraitLayer' and mirror['echo']['base']==active['drawings'][0]['base']
                assert active['actor']['id']==(old if r['clock']-r['start']<150 else new)
                assert active['actor']['ready']and active['actor']['mode']=='dynamic'
        item=live['drawings'][0];raw=z['resources'][item['source']];composite=z['resources'][item['base']]
        assert item['composed']==(line=='70'and name=='portrait02')
        assert composite['size']==('(2365.0, 2705.0)'if line=='66'else '(1608.0, 1839.0)'if name=='portrait02'else '(473.0, 541.0)')
        frames_to_measure={}
        for suffix in ('left','cut','last','handover'):
            key=target+'-'+(str(pc)+'-' if suffix!='handover'else '')+suffix
            f=q/(key+'.png');assert sha(f)==z['screens'][key]['sha256']
            frames_to_measure[suffix]=np.asarray(Image.open(f).convert('L'),dtype='f')
        measure={s+'_'+d:marks(frames_to_measure[s],frames_to_measure[d]) for s,d in [('left','cut'),('cut','last'),('last','handover')]}
        result[name][line]={'post_frames':len(frames),'actor':new,'live_uid':live['uid'],'source':raw,'base':composite,'movement':measure,'detail':{s:detail(m)for s,m in frames_to_measure.items()}}
        print(name,line,measure['last_handover'],result[name][line]['detail'])
out=T/'firstframe/frames-r01.json'
b=(json.dumps(result,ensure_ascii=False,indent=1,sort_keys=True)+'\n').encode()
if '--save'in sys.argv:
    with out.open('xb')as f:f.write(b)
assert out.read_bytes()==b
print(sha(out))