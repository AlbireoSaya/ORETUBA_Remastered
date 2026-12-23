"""Build only one set of playable pictures. Store patch coordinates alongside the pin table."""
from paths import *
from PIL import Image, ImageChops
from collections import defaultdict, Counter
from concurrent.futures import ProcessPoolExecutor
import math, io, time, argparse

def area(r):
    return (r[2]-r[0])*(r[3]-r[1])
def atlas(source,base):
    # Compare all channels, including the RGB hidden by alpha==0.
    mask=ImageChops.difference(source,base)
    bounds=mask.getbbox(alpha_only=False)
    if not bounds:
        return source, []
    def trim(box):
        x,y=box[:2]
        b=mask.crop(box).getbbox(alpha_only=False)
        if b:
            return x+b[0],y+b[1],x+b[2],y+b[3]
    def split(rect):
        x,y,r,b=rect
        best=(0,[])
        for dim in (0,1):
            if rect[dim+2]-rect[dim]<64: continue
            first,second=list(rect),list(rect)
            first[dim+2]=second[dim]=(rect[dim]+rect[dim+2])//2
            parts=[s for s in (trim(first),trim(second)) if s]
            score=area(rect)-sum(map(area,parts))
            if score>best[0]: best=(score,parts)
        return best
    pieces={bounds:split(bounds)}
    while len(pieces)<10:
        parent=max(pieces,key=lambda r:pieces[r][0])
        gain,parts=pieces[parent]
        if gain<max(3200,area(bounds)*.015):break
        del pieces[parent]
        pieces.update({p:split(p) for p in parts})
    if sum(map(area,pieces))>source.width*source.height*.69:
        return source,[]
    by_height=sorted(pieces,key=lambda r:(r[1]-r[3],r[0]-r[2],r))
    max_w=max(r[2]-r[0]for r in pieces)
    def place(limit):
        ax=ay=high=wide=0
        slots=[]
        for x,y,r,b in by_height:
            w,h=r-x,b-y
            if ax+w>limit:
                ay+=high
                ax=high=0
            slots.extend((ax,ay,w,h,x,y))
            high=max(high,h)
            ax+=w
            wide=max(wide,ax)
        return wide*(ay+high),wide,ay+high,slots
    size,w,h,slots=min(place(limit) for limit in range(max_w, min(4096,source.width*2)+1,64))
    if size>source.width*source.height*.82 or max(w,h)>4096:
        return source,[]
    out=Image.new(source.mode,(w,h))
    for n in range(0,len(slots),6):
        u,v,w,h,x,y=slots[n:n+6]
        out.paste(source.crop((x,y,x+w,y+h)),(u,v))
    return out,slots

def proposals(rows):
    directory=SRC/'formal_data/image-library'
    idx=json.loads((directory/'index.json').read_bytes())
    op=next(d['file'] for d in idx['scenes'] if d['scene']=='op.sob' and d['source']=='OT')
    keep={a['sha256'] for item in json.loads((directory/op).read_bytes())['selections']
          if item['request']['role']=='background' for a in item['rendition']['parts']}
    allowed=set()
    for i,(k,size,mode,w,h,pixels,meta) in enumerate(rows):
        if mode not in ('RGB','RGBA') or Path(k).stem in keep or size<6000 or max(w,h)>4096:
            continue
        if 'gamma' in meta:
            with Image.open(SRC/k) as x:
                if abs(float(x.info['gamma'])-.45455)>.0001: continue
        allowed.add(i)
    # Representatives have no parent. Never require more than two reads.
    edges=defaultdict(dict)
    for i,j,n,m in json.loads((QA/'similar.json').read_bytes()):
        if i not in allowed or j not in allowed or n/m<.38: continue
        if rows[i][0].split('/')[1]!=rows[j][0].split('/')[1]:continue
        edges[i][j]=edges[j][i]=n/m
    roots=set()
    unassigned=set(edges)
    while unassigned:
        root=max(unassigned,key=lambda k:(sum(v*v for j,v in edges[k].items() if j in unassigned),-k))
        roots.add(root)
        unassigned.remove(root)
        unassigned.difference_update(edges[root])
    return {i:max((j for j in edges[i] if j in roots),key=lambda j:(edges[i][j],-j),default=None)
            if i not in roots else None for i in allowed}

