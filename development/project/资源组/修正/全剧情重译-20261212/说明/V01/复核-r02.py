"""V01-r02 复验，默认只读。--freeze 在确认手工差量后首次生成表及清单。"""
from pathlib import Path
import sys, runpy, hashlib, io, contextlib
v=Path(__file__).resolve().parent
freeze='--freeze' in sys.argv
sys.argv=[str(v/'校验.py')]
q=runpy.run_path(sys.argv[0])
g,w,j,t,sha,load,meta,scenes=[q[x] for x in ('g','w','j','t','sha','load','meta','scenes')]
scenes=scenes[:12]
archive=v/'旧版-r01'
new=v/'V01-r02.sha256'
d=v/'返修差量-r02.tsv'
def lines(p):return p.read_text(encoding='utf8').splitlines()
def emit(p,rows):
    with p.open('x',encoding='utf8',newline='') as f:f.write('\n'.join(rows)+'\n')
oldhash={
'M01-r01.sha256':'1ac111d0178f020117b5ded7e9179b2b8e158e65085a586c483b07a758c25496',
'M01-r02.sha256':'ab5afce986507d79414cc0a53e6fbfc4377c22c8f0bef9c33fecb43a7fb6dbf1',
'M02-r01.sha256':'34cd7c7b213a91ce3cea750e5456e86659a864b5b4625e011e0c9abf7fbf67db'}
audit=w/'独审/Q04-r01.md'
assert sha(audit)=='912a952251c4023ad18d231809eff555a57a25542f6c14b5df3463913f78a321'
edits={'M01_01':[21],'M01_02':[70,71],'M01_03':[14,23,24,35,37,61,62,64],'M01_04':[3],
       'M02_03':[151],'M02_04':[6,177],'M02_05':[80,84],
       'M02_07':[70,71,79,80,88,98,99,142,143,145,156,163],
       'M02_08':[11,13,14,16,17,18,22,29,31]}
assert sorted(p.stem for p in archive.glob('*.txt'))==sorted(edits)
def baseline(p):
    if p.parent==t and p.stem in edits:return archive/p.name
    return p
paths=[]
for name,h in oldhash.items():
    manifest=v/name
    assert sha(manifest)==h,manifest
    paths.append(manifest)
    for row in lines(manifest):
        digest,rel=row.split('  ',1)
        path=g/rel
        prev=v/'初版-M01_04.txt' if name=='M01-r01.sha256' and path==t/'M01_04.txt' else baseline(path)
        assert sha(prev)==digest,(name,prev)
        paths.extend([path,prev])
    print(name,'verified against saved texts and unchanged files')
q['terms'].update({'日和子さん':'日和子小姐','ひよこさん':'日和子小姐','鳳凰寺カケル':'凤凰寺翔','Ｈ子さん':'Ｈ子小姐',
                  'Ｔ泉':'Ｔ泉','店長':'店长','マスター':'老板','残務処理':'残务处理','羽田邸':'羽田家',
                  '叔父さん':'舅舅','叔母さん':'舅妈','紀奈子さん':'纪奈子同学','ペガサス':'天马'})
delta=['source\tscript\tseq\tid\tspeaker_jp\tvoice\tjp\tQ04修前\tV01-r02\t前一槽\t后一槽']
cn={}
for sc in scenes:
    s=sc['script']
    with contextlib.redirect_stdout(io.StringIO()) as out:q['check'](sc)
    report=out.getvalue().splitlines()
    assert len(report)==1 and report[0].startswith(s+' '),report
    print(report[0])
    p=t/(s+'.txt')
    old=lines(baseline(p))
    z=cn[s]=lines(p)
    jp=load(j/(s+'.jsonl'))
    assert len(old)==len(z)
    changed=[i for i,(a,b) in enumerate(zip(old,z),1) if a!=b]
    assert changed==edits.get(s,[]),(s,changed)
    for i in changed:
        l=jp[i-1]
        row=['otv',s,str(i),l['id'],l.get('speaker_jp',''),l.get('voice',''),l['jp'],old[i-1],z[i-1],z[i-2],z[i]]
        assert all('\t' not in cell and '\n' not in cell for cell in row)
        delta.append('\t'.join(row))
def get(s,i):return cn[s][i-1]
assert len(delta)==39
assert len(meta)==823 and sum(':Name:' in r for r in meta)==810
assert sum(s['voice_count'] for s in scenes)==436
assert sum(len(z) for z in cn.values())==1727
assert sum(l.count('\\n') for z in cn.values() for l in z)==26
assert get('M01_01',27)==get('M01_02',2)
assert '精神吗？太平吗？青春吗？' in get('M01_04',25) and '精神！太平！青春！' in get('M02_08',44)
assert all('宰了你个王八蛋' in get(s,n) for s,n in [('M01_02',71),('M01_04',158),('M02_05',84)])
assert '俺' in get('M01_02',71) and '我' not in get('M01_02',71) and '王子也好王八蛋也好' in get('M01_02',72)
assert all('俺' in get('M01_03',n) and '我' not in get('M01_03',n) for n in (23,35))
assert '俺最讨厌' in get('M02_05',84) and '我现在还记得' in get('M02_05',84)
assert '巨乳日和酱' in get('M01_03',49) and '叔叔我' in get('M01_04',78) and '叔叔我' in get('M01_04',175)
assert sum('日和子小姐' in l for z in cn.values() for l in z)==9 and sum('Ｈ子小姐' in l for z in cn.values() for l in z)==4
assert '糖' not in get('M02_03',151) and '普利斯克' in get('M02_03',152)
assert '平等' in get('M02_04',177) and '平视' not in get('M02_04',177)
assert '沟' not in get('M02_05',80) and '保龄球' in get('M02_05',81) and '沟' in get('M02_05',147)
assert get('M02_07',88)=='“美……！？”' and '美咲' in get('M02_07',89)
assert '“这人一边对我示好' in get('M02_08',17) and all('动心' in get('M02_08',i) or '动了心' in get('M02_08',i) for i in [29,31])
paths+= [j/'说话人日文表.json',audit,v/'返修说明-r02.md',Path(__file__),d]
paths=list(dict.fromkeys(paths))
if freeze:
    assert not new.exists() and not d.exists()
    emit(d,delta)
    emit(new,[sha(p)+'  '+p.relative_to(g).as_posix() for p in paths])
if new.exists():
    assert lines(d)==delta
    assert lines(new)==[sha(p)+'  '+p.relative_to(g).as_posix() for p in paths]
    print(new.name,len(paths),'files',sha(new),'OK')
print('V01 12 scenes, 1727 slots, 436 voice, 810 name boxes, 12 titles, 26 breaks, no empty or choice, 9 archived files and 38 changes verified')
