"""Confirm LR201 and the five cropped poses share the same crown at integer registration."""
from measure import roster,sha,read,S,json_value
from PIL import Image
import io,json
import numpy as np


def audit():
    rows,profiles,saved=roster()
    filename=S/'project/motion/asset_map.json'
    assert sha(filename)==saved['project/motion/asset_map.json']
    table=read(filename)
    def get(code):
        r=rows['portrait:'+code]
        offset,n,w,h,inline,registered=table['items'][r['file']]
        assert r['eligible'] and r['id']in registered and not inline and r['size']==[w,h]
        with (S/'Windows/AsukaMotion.assets').open('rb') as f:
            assert f.read(8)==b'AWINGS01' and f.read(32).hex()==table['identity']
            f.seek(offset)
            block=f.read(n)
        assert sha(block)==r['sha256']
        return np.asarray(Image.open(io.BytesIO(block)),dtype='i2')
    donor=get('lr201')
    result={}
    for suffix in 'dfghi':
        code='lr201'+suffix
        target=get(code)
        expected_x=int(profiles['portrait:'+code]['body']['pivot'][0])-496
        possibilities=[]
        a=donor[:70,376:616,3]
        for x in range(expected_x-5,expected_x+6):
            t=target[:24,376+x:616+x,3]
            for y in range(32):
                possibilities.append((float(np.abs(t-a[y:y+24]).mean()),x,y))
        best,runner=sorted(possibilities)[:2]
        assert best[1:]==(expected_x,10) and best[0]<.5 and runner[0]>best[0]*3
        src=donor[10:30,376:616]
        dst=target[:20,376+expected_x:616+expected_x]
        opaque=(src[...,3]>=230)&(dst[...,3]>=230)
        delta=abs(src-dst)
        error=delta[6:][opaque[6:]]
        result[code]=dict(best=best,next=runner,alpha_max=int(delta[...,3].max()),
          first_opaque_mean=float(delta[0][opaque[0]].mean()),common=int(opaque[6:].sum()),
          center_mean=float(error.mean()),center_p99=float(np.percentile(error,99)))
        assert result[code]['center_p99']<=5 and result[code]['center_mean']<.6
    return result


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(audit(),default=json_value))
