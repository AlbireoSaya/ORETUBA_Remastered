"""Verify live first/second framing, source overlap and original-mode identity."""
from measure import HERE, S, T, BEFORE, AFTER, SCALES, roster, sha, read, receipt, json_value
from PIL import Image
from collections import Counter
import hashlib,io,json,re
import numpy as np

def overlap(rows,profiles,manifest):
    path=S/'project/motion/asset_map.json'
    assert sha(path)==manifest['project/motion/asset_map.json']
    lookup=read(path)
    def native(code):
        row=rows['portrait:'+code]
        at,n,w,h,special,ids=lookup['items'][row['file']]
        assert row['eligible'] and row['id'] in ids and not special and row['size']==[w,h]
        with (S/'Windows/AsukaMotion.assets').open('rb') as f:
            assert f.read(8)==b'AWINGS01' and f.read(32).hex()==lookup['identity']
            f.seek(at)
            block=f.read(n)
        assert sha(block)==row['sha256']
        with Image.open(io.BytesIO(block)) as im:
            assert im.mode=='RGBA'
            return np.asarray(im,dtype='i2')
    observed={}
    for code,suffixes,x,w,h in [('lr201','dfghi',424,144,11),('chi01','defgh',408,256,29)]:
        donor=native(code)
        cols=np.nonzero(donor[:h,:,3])[1]
        assert x<min(cols)<=max(cols)<x+w-1
        for variant in suffixes:
            key=code+variant
            target=native(key)
            pivot=lambda k:profiles['portrait:'+k]['body']['pivot']
            dx=int(pivot(key)[0]-pivot(code)[0])
            # Independent integer search on the overlap below the missing region.
            scores=sorted((np.abs(target[:24,x+sx:x+w+sx,3]-donor[sy:sy+24,x:x+w,3]).mean(),sx,sy)
                          for sx in range(dx-4,dx+5) for sy in range(40))
            best,runner=scores[:2]
            assert best[1:]==(dx,h-1) and best[0]<.5 and runner[0]>best[0]*3
            a=donor[h-1:h+16,x:x+w]
            b=target[:17,x+dx:x+w+dx]
            valid=(a[...,3]>230)&(b[...,3]>230)
            observed[key]={'donor':code,'first':best,'next':runner,'width':w,'height':h,
              'native_ink':[min(cols),max(cols)],'common':valid.sum(),
              'common_rgba_mae':np.abs(a-b)[valid].mean(),'common_rgba_max':np.abs(a-b)[valid].max()}
    return observed


def check():
    rows,profiles,manifest=roster()
    old,new={},{}
    summary={}
    assert sha(HERE/'base-a92e9993.gd.txt')==BEFORE and sha(HERE/'base-07a75c33.gd.txt')==AFTER
    for label,data in [('fitbase01',old),('fit02',new)]:
        path,probe=receipt(label,'fit2',manifest)
        result=probe['details']['fit2']
        assert probe['window']==[1440,1080] and result['ok'] and not result['failures'] and result['directed']==20
        actual=path/'body-fit.json'
        assert sha(actual)==result['sha256']
        data.update(read(actual))
        assert len(data)==result['frames']==23*7
        for k,rec in data.items():
            assert k.startswith(rec['id'][9:]+'-') and rec['id'] in rows
            assert len(rec['tops'])==85 and len(rec['rgb'])==64
            if 'png' in rec: assert sha(path/f'body-{k}.png')==rec['png']
        assert sum('png' in rec for rec in data.values())==result['shots']==14
        summary[label]=dict(result,probe=sha(path/'probe.json'))
    assert old.keys()==new.keys()
    same=Counter()
    changes=Counter()
    tips={}
    stripes={}
    for k,r in new.items():
        base=old[k]
        who=r['id']
        assert all(r.get(f)==base.get(f)for f in ('id','face','raw','native','pivot'))
        if k.endswith('-orig'):assert re.fullmatch('[a-f0-9]{64}',r['raw'])
        if who not in SCALES:
            assert r['rgb']==base['rgb']
            same[who]+=1
            continue
        changes[who]+=1
        assert r['rgb']!=base['rgb'] and abs(SCALES[who]-r['scale'])<1e-7
        if k.endswith('-orig'):continue
        row=r['tops']
        if who.startswith('portrait:men'):
            assert row==[0]*85 and min(base['tops'])>40
            tips[k]=dict(top=0,old=min(base['tops']))
            continue
        key='chi01' if who.startswith('portrait:chi')else 'lr201'
        sample=new[key+'-'+k.split('-')[-1]]['tops']
        assert min(row)==min(sample) and min(row)>0
        # Single-pixel edge columns of detached locks may see the next lock below.
        # Report the raw maximum plus a +/-1 x neighbor silhouette check.
        e=max(min(abs(y-yy)for yy in v[max(0,i-1):i+2])for a,v in [(sample,row),(row,sample)]
              for i,y in enumerate(a))
        tips[k]=dict(top=min(row),old=min(base['tops']),ref=min(sample),
                     max_same_column=max(abs(x-y)for x,y in zip(sample,row)),max_nearest=e)
        if 'png' not in r:continue
        with Image.open(path/f'body-{k}.png') as im:
            im=np.asarray(im,dtype='i2')[:100,:,:3]
        mask=np.max(np.abs(im-im[0,0]),axis=-1)>12
        sx,sy=(round(float(v))for v in r['mesh_top'][1:-1].split(','))
        # Full-width live seam readings on the three separate locks, also at .85s.
        bands=[(18,50),(51,76),(100,146)] if key=='chi01' else [(-36,36)]
        occupied=[np.count_nonzero(mask[sy-2:sy+3,sx+a:sx+b],axis=1).tolist()for a,b in bands]
        assert all(min(section)>6 for section in occupied)
        stripes[k]=occupied
    assert changes.keys()==SCALES.keys() and all(n==7 for n in changes.values())
    assert len(same)==10 and all(n==7 for n in same.values())
    assert len(tips)==78 and len(stripes)==8
    return dict(receipts=summary,registration=overlap(rows,profiles,manifest),changed=changes,unchanged=same,
                top_samples=tips,live_seams=stripes,raw=sum('raw' in x for x in new.values()))


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(check(),default=json_value))
