"""Compare captured pilot pixels at the matched voice timing, without image export."""
from sources import *
from functools import lru_cache
RELEASE=TEMP.parent/"release"

@lru_cache(maxsize=3)
def probe(label):
    return load(RELEASE/label/"probe.json")["records"]

def delta(label,k,frame):
    records=probe(label)
    data=[];proof=[]
    for phase in ("rest","peak"):
        key=k+"-"+frame+"-"+phase
        record=records[key];path=RELEASE/label/(key+".png")
        assert digest(path)==record["png"]
        x,y=map(round,record["center"])
        with Image.open(path) as original:
            assert 55<=x<=original.width-55 and 35<=y<=original.height-35
            data.append(np.asarray(original)[y-35:y+35,x-55:x+55,:3].astype(np.int16))
        proof.append({f:record[f] for f in ("id","voice","mouth","tick","center","png")})
    change=np.abs(data[0]-data[1]).max(axis=2)>5
    return dict(capture=label,pixels=int(change.sum()),lines=int(change.any(axis=1).sum()),
                columns=int(change.any(axis=0).sum()),evidence=proof)

def main():
    items=[]
    for k in ("hiy07c","ban01","bok01"):
        for frame in ("panel","full"):
            old=delta("base01",k,frame);new=delta("second01",k,frame)
            for a,b in zip(old["evidence"],new["evidence"]):
                for field in ("id","voice","mouth","tick","center"):assert a[field]==b[field]
            items.append(dict(variant=k,frame=frame,baseline=old,pilot=new))
            print(k,frame,old["lines"],new["lines"],old["pixels"],new["pixels"])
    out=TEMP/"pilot-compare.json"
    put(out,compact(dict(band=[110,70],threshold_gt=5,pilot="56b5fbcc",items=items))+"\n")
    print(digest(out))
if __name__=="__main__":main()
