"""Enumerate the scripts actually reached by the frozen rev12 client."""
import argparse, hashlib, json, sys, re
from collections import defaultdict,Counter
from pathlib import Path
if not __debug__ or not sys.dont_write_bytecode:
    raise SystemExit('Use python -B -I -X utf8 without optimization.')
HERE=Path(__file__).resolve().parent
P=HERE.parent
D=P.parent
T=Path('E:/Wingless-LidFollow-20261222')
OUT=T/'integration'
OLD=D/'gallery-revision-20261222/integration/r12'
PRIOR=Path('E:/Wingless-Gallery-20261222/release/rev12')
PIN='d17decb22c9ae0173ab43535a08c1c777fff613bcf9f6e7dfef1b57f14a2a867'
MANIFEST='5c3cd4cd1a076eb69df7a82e44a6c238f2070886b9f6e658126b25270ad53de4'
legacy=D/'eyelids-20261222b/integration'
assert hashlib.sha256((legacy/'baseline.py').read_bytes()).hexdigest()=='995690186da4edd68990f69c41d6db356ed68e7701b41e2081670dbe74227e84'
sys.path.insert(0,str(legacy))
from baseline import sha, pack, load, save, tsv, mapping, eyes, verify_atlas, programs, GAME, DATA, PREFIX
sys.path.pop(0)
sys.path.insert(0,str(D/'ui-r40/release'))
from pck40 import parse
sys.path.pop(0)
def original():
    for path in (GAME/'Wingless.pck',PRIOR/'Wingless.pck'):
        if path.is_file():
            blob=path.read_bytes()
            if sha(blob)==PIN:
                return parse(blob)
    raise ValueError('No archived rev12 pack found.')
F=original()
assert len(F)==896 and sha((OLD/'manifest.json').read_bytes())==MANIFEST
proof=load(OLD/'manifest.json')
assert proof['delta_sha256']==sha((OLD/'delta.json').read_bytes())
assert all(sha(F[n])==v for n,v in proof['files'].items())
delta=load(OLD/'delta.json')
M=PREFIX
links=json.loads(F[M+'links.json'])
index=json.loads(F[M+'index.json'])
lids=json.loads(F[M+'lids.json'])
cards=index['items']|lids
assert len(cards)==312 and verify_atlas(F[M+'iris.bin'],cards)==192
performance=json.loads(re.search(rb'(?m)^const PERF_CARD := (.*)$',F[M+'surface.gd'])[1])
titles={s:m['title'] for s,m in mapping.items()}
picture={s:m['row']['id'] for s,m in mapping.items()}
labels={s:m['row']['label'] for s,m in mapping.items()}
def picture_slot(entry):
    return bypic[entry['picture_id']]
bypic={v:k for k,v in picture.items()}
groups=('gallery','story','prelude')
fields=('picture_id','use_id','site')
records={v:delta[v] for v in groups}
assert [len(records[v]) for v in groups]==[226,383,10]
catalog={r['slot']:r for r in records['gallery']}
assert len(catalog)==226
retired={s for s in catalog if titles[s]=='背景-231'}
assert retired=={981}
removed={r['use_id'] for r in records['story'] if r['slot'] in retired}
assert removed=={81463,81508} and all(r['slot'] not in retired for r in records['prelude'])
active={}
by_slot=defaultdict(list)
by_card=defaultdict(list)
patterns=defaultdict(set)
for group,field in zip(groups,fields):
    entries=links[group]
    assert set(entries)=={str(r[field]) for r in records[group]} and len(entries)==len(records[group])
    for r in records[group]:
        s=r['slot']
        key=r[field]
        entry=entries[str(key)]
        card=cards[entry['id']]
        assert r['card']==entry['id'] and r['mode']==entry['mode'] and r['rect']==entry['rect']
        if group=='gallery':
            img=entry['image']
            assert img==mapping[s]['row']['image'] and picture_slot(r)==s
            texture,size=img['sha256'],img['size']
        else:
            assert r['sha']==entry['sha'] and r['size']==entry['size']
            assert entry['request']['use_id']==(key if group=='story' else None)
            if group=='prelude':
                req=entry['request']
                assert key==req['scene']+':'+str(req['site']['pc']) and r['processing_word']==entry['processing_word']
            texture,size=r['sha'],r['size']
        count=eyes(card) if entry['mode']=='motion' else 0
        assert count==r['eyes'] and (not count or card['iris_slot']==s)
        prog=programs(card,entry) if count else ['plain']
        if not count and card['sha256']=='2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd':
            prog=['paper']
        if card['sha256'] in performance:
            prog=[performance[card['sha256']]]
        assert prog==r['programs']
        row=r|dict(source=group,position=key,texture=texture,dimensions=size)
        by_slot[s].append(row)
        by_card[entry['id']].append(row)
        if count and s not in retired:
            patterns[s].update(prog)
            active[entry['id']]=s
