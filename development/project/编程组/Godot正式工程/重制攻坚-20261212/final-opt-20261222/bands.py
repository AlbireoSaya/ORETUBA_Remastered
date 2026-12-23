"""Offline lossless scanline experiments against the actual released decoders.
Input is a previously verified image or atlas, never a re-scaled picture."""
from paths import *
from PIL import Image
from concurrent.futures import ProcessPoolExecutor
from compression import zstd
from operator import itemgetter
import io,math,time,struct,statistics
BAND=QA/'bands'
MAGIC=b'WFB1'

def current():
    from build import raw_exceptions
    _,_,src=pck()
    held=raw_exceptions(src)
    if (QA/'keep-pixels.json').is_file():held.update(json.loads((QA/'keep-pixels.json').read_bytes()))
    return {k:v for t in ['art','donors'] for k,v in json.loads((QA/(t+'.json')).read_bytes()).items()
            if Path(k).stem not in held and k not in held}
def entries():
    records={r[0]:r for r in map(json.loads,(QA/'runs/images03/images.ndjson').read_bytes().splitlines())}
    assert len(records)==4852
    return records

def read_packet(k,row):
    p=(GAME/k).with_suffix('.webp')
    buf=p.read_bytes()
    assert len(buf)==row[4] and sha(buf)==row[5]
    with Image.open(io.BytesIO(buf))as image:
        active=image.convert('RGBA' if row[3] else 'RGB')
    if not row[6]:assert active.size==tuple(row[1:3])
    return buf,active

def tiles(image,n,method=5,quality=90):
    w,h=image.size
    assert 2<=n<=8 and 1<=w<=16383 and n<h<=16383
    bands=[int(h*i/n)for i in range(n+1)]
    frames=[]
    for y,y2 in zip(bands,bands[1:]):
        output=io.BytesIO()
        image.crop((0,y,w,y2)).save(output,format='WEBP',lossless=True,quality=quality,method=method,exact=True)
        frame=output.getvalue()
        assert frame[:4]==b'RIFF' and frame[12:16]==b'VP8L'
        frames.append(frame)
    return struct.pack('<4sHHHH',MAGIC,w,h,4 if image.mode=='RGBA'else 3,n)+struct.pack('<%dI'%n,*map(len,frames))+b''.join(frames)
def unpack(buf):
    magic,w,h,c,n=struct.unpack_from('<4sHHHH',buf)
    assert magic==MAGIC and c in (3,4) and 2<=n<=8 and n<h<=16383 and 0<w<=16383
    lengths=struct.unpack_from('<%dI'%n,buf,12)
    idx=12+4*n
    out=Image.new('RGBA'if c==4 else 'RGB',(w,h))
    for i,length in enumerate(lengths):
        y,y2=h*i//n,h*(i+1)//n
        with Image.open(io.BytesIO(buf[idx:idx+length]))as image:
            assert image.size==(w,y2-y)
            out.paste(image.convert(out.mode),(0,y))
        idx+=length
    assert idx==len(buf)
    return out

def transform(image,kind):
    import numpy as np
    # Compare a reversible green difference transform with the gradient.
    v=np.ascontiguousarray(np.asarray(image).transpose(2,0,1))
    if kind.startswith('g'):
        v[0]-=v[1]
        v[2]-=v[1]
    if 'x' in kind:v[:,:,1:]-=v[:,:,:-1]
    if 'y' in kind:v[:,1:,:]-=v[:,:-1,:]
    comp=zstd.compress(v.tobytes(),level=8)
    v=np.frombuffer(zstd.decompress(comp),np.uint8).reshape(v.shape).copy()
    if 'y' in kind:np.cumsum(v,axis=1,dtype=np.uint8,out=v)
    if 'x' in kind:np.cumsum(v,axis=2,dtype=np.uint8,out=v)
    if kind.startswith('g'):
        v[0]+=v[1]
        v[2]+=v[1]
    assert v.transpose(1,2,0).tobytes()==image.tobytes()
    return len(comp)
def experiment(args):
    i,k,row,folder,partitions,predict=args
    old,image=read_packet(k,row)
    result={'source':len(old)}
    if predict:
        for kind in ['gxy','gx','gy','xy']:
            result[kind]=transform(image,kind)
    for n in partitions:
        label='tile'+str(n)
        packet=tiles(image,n)
        assert unpack(packet).tobytes()==image.tobytes()
        safe_write(folder/f'{i}_{n}.wfi',packet)
        result[label]=len(packet)
    return {'file':k,'id':i,'width':image.width,'height':image.height,'channels':int(row[3])+3,'size':result,'sha':sha(image.tobytes())}
def select(records,raw,n):
    groups=[[]for _ in range(5)]
    for k,row in raw.items():
        key=Path(k).stem
        if row[6] or row[4]<95000 or row[1]*row[2]<440000:continue
        groups[(0 if row[1]*row[2]<1e6 else 3 if row[1]*row[2]>=3.1e6 else 1)+int(row[3])].append((records[key][2],k))
    print('samples from groups',[len(g)for g in groups],flush=True)
    keys=[]
    for group in groups:
        g=sorted(group)
        for q in range(n):keys.append(g[int((len(g)-1)*(q+.5)/n)][1])
    assert len(keys)==len(set(keys))
    return keys
def compare(label,n=6,jobs=5,include=True):
    check_root()
    lower_priority()
    raw=current()
    selected=select(entries(),raw,int(n))
    folder=BAND/label
    assert label.isalnum()
    folder.mkdir(exist_ok=False,parents=True)
    parts=[3,5] if include is True else [6,8]
    start=time.monotonic()
    rows=[]
    with ProcessPoolExecutor(int(jobs),initializer=lower_priority)as ex:
        for sample in ex.map(experiment,[(i,k,raw[k],folder,parts,include is True) for i,k in enumerate(selected)]):
            rows.append(sample)
            if len(rows)%10==0:print('progress',len(rows),round(time.monotonic()-start,1),flush=True)
    save_json(folder/'sizes.json',rows)
    for code in rows[0]['size']:
        sizes=[r['size'][code]for r in rows]
        base=[r['size']['source']for r in rows]
        ratio=sorted(v/b for v,b in zip(sizes,base))
        print(code,sum(sizes),[round(ratio[int((len(ratio)-1)*p)],3) for p in [.1,.5,.95]],round(sum(sizes)/sum(base),4))
if __name__=='__main__':compare(*sys.argv[1:])
