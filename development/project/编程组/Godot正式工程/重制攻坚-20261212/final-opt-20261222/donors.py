"""Convert the embedded HD portrait masters once. Rebuild each frame from the stored bytes."""
from paths import *
from PIL import Image
from pictures import atlas
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict, Counter
import numpy as np
import io, zlib
PREFIX='formal_data/portrait-reuse/objects/'
def scan(pair):
    name,raw=pair
    with Image.open(io.BytesIO(raw)) as pic:
        assert pic.mode=='RGBA' and sha(raw)==Path(name).stem and pic.size[0]<=4096
        raster=np.array(pic)
        rows={}
        for y in range(0,pic.height-63,64):
            for x in range(0,pic.width-63,64):
                tile=raster[y:y+64,x:x+64]
                if not np.array_equal(tile[0,0],tile[40,40]):
                    rows[(x,y)]=zlib.crc32(tile.copy())
        return pic.size,rows
def pack(job):
    name,entire,reference,raw=job
    key=Path(name).stem
    original=Image.open(io.BytesIO(entire))
    original.load()
    item=original
    splits=[]
    if reference:
        base=Image.open(io.BytesIO(raw))
        base.load()
        item,splits=atlas(original,base)
    buf=io.BytesIO()
    item.save(buf,format='WEBP',lossless=True,quality=95,method=6,exact=True)
    wire=buf.getvalue()
    restored=Image.open(io.BytesIO(wire)).convert('RGBA')
    if splits:
        for i in range(0,len(splits),6):
            u,v,w,h,x,y=splits[i:i+6]
            base.paste(restored.crop((u,v,u+w,v+h)),(x,y))
        restored=base
    assert restored.size==original.size and restored.tobytes()==original.tobytes()
    rel=PREFIX+key[:2]+'/'+key+'.png'
    row=[len(entire),*original.size,1,len(wire),sha(wire),Path(reference).stem if splits else '',splits]
    safe_write((GAME/rel).with_suffix('.webp'),wire)
    return rel,row
def generate():
    check_root()
    lower_priority()
    pk,head,src=pck()
    selected={k:v for k,v in sorted(src.items()) if k.startswith('portrait-reuse/') and k.endswith('.png')}
    assert len(selected)==97
    probes=defaultdict(list)
    graph=defaultdict(dict)
    with ThreadPoolExecutor(4) as pool:
        for k,(dimensions,tiles) in zip(selected,pool.map(scan,selected.items(),buffersize=7)):
            scores=Counter()
            for xy,crc in tiles.items():
                peers=probes[dimensions,xy,crc]
                scores.update(peers)
                peers.append(k)
            for other,count in scores.items():
                if count>=max(4,len(tiles)*.35):
                    graph[k][other]=graph[other][k]=count
        todo=set(selected)
        roots=set()
        while todo:
            root=max(todo,key=lambda k:(sum(n**2 for v,n in graph[k].items() if v in todo),k))
            roots.add(root)
            todo.remove(root)
            todo.difference_update(graph[root])
        plan={k:'' if k in roots else max((v for v in graph[k] if v in roots),key=lambda v:(graph[k][v],v)) for k in selected}
        print(len(roots),'bases of',len(plan),flush=True)
        work=((n,selected[n],p,selected.get(p))for n,p in plan.items())
        out=dict(pool.map(pack,work,buffersize=6))
    save_json(QA/'donors.json',out)
    print(len(out),'donors',sum(v[0]for v in out.values()),sum(v[4]for v in out.values()),sum(bool(v[6])for v in out.values()))
if __name__=='__main__':generate()
