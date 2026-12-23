"""Group portraits from registered torso geometry. Persist numeric evidence only."""
import register as rg
from register import *
from concurrent.futures import ThreadPoolExecutor
import statistics
PROJ=json.loads((HERE/"projection.json").read_text())
TEMP=ROOT/"临时/Wingless-FullMotion-20261219/portraits"

@lru_cache(None)
def features(fam,tag):
    ref=nor_reference(fam)[1]
    return landmarks(gray(ref),roi=(300,145 if tag in ("x","zoom") else 40,622,310),cap=800)

def probe(k):
    im=read_hd(k)
    if im.size!=tuple(META[k]["size"]): raise ValueError("Image size changed "+k)
    mode="native"
    if native(k):
        tr=direct(k)
        score=None
    else:
        mode=np_type(k)
        fit=PROJ[key(k)]
        tr,score=search(features(family(k),mode),gray(im),fit["tr"],steps=((6,2),(1.5,.5)),lock_scale=True)
    x,y,r,b=im.getbbox()
    bound=[x,y,r-x,b-y]
    s,tx,ty=tr
    clip = [(x-tx)/s,(y-ty)/s,(r-tx)/s,(b-ty)/s]
    # Measure only the part common to the original and the catalogue's crop.
    cut = norm(im,tr,size=(150,170),step=8)
    rgba=np.asarray(cut,dtype=np.int16)
    sample = np.concatenate((rgba[:,:,:3]*0+((rgba[:,:,:3].astype(np.int32)-148)*rgba[:,:,3:4]//255).astype(np.int16), rgba[:,:,3:4]//2),-1)
    return dict(k=k,family=family(k),mode=mode,tr=tr,bounds=bound,clip=[round(a,1) for a in clip],edge=score),sample

def diff(aa,bb):
    a,im=aa;b,ref=bb
    # Each group must share the full-scale torso. A close crop alone cannot
    # prove that the unseen hand pose and sleeves are equal.
    top=max(421,a["clip"][1],b["clip"][1])
    bottom=min(1240,a["clip"][3],b["clip"][3])
    sl=np.s_[math.ceil(top/8):math.floor(bottom/8),:]
    changed=np.max(np.abs(im[sl]-ref[sl]),axis=-1)
    n=int((changed>38).sum())
    return n

def group(inventory):
    unions=defaultdict(list)
    for item in sorted(inventory,key=lambda v:(v[0]["family"],v[0]["mode"] not in ("native","s"),v[0]["mode"]!="native",len(v[0]["k"]),v[0]["k"])):
        a,im=item
        candidates=unions[a["family"]]
        scores=sorted([(diff(item,prior),prior[0]["k"]) for prior in candidates])
        a["score"]=scores[0][0] if scores else None
        a["nearest"]=scores[0][1] if scores else ""
        if not scores or a["score"]>105:
            candidates.append(item)
            a["cluster"]=a["k"]
        else:a["cluster"]=scores[0][1]

def main():
    TEMP.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        inventory=list(pool.map(probe,META))
    group(inventory)
    results={a["k"]:a for a,_ in inventory}
    write(TEMP/"reg.json",tiny(results))
    print(len(results),len({v["cluster"] for v in results.values()}),flush=True)
    print("By error:",[(v["k"],v["edge"]) for v in results.values() if v["edge"] and v["edge"]>32])
if __name__=="__main__": main()
