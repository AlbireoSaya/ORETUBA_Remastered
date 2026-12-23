"""The nine tall sheets excluded by the original single-image import limit.
Extend the same lossless, authenticated packet path, then reprove all pixels.
"""
from paths import *
from bands import tiles,unpack
from bandpack import destination
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
import re

PROOF=QA/'tall-pictures.json'
RETIRED=QA/'tall-pictures-retired.json'
COUNT=9
PIXELS=84162790

def select():
    rows=json.loads((QA/'raster.json').read_bytes())
    picks=[r for r in rows if max(r[3:5])>4096]
    assert len(picks)==COUNT and sum(x[3]*x[4] for x in picks)==PIXELS
    assert all(r[0].startswith(IMAGE_ROOTS[0]) and r[2]=='RGBA' and r[3]*r[4]<16000000 for r in picks)
    return picks

def convert(r):
    k,length,kind,w,h,pixel,_=r
    raw=SRC/k
    assert raw.stat().st_size==length and digest(raw)==raw.stem
    path=destination(k,'.wfi')
    with Image.open(raw) as src:
        assert src.mode==kind and src.size==(w,h)
        data=path.read_bytes() if path.is_file() else tiles(src,8)
        pixels=src.tobytes()
        assert sha(pixels)==pixel and unpack(data).tobytes()==pixels and 0<len(data)<=length
    safe_write(path,data)
    print(raw.stem[:12],length,len(data),flush=True)
    return k,[length,w,h,1,len(data),sha(data),'',[],0,[w,h,8]]

def prepare():
    from deploy import idle
    idle()
    lower_priority()
    with ProcessPoolExecutor(4,initializer=lower_priority) as workers:
        items=dict(workers.map(convert,select()))
    original=sum(r[0]for r in items.values())
    packed=sum(r[4]for r in items.values())
    save_json(PROOF,{'version':PIN,'pixels':PIXELS,'original':original,'packed':packed,'rows':items})
    print(len(items),original,packed,original-packed)

def ready():
    if not PROOF.is_file():return {}
    meta=json.loads(PROOF.read_bytes())
    assert meta['version']==PIN and meta['pixels']==PIXELS
    rows=meta['rows']
    assert len(rows)==COUNT
    for k,size,_,w,h,_,_ in select():
        r=rows[k]
        assert r[:4]==[size,w,h,1] and r[6:]==['',[],0,[w,h,8]]
        assert 0<r[4]<size and re.fullmatch('[a-f0-9]{64}',r[5])
    return rows

def retire():
    retire_encoded(ready(),COUNT,PROOF,RETIRED)

def retire_encoded(rows,count,proof,retired):
    import proof_art
    from deploy import idle
    idle()
    assert len(rows)==count and not retired.exists()
    seal=json.loads(proof_art.SEAL.read_bytes())
    validated=seal['pictures']
    pk,h,_=pck()
    release=pk.parse((GAME/PCK).read_bytes())
    assert sha(release['fast/art.idx'])==seal['evidence']['index']
    assert sha(release['fast/art.gd'])==seal['evidence']['art']
    assert sha(release['fast/data.gd'])==seal['evidence']['data']
    files=json.loads((QA/'unchanged.json').read_bytes())
    paths=[]
    for k,row in rows.items():
        path=GAME/k
        assert path.resolve()==path and path.is_relative_to(GAME)
        assert path.stem in validated and path.stem==files[k]==digest(SRC/k)
        assert digest(destination(k,'.wfi'))==row[5]
        if path.exists():
            assert path.is_file() and path.stat().st_nlink==1 and digest(path)==path.stem
            paths.append(path)
    idle()
    for path in paths:
        assert path.resolve()==path and path.is_relative_to(GAME) and path.stat().st_nlink==1 and digest(path)==path.stem
        path.unlink()
    save_json(retired,{'proof':digest(proof),'seal':digest(proof_art.SEAL),'validated':seal['validation'],'bytes':sum(r[0]for r in rows.values()),'rows':sorted(rows)})
    print('retired owned transitional PNG files',len(paths))
if __name__=='__main__':{'prepare':prepare,'retire':retire}[sys.argv[1]]()
