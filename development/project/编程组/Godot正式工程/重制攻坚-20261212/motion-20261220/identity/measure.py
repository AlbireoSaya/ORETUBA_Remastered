"""Measure independent source / selected-raster landmark agreement. No derivative assets."""
from selection import *
import functools, time, io
import numpy as np
from PIL import Image

checked = {}
@functools.lru_cache(maxsize=10)
def read(path, size, token):
    assert path.is_relative_to(root) and path.is_file()
    b = path.read_bytes()
    assert hashlib.sha256(b).hexdigest()==token
    a = Image.open(io.BytesIO(b))
    assert a.size==size and a.mode=='RGBA', (path,size,a.mode,a.size)
    checked[str(path.relative_to(root).as_posix())]=token
    a.load()
    return a

def base_layers(row, formal):
    if formal:
        parts = row['parts']
        for index, p in enumerate(parts):
            if index==0:
                x=y=0
            elif p['role']=='patch':
                x,y,x1,y1=row['composition']['patch_rect']
                assert [x1-x,y1-y]==p['raster_size']
            else:
                continue # native drawing overlays verified separately
            yield read(L/p['path'],tuple(p['raster_size']),p['sha256']),int(x),int(y)
    else:
        for p in row.get('parts',[row]):
            x,y=p.get('offset',[0,0])
            yield read(root/p['file'],tuple(p['size']),p['sha256']),int(x),int(y)

def rgba(layers, positions):
    out=np.zeros((len(positions),4),dtype=np.float32)
    for im,x,y in layers:
        points=np.floor(positions-(x,y)).astype(np.int32)
        ok=np.nonzero(((points>=0)&(points<im.size)).all(axis=1))[0]
        if len(ok):
            px=im.load()
            out[ok]=[px[i,j] for i,j in points[ok].tolist()]
    out[:,:3] *= out[:,3:4]/255.0
    return out

def samplepoints(row):
    sz=np.array(row['body']['size'])
    eye=row['facial'].get('eyes') or []
    mouth=row['facial'].get('mouth') or {}
    rng=np.random.default_rng(1220)
    body=rng.random((4000,2))*sz
    face=[]
    for b in [*eye,mouth]:
        if not b.get('rect'):continue
        l,t,w,h=b['rect']
        wh=np.maximum((w,h),5)
        face.append((rng.random((1050,2))*1.28-.14)*wh+(l,t))
    if not face:
        face=[(rng.random((1300,2))-.5)*sz[1]*.16+row['body']['head']]
    return np.vstack([body,*face])

def score(px,q):
    a=px[:4000]; b=q[:4000]
    show=np.maximum(a[:,3],b[:,3])>64
    diff=np.abs(a[show]-b[show])
    f=np.abs(px[4000:]-q[4000:])
    return [round(float(x),3) for x in (np.mean(diff),np.mean(diff[:,3]),np.mean(f),np.mean(f.max(axis=1)>48)*100)]

def affine(i,row):
    sw,sh=art[i]['size']
    fw,fh=row['parts'][0]['raster_size']
    return [fw/sw,fh/sh,0,0]

def unique_key(row):
    return (tuple((p['role'],p['sha256']) for p in row['parts'] if p['role'] in {'base','patch','main','master'}),tuple(row['composition'].get('patch_rect') or []))
def scan():
    t=time.monotonic()
    cache={}
    rows=[]
    for k,row in sorted(pict.items(),key=lambda item:unique_key(item[1])):
        fs=unique_key(row)
        for i in row['raw_membership']:
            key=(fs,i)
            if key in cache:
                rows.append([k,i,*cache[key]])
                continue
            target = art[i]
            x=affine(i,row)
            if target.get('sha256')==row['parts'][0]['sha256'] and row['operation']=='file':
                for p in (L/row['parts'][0]['path'],root/target['file']):
                    if str(p.relative_to(root).as_posix()) not in checked:
                        token=sha(p)
                        assert token==target['sha256']
                        checked[str(p.relative_to(root).as_posix())]=token
                data=[x,[0.,0.,0.,0.],'identical']
            else:
                layers=list(base_layers(row,True))
                sample=list(base_layers(target,False))
                points=samplepoints(reg[aliases[i]])
                px=rgba(sample,points)
                data=[x,score(px,rgba(layers,points*x[:2]+x[2:])),'probes']
            cache[key]=data
            rows.append([k,i,*data])
            if len(cache)%200==0:
                print(len(cache),len(rows),round(time.monotonic()-t,2),flush=True)
                write(II/'samples.work.json',rows)
    write(II/'samples.json',rows)
    write(II/'physical.json',checked)
    print(len(rows),len(checked),len(cache),round(time.monotonic()-t,2))
if __name__=='__main__':
    scan()
