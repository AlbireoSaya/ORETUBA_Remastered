"""Audit frozen host receipts. Never launch the app or alter images."""
import argparse, ast, hashlib, json, math, re
from collections import Counter
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
U = HERE.parents[2]
S = U.parents[1]
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
H = ROOT / "临时/Wingless-FullMotion-20261219/speech"
T = H / "inspection/stage/blink-lines"
J = S / "project"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def table():
    data = (J / "routes/eyes/traces.gd").read_text("utf8").split("const DATA := ", 1)[1]
    return ast.literal_eval(re.sub(r"Vector[24]\(([^)]+)\)",r"[\1]",data))


def centers():
    """centre, approximate visible iris radii and angle, at 1440 x 1080."""
    result = {"asu21":[(364,259,14,18,-.661),(445,196,14,19,-.661)],
              "asu20":[(886,335,33,40,.5),(1065,439,31,39,.5)]}
    for scene, spec in table().items():
        fx,fy,px,py=spec["frame"]
        a=spec["angle"]
        s,c=math.sin(a),math.cos(a)
        result[scene]=[]
        for eye in spec["eyes"]:
            x,y,w,h=eye["iris"]
            result[scene].append((round((fx+(x-px)*c-(y-py)*s)*1440/1934),
                        round((fy+(x-px)*s+(y-py)*c)*1080/1450),round(w*.745),round(h*.745),a))
    group=[(932,231),(1002,247),(277,354),(356,332),(1223,350),(1293,368),(585,651),(663,628)]
    for i,a in enumerate((.273,-.244,.226,-.334)):
        result["tl2_bg1-"+str(i)]=[(round(x*.9),round(y*.9),10,15,a) for x,y in group[2*i:2*i+2]]
    for pose in range(2):
        for face, both in enumerate([[(92,101),(213,88)],[(89,102),(204,94)],[(98,106),(214,94)]]):
            result[f"room-{pose}-{face}"]=[(round(291.36+.94*(300+x)),round(63.92+.94*(144+y)),16,20,0.) for x,y in both]
    return result


def make_grid(eye, rect):
    # Re-index read-only numerical arrays into the resting local eye axes.
    # No rotation or interpolation is ever written to the observed pictures.
    cx,cy,rx,ry,a=eye
    c,s=math.cos(a),math.sin(a)
    x0,y0,w,h=rect
    hh=round(ry*1.6)+7
    ww=round(rx*1.32)+5
    v,u=np.mgrid[-hh:hh+1,-ww:ww+1]
    src_x=(cx-x0+u*c-v*s).round().astype(int)
    src_y=(cy-y0+u*s+v*c).round().astype(int)
    return (np.clip(src_y,0,h-1),np.clip(src_x,0,w-1)),ww,hh


def spans(rgb, geo, eye):
    """Longest strong straight rising and falling luminance edge in local eye axes.
    Two source pixels of thickness tolerate pixel quantization and AA. Edge length
    ranks a candidate for inspection. Normal lash ink can produce a long span too.
    """
    grid,ww,hh=geo
    samples=rgb[grid].astype(np.int16)
    lum=(samples[:,:,0]+2*samples[:,:,1]+samples[:,:,2])//4
    d=lum[2:]-lum[:-2]
    axis=hh-1
    vals=[]
    for region,offset in [(d[:axis],-axis),(d[axis:],0)]:
        mask=(region>43)
        mask[1:-1,:] |= (region[:-2,:]>43) | (region[2:,:]>43)
        # A gap of one projected pixel may simply be rounding.
        mask[:,1:-1] |= mask[:,:-2] & mask[:,2:]
        padded=np.pad(mask.astype(np.int8),((0,0),(1,1)))
        yy,starts=np.where(np.diff(padded,axis=1)==1)
        _,ends=np.where(np.diff(padded,axis=1)==-1)
        if len(yy)==0:
            vals.append([0,0,0])
            continue
        n=(ends-starts).argmax()
        vals.append([int(ends[n]-starts[n]),int(starts[n]-ww),int(yy[n]+offset)])
    return vals


