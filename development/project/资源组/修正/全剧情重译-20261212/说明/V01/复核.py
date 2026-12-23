"""V01 在 M01-r01 冻结后收到第一批跨篇用语，用本入口复验两组。"""
from pathlib import Path
import sys,runpy
v=Path(__file__).resolve().parent
freeze='--freeze' in sys.argv
sys.argv=[str(v/'校验.py'),'M02']
ctx=runpy.run_path(sys.argv[0])
g,t,sha=ctx['g'],ctx['t'],ctx['sha']
sc=ctx['scenes'][:4]
for s in sc:ctx['check'](s)
cn=lambda f:f.read_text(encoding='utf-8').splitlines()
assert cn(t/'M01_01.txt')[26]==cn(t/'M01_02.txt')[1]
old=v/'初版-M01_04.txt'
live=t/'M01_04.txt'
manifest=v/'M01-r01.sha256'
assert sha(manifest)=='1ac111d0178f020117b5ded7e9179b2b8e158e65085a586c483b07a758c25496'
bound=[]
for row in cn(manifest):
    a,rel=row.split('  ',1)
    p=g/rel
    bound.append(p)
    assert sha(old if p==live else p)==a,p
delta=[(i,prev,cur) for i,(prev,cur) in enumerate(zip(cn(old),cn(live)),1) if prev!=cur]
assert len(delta)==1 and delta[0][0]==25
assert delta[0][1].replace('和平吗？','太平吗？')==delta[0][2] and '精神吗？太平吗？青春吗？' in delta[0][2]
assert '精神！太平！青春！' in cn(t/'M02_08.txt')[43]
print('M01-r01 verified from archive, only M01_04 #25 changed',delta[0])
current=v/'M01-r02.sha256'
if freeze:
    with current.open('x',encoding='utf-8',newline='') as f:
        for p in bound+[old,manifest,Path(__file__),v/'M02梗与疑点.md']:
            f.write(sha(p)+'  '+p.relative_to(g).as_posix()+'\n')
if current.exists():
    for row in cn(current):
        a,rel=row.split('  ',1)
        assert sha(g/rel)==a,rel
    print(current.name,sha(current),'OK')
