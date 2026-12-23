"""Offline grouping of facial marks using original RGB, including NP crop registration."""
from measure import *
from face_seeds import *

def head_info(r):
    i=frame(r)
    tag,l,rgt,m,mask=FACES[i]
    if i>=315:return (525,142.5),tag,l,rgt,m,mask
    x,y=RIGS[i][0][:2]
    return (x*STEP-150,y*STEP-75),tag,l,rgt,m,mask

def patch(k,r,im=None):
    if im is None: im=read_hd(k)
    (x,y),tag,l,rt,m,mask=head_info(r)
    source=norm(im,r["tr"],size=(240,226),box=(x,y-42*1.25),step=1.25)
    return np.asarray(source.convert("L")).astype(np.int16)

def feature_squares(seeds):
    left,right,mouth=seeds
    regions=[]
    for box in (left,right):
        if box:
            x,y,x1,y1=box
            regions.append((x-2,y-4,x1+3,y1+5))
    if mouth:
        x,y=mouth
        regions.append((x-24,y-14,x+24,y+14))
    return regions

def get_census(reg):
    # A small local translation accounts for a different crop or hair accessory in a new costume.
    heads={}
    views={}
    def read_one(k):
        return patch(k,reg[k])
    with ThreadPoolExecutor(max_workers=3) as pool:
        for k,im in zip(reg,pool.map(read_one,reg)):
            views[k]=im
    for k,r in reg.items():
        (x,y),tag,left,right,m,pin=head_info(r)
        if tag not in heads or (native(k) and len(k)<len(heads[tag])):heads[tag]=k
    clusters=defaultdict(list);measurements={}
    for k,r in reg.items():
        (x,y),tag,left,right,m,pin=head_info(r)
        ref=views[heads[tag]]
        now=views[k]
        # Use hair, cheek outlines and the nose for the common head registration.
        valid=np.zeros_like(now,dtype=bool)
        valid[22:192,18:222]=True
        for a,b,c,d in feature_squares((left,right,m)):
            valid[b+35:d+49,a-5:c+5]=False
        valid &= (np.abs(np.roll(ref,2,0)-ref)+np.abs(np.roll(ref,2,1)-ref))>50
        yy,xx=np.nonzero(valid)
        yy,xx=yy[::3],xx[::3]
        if tag not in ("oni","mask","bag","foam","dab") and len(yy)>18:
            def err(dx,dy):
                return float(np.minimum(55,np.abs(ref[yy,xx]-now[yy+dy,xx+dx])).mean())+.025*(abs(dx)+abs(dy))
            e,dx,dy=min((err(i,j),i,j) for i in range(-12,13,3) for j in range(-15,16,3))
            e,dx,dy=min((err(i,j),i,j) for i in range(dx-2,dx+3) for j in range(dy-2,dy+3))
        else:e=dx=dy=0
        if e>32:dx=dy=0
        target=np.roll(now,(-dy,-dx),(0,1))
        evidence=[]
        for a,b,c,d in feature_squares((left,right,m)):
            evidence.append(target[b+42:d+42:2,a:c:2].reshape(-1))
        ink=np.concatenate(evidence) if evidence else np.zeros(1)
        scores=sorted((float(np.minimum(85,np.abs(ink-previous)).mean()),src) for src,previous in clusters[tag])
        score,match=scores[0] if scores else (None,None)
        if not match or score>12.5:
            clusters[tag].append((k,ink));group=k
        else:group=match
        measurements[k]=dict(seed=tag,reference=heads[tag],offset=[dx,dy],edge_score=round(e,2),face=group,near=match,delta=round(score,2) if score is not None else None)
    return measurements,clusters
def main():
    reg=json.loads((TEMP/'reg.json').read_text())
    census,clusters=get_census(reg)
    refs=[k for tag in sorted(clusters) for k,_ in clusters[tag]]
    write(TEMP/"faces.json",tiny(census))
    write(TEMP/"face_refs.json",json.dumps(refs,indent=2))
    print(len(refs),len(clusters))
    for tag in sorted(clusters):
        linked=[v for v in census.values() if v["seed"]==tag]
        largest=max(linked,key=lambda v:sum(map(abs,v["offset"])))
        print(tag,len(linked),len(clusters[tag]),largest['offset'],round(max(v['edge_score'] for v in linked),1))
if __name__=="__main__": main()
