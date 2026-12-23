"""Re-read one immutable overlay. Optional comparison to an actual release PCK."""
from pathlib import Path
import argparse
from collections import Counter
import json
import hashlib
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import source as b
import concert,additional
from donors import PAIRS
from profiles import NEW

M=b.PREFIX
LOCKS={617,770,913,778,799,993,1069}
NOTES={
 613:'双眼随原同姿势闭眼差分过渡，动态模式移出眼上发梢',
 614:'原本闭眼，动态模式仍移出发梢',
 615:'双眼睁开，保留原剧情两种尺寸，动态模式移出发梢',
 616:'睁眼主角，对应同姿势闭眼图617',
 617:'微笑闭眼，保持原表情',
 652:'正面双眼与侧面单眼共三眼，沿用剧情动作及精修',
 662:'两个正面人物共四眼，沿用剧情动作及精修',
 673:'面部睁眼，按本图眼睑和刘海重新标定',
 674:'车窗后半睁双眼，沿用剧情动作',
 716:'倾斜正面睁眼，按本图眼睑和刘海重新标定',
 769:'睁眼，对应同姿势闭眼图770',
 770:'微笑闭眼，保持原表情',
 771:'睁眼，对应同姿势闭眼图770',
 772:'半睁，对应同姿势闭眼图770',
 778:'书遮住眼睛，维持原动作',
 799:'主角笑闭，陪衬人物保留夸张表情',
 912:'睁眼，对应同姿势闭眼图913',
 913:'微笑闭眼，保持原表情',
 914:'睁眼，对应同姿势闭眼图913',
 915:'睁眼，对应同姿势闭眼图913',
 949:'鸣双眼睁开。按本表情标定，同构图的男性保持原表情',
 950:'鸣双眼睁开。按本表情标定，同构图的男性保持原表情',
 951:'鸣双眼睁开。按本表情标定，同构图的男性保持原表情',
 984:'保留鉴赏及两种剧情贴图、原眼动资格，新增悬浮',
 993:'主角笑闭，另一人物局部出画，保持原表情',
 994:'沿用原版。卡、入口及眼部数据均保持',
 1069:'夸张圆眼表情，原样保留',
 1070:'睁眼落泪，按两侧泪光分别标定',
 1097:'飞行动作，原表情保持',
 1111:'双眼星光瞳，按原构图标定，接入两处序章原图',
 1143:'仅中央睁眼，左右笑闭。保留两次黑白落场和两次原色落场'
}

