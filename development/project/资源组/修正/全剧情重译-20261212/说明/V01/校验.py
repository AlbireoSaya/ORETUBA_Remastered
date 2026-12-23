from pathlib import Path
import re, json, sys, hashlib, csv
v=Path(__file__).resolve().parent
w=v.parents[1]
g=next(p for p in v.parents if (p/'Galgame.md').is_file())
b=g/'临时/全剧情重译资料-20261211-r01'
d=b/'02_工程双语与成品对照/项目六源双语/scene_otv.jsonl'
j=b/'01_日文原稿/OTV'
h=b/'04_原脚本与旧译索引/OTV/原脚本'
t=w/'译稿/otv'
sha=lambda x:hashlib.sha256(x.read_bytes()).hexdigest()
load=lambda x:[json.loads(k) for k in x.read_text(encoding='utf-8-sig').splitlines()]
scenes=load(d)[:13]
people=json.loads((j/'说话人日文表.json').read_text(encoding='utf-8-sig'))
title=['承前～前奏曲到此为止～','鹫介与美咲','守望亚历山大的鹫介','鹫介与明日香','鹰志与小鸠','鹰志与明日香','鹰志与京','放学后的邀约','昌子的原点','鹰志与美咲','鹫介再登场','小丑失手']
names={'女生徒':'女学生','鷹志':'鹰志','鷲介':'鹫介','美咲':'美咲','恐ろしい声':'可怕的声音','日和子':'日和子','狩男':'狩男','カケル':'翔','明日香':'明日香','小鳩':'小鸠','京':'京','蔵人':'藏人','高内':'高内','昌子の友人Ａ':'昌子的朋友A','昌子の友人Ｂ':'昌子的朋友B','林さん':'林同学'}
meta=['source\tscript\tid\tjp\tcn\tnote']
def checksources(sc,k):
    s=sc['script']
    raw=(h/s).read_text(encoding='cp932')
    jp=load(j/(s+'.jsonl'))
    tasks={m[1]:m[2] for m in re.finditer(r'\[(Task\d+)\]\s*\{([^{}]*)\}',raw)}
    assert sc['next']==[scenes[k+1]['script']] and sc['choices']==[]
    assert not re.search(r'^\s*:Choice\b',raw,re.M)
    vs=sc['title_variants']
    assert len(vs)==1 and vs[0]['jp']==sc['title_jp']==re.search(r':SceneName\s+"(.*?)"',raw)[1]
    meta.append('\t'.join(['otv',s,'SceneName@'+str(vs[0]['offset']),sc['title_jp'],title[k],'原脚本 SceneName，独立章名']))
    assert len(jp)==len(sc['lines'])==sc['line_count']
    assert sum(bool(l.get('voice')) for l in jp)==sc['voice_count']
    for i,(o,l) in enumerate(zip(jp,sc['lines']),1):
        assert i==l['seq']==l['lineno'] and not l['empty_slot']
        assert o['jp'].replace('\\n','\n')==l['jp'] and o.get('voice','')==l['voice'] and o.get('speaker_jp','')==l['speaker_jp'],(s,i)
        assert o['kind']==('synopsis' if i==1 else 'message')
        key,field,num=o['id'].split(':')
        body=re.sub(r'(?m)^\s*//.*$', '', tasks[key])
        assert re.search(':'+field+r'\s+"(.+?)"',body)[1]==o['jp'],(s,i,o['id'])
        if o.get('voice'):assert re.search(r':Voice\s+(\d+)',body)[1]==o['voice']
        if 'speaker_id' in o:
            sid=str(o['speaker_id'])
            assert re.search(r':Name\s+(\d+)',body)[1]==sid and people[sid]==o['speaker_jp']
            n=o['speaker_jp']
            assert names[n]==l['speaker'],(n,sid,l['speaker'])
            meta.append('\t'.join(['otv',s,key+':Name:1',n,names[n],f'名字框 Name{sid}，seq {i}，保留原位身份']))
