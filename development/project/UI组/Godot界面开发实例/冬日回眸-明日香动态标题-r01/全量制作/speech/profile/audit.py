"""Check profile provenance, old vs. new geometry and every donor band without editing art."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from build import *
from functools import lru_cache

@lru_cache(maxsize=5)
def samples(k):
    if k in NORMAL:return get(k)
    box=source_box(k)
    return box[:2],read_box(k,box).astype(float)

def band(tables,j,f):
    (x0,y0),src=samples(j)
    p=tables[j]
    loc=np.linspace(f[0],f[1],128)
    x=p["x"][0]+loc*(p["x"][1]-p["x"][0])
    s=np.linspace(0.,1.,len(p["upper"]))
    top=np.interp(loc,s,p["upper"])
    bottom=np.interp(loc,s,p["lower"])
    y=top[None,:]+np.linspace(f[2],f[3],65)[:,None]*(bottom-top)[None,:]
    assert np.all(x>=x0+.5) and np.all(y>=y0+.5)
    assert np.all(x<x0+src.shape[1]-.5) and np.all(y<y0+src.shape[0]-.5)
    rgba=sample(src,x-x0,y-y0)
    r,g,b,a=np.moveaxis(rgba,2,0)
    # A light/achromatic sample warrants checking against tooth or cheek paint.
    # Record broad bright coverage separately from actual pale neutral bands.
    neutral=((g>196)&(b>183)&(r-g<42))|((g>173)&(r-g<20))|(a<254)
    return dict(id=j,band=f,samples=int(r.size),light=int((g>194).sum()),
        neutral=int(neutral.sum()),alpha_min=round(float(a.min()),2),
        green_max=round(float(g.max()),2),rgb50=pack(np.median(rgba[:,:,:3],axis=(0,1))))

def main():
    ap=ArgumentParser()
    ap.add_argument("--file",type=Path,default=OUT)
    ap.add_argument("--special",default=FINAL_SPECIAL)
    args=ap.parse_args()
    table=load(args.file);sha=digest(args.file)
    data={k[9:]:v for k,v in table.items()}
    validate(data,set(ROWS)-HELD)
    special=load(checked_special(args.special))
    assert set(special)=={"portrait:"+k for k in SPECIAL}
    assert set(table)=={ROWS[k]["id"] for k in data}
    assert all(v==table[k] for k,v in special.items())
    rows=[]
    groups=defaultdict(list)
    stats=Counter();labels=Counter();matrix=Counter()
    for k,r in ROWS.items():
        ref=r["facial"]["mouth"]
        result=dict(id=r["id"],actor=r["actor"],category=r["character_id"],pose=r["pose_id"],
                    parts=[dict(sha256=p["sha256"],offset=p.get("offset",[0,0])) for p in parts(k)])
        rows.append(result)
        if k in HELD:
            result.update(mode="masked")
            continue
        v=data[k]
        source=v.get("donor","")[9:]
        native=v["kind"]=="cavity"
        if source:groups[(source,tuple(v.get("donor_band",[.115,.885,.15,.85])))].append(k)
        old_native=ref.get("preserve",False) or ref["opening"]>=.49
        mode="native" if native else "same_character" if source else "stroke"
        labels[mode]+=1
        old_path="protected" if ref.get("preserve") else "native" if old_native else "redraw"
        matrix[old_path+"_"+v["kind"]]+=1
        if native and not old_native:stats["cavity_in_redraw_path"]+=1
        if old_path=="native" and not native:stats["line_or_teeth_in_native_path"]+=1
        if old_path=="native":stats["old_zoom"]+=1
        if "depth" in v:stats["depth_sampler"]+=1
        if "split" in v:stats["split"]+=1
        if "carry" in v:stats["carry"]+=1
        if "gate" in v:stats["gate"]+=1
        if "gate_width" in v:stats["gate_width"]+=1
        if "enamel" in v:stats["enamel"]+=1
        a=np.array(v["upper"]);b=np.array(v["lower"])
        top=np.array(v.get("top",[v.get("safe",[0,0])[0]]*len(a)))
        bottom=np.array(v.get("bottom",[v.get("safe",[0,0])[1]]*len(a)))
        if np.any(a<=top) or np.any(b>=bottom):
            stats["limits_including_locked_edges"]+=1
        assert np.min(top)>=0 and np.max(bottom)<=r["body"]["size"][1]
        result.update(mode=mode,kind=v["kind"],source=source or (k if native else ""),
            x=v["x"],extent_y=pack([a.min(),b.max()]),stroke_count=len(a),
            actual_gap=round(float(max(b-a)),2),target_gap=v["gap"],
            old_rect=ref["rect"],old_opening=ref["opening"],old_tilt=ref["tilt"],
            old_path=old_path,old_preserve=ref.get("preserve",False),
            corners=pack([(a[0]+b[0])*.5,(a[-1]+b[-1])*.5]))
    points=defaultdict(list)
    for client,p in data.items():
        if "depth" in p:
            points[(p["donor"][9:],tuple(p["depth"]))].append(client)
    deep=[]
    for (j,(x,y)),clients in sorted(points.items()):
        (x0,y0),pixels=samples(j)
        assert .5<=x-x0<=pixels.shape[1]-.5 and .5<=y-y0<=pixels.shape[0]-.5
        col=pack(sample(pixels,np.asarray(x-x0),np.asarray(y-y0)))
        assert col[3]>=254 and col[1]<135 and col[0]>col[1]+15,(j,x,y,col)
        deep.append(dict(id=j,point=[x,y],rgba=col,clients=clients))
    stats["dark_points"]=len(deep)
    stats["dark_green_max"]=max(r["rgba"][1] for r in deep)
    diagnostics=[]
    for (source,f),dst in sorted(groups.items()):
        d=band(data,source,f);d["clients"]=dst
        diagnostics.append(d)
    stats["band_count"]=len(groups)
    stats["source_count"]=len(set(j for j,_ in groups))
    stats["source_points"]=sum(s["samples"] for s in diagnostics)
    stats["source_neutral"]=sum(s["neutral"] for s in diagnostics)
    stats["source_light"]=sum(s["light"] for s in diagnostics)
    assert not stats["source_neutral"] and not stats["source_light"]
    result=dict(sha256=sha,actors=len(set(r["actor"] for r in rows)),rows=len(rows),masked=sorted(HELD),
                visible=len(data),counts=labels,geometry=stats,paths=matrix,kinds=Counter(v["kind"] for v in data.values()))
    print(compact(result))
    for v in diagnostics:
        if v["neutral"] or v["light"]:print(v["id"],v["band"],v["neutral"],v["light"],v["green_max"])
    put(TEMP/(sha+".audit-v2.json"),compact(dict(summary=result,bands=diagnostics,deep=deep,items=rows))+"\n")
if __name__=="__main__":main()
