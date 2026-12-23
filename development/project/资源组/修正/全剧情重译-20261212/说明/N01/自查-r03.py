from pathlib import Path
from hashlib import sha256
import json,sys,re
n=Path(__file__).resolve().parent
d=n.parents[1]
w=d.parents[2]
t=d/'译稿/np'
r=Path('临时/全剧情重译资料-20261211-r01')
raw=r/'01_日文原稿/NP'
b=r/'02_工程双语与成品对照/项目六源双语/scene_np.jsonl'
perf=w/'资源组/剧本/Godot正式剧本/逐场演出/NP/各场'
orig=r/'04_原脚本与旧译索引/NP/原脚本'
def read(p):
    return list(map(json.loads,p.read_text('utf-8-sig').splitlines()))
def digest(p):
    return sha256(p.read_bytes()).hexdigest()
rows=['script\tlines\tbody\tvoice_use\tjp_sha256\toriginal_sha256\tcn_sha256']
roles=['script\tseq\tFILE\tCODE\tspeaker_jp\tspeaker_cn\tvoice\t工程提示一致']
titles,translated={},{}
def show(*v):
    print(' '.join(map(str,v)))
for sc in read(b):
    s=sc['script']
    if len(sys.argv)>1 and not s.startswith(tuple(sys.argv[1:])): continue
    q=t/(s+'.txt')
    if not q.exists():
        show('未交',s)
        continue
    z=q.read_text('utf-8').splitlines()
    translated[s]=z
    src=raw/(s+'.jsonl')
    a=read(src) if src.exists() else []
    data=(orig/s).read_bytes()
    def get(i):
        return data[i:data.index(0,i)].decode('cp932')
    assert len(z)==len(a)==len(sc['lines'])==sc['line_count'],s
    offsets={e['offset']:i for i,e in enumerate(a,1)}
    for i,(e,l,c) in enumerate(zip(a,sc['lines'],z),1):
        j=e['jp']
        assert i==l['seq'] and l['index']==e['index'] and j==l['jp']==get(e['offset']),(s,i,j,l['jp'],get(e['offset']))
        assert bool(c.strip())==bool(j.strip()) and c==c.strip(),(s,i)
        if re.search(r'[ぁ-ヿ「」『』　,;!?\\]|羽田同学|鷹志|(?<!…)…(?:……)*(?!…)|(?<!—)—(?:——)*(?!—)',c) or any(c.count(f)!=c.count(g) for f,g in ['“”','‘’','《》','（）']):show('标点',s,i,c)
        if j.strip().startswith('「') and j.strip().endswith('」') and not (c.startswith('“') and c.endswith('”')):show('对话',s,i,c)
        for jp,cn in [('渡来さん','渡来同学'),('羽田君','羽田君'),('千歳君','千岁同学'),('森里君','森里同学'),('こばっちゃん','小鸠鸠'),('小鳩','小鸠'),('針生さん','针生同学')]:
            if jp in j and cn not in c: show('专名',s,i,jp,c)
        if re.search(r'[\t\n\\%]|<|[{}]',j):show('控制',s,i,j,c)
        if len(c)>max(10,len(j)*1.2): show('比长',s,i,len(j),c)
    if sc['title_jp']:titles[sc['title_jp']]=(s,sc['title_variants'][0]['offset'])
    seen=set()
    num=voiced=0
    if s.startswith('a'):
        ev=json.loads((perf/(s+'.json')).read_text('utf-8-sig'))['events']
        voice=''
        for k,e in enumerate(ev):
            if e['operation']=='np.call._PlayVoice':
                voice=e['parameters']['call']['callee_pop_order_expressions'][2]['safe_ascii_identifier']
            if e['operation']!='np.op.140':continue
            of=ev[k-1]['parameters']['raw_operands'][0]+64
            name=get(ev[k-2]['parameters']['raw_operands'][0]+64) if ev[k-2]['operation']=='np.op.003' else ''
            seq=offsets.get(of,'-')
            if seq=='-':show('缺位',s,of,get(of))
            seen.add(seq)
            sp=sc['lines'][seq-1]['speaker_jp'] if seq!='-' else '？'
            cn=dict(zip((x['jp'] for x in a),z)).get(name,{'声':'声音'}.get(name,'?' if name else ''))
            roles.append('\t'.join(map(str,[s,seq,of,e['site']['CODE'],name,cn,voice,'Y' if sp==name else 'N'])))
            num+=1
            voiced+=bool(voice)
            voice=''
        miss=[(i,c) for i,c in enumerate(z,1) if i not in seen and a[i-1]['kind'] not in ('label','unknown')]
        if miss:show('非正位',s,miss)
    rows.append('\t'.join(map(str,[s,len(z),num,voiced,digest(src) if a else '-',digest(orig/s),digest(q)])))
