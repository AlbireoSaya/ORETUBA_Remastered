"""Lossless image reuse census. No intermediate artwork is written."""
from paths import *
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import io, time, zlib, numpy as np
def survey(name):
    data=(SRC/name).read_bytes()
    assert sha(data)==Path(name).stem and data[24]==8
    with Image.open(io.BytesIO(data)) as im:
        mode=im.mode
        meta=list(im.info)
        wh=im.size
        img=im.convert("RGBA")
        raw=img.tobytes()
        token=sha(raw)
        # Compare exact, position-sensitive 64 px blocks. Skip uniform blocks.
        tiles={}
        if min(wh)>=128 and mode in ('RGB','RGBA'):
            a=np.frombuffer(raw,dtype=np.uint8).reshape(wh[1],wh[0],4)
            for yy in range(0,wh[1]-63,64):
                for xx in range(0,wh[0]-63,64):
                    buf=a[yy:yy+64,xx:xx+64].copy()
                    if buf.max()!=0 and not np.array_equal(buf[0,0],buf[40,40]):
                        tiles[xx+yy*16384]=zlib.crc32(buf)
        return [name,len(data),mode,*wh,token,meta],tiles
def main():
    check_root()
    lower_priority()
    inv=source_list()
    assert len(inv)==48352 and sum(inv.values())==11750565799
    save_json(QA/'source.json',inv)
    keys=[k for k in inv if k.startswith(IMAGE_ROOTS) and k.endswith('.png')]
    groups=defaultdict(lambda:defaultdict(list))
    res=[]
    matches=[]
    with ThreadPoolExecutor(3) as ex:
        for i,(row,tiles) in enumerate(ex.map(survey,keys,buffersize=10)):
            group=groups[tuple(row[2:5])]
            votes=Counter()
            for xy,crc in tiles.items():
                others=group[xy,crc]
                if len(others)<40:
                    votes.update(others)
                    others.append(i)
            for j,count in votes.most_common(8):
                if count>=max(4,len(tiles)*.12):
                    matches.append([i,j,count,len(tiles)])
            res.append(row)
            if i%500==0: print(i,flush=True)
    save_json(QA/'raster.json',res)
    save_json(QA/'similar.json',matches)
    print(len(res),Counter(str(row[-1])for row in res).most_common(15))
    print('pixel aliases',len(res)-len({tuple(row[3:6]) for row in res}))
    for threshold in (.15,.4,.75,.90):
        selected={i for i,j,n,m in matches if n/m>=threshold}
        print('similar',threshold,len(selected),sum(res[i][1] for i in selected))
if __name__=='__main__':
    main()
