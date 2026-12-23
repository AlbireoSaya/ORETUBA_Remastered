"""核对额发备用来源与相同构图下的原深线，只比较实际采用该层的姿势。"""
from pathlib import Path
import re,argparse
import numpy as np
from audit import OUT,H,need,digest,read,write,encode,active
from sequence import Series
from inspect_pixels import sample,rnd

def foreground(c,k,i,spec,pair,obs,older):
    src=spec[0]
    scale,dx,dy=pair[1:4]
    l,t,w,h=c.profiles[k]["facial"]["eyes"][i]["rect"]
    u,v=np.meshgrid(np.linspace(.04,.96,79),np.linspace(-.26,.34,43))
    x=l+u*w
    y=t+v*h
    target=c.profiles[src]["facial"]["eyes"]
    def dist(j):
        a,b,cw,ch=target[j]["rect"]
        return ((l+w*.5)*scale+dx-a-cw*.5)**2+((t+h*.5)*scale+dy-b-ch*.5)**2
    j=min(range(len(target)),key=dist)
    top,good=sample(obs,src,520,j,x*scale+dx,y*scale+dy)
    normal,m=sample(c,k,520,i,x,y)
    normal2,n=sample(c,k,1800,i,x,y)
    others=[c]
    if k in older.records:others.append(older)
    fields=[(stage.label,t, *sample(stage,k,t,i,x,y)) for stage in others for t in (850,925)]
    lum=lambda a:a[...,0]*.30+a[...,1]*.59+a[...,2]*.11
    valid=good&m&n&np.logical_and.reduce([f[3] for f in fields])
    # 原表情的两次睁眼与同人高眉原表情的暗部相同。纯深区也可能是眉或睫线。
    common=valid&(lum(top)<115)&(lum(normal)<115)&(lum(normal2)<115)&(np.abs(lum(top)-lum(normal))<50)
    denom=int(common.sum())
    vals={}
    for label,t,a,_ in fields:
        bright=int(np.sum(common&(lum(a)>175)))
        vals.setdefault(label,{})[t]=[bright,rnd(bright/denom) if denom else None]
    return {"eye":i,"source_eye":j,"valid":int(valid.sum()),"common":denom,"above_175":vals}

def run(label,version,check):
    need(re.fullmatch(r"wide[0-9]{2}[a-z]?",version),"版本")
    path=H/"renderer/eyes"/version
    c=Series(label,False)
    older=Series("eyes04",False)
    ref=Series("parts02",False)
    shas={}
    for f in ("portrait.gdshader","face.gd","joins.json","lids.json","eyes.gdshaderinc","companion.gd"):
        shas[f]=digest(path/f)
        need(shas[f]==c.runtime["motion/faces/"+f],f+" 未匹配实机")
    guides=read(path/"joins.json")
    pairs=read(path/"lids.json")
    specs={k:r["cover"] for k,r in guides.items() if isinstance(r,dict) and r.get("cover") and k in c.records}
    details=[]
    for k,rec in c.records.items():
        spec=specs.get(k)
        for _,item in rec.values():
            face=item["face"]
            need(face.get("fringe_status") in ("original","matched"),k+" 额发上层未成功取用")
            need((face["fringe_status"]=="matched")==bool(spec),k+" 额发开关")
            need(face["fringe_source"]==(spec[0] if spec else ""),k+" 额发来源")
        if not spec:continue
        peer,source_sha,dest_sha,closed=spec
        need(closed==c.ref[k]==pairs[k][0] and peer not in (closed,k),k+" 闭眼来源")
        r,a,b=(c.rows[n] for n in (k,peer,closed))
        need(a["sha256"]==source_sha and r.get("sha256",r.get("recipe_id"))==dest_sha and
             a["actor_id"]==r["actor_id"]==b["actor_id"] and a["size"]==b["size"],k+" 额发身份")
        need(not any(active(e) for e in c.profiles[peer]["facial"]["eyes"]),k+" 额发来源含睁眼")
        eyes=[foreground(c,k,i,spec,pairs[k],ref,older) for i,e in enumerate(c.profiles[k]["facial"]["eyes"]) if active(e)]
        details.append({"id":k,"number":c.targets.index(k)+1,"source":spec,"eyes":eyes})
    need(bool(details),"没有取用额发层")
    comparable=[e for r in details for e in r["eyes"] if "eyes04" in e["above_175"]]
    need(bool(comparable),"缺少前批对照")
    counts={stage:{t:sum(e["above_175"][stage][t][0] for e in comparable) for t in (850,925)} for stage in (label,"eyes04")}
    n=sum(e["common"] for e in comparable)
    result={"label":label,"version":version,"inputs":shas,"marks":{s.label:s.intact()["captured"] for s in (c,ref,older)},
        "script":digest(Path(__file__)),"coverage":{"ids":len(details),"unique_sources":len({r["source"][0] for r in details}),
                       "compare_eyes":len(comparable),"common_points":n},
        "sum_above_175":counts,"rows":details}
    print(encode(result["coverage"]),encode(counts))
    print(write(OUT/"trials"/label/"fringe.json",encode(result,True)+"\n",check))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("label")
    p.add_argument("version")
    p.add_argument("--check",action="store_true")
    a=p.parse_args()
    run(a.label,a.version,a.check)
