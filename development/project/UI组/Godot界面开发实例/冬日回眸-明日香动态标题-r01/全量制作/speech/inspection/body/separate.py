"""Read only the first PNG scanline for separated tufts in the allowed actor rows."""
import json
import zlib
import numpy as np
from measure import json_value,read,roster,S,T,sha


def top_bytes(stream,n):
    head=stream.read(33)
    assert head[:8]==b'\x89PNG\r\n\x1a\n' and head[12:16]==b'IHDR' and head[24:29]==bytes([8,6,0,0,0])
    w=int.from_bytes(head[16:20],'big')
    assert w==n
    data=b''
    decomp=zlib.decompressobj()
    wanted=w*4+1
    while len(data)<wanted:
        length=int.from_bytes(stream.read(4),'big')
        kind=stream.read(4)
        assert len(kind)==4 and kind!=b'IEND'
        if kind==b'IDAT':
            data+=decomp.decompress(stream.read(min(length,65536)),wanted-len(data))
            if len(data)==wanted:break
            assert length<=65536
            stream.seek(4,1)
        else:stream.seek(length+4,1)
    # PNG filter previous row is zero on row zero. Paeth reduces to left.
    a=np.frombuffer(data,dtype='u1')[4::4]
    if data[0] in (1,4):a=np.cumsum(a,dtype='u1')
    elif data[0]==3:
        a=a.copy()
        for i in range(1,len(a)):a[i]=(int(a[i])+int(a[i-1])//2)&255
    else:assert data[0] in (0,2)
    return a


def scan():
    rows,profiles,freeze=roster()
    metadata=S/'project/motion/asset_map.json'
    assert freeze['project/motion/asset_map.json']==sha(metadata)
    table=read(metadata)
    edges=T/'speech/inspection/body/edges01.json'
    assert sha(edges)=='7408471064ba17edef36d86d475a8abf507cb2da394ee93935e086822e8e63a8'
    previous=read(edges)['rows']
    task=[]
    for k,r in rows.items():
        b=profiles[k]['body']
        if b['scale']*b['pivot'][1]>=1081:continue
        file=r.get('parts',[r])[0]
        offset,n,w,h,inline,ids=table['items'][file['file']]
        assert file['id'] in ids and file['eligible']
        task.append((offset,k,w,inline))
    results={}
    with (S/'Windows/AsukaMotion.assets').open('rb') as g:
        assert g.read(8)==b'AWINGS01' and g.read(32).hex()==table['identity']
        for offset,k,width,inline in sorted(task):
            if inline:
                with (S/'project'/inline[6:]).open('rb')as stream: alpha=top_bytes(stream,width)
            else:
                g.seek(offset)
                alpha=top_bytes(g,width)
            ends=np.flatnonzero(np.diff(np.r_[0,(alpha>=128).astype('i1'),0]))
            runs=ends.reshape(-1,2)
            sizes=runs[:,1]-runs[:,0]
            assert max(sizes,default=0)==previous[k]['runs'][0][2],k
            robust=runs[sizes>=5]
            scale=profiles[k]['body']['scale']
            results[k]={'width':float(np.sum(sizes)*scale),'intervals':runs,
              'spread':round(float((robust[-1,1]-robust[0,0])*scale),2) if len(robust)>1 else 0.}
    return results


if __name__=='__main__':
    if not __debug__: raise ValueError('Assertions required')
    print(json.dumps(scan(),default=json_value))