assert len(patterns)==174 and len(active)==178
g3={s for s in patterns if titles[s] in {'背景-200','背景-227','日和子-25','日和子-26','亚衣-14','亚衣-16','美咲-6'}}
g1={s for s,p in patterns.items() if p&{'paired','custom'} or titles[s] in {'鸣-1','鸣-2','鸣-3','鸣-5','鸣-17','明日香-44'}}-g3
g2=set(patterns)-g1-g3
assert (len(g1),len(g2),len(g3))==(44,120,10)
owner={s:k for k,slots in [('g1',g1),('g2',g2),('g3',g3)] for s in slots}
def join(seq):
    return ','.join(map(str,seq))
def build(emit=False):
    body=[['槽位','鉴赏标题','原标签','本轮范围','眼部负责人','鉴赏眼数','剧情眼数','序章眼数','着色器','剧情调用','序章位置','鉴赏动作卡','鉴赏原画']]
    configs=[['编号','槽位','鉴赏标题','原标签','眼部负责人','入口','位置','模式','眼数','着色器','纹理尺寸','原图矩形','处理字','动作卡','纹理摘要','眼区摘要']]
    details=[]
    for s,r in sorted(catalog.items()):
        rows=by_slot[s]
        names=[s,titles[s],labels[s]]
        tag='退静态' if s in retired else '全量复查' if r['eyes'] else '仅剧情有眼' if s in patterns else '保留表情'
        ne=[join(sorted(set(y['eyes'] for y in rows if y['source']==g))) for g in groups]
        body.append(names+[tag,owner.get(s,'-')]+ne+[join(sorted(set(v for y in rows for v in y['programs']))),join(y['use_id'] for y in rows if 'use_id' in y),join(y['site'] for y in rows if 'site' in y),r['card'],mapping[s]['row']['image']['file']])
        merged=defaultdict(list)
        for row in rows:
            identity=(row['source'],row['mode'],row['eyes'],tuple(row['programs']),tuple(row['dimensions']),tuple(row['rect']),row.get('processing_word',-1),row['card'],row['texture'])
            merged[identity].append(row['position'])
        for (kind,mode,count,program,dimensions,rect,word,card,texture),keys in merged.items():
            cid='cfg%03d'%len(configs)
            who=owner[s] if count and s in patterns else '退静态' if s in retired else '-'
            digest=cards[card].get('iris_patch',{}).get('digest','')
            configs.append([cid]+names+[who,kind,join(keys),mode,count,join(program),join(dimensions),join(rect),word if word>=0 else '',card,texture,digest])
            details.append(dict(config=cid,slot=s,title=titles[s],label=labels[s],owner=who,source=kind,positions=keys,mode=mode,eyes=count,programs=list(program),size=list(dimensions),rect=list(rect),word=word,card=card,sha=texture))
    assert sum(len(x['positions']) for x in details)==619
    report=dict(base=PIN,manifest=MANIFEST,static_slots=sorted(retired),removed_uses=sorted(removed),
                owners={k:sorted(v) for k,v in [('g1',g1),('g2',g2),('g3',g3)]},active=active,configs=details,**records)
    for name,blob in [('鉴赏226.tsv',tsv(body)),('运行配置.tsv',tsv(configs)),('baseline.json',pack(report))]:
        save(HERE/name,blob,emit)
        print(name,len(blob),sha(blob))
    print('frames',Counter((y['source'],y['eyes']>0) for y in details if y['slot'] in patterns and y['eyes']))
    print('unique raw cards',len(by_card),'all configurations',len(details),'eyed cards',len(active),'eyes',sum(eyes(cards[k]) for k in active))
    print('owners',Counter(owner[s] for k,s in active.items()))
if __name__=='__main__':
    build('--emit' in sys.argv)

