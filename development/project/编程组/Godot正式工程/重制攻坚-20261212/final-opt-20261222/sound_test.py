from paths import *
from compression import zstd
import numpy as np, subprocess as sp, io, wave
def transform(data,mid,order,mode):
    raw=data[44:]
    b=data[34]//8
    c=data[22]
    dt=np.dtype('<i'+str(b))
    xy=np.frombuffer(raw,dt).reshape(-1,c).copy()
    if mid and c==2:
        lr=xy[:,0]-xy[:,1]
        xy[:,0]=xy[:,1]+(lr>>1)
        xy[:,1]=lr
    for i in range(order):
        xy[1:]-=xy[:-1].copy()
    xy=(xy<<1)^(xy>>(8*b-1))
    xy=xy.view(np.uint8).reshape(len(xy),c,b).transpose(1,2,0).copy()
    if mode=='plane':
        xy=np.packbits(np.unpackbits(xy,axis=2).reshape(c,b,-1,8).transpose(0,1,3,2),axis=3)
    return xy.tobytes()

def test():
    keep=json.loads((QA/'unchanged.json').read_bytes());sizes=json.loads((QA/'source.json').read_bytes())
    ks=[k for k in sorted(keep,key=lambda k:-sizes[k]) if k.endswith('.wav')]
    lower_priority()
    for k in [ks[0],ks[11],ks[23],ks[-110],ks[-201]]:
        orig=(SRC/k).read_bytes();header=bytearray(orig[:44]);raw=orig[44:44+1024*1024]
        if len(orig)>8000000:raw=orig[44+1024*1024*4:44+1024*1024*5]
        import struct
        struct.pack_into('<I',header,4,len(raw)+36);struct.pack_into('<I',header,40,len(raw))
        data=bytes(header)+raw
        x={}
        for order in (1,2,3):
            for mode in ['plane','b']:
                for mid in [0,1] if data[22]==2 else [0]:
                    x[f'{order}{"s" if mid else ""}{mode[0]}']=round(len(zstd.compress(transform(data,mid,order,mode),level=7))/len(data),3)
        flac=sp.run([shutil.which('ffmpeg'),'-hide_banner','-nostdin','-loglevel','error','-i','pipe:0','-c:a','flac','-strict','experimental','-bits_per_raw_sample',str(data[34]),'-f','flac','pipe:1'],input=data,capture_output=True,creationflags=sp.CREATE_NO_WINDOW)
        print(k[-68:-61],data[34],round(len(zstd.compress(data,level=7))/len(data),3),'flac',round(len(flac.stdout)/len(data),3),sorted(x.items(),key=lambda a:a[1])[:5],flush=True)
if __name__=='__main__':test()
