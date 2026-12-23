"""Lossless OT opening backgrounds. The 7 raw camera proof inputs stay raw."""
from paths import *
from bands import tiles,unpack
from bandpack import destination
from concurrent.futures import ProcessPoolExecutor
from PIL import Image
import re

PROOF=QA/'opening-pictures.json'
RETIRED=QA/'opening-pictures-retired.json'
COUNT=5
PIXELS=13023360
ORIGINAL=14831226

def select():
    library=SRC/'formal_data/image-library'
    source=library/'scenes/OT-6b67a7ca13443b11d1c58546.json'
    assert digest(source)=='6ccc6f21c827df0acbbcab5bbf0f65a7673760d305d9222ca7867f00254ac376'
    keys={part['sha256'] for x in json.loads(source.read_bytes())['selections']
          if x['request']['role']=='background' for part in x['rendition']['parts']}
    picks=[r for r in json.loads((QA/'raster.json').read_bytes()) if Path(r[0]).stem in keys]
    assert len(keys)==len(picks)==COUNT and sum(k[3]*k[4] for k in picks)==PIXELS
    assert sum(k[1] for k in picks)==ORIGINAL and all(r[0].startswith(IMAGE_ROOTS[0]) and r[2]=='RGB'and not r[6] for r in picks)
    return picks

def convert(r):
    k,n,mode,w,h,pixels,_=r
    raw=SRC/k
    assert raw.stat().st_size==n and digest(raw)==raw.stem
    path=destination(k,'.wfi')
    with Image.open(raw) as img:
        assert img.mode==mode and img.size==(w,h)
        blob=path.read_bytes() if path.is_file() else tiles(img,8)
        # The earlier inventory normalized every source to RGBA for hashing.
        # Also compare native RGB bytes without an opaque alpha conversion.
        assert sha(img.convert('RGBA').tobytes())==pixels and unpack(blob).tobytes()==img.tobytes()
        assert 0<len(blob)<n
    safe_write(path,blob)
    print(raw.stem[:9],n,len(blob),flush=True)
    return k,[n,w,h,0,len(blob),sha(blob),'',[],0,[w,h,8]]

def prepare():
    from deploy import idle
    idle()
    lower_priority()
    with ProcessPoolExecutor(4,initializer=lower_priority) as workers:
        rows=dict(workers.map(convert,select()))
    total=sum(r[4] for r in rows.values())
    save_json(PROOF,{'version':PIN,'pixels':PIXELS,'original':ORIGINAL,'packed':total,'rows':rows})
    print(len(rows),ORIGINAL,total,ORIGINAL-total)

def ready():
    if not PROOF.is_file():return {}
    p=json.loads(PROOF.read_bytes())
    assert p['version']==PIN and p['pixels']==PIXELS and p['original']==ORIGINAL
    rows=p['rows']
    assert len(rows)==COUNT and sum(r[4]for r in rows.values())==p['packed']
    for k,size,_,w,h,_,_ in select():
        r=rows[k]
        assert r[:4]==[size,w,h,0] and r[6:]==['',[],0,[w,h,8]]
        assert 0<r[4]<size and re.fullmatch('[a-f0-9]{64}',r[5])
    return rows

def retire():
    from scrolls import retire_encoded
    retire_encoded(ready(),COUNT,PROOF,RETIRED)

if __name__=='__main__':{'prepare':prepare,'retire':retire}[sys.argv[1]]()