for k,sc in enumerate(scenes[:12]): checksources(sc,k)
m=v/'补充.tsv'
if '--meta' in sys.argv:
    with m.open('x',encoding='utf-8',newline='') as f:f.write('\n'.join(meta)+'\n')
assert m.read_text(encoding='utf-8').splitlines()==meta
print('12 scenes',len(meta)-1,'metadata rows, no choices, source and speaker IDs match')
terms={'林田さん':'林田同学','ハヤシさん':'林同学','林さん':'林同学','羽田先輩':'羽田前辈','高内さん':'高内同学','フレイムバーズ':'火烈鸟','グレタガルド':'格雷塔迦露德','鷲介':'鹫介','奈落':'奈落','渡来さん':'渡来同学','森里君':'森里君','世界が平和でありますように':'愿世界和平','日和子さん':'日和子同学','タカシ君':'鹰志君','羽田君':'羽田君','美咲さん':'美咲同学','小鳩さん':'小鸠','千歳さん':'千岁先生','アレキサンダー':'亚历山大','面談':'面谈','取り決め':'约定','スイッチオフ':'关闭开关','コックピット':'驾驶舱','スクランブル':'紧急出动','班長':'组长','委員長':'班长','山科さん':'山科同学','針生さん':'针生同学','渡来明日香':'渡来明日香'}
def check(sc):
    s=sc['script']
    fp=t/(s+'.txt')
    z=fp.read_bytes()
    assert not z.startswith(b'\xef\xbb\xbf') and not b'\r' in z and z.endswith(b'\n')
    ct=z.decode().splitlines()
    assert len(ct)==sc['line_count']
    for (i,c),l in zip(enumerate(ct,1),sc['lines']):
        x=l['jp']
        assert c and c.strip()==c and c.count('\\n')==x.count('\n') and not re.search(r'\\(?!n)|[ぁ-ヿ「」『』　,!?;:.\t]|(?<!…)…(……)*(?!…)|(?<!—)—(——)*(?!—)',c),(s,i,c)
        assert all(c.count(lf)==c.count(rt) for lf,rt in ['“”','‘’','（）','《》']),(s,i,c)
        if x.startswith('「'):assert c.startswith('“') and c.endswith('”'),(s,i,c)
        if (x.startswith('「') and x.endswith('」')) != (c.startswith('“') and c.endswith('”')) and '“' not in x:print('quote',s,i,x,c)
        for jp,cn in terms.items():
            if jp in x and cn not in c: print('term',s,i,jp,c)
        for mark in '…！？':
            if x.count(mark)>c.count(mark):print('weaker',s,i,mark,c)
    print(s,len(ct),'slots',sum(x.count('\\n') for x in ct),'breaks',sc['voice_count'],'voice',sha(fp))
for grp in [g for g in sys.argv[1:] if g in ['M01','M02']]:
    batch=[s for s in scenes if s['script'].startswith(grp)]
    for s in batch:check(s)
    if grp=='M01':
        assert (t/'M01_01.txt').read_text(encoding='utf-8').splitlines()[26]==(t/'M01_02.txt').read_text(encoding='utf-8').splitlines()[1]
    manifest=v/(grp+'-r01.sha256')
    if '--freeze' in sys.argv:
        paths=[d,v/'校验.py',m,v/('梗与疑点.md' if grp=='M01' else 'M02梗与疑点.md')]
        for sc in batch:
            s=sc['script']
            paths.extend([j/(s+'.jsonl'),h/s,t/(s+'.txt')])
        with manifest.open('x',encoding='utf-8',newline='') as f:
            for p in paths: f.write(sha(p)+'  '+p.relative_to(g).as_posix()+'\n')
    if manifest.exists():
        for line in manifest.read_text(encoding='utf-8').splitlines():
            a,p=line.split('  ',1)
            assert sha(g/p)==a,p
        print(manifest.name,sha(manifest),'OK')