def ranges(p):
    if p=="asu20": return 17
    return 27


def smooth(a,b,z):
    q=max(0.,min(1.,(z-a)/(b-a)))
    return q*q*(3.-2.*q)


def envelope(p,mode,k):
    elapsed=k/60
    if p=="asu20":
        b=smooth(0,.078,elapsed)*(1-smooth(.121,.265,elapsed))
        return (b,b+.064*b*(1.-b))
    if mode=="joy":
        b=smooth(0,.31,elapsed)*(1-smooth(.78,1.18,elapsed))
        return (b,b)
    if mode=="wake":
        elapsed-=.03
    if elapsed <= .182:
        b=smooth(0,.126,elapsed)
    elif elapsed < .420:
        u=(elapsed-.182)/.238
        b=(1.-smooth(0,1,u))*(1.-.4*u*u)
    else:
        b=0.
    if mode=="wake":
        b=1-(1-b)*smooth(.78,1.68,.77+k/60)
    if p.startswith("tl2_bg1"):
        return (b,b+.044*b*(1.-b))
    return (b,b)


def expected():
    out={"room-art":4}
    for p in centers():
        out[p+"-auto"]=ranges(p)
        out[p+"-B"]=ranges(p)
        if not p.startswith("room"):
            out[p+"-art"]=1
    out.update({"asu21-joy":73,"nar13-joy":73,"kob28a-wake":57})
    return out


def load_data(folder):
    manifest=folder/"stageblink.jsonl"
    raw=[json.loads(x) for x in manifest.read_text("utf8").splitlines()]
    assert len(raw)==1501==len({r["file"] for r in raw})
    assert Counter(x["clip"] for x in raw)==expected()
    return raw


