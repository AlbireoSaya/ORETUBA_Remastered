"""Extract bounded numerical measurements from the signed ordinary drawings."""
from argparse import ArgumentParser
import time
from concurrent.futures import ThreadPoolExecutor
from sources import *
CACHE=TEMP/"samples"
def sample(k):
    x0,y0,x1,y1=source_box(k)
    a=read_box(k,(x0,y0,x1,y1))
    loc=CACHE/(k+".npz")
    # Keep numeric channels at original coordinates solely for comparisons.
    np.savez_compressed(loc,red=a[:,:,0].astype(np.uint8),
        green=a[:,:,1].astype(np.uint8),blue=a[:,:,2].astype(np.uint8),alpha=a[:,:,3].astype(np.uint8),
        origin=[x0,y0],key=[digest_src(k)])
    return k
def digest_src(k):
    return hashlib.sha256(compact([ROWS[k]["facial"]["mouth"],source_box(k),
        [x["sha256"] for x in parts(k)]]).encode()).hexdigest()
def get(k):
    with np.load(CACHE/(k+".npz"),allow_pickle=False) as d:
        assert str(d["key"][0])==digest_src(k)
        return tuple(d["origin"]),np.stack([d[x] for x in ("red","green","blue","alpha")],axis=-1).astype(np.float32)
def verify(k):
    """Check the measurement cache byte-for-byte against the original."""
    origin,measurements=get(k)
    rect=source_box(k)
    assert tuple(origin)==tuple(rect[:2])
    assert np.array_equal(measurements,read_box(k,rect)),k
    return k

def main():
    ap=ArgumentParser()
    ap.add_argument("--verify",action="store_true")
    args=ap.parse_args()
    CACHE.mkdir(exist_ok=True,parents=True)
    t=time.time()
    keys=[*NORMAL,"kyo01b"]
    remaining=keys if args.verify else [k for k in keys if not (CACHE/(k+".npz")).exists()]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i,k in enumerate(pool.map(verify if args.verify else sample,remaining)):
            if i%150==0: print(i,k,round(time.time()-t,1),flush=True)
    print("OK",len(keys),len(remaining),round(time.time()-t,1))
if __name__=="__main__":main()