def inspect(version,pack=None,receipt=False):
    folder=b.HERE/version
    root=b.OUT/version/'project'
    m=b.load(folder/'manifest.json')
    delta=b.load(folder/'delta.json')
    assert m['version']==delta['version']==version and m['base']==delta['base']==b.PIN
    assert b.sha((folder/'delta.json').read_bytes())==m['delta_sha256']
    changes={k:(root/k).read_bytes() for k in m['files']}
    assert m['files']=={k:b.sha(v) for k,v in changes.items()}
    assert set(changes)=={v.relative_to(root).as_posix() for v in root.rglob('*') if v.is_file()}
    client=b.F|changes
    if pack:
        data=Path(pack).read_bytes()
        assert b.parse(data)==client
        print('pack',b.sha(data))
    assert len(client)==896
    assert set(client)-set(b.F)==({M+p+'.'+ext for ext in ('gdshader','bin') for p in set(concert.CLOCKS.values())}|{M+'beat.gd'})
    stages=['candidate_stage_p01.gd','candidate_stage_p020304.gd']
    if version>='r10':
        stages+=['candidate_stage_03.gd','candidate_stage_p04trans69.gd']
    assert {k for k in changes if not k.startswith(M)}==set(stages)|{'motion/events.gd'}
    for k,v in changes.items():
        assert v!=b.F.get(k)
        if k.endswith(('.gd','.gdshader','.json')):
            code=v.decode()
            assert not re.search(r'(?i)(?:[exh]:[\\/]|file://|Wingless-Gallery-20261222|Wingless-Eyelids-20261222)',code)
    table=json.loads(client[M+'links.json'])
    check_prelude={'gallery':table['gallery']}
    concert.collect(check_prelude)
    cues=concert.CUES.copy()
    if version>='r10':
        additional.collect(check_prelude)
        cues.update(additional.CUES)
    assert check_prelude['prelude']==table['prelude']
    contract=client[M+'contract.gd'].decode()
    registered=json.loads(re.search(r'^const PRELUDE := (.*)$',contract,re.M)[1])
    assert registered=={k:v['request']['asset_key'] for k,v in table['prelude'].items()}
    uses=re.search(r'^const USES := \{(.*)\}',contract,re.M)[1]
    assert {x.split(':')[0] for x in uses.split(',')}==table['story'].keys()
    assert all(x.split(':')[1]=='true' for x in uses.split(','))
    for code,path in [('LINKS','links.json'),('INDEX','index.json'),('SHADER','paper.gdshader'),('SURFACE','surface.gd'),('LIDS','lids.json')]:
        assert f'const {code} := "{b.sha(client[M+path])}"' in contract
    surface=client[M+'surface.gd'].decode()
    for shader in ['soft_lids','paired','basic','custom','plain',*set(concert.CLOCKS.values())]:
        assert b.sha(client[M+shader+'.gdshader']) in surface
    for show in set(concert.CLOCKS.values()):
        assert b.sha(client[M+show+'.bin']) in surface
    for stage in stages:
        src=client[stage].decode()
        assert src.count('EventHooks.prelude(self,index)')==1
        assert src.replace(' EventHooks.prelude(self,index)\n','').replace('const EventHooks := preload("res://motion/events/hooks.gd")\n','')==b.F[stage].decode()
    assert table['gallery'].keys()==table['gallery_scope'].keys()==b.links['gallery'].keys()-{b.picture[s] for s in b.static}
    assert table['story'].keys()==b.links['story'].keys()-{str(u) for u in b.removed}
    promoted=set(PAIRS)|NEW|b.reuse
    assert promoted==set(delta['promoted']) and b.missing-promoted=={617,770,913}
    assert set(delta['slots'])==b.scope.keys()-(LOCKS|{994})
    cards=json.loads(client[M+'index.json'])['items']|json.loads(client[M+'lids.json'])
    assert cards.keys()==b.cards.keys() and b.verify_atlas(client[M+'iris.bin'],cards)==192
    assert client[M+'lids.bin'].startswith(b.F[M+'lids.bin'])
    allowed=set(map(int,delta['eyes']))|NEW|set(PAIRS)
    assert 994 not in allowed
    counts=Counter()
    for key,obj in cards.items():
        before=b.cards[key]
        slot=obj.get('iris_slot')
        if obj!=before:
            diff={k for k in obj.keys()|before.keys() if obj.get(k)!=before.get(k)}
            assert slot in allowed and obj['sha256']==before['sha256']
            if slot in NEW or slot in PAIRS:
                assert diff<={'people','finish','soft','iris_slot','iris_patch','paired'}
                assert len(obj['people'])==len(before['people'])
                assert all(a|{'eyes':z.get('eyes',[])}==z for a,z in zip(before['people'],obj['people']))
                assert b.eyes(obj)==2
            elif slot==614:
                assert diff=={'iris_slot'} and not b.eyes(obj)
            else:
                assert diff=={'iris_patch'} and obj['iris_patch']|{'digest':before['iris_patch']['digest']}==before['iris_patch']
            counts[slot]+=1
        if 'paired' in obj:
            r=obj['paired']; offset=r['offset']; length=r['bytes']
            assert b.sha(client[M+'lids.bin'][offset:offset+length])==r['digest']
    assert set(PAIRS)|NEW<=counts.keys()
    assert {v for v in counts if v in set(PAIRS)|NEW}==set(PAIRS)|NEW
    rows=['槽位\t鉴赏标题\t原标签\t本轮工作\t旧眼数\t鉴赏眼数\t渲染程序\t原数字调用\t现数字调用\t序章位置\t处理依据']
    for slot,key in sorted(b.picture.items()):
        s=b.scope.get(slot)
        row=b.mapping[slot]['row']
        item=table['gallery'].get(key)
        before=b.links['gallery'].get(key)
        e=0
        if item:
            assert item==(before|{'mode':'motion'} if slot in promoted else before)
            assert table['gallery_scope'][key]==b.links['gallery_scope'][key]
            g=next(g for g in delta['gallery'] if g['slot']==slot)
            assert g['card']==item['id'] and g['mode']==item['mode']
            e=b.eyes(cards[item['id']]) if item['mode']=='motion' else 0
            assert e==g['eyes']
            if slot in LOCKS|{614,624,625,626}:
                assert e==0 and not b.eyes(cards[item['id']])
        else:
            assert slot in b.static or not before
        prior=[]; active=[]
        for number,old in b.uses_by_slot.get(slot,[]):
            prior.append(str(number))
            use=str(number)
            if slot in b.static:
                assert use not in table['story']
                continue
            original=b.links['story'][use]
            now=table['story'][use]
            assert now==(original|{'mode':'motion'} if slot in promoted else original)
            if slot in LOCKS|{614,624,625,626}:
                assert now['mode']=='breath'
            active.append(use)
        if not s:
            continue
        image=row['image']
        assert b.sha((b.DATA/image['file']).read_bytes())==image['sha256']
        note=NOTES.get(slot,'')
        if slot in b.static:
            note='仅撤销动作入口，原画及分组保留'
        elif 624<=slot<=626:
            note='仅变换站姿，锁定原有表情'
        elif not note:
            assert str(slot) in delta['eyes']
            note='保留原有眼位和角色选择，修整睫线与遮挡'
        sites=[k for k,(n,t) in cues.items() if n==slot]
        rows.append('\t'.join(map(str,[slot,s['鉴赏标题'],s['原标签'],s['本轮工作'],s['上版眼数'],e,','.join(g['programs']) if item else '静态',
            ','.join(prior),','.join(active),','.join(sites),note])))
    assert len(rows)==122
    assert not set(LOCKS)&set(counts) and 994 not in counts
    assert b.links['gallery'][b.picture[994]]==table['gallery'][b.picture[994]]
    for key in ['basic','soft_lids','custom','paper','paired','plain']:
        before=b.F[M+key+'.gdshader'].decode()
        now=client[M+key+'.gdshader'].decode()
        assert now.split('void vertex() {')[1].split('}',1)[0]==before.split('void vertex() {')[1].split('}',1)[0]
    body=('\n'.join(rows)+'\n').encode('utf-8-sig')
    if receipt:
        b.save(folder/'复查逐项.tsv',body,True)
    print(version,'scope',len(rows)-1,'cards',sum(counts.values()),'gallery',len(table['gallery']),'story',len(table['story']),'prelude',len(table['prelude']),'report',b.sha(body))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version',choices=[f'r{i:02}' for i in range(8,100)])
    parser.add_argument('--pack',type=Path)
    parser.add_argument('--receipt',action='store_true')
    inspect(**vars(parser.parse_args()))