def audit(folder, save):
    actual=json.loads((folder/"actual.json").read_text("utf-8-sig"))
    assert actual["case"]=="stageblink"
    assert actual["helpers"]["inspection/stage/blink-lines/continuous.gd"]==sha(HERE/"continuous.gd")
    assert actual["overlay"]["overlay"]["routes/eyes/lid.gdshader"]==sha(U/"project/routes/eyes/lid.gdshader")
    inputs={s:sha(J/s) for s in ("main.gd","motion.gd","stage.gd","routes/eyes.gd",
        "routes/eyes/traces.gd","routes/eyes/skin.gdshaderinc","routes/group.gd",
        "routes/group/eyes.gdshader","routes/group/ensemble.gd","summer/summer.gd",
        "summer/expression.gdshader","face/face.gd","face/eyelid.gdshader",
        "actor/studio.gd","actor/rig/rig.gd","actor/face/face.gd","actor/face/portrait.gdshader")}
    target=T/folder.name
    if save:
        target.mkdir(parents=True,exist_ok=True)
    raw=load_data(folder)
    people=centers()
    grids,series,report={},{},[]
    thumbs,apertures={},{}
    ideal_delta=0.
    for r in raw:
        clip=r["clip"]
        k=r["frame"]
        series.setdefault(clip,[])
        assert k==len(series[clip])
        series[clip].append(r)
        assert r["file"]==f"{clip}-{k:02d}.png"
        file=folder/r["file"]
        assert sha(file)==r["sha256"]
        im=Image.open(file)
        assert list(im.size)==r["rect"][2:]
        if r["mode"]=="art":
            continue
        p=clip.rsplit("-",1)[0]
        if p not in grids:
            grids[p]=[make_grid(e,r["rect"]) for e in people[p]]
            rois=[]
            for x,y,rx,ry,a in people[p]:
                rw=round(1.68*rx)+11
                rh=round(1.58*ry)+11
                x0,y0,w,h=r["rect"]
                lo=max(x-x0-rw,0)
                top=max(y-y0-rh,0)
                rois.append([lo,top,min(w-lo,rw*2),min(h-top,rh*2)])
            thumbs[p]=rois
        assert abs(r["t"]-series[clip][0]["t"]-k/60)<1e-6
        ideal_delta=max(ideal_delta,max(abs(u-v) for u,v in zip(r["lids"],envelope(p,r["mode"],k))))
        rgb=np.asarray(im)[:,:,:3]
        for n,e in enumerate(people[p]):
            a,b=spans(rgb,grids[p][n],e)
            report.append([p,n,r["mode"],k,round(r["lids"][n],6),a,b])
            grid,ww,hh=grids[p][n]
            _,_,rx,ry,_=e
            v=rgb[grid][hh-ry:hh+ry,ww-rx:ww+rx].astype(np.int16)
            if r["mode"] in ("auto","B"):
                apertures.setdefault(f"{clip}:{n}",[]).append(v)
    assert ideal_delta<1.e-5,ideal_delta
    optical={}
    for key,stack in apertures.items():
        mid=6 if key.startswith("asu20") else 9
        d=np.abs(stack[mid]-stack[0])
        optical[key]=[round(float(d.mean()),3),int((d.max(axis=2)>25).sum()),int(d.max())]
        assert optical[key][1]>10,(key,optical[key])
    diffs={}
    for p in people:
        a,b=series[p+"-auto"],series[p+"-B"]
        assert [x["sha256"] for x in a]!=[x["sha256"] for x in b]
        for sample in (a,b):
            f=np.array([x["lids"] for x in sample])
            assert f[0].max()<.003 and f[-1].max()<.003 and f.max(axis=0).min()>.995
            mid=f[:,0].argmax()
            assert np.all(np.diff(f[:mid+1],axis=0)>-1.e-6) and np.all(np.diff(f[mid:],axis=0)<1.e-6)
        diffs[p]=max(abs(u-v) for x,y in zip(a,b) for u,v in zip(x["lids"],y["lids"]))
    ranked={}
    for p,eyes in people.items():
        for n,e in enumerate(eyes):
            lines=[x for x in report if x[0]==p and x[1]==n]
            for mode in ("auto","B","joy","wake"):
                seq=[x for x in lines if x[2]==mode]
                if not seq: continue
                best=max((x for x in seq if .20<x[4]<.95), key=lambda z:z[6][0])
                ranked[f"{p}:{n}:{mode}"]=[best[3],best[4],*best[6],round(best[6][0]/(e[2]*2),3)]
    info={"rows":len(raw),"dynamic":len(raw)-22,"subjects":len(people),
          "eye_instances":sum(map(len,people.values())),"per_eye_samples":len(report),
          "clips":len(series),"manual_auto_max_delta":max(diffs.values()),"per_pair":diffs,
          "max_analytic_error":ideal_delta,"optical_open_closed":optical,
          "stageblink_sha256":sha(folder/"stageblink.jsonl"),"probe_script":sha(HERE/"continuous.gd"),
          "shader_sha256":sha(U/"project/routes/eyes/lid.gdshader"),
          "base":actual["baseline"],"sources":inputs,"receipt":sha(folder/"actual.json")}
    if save:
        for name,obj in [("metrics",info),("rois",thumbs),("peaks",ranked),("edges",report)]:
            file=target/(name+".json")
            encoded=(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n").encode()
            if file.exists():
                assert file.read_bytes()==encoded
            else:
                file.write_bytes(encoded)
    print("rows %d, eye samples %d, auto/B max=%.9g, sha %s"%
          (len(raw),len(report),max(diffs.values()),info["stageblink_sha256"][:10]))
    print("longest low edges by local px (ink included)")
    print(" ".join(k+"=%d@%d"%(v[2],v[0]) for k,v in sorted(ranked.items(),key=lambda i:-i[1][2]) if k.endswith("auto") and v[2]>30))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--save",action="store_true")
    args=ap.parse_args()
    assert re.fullmatch(r"stageblink\w+",args.run)
    audit(H/"release"/args.run,args.save)
