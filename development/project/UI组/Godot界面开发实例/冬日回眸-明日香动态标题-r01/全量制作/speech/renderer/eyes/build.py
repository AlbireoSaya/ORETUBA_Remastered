"""Build and verify coordinate-only lid registers in an isolated directory.

No texture files are written. The input index must match the approved r2
portrait catalogue, including any replacement parts and their source checks.
"""
from collections import Counter
from pathlib import Path
import argparse
import hashlib
import sys
import numpy as np
from contours import ROWS, CAT, BASE, SP, ROOT, records, generate, read, sample, load, digest, compact, U, V, smooth, seam, shift
from margins import cuts
sys.path.insert(0,str(SP.parent/"faces"))
from pair_lids import compatible, fringe

BASE_LIDS = BASE / "faces/lids.json"
FINAL = SP / "project/motion/faces"
BARS = {"portrait:aki0%dk" % n for n in range(1,5)} | {"portrait:extra_mis_030_v1370"}

def choose():
    # The registration of a source figure can differ from its donor by a
    # fractional pixel; preserve all of it when a different donor is used.
    entries=load(BASE_LIDS)
    assert len(entries)==958
    assert digest(BASE_LIDS)=="52f6dd4645d838beb427387271500384f98b53372755c6c09fb916e6033309e2"
    changes={}
    for key,v in entries.items():
        current=key[9:]
        ref=v[0][9:]
        new=ref
        if v[0] in BARS:
            if ref.startswith("aki"):
                new=current[:5]+("e" if current.startswith(("aki03","aki04")) else "m")
            else:
                new="extra_mis_031_v1376"
        if ref.startswith("har") and ref.endswith("l"):
            new=current[:5]+"n"
        where=ROWS[current]
        if "眼镜" in where["outfit"] or where["facial"].get("occlusion")=="glasses":
            continue
        if ref in ("hiy01k","hiy02k","hiy03k","hiy04k","hiy07k"):new=ref[:-1]+"a"
        if ref=="extra_hiy_001_v240":new="extra_hiy_001"
        if ref in ("hiy_c12x","hiy_c12l"):new=ref.replace("c12","c02")
        raised=current in ("aki01g","aki02g","aki03g","aki04g","har01g","har02g")
        if raised:new=current[:-1]+"a"
        if ref==new:continue
        rs,rx,ry=where["registration"]["transform"]
        ds,dx,dy=ROWS[new]["registration"]["transform"]
        assert len(records(new))==len(records(current))
        assert all(z.get("closed") for z in records(new))
        assert ROWS[new]["eligible"] and compatible(where,ROWS[new],ds/rs)
        assert CAT[new]["actor_id"]==CAT[current]["actor_id"]
        assert not ("portrait:"+new) in BARS
        v[0]="portrait:"+new
        if ref=="extra_mis_030_v1370":
            v[2]=round(dx-(ds/rs)*rx,3)
            v[4]=[.74,.79]
        if ref.startswith("har") and ref.endswith("l"):
            v[4]=[.79,.75]
        if new.startswith(("hiy","extra_hiy")) or raised:
            v[4]=[.489,.470]
        assert abs(v[1]-ds/rs)<.0001
        assert abs(v[2]-(dx-(ds/rs)*rx))+abs(v[3]-(dy-(ds/rs)*ry))<.03
        changes[key]=ref
    assert not any(v[0] in BARS for v in entries.values())
    return entries,changes


def compare_head(k,v):
    """Numerical secondary check outside the active lid and brow."""
    d=v[0][9:]
    scale,dx,dy=v[1:4]
    a,b=np.meshgrid(np.linspace(-.41,1.41,65),np.linspace(-.91,.97,52))
    rim=(b<-.54)|((b<.7)&((a<-.28)|(a>1.28)))
    errors=[]
    for e in records(k):
        x,y,w,h=e["rect"]
        u=x+w*a[rim]; w0=y+h*b[rim]
        first=sample(k,u,w0)
        second=sample(d,u*scale+dx,w0*scale+dy)
        errors.extend(np.abs(first-second))
    return [round(float(np.mean(np.minimum(errors,85))),3),
            round(float(np.mean(np.asarray(errors)>68)),5)]