def convert(task):
    row,ref=task
    k,s,m,w,h,pixel_sha,meta=row
    source=SRC/k
    buf=source.read_bytes()
    assert len(buf)==s and sha(buf)==source.stem
    with Image.open(io.BytesIO(buf)) as decoded:
        original=decoded.convert(m)
    crop=original
    slots=[]
    if ref:
        with Image.open(SRC/ref[0]) as im:
            base=im.convert(m)
        crop,slots=atlas(original,base)
    dst=(GAME/k).with_suffix('.webp')
    if dst.exists():
        payload=dst.read_bytes()
    else:
        output=io.BytesIO()
        crop.save(output,format='WEBP',lossless=True,method=5,quality=90,exact=True)
        payload=output.getvalue()
    assert payload[:4]==b'RIFF' and payload[12:16]==b'VP8L'
    with Image.open(io.BytesIO(payload)) as im:
        assert im.size==crop.size and im.format=='WEBP'
        restored=im.convert(m)
    if slots:
        for n in range(0,len(slots),6):
            u,v,sw,sh,x,y=slots[n:n+6]
            base.paste(restored.crop((u,v,u+sw,v+sh)),(x,y))
        restored=base
    assert sha(restored.convert('RGBA').tobytes())==pixel_sha and restored.tobytes()==original.tobytes(),k
    # Parents used by a child must remain decodable by the same pinned codec.
    pin=[s,w,h,int(m=='RGBA'),len(payload),sha(payload),Path(ref[0]).stem if slots else '',slots]
    safe_write(dst,payload)
    return k,pin

def run(jobs):
    check_root()
    lower_priority()
    rows=json.loads((QA/'raster.json').read_bytes())
    plan=proposals(rows)
    graph={rows[i][0]: rows[j][0] if j!=None else '' for i,j in plan.items()}
    save_json(QA/'proposal.json',graph)
    log=QA/'art.ndjson'
    done={}
    if log.exists():
        done=dict(json.loads(line) for line in log.read_bytes().splitlines())
        for k,pin in done.items():
            assert digest((GAME/k).with_suffix('.webp'))==pin[5]
    keys=[i for i in sorted(plan,key=lambda i:(plan[i] is not None,-rows[i][1])) if rows[i][0] not in done]
    print(len(rows),len(plan),sum(bool(v) for v in graph.values()),'planned',len(keys),'left',flush=True)
    start=time.monotonic()
    with log.open('a',encoding='utf-8') as f,ProcessPoolExecutor(jobs,initializer=lower_priority) as ex:
        work=((rows[i],rows[plan[i]] if plan[i]!=None else None) for i in keys)
        for k,pin in ex.map(convert,work,buffersize=jobs*4):
            done[k]=pin
            f.write(json.dumps([k,pin],separators=(',',':'))+'\n')
            f.flush()
            if len(done)%100==0:
                print(len(done),round(time.monotonic()-start),sum(r[0] for r in done.values()),sum(r[4] for r in done.values()),flush=True)
    assert set(done)==set(graph)
    by_hash={Path(k).stem:pin for k,pin in sorted(done.items())}
    assert len(by_hash)==len(done)
    for k,r in by_hash.items():
        if r[6]:
            assert by_hash[r[6]][6]=='' and by_hash[r[6]][1:4]==r[1:4]
    print('savings',sum(r[0]-r[4]for r in done.values()),'patches',sum(bool(r[6])for r in done.values()))
    save_json(QA/'art.json',done)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--jobs',type=int,default=4)
    run(parser.parse_args().jobs)
