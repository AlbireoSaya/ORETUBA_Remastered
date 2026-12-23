"""Compare the intermediate eyelid stroke with sweep09 for the three AI_06 plates."""
from pathlib import Path
import json,re,sys
import numpy as np
from PIL import Image
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from recheck import sample,ORDER,publish,W,T,read,sha

def compare(version):
    assert re.fullmatch(r'[0-9]{2}',version) and version>'09'
    result={}
    stamps={}
    for mode in ('gallery','story'):
        before,stamps[mode+'09']=sample(mode+'09')
        after,stamps[mode+version]=sample(mode+version)
        tags=sorted(tag for tag in before if tag.startswith('AI_06'))
        assert len(tags)==3 and set(tags)<=after.keys()
        for tag in tags:
            old=before[tag]; now=after[tag]
            assert all(old[k]==now[k] for k in ('id','name','shader','source','owners','geometry','pose_time','phases_expected'))
            assert now['shader']=='res://motion/events/paired.gdshader'
            assert old.get('uid')==now.get('uid')
            assert len(old['eyes'])==len(now['eyes'])==2
            assert [a[0] for a in now['phases_expected']]==ORDER
            changed=[phase for phase in ORDER if old[phase]!=now[phase]]
            eyes=[]
            for i,(x,y) in enumerate(zip(old['eyes'],now['eyes']),1):
                assert x['box']==y['box'] and len(x['sha'])==len(y['sha'])==12
                name=f'{tag}-eye{i:02}.png'
                def load(id):
                    with Image.open(W/(mode+id)/'lids'/name) as im:
                        return np.asarray(im,dtype=np.int16)
                a,b=load('09'),load(version)
                assert a.shape==b.shape and a.shape[0]%3==a.shape[1]%4==0
                h,w=a.shape[0]//3,a.shape[1]//4
                differences={}
                for j,phase in enumerate(ORDER[:-1]):
                    row,col=divmod(j,4)
                    delta=np.abs(a[row*h:(row+1)*h,col*w:(col+1)*w]-b[row*h:(row+1)*h,col*w:(col+1)*w]).max(axis=-1)
                    assert bool(delta.any())==(x['sha'][j]!=y['sha'][j])
                    if delta.any():
                        differences[phase]=dict(pixels=int((delta!=0).sum()),max_channel=int(delta.max()))
                eyes.append(differences)
            assert set(eyes[0])|set(eyes[1])<=set(changed)
            result[tag]=dict(changed=changed,eyes=eyes,open_return=old['open']==now['open']==now['return']==old['return'],
                             near_closed=old['p95']==now['p95'],closed=old['closed']==now['closed'])
    assert len(result)==6
    out=W/('paired'+version+'.json')
    digest=publish(out,(json.dumps(dict(before='sweep09',target='sweep'+version,receipts=stamps,samples=result),indent=1)+'\n').encode())
    print(out,digest)
    for k,v in sorted(result.items()):print(k,v['changed'],[len(x) for x in v['eyes']])
    assert all(v['open_return'] and v['near_closed'] and v['closed'] for v in result.values())
if __name__=='__main__':compare(sys.argv[1])