def record_details(k,v,guides):
    guide=guides["guides"] if isinstance(guides,dict) else guides
    (left,top),Y=read(v[0][9:])
    scale,dx,dy=v[1:4]
    cut=(scale,dx-left,dy-top)
    v[4]=[round(float(np.median(row[3][13:36]))*.001,3) for row in guide]
    v[5]=[fringe(e,Y,cut) for e in records(k)]
    assert all(.18<=q<=1.05 for q in v[4]),k


def secondary(k,pair):
    ref=pair[0][9:]
    d=dict(asu01n='asu01e',asu03n='asu03a',asu04n='asu04a',asu07n='asu07a',asu08n='asu07a',kob04e='kob04a',sak01d='sak01e',sak02d='sak02e').get(ref)
    if ref.startswith('asu_')and ref[-3:-1] in ('15','06','21','30'):d=ref[:-3]+'02'+ref[-1]
    if ref.startswith('aki0')and ref.endswith(('e','m')):d=ref[:-1]+'a'
    if not d or d not in CAT:return None
    offset=-.5 if ref in ('asu_b15l','asu_d30x') else 0.
    registration=np.array(ROWS[ref]['registration']['transform'])+[0.,0.,offset]
    if CAT[ref]['size']!=CAT[d]['size'] or not np.allclose(registration,ROWS[d]['registration']['transform']):return None
    if not CAT[d].get('sha256'):return None
    assert all(e['closed'] for e in records(d))
    assert CAT[d]['actor_id']==CAT[k]['actor_id']
    return d

def caps(table,pairs):
    for key,entry in table.items():
        if isinstance(entry,dict):continue
        k=key[9:];pair=pairs[key]
        d=secondary(k,pair)
        if d is None:continue
        sc,dx,dy=pair[1:4];ref=pair[0][9:]
        offset=-.5 if ref in ('asu_b15l','asu_d30x') else 0.
        assert compatible(ROWS[k],ROWS[d],sc)
        error=compare_head(k,[CAT[d]['id'],sc,dx,dy+offset])
        assert error[0]<11 and error[1]<.07,(k,d,error)
        assert CAT[d]['size']==CAT[ref]['size']
        for side,(eye,row) in enumerate(zip(records(k),entry)):
            x,y,w,h=eye['rect']
            xx=(x+U[None,:]*w)*sc+dx;yy=(y+V[:,None]*h)*sc+dy
            a,b=sample(ref,xx,yy),sample(d,xx,yy+offset)
            diff=np.minimum(abs(a-b)/87,1)
            level=.325 if ref.startswith('asu_') else .31
            u=np.asarray(row[0])*.001
            dest=np.asarray(row[3])*.001
            y1=np.minimum(dest-.09,.485)
            aim=np.clip(u+.105,level,y1)
            cost=diff*1.4+(shift(diff,1)+shift(diff,-1))*.58+np.abs(V[:,None]-aim)*3.
            cost+=np.clip(V[:,None]-y1,0,1)*28.
            patch=smooth(V[seam(cost,.034,3)],2)
            if ref.startswith('asu_') and ref[-3:-1]=='15':
                if side:
                    patch=np.maximum(patch,np.interp(U,[.69,.80,.89,1.0],[.26,.32,.41,.49]))
                else:
                    patch=np.minimum(patch,np.interp(U,[0,.21,.36,.62,.83,1.0],[.35,.33,.20,.148,.18,.19]))
            if ref.startswith('sak') and k.endswith('h'):
                patch=np.interp(U,[0,.15,.26,.41,.61,.78,1], [.59,.61,.61,.60,.55,.43,.38]) if side==0 else np.zeros_like(patch)
            row[2]=np.rint(patch*1000).astype(int).tolist()
        table[key]={'guides':entry,'cover':[CAT[d]['id'],CAT[d]['sha256'],CAT[k].get('sha256',CAT[k].get('recipe_id','')),pair[0]]}
    return table

