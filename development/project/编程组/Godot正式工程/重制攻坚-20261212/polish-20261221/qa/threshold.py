"""Numerical readback of existing, unscaled 12-frame viewport strips. No image output."""
import sys, json
from pathlib import Path
import numpy as np
from PIL import Image
if not (sys.dont_write_bytecode and sys.flags.isolated and __debug__):raise SystemExit('use python -B -I -X utf8')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from dense_audit import audit,decode,T,check
def series(label):
    checked=audit(label)
    result={}
    which=T/'qa'/label/'lids'
    for tag,record in decode(which/'result.json')['samples'].items():
        check(abs(record['phases_expected'][3][1]-.1579)<1e-6 and abs(record['phases_expected'][4][1]-.1581)<1e-6)
        for n,item in enumerate(record['eyes']):
            key=f'{tag}-eye{n+1:02d}'
            bx,by,w,h=item['box']
            with Image.open(which/(key+'.png')) as pic: pixels=np.asarray(pic,dtype=np.int16)[:,:,:3]
            check(pixels.shape==(h*3,w*4,3))
            gap=np.abs(pixels[:h,3*w:4*w]-pixels[h:2*h,:w]).max(axis=-1)
            result[key]={'box':item['box'],'maxabs':int(gap.max()),'ge10':int((gap>=10).sum()),'ge32':int((gap>=32).sum()),'ge64':int((gap>=64).sum()),'changed':int(np.count_nonzero(gap)),'source':record['source']}
    return {'checked':checked,'eyes':result,'ge10':sum(d['ge10'] for d in result.values()),'maxabs':max(d['maxabs'] for d in result.values())}
if __name__=='__main__':
    old={}
    for label in sys.argv[1:]:
        values=series(label)
        if old:
            check(all(old[k]['box']==v['box'] and old[k]['source']==v['source'] for k,v in values['eyes'].items()))
        old=values['eyes']
        print(label,values['maxabs'],values['ge10'])
        print([(k,v['maxabs'],v['ge10']) for k,v in old.items()])
        out=T/'qa'/(label+'-threshold.json')
        raw=(json.dumps(values,sort_keys=True,separators=(',',':'))+'\n').encode()
        if out.exists():check(out.read_bytes()==raw)
        else:
            with out.open('xb') as f:f.write(raw)
