"""Classify only signed event identifiers. No art, player data or screenshots."""
from pathlib import Path
import json,hashlib,sys,os,runpy
from collections import Counter
here=Path(__file__).resolve().parent
assert hashlib.sha256((here/'r01.json').read_bytes()).hexdigest()=='825afbcd5d38d2bc5dab05a6c8858b4ec84ce77241c60908b7b2c017381aa7ca'
globals().update(runpy.run_path(str(here/'build.py')))
def js(p):return json.loads(p.read_bytes())
seal=js(here/'r01.json')
assert seal['hashes']==hashes
old=Y/'gallery-20261220/mapping'
pp=root/'临时/Wingless-FullMotion-20261219/formal/events/projection01.json'
assert sha(pp.read_bytes())=='ee5fb9232b63d56c4656e56196af11088aaa47543ed0c2fc8f6df1f2d228ba57'
assert sha((old/'masters.jsonl').read_bytes())=='c8a35437b10660e32278a0fd127515046a470d441e3a3d3eb6d818651870adf5'
assert sha((old/'ota-registration.json').read_bytes())=='80b82c3870f8eda66bf0c04e0169c4080fddbc140f0177e86cd13f099cc2128f'
projected=js(pp)['pairs']
masters=[json.loads(l) for l in (old/'masters.jsonl').read_text('utf8').splitlines()]
assert len(masters)==236 and {a['id']for a in masters}==set(poses)
assert all(links['gallery'][a['formal']]['id']==a['used'] for a in masters)
hold={'cg:cg_miy05','cg:kob27','cg:kob28','cg:nar13','cg:nar25'}
reasons={
'cg:aki61':'头部和菜单固定边界覆盖原衣区',
'cg:aki61a':'头部和菜单固定边界覆盖原衣区',
'cg:aki61b':'菜单完全遮脸，标定无衣区，只有原发束和头部',
'cg:kob18':'车门窗框内仅露头部，邻接固定窗框和指尖',
'cg:kob18a':'车门窗框内仅露头部，邻接固定窗框和指尖',
'cg:yy_18':'肩后可用部分受前景道具、手臂和头部夹限',
'cg:e_yy_18':'另一幅面，握持区与手臂覆盖安全衣区',
'cg:mis76':'彩册、前臂、脸和门框之间无足够衣区',
'cg:nar11a':'车门玻璃窗、标志和头部之间无足够衣区',
**{'cg:asu10'+v:'倾斜双臂、长发和头部之间的衣区不足以容纳平滑网格' for v in ('','a','b','c')}}
assert set(reasons)==quiet
report={'story':{},'gallery':{}}
for kind,items in report.items():
 for key,entry in links[kind].items():
    label=entry['id'];card=idx[label];image=entry.get('image',entry)
    pair=card['sha256']+'/'+image.get('sha',image.get('sha256'))
    details={}
    if pair in projected:
        pr=projected[pair]
        assert pr['id']==label and [round(u,4) for u in pr['rect']]==entry['rect']
        eyes=pr['eyes']
        mae=max((v['mae'] for v in eyes),default=0);p95=max((v['p95'] for v in eyes),default=0)
        eye='not_marked' if not eyes else 'explicit_hold' if label in hold else 'mae' if mae>8 else 'p95' if p95>28 else 'admitted'
        details={'eye_mae':mae,'eye_p95':p95}
    else:
        assert label=='cg:ota_yy_01'
        if kind=='story':
            assert entry['sha']==card['sha256'] and key=='82595'
            eye='admitted'
        else:
            assert entry['rect']==[-4,-.5,800,600]
            eye='sd_fixed'
    assert (eye=='admitted')==(entry['mode']=='motion')
    active=label not in quiet
    blink=eye=='admitted'
    mode='both' if active and blink else 'breath' if active else 'eyes' if blink else 'still'
    items[key]=dict(id=label,mode=mode,reason=reasons.get(label,'原衣区内有可用空间'),eye=eye,**details)
 assert dict(Counter(v['mode'] for v in items.values()))==seal[kind]
 print(kind,Counter(v['eye']for v in items.values()))
dest=here/'coverage-r01.json'
payload=json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2).encode('utf8')
if dest.exists():assert dest.read_bytes()==payload
else:
 with dest.open('xb') as f:f.write(payload)
print(dest.name,sha(payload))