def register():
    table,changes=choose()
    result=caps(cuts(generate(table,table)),table)
    old=load(BASE_LIDS)
    for key,k0 in changes.items():
        k=key[9:]
        v=table[key]
        stats=compare_head(k,v)
        assert stats[0]<11 and stats[1]<.07,(k,stats)
        record_details(k,v,result[key])
        changes[key]=dict(prior=k0,current=v[0][9:],outer_error=stats)
    assert all(table[k]==old[k] for k in old if k not in changes)
    return table,result,changes

def validate(lids,joins):
    counts=Counter()
    assert len(lids)==958 and len(joins)==933 and set(joins)<=set(lids)
    for key,pair in lids.items():
        src=ROWS[key[9:]]
        ref=ROWS[pair[0][9:]]
        assert compatible(src,ref,pair[1]) and pair[0] not in BARS,key
        if key not in joins:
            assert src["facial"].get("occlusion")=="glasses" or "眼镜" in src["outfit"]
            counts["glasses"]+=1
            continue
        record=joins[key]
        guides=record["guides"] if isinstance(record,dict) else record
        e=records(key[9:])
        assert len(guides)==len(e)==len(pair[4])==len(pair[5])
        counts["eyes"]+=len(guides)
        counts["fringe_strips"]+=int("cover" in record)
        if "tears" in record:
            counts["tearful"]+=1
            assert len(record["tears"])==len(e)==2
            w,h=CAT[key[9:]]["size"]
            for x,y,rx,ry in record["tears"]:
                assert rx>0 and ry>0 and x>=rx and y>=ry and x+rx<w and y+ry<h
        if "cover" in record:
            peer,donor_sha,src_sha,primary=record["cover"]
            assert pair[0]==primary and peer!=primary
            assert len(donor_sha)==len(src_sha)==64
            assert CAT[peer[9:]]["sha256"]==donor_sha
            assert CAT[key[9:]].get("sha256",CAT[key[9:]].get("recipe_id",""))==src_sha
            assert compatible(src,ROWS[peer[9:]],pair[1])
            width,height=CAT[peer[9:]]["size"]
            for eye in e:
                x,y,w,h=eye["rect"];s,dx,dy=pair[1:4]
                if primary in ("portrait:asu_b15l","portrait:asu_d30x"):dy-=.5
                assert 0<=x*s+dx<(x+w)*s+dx<=width
                assert 0<=y*s+dy<(y+h)*s+dy<=height
        for row in guides:
            cells=np.asarray(row)
            assert cells.shape==(5,49) and np.isfinite(cells).all()
            assert cells.dtype.kind=="i"
            assert cells[0].min()>=-380 and cells[0].max()<1000,key
            assert cells[2].min()>=0 and cells[2].max()<=630,key
            assert cells[4].max()<1790,key
    assert counts["eyes"]==1804 and counts["tearful"]==17 and counts["glasses"]==25
    return dict(counts)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--compare",type=Path,default=FINAL,help="Check an isolated candidate or the signed overlay")
    args=ap.parse_args()
    table,result,audit=register()
    stats=validate(table,result)
    for name,body in [("lids.json",table),("joins.json",result)]:
        raw=compact(body).encode("utf-8")
        ref=(args.compare/name).read_bytes()
        assert raw==ref,name
        print(name,len(body),hashlib.sha256(raw).hexdigest())
    print("Modified donors",len(audit),"of",len(table),"with",len(result),"stroke registrations")
    print(compact(stats))


if __name__=="__main__":
    main()
