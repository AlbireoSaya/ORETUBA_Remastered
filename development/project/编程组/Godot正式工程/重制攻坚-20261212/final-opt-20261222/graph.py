"""Read-only audit of static load-time dependencies and candidate deferrals."""
from paths import *
import re,collections

def deps(src):
    g={}
    for name,v in src.items():
        if name.endswith('.gd'):
            g[name]=set(re.findall(r'(?:preload\(|extends\s+)["\']res://([^"\']+\.gd)["\']',v.decode()))
    return g
def reached(g,seeds,drop=(None,None)):
    seen=set(seeds)
    todo=list(seeds)
    while todo:
        k=todo.pop()
        for q in g.get(k,[]):
            if q in seen or (k,q)==drop:continue
            seen.add(q)
            todo.append(q)
    return seen
def weights(src,start,earlier=None):
    g=deps(src)
    a=reached(g,start)
    b=reached(g,earlier or [])
    size=lambda k:len(src[k])
    total=lambda ks:sum(map(size,ks))
    print([p.rsplit('/',1)[-1]for p in start],len(a-b),total(a-b))
    out=[]
    for k in a-b:
        for t in g.get(k,set())-b:
            lost=a-b-reached(g,start,(k,t))
            if lost:out.append((total(lost),len(lost),k,t))
    for n,c,k,t in sorted(out,reverse=True)[:14]:print(n,c,k.rsplit('/',1)[-1],t.rsplit('/',1)[-1])
    print('biggest',[(k.rsplit('/',1)[-1],len(src[k]))for k in sorted(a-b,key=size,reverse=True)[:6]])
START=['formal/title_startup.gd']
SHARED=['formal/'+n+'.gd'for n in ('session','presentation','presentation_catalog','main_opening_preparation')]
PLAYER=['formal/player.gd']
if __name__=='__main__':
    pk,_,_=pck()
    src=pk.parse((GAME/PCK).read_bytes())
    weights(src,START)
    weights(src,SHARED,START)
    weights(src,PLAYER,START+SHARED)
