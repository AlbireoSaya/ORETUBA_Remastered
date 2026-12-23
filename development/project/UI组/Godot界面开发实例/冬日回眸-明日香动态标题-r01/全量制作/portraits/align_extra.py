"""Resolve selected source sprites and RGBA replacement recipes against the original drawings."""
from extra_basis import *
from concurrent.futures import ThreadPoolExecutor

REG=json.loads((TEMP/"reg.json").read_text("utf8"))
CENSUS=json.loads((TEMP/"faces.json").read_text("utf8"))
ARMOR_ANCHOR="extra_kaz_015"

def base_tr(r):
    s=r["size"][1]/(r["native_size"][1]*2)
    return (s,(200-r["native_origin"][0]*2)*s,0.)

def canon(fam):
    if fam=="kaz05":
        row=EX[ARMOR_ANCHOR]
        return norm(read_extra(row),base_tr(row),size=(1200,640))
    return nor_reference(fam)[1]

@lru_cache(None)
def otv(fam):
    r=next(r for r in EX.values() if r["source"]=="OTV" and family_for(r)==fam)
    im=read_extra(r).resize(tuple(v*2 for v in r["native_size"]),Image.Resampling.BILINEAR)
    ref=canon(fam)
    start=fit_initial(ref,im,"v")
    pts=landmarks(gray(ref),roi=(300,45,600,370),cap=850)
    return search(pts,gray(im),start,steps=((7,2),(3,1),(.8,.4)))[0]

def align(k):
    row=ALL_EXTRA[k]
    im=read_extra(row)
    src=row["source"];fam=family_for(row)
    nominal=im.height/(2*row["native_size"][1])
    e=None
    if src=="NP":
        mode=original_name(row)[-1]
        tr=[v*nominal for v in PROJ[fam+"-"+mode]["tr"]]
    elif src=="OTV":
        mode="v"
        tr=[v*nominal for v in otv(fam)]
    else:
        mode="native"
        tr=base_tr(row)
    if mode!="native" or src=="Prelude":
        ref=canon(fam)
        pts=landmarks(gray(ref),roi=(300,65,600,365),cap=700)
        tr,e=search(pts,gray(im),tr,steps=((4,1),(.8,.4)),lock_scale=True)
    x,y,r,b=im.getbbox()
    s,tx,ty=tr
    clip=[(x-tx)/s,(y-ty)/s,(r-tx)/s,(b-ty)/s]
    rec=dict(k=k,family=fam,mode=mode,tr=[round(v,7) for v in tr],
             bounds=[x,y,r-x,b-y],clip=[round(v,2) for v in clip],edge=e,
             rgba=hashlib.sha256(im.tobytes()).hexdigest())
    if fam=="kaz05":
        rec["native_height"]=1192
    else:
        rec["native_height"]=META[nor_reference(fam)[0]]["size"][1]
    return rec

def small(r,im):
    # 4 px cell at native HD. Subtract the neutral background before matching.
    a=norm(im,r["tr"],size=(300,337),step=4)
    x=np.asarray(a,dtype=np.int16)
    return np.concatenate(((x[:,:,:3].astype(np.int32)-145)*x[:,:,3:4]//255,x[:,:,3:4]//2),-1).astype(np.int16)

def distance(a,b,top,bottom,step=1):
    y0=max(0,math.ceil(top/4));y1=min(337,math.floor(bottom/4))
    sl=np.s_[y0:y1:step,::step]
    d=np.max(np.abs(a[sl]-b[sl]),-1)
    return round(float(np.minimum(78,d).sum()/max(1,(np.maximum(a[sl][...,3],b[sl][...,3])>20).sum())),4),int((d>42).sum())

def closest(key,im,r,db):
    full=[]
    for name,(peer,other) in db.items():
        if peer["mode"] in ("x","zoom") or (peer["mode"]=="l" and r["mode"]!="l"):continue
        lo=max(r["clip"][1],peer["clip"][1])
        hi=min(1250,r["clip"][3],peer["clip"][3])
        torso=distance(im,other,420,hi,2)
        face=distance(im,other,max(45,lo),420)
        full.append((torso[0]+face[0],name,torso,face))
    if not full:return
    _,near,t,f=min(full)
    _,body,bt,_=min(full,key=lambda v:(v[2][0],v[3][0],v[1]))
    _,face,_,ff=min(full,key=lambda v:(v[3][0],v[2][0],v[1]))
    r.update(near=near,torso=t,face=f,body_near=body,body_d=bt,face_near=face,face_d=ff)

def main():
    with ThreadPoolExecutor(max_workers=2) as pool: records={r["k"]:r for r in pool.map(align,ALL_EXTRA)}
    write(TEMP/"extra-align.json",tiny(records))
    for fam in sorted({r["family"] for r in records.values()}):
        ks=[k for k,r in records.items() if r["family"]==fam]
        main=[k for k,r in REG.items() if r["family"]==fam and r["mode"] not in ("x","zoom")]
        def one(k):return REG[k],small(REG[k],read_hd(k))
        with ThreadPoolExecutor(max_workers=2) as pool: db=dict(zip(main,pool.map(one,main)))
        for k in sorted(ks,key=lambda k:(ALL_EXTRA[k]["source"]=="OTV",k)):
            r=records[k]
            im=small(r,read_extra(ALL_EXTRA[k]))
            closest(k,im,r,db)
            if fam=="kaz05":db[k]=(r,im)
    write(TEMP/"extra-measured.json",tiny(records))
    print("measured",len(records))
if __name__=="__main__":main()
