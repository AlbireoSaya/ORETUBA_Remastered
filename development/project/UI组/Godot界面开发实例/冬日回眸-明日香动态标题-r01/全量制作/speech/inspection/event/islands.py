"""Numerical review aid. Extract small isolated dark components near changed eyelids.
No image is written. This is an attention list, not a verdict about an artwork.
"""
from __future__ import annotations
import argparse
from recheck import signed,native
from evidence import pack,checked,dump,H,np


def components(mask):
    inside=np.pad(mask,((0,0),(1,1)))
    ys,xs=np.nonzero(inside[:,1:]!=inside[:,:-1])
    parents=[]
    parts=[]
    prev=[]
    curr=[]
    prior=-1
    def root(i):
        while parents[i]!=i:
            parents[i]=parents[parents[i]]
            i=parents[i]
        return i
    for i in range(0,len(xs),2):
        y=int(ys[i]);x=int(xs[i]);right=int(xs[i+1])
        if prior!=y:
            prev=curr if prior+1==y else []
            prior=y
            curr=[]
        k=len(parts)
        parts.append((x,y,right))
        parents.append(k)
        for x0,b0,p in prev:
            if b0<x: continue
            if x0>right: break
            a=root(p);b=root(k)
            if a!=b: parents[a]=b
        curr.append((x,right,k))
    buckets={}
    for k,line in enumerate(parts): buckets.setdefault(root(k),[]).append(line)
    return list(buckets.values())


def mark(area,old,q,actor,phase,origin):
    dark=(area[...,0]<132)&(area[...,1]<120)&(area[...,2]<134)
    changed=np.max(np.abs(np.subtract(old,area,dtype=np.int16)),2)>8
    near=np.cumsum(np.cumsum(np.pad(changed,((1,0),(1,0))),0),1)
    height,width=changed.shape
    points=[]
    for comp in components(dark):
        count=sum(x1-x0 for x0,y,x1 in comp)
        if not 2<=count<=190: continue
        x=min(p[0] for p in comp);u=max(p[2] for p in comp)
        y=comp[0][1];v=comp[-1][1]+1
        if min(x,y,width-u,height-v)<6: continue
        a,b=x-6,y-6;c,d=u+6,v+6
        density=float(near[d,c]-near[b,c]-near[d,a]+near[b,a])/((d-b)*(c-a))
        if density<.06: continue
        fresh=sum(int(changed[t,lo:hi].sum()) for lo,t,hi in comp)
        points.append(dict(n=q['n'],id=q['id'],person=actor,phase=phase,pixels=count,fresh=fresh,
                  vicinity=round(density,3),rect=[x+origin[0],y+origin[1],u-x,v-y]))
    return points


def collect(version,write):
    path,proof,_,shots,info=signed(version)
    rows=pack()[0]
    found=[]
    for shot in shots:
        n=shot['n']
        if not any('windows' in f or 'file' in f for f in shot['frames'].values()): continue
        q=rows[n-1]
        assert q['id']==shot['id'] and q['sha256']==shot['sha256']
        for phase in ('half','shut'):
            panes=shot['frames'][phase].get('windows',[])
            for pane in panes:
                actor=pane['person']
                high=next((z for z in shot['frames']['half'].get('windows',[]) if z['person']==actor),None)
                if high is None or len(panes)==0: continue
                # Only inspect the actual new image. Compare half vs shut here;
                # original high remains available in the viewer for judgment.
                if phase!='shut':continue
                x,y,w,h=pane['rect']
                assert high['rect']==pane['rect']
                a=native(path,proof,pane,f'ev-{n:03d}-shut-p{actor}',(w,h))
                b=native(path,proof,high,f'ev-{n:03d}-half-p{actor}',(w,h))
                found.extend(mark(a,b,q,actor,phase,(x,y)))
    found.sort(key=lambda e:-(e['pixels']+e['fresh'])*e['vicinity'])
    if write: checked(H/f'islands-r{version:02d}.jsonl',dump(found))
    print('proximity candidates',len(found),'in',len(set(x['n'] for x in found)),'pictures')
    for z in found[:20]: print(z['n'],z['id'],z['person'],z['rect'],z['pixels'],z['fresh'],z['vicinity'])


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--version',type=int,default=9)
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    collect(args.version,args.write)