key=('-'.join(sys.argv[1:]) or '全卷')+'-r03'
for typ,items in [('冻结',rows),('名框和语音',roles)]:
    (n/(key+'-'+typ+'.tsv')).write_text('\n'.join(items)+'\n','utf-8')
show(len(rows)-1,'场',sum(map(len,translated.values())),'槽',len(roles)-1,'提交',sum(x.endswith('\tN') for x in roles),'名框差异')
if 'start_oretuba' in translated:
    items=['source\tscript\tid\tjp\tcn\tnote']
    for i,v in enumerate(read(raw/'start_oretuba.jsonl'),1):
        jp=v['jp']
        if jp in titles:
            sc,off=titles[jp]
            assert off==v['offset'] and translated[sc]
            items.append('\t'.join(['np',sc,'title@'+str(off),jp,translated['start_oretuba'][i-1],'start_oretuba seq '+str(i)]))
    for opt in read(r/'02_工程双语与成品对照/项目原位与路线/正文对位/NP正常选择.jsonl'):
        for v in opt['options']:
            ix=v['existing_zh']['seq']
            col=read(raw/'start_oretuba.jsonl')[ix-1]
            assert col['offset']==v['file_string_offset']
            items.append('\t'.join(['np','start_oretuba','CODE'+str(opt['code'])+'@'+str(v['file_string_offset']),col['jp'],translated['start_oretuba'][ix-1],f"seq {ix} → "+v['target_from_static_original_control']]))
    assert len(items)==39,len(items)
    assert len(rows)==29 and len(roles)==1878
    assert all(len(x.split('\t'))==8 and '?' not in x for x in roles)
    assert len(set(tuple(x.split('\t')[:2]) for x in roles[1:]))==1844
    assert sum(bool(x.split('\t')[6]) for x in roles[1:])==641
    assert sum(map(len,translated.values()))==1961
    assert {p.stem for p in t.glob('*.txt')}==set(translated)
    def section(script,first,last):
        v=read(raw/(script+'.jsonl'))
        return [(x['jp'],c) for x,c in zip(v,translated[script])][first-1:last]
    assert section('a05_b1',191,226)==section('a05_c1',202,237)
    assert section('a06_b1',1,6)==section('a06_b4',1,6)
    for i in [1,2,3,4]:
        assert section('a06_b'+str(i),1,4)==section('a06_b1',1,4)
    for s in ['start_oretuba','end_oretuba']:
        e=json.loads((perf/(s+'.json')).read_text('utf-8-sig'))['events']
        assert not any(x['operation']=='np.op.140' for x in e)
    assert len(e)==233 and not translated['end_oretuba']
    assert 'END_STAFF' in str(e)
    ev=json.loads((perf/'a03_a0.json').read_text('utf-8-sig'))['events']
    i=next(i for i,v in enumerate(ev) if v['site']['CODE']==5196)
    p=ev[i-2]['parameters']['raw_operands'][0]+64
    assert p==51486 and (orig/'a03_a0').read_bytes()[p:p+3]=='声\0'.encode('cp932')
    items.append('\t'.join(['np','a03_a0','name@51486','声','声音','seq 44 CODE 5196 HIY30001，原稿漏抽单字名框。']))
    show('独有正文 1844，语音 641，片尾 233 指令，双路尾段 36 槽、4 条尾声开门复用、标题 26、菜单 12、单字名框 1 通过')
    (n/'补充-r03.tsv').write_text('\n'.join(items)+'\n','utf-8')
