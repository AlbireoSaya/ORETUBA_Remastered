"""Reversible byte-plane PCM packing. Keep all source sample bits and the RIFF header."""
from paths import *
from sound_test import transform
from compression import zstd
import numpy as np, struct, time
from concurrent.futures import ThreadPoolExecutor

def restore(packet):
    b=packet[34]//8
    c=packet[22]
    n=(len(packet)-44)//(b*c)
    x=np.frombuffer(packet[44:],np.uint8).reshape(c,b,n).transpose(2,0,1).copy().view('<u'+str(b)).reshape(n,c)
    s=((x>>1).astype('<i'+str(b))^-((x & 1).astype('<i'+str(b))))
    s=np.cumsum(s,axis=0,dtype=s.dtype)
    s=np.cumsum(s,axis=0,dtype=s.dtype)
    return packet[:44]+s.tobytes()
def pack(key):
    data=(SRC/key).read_bytes()
    rawhash=sha(data)
    assert rawhash==Path(key).stem
    assert data[:4]==b'RIFF' and data[8:16]==b'WAVEfmt ' and data[36:40]==b'data'
    fmt,ch,hz,rate,stride,bits=struct.unpack_from('<HHIIHH',data,20)
    assert fmt==1 and ch in (1,2) and bits in (16,32) and stride==bits//8*ch and hz*stride==rate
    assert struct.unpack_from('<I',data,4)[0]==len(data)-8 and struct.unpack_from('<I',data,40)[0]==len(data)-44
    assert (len(data)-44)%stride==0 and len(data)<64*2**20
    filt=data[:44]+transform(data,0,2,'b')
    blob=zstd.compress(filt,level=9)
    if len(blob)>=len(data)*.965:return key,None
    assert restore(zstd.decompress(blob))==data
    safe_write(GAME/(key+'.zst'),blob)
    return key,[len(data),len(blob),sha(blob),ch,hz,bits,(len(data)-44)//stride]
def generate():
    check_root()
    lower_priority()
    columns=json.loads((QA/'source.json').read_bytes())
    keep=json.loads((QA/'unchanged.json').read_bytes())
    keys=sorted((k for k in keep if k.endswith('.wav')),key=lambda k:-columns[k])
    assert len(keys)==516 and all(k.startswith('formal_data/media/')for k in keys)
    out={}
    with ThreadPoolExecutor(3) as pool:
        for k,row in pool.map(pack,keys,buffersize=6):
            if row:out[k]=row
            if len(out) in [5,25,100,250]:print(len(out),sum(v[0] for v in out.values()),sum(v[1] for v in out.values()),flush=True)
    save_json(QA/'waves.json',out)
    print(len(keys),len(out),sum(v[0] for v in out.values()),sum(v[1] for v in out.values()),flush=True)
if __name__=='__main__':generate()
