"""Rebuild WINGS-ART-01/kinds using metadata only. No raster decoder or game startup."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(d for d in HERE.parents if (d / 'Galgame.md').is_file())
OUT = HERE.relative_to(ROOT)
Q = OUT.parent
ART = Q.parent
R = ART.parent
W = R.parent
TMP = Path('临时/Wingless-Assets-20261219/kinds')
F = Path('成品/我们没有翅膀 重制版/formal_data')
LINKS = Q / 'links/links.jsonl'
CALLS = Q / 'links/calls.jsonl'
X = ART / '1080p批量超分/本地超分交接/全角色事件CG盘点/全覆盖及原场索引.jsonl'
D = ART / '1080p批量超分'
Z = R / '游戏资源库/美术'
JOB = Z / '工单索引.jsonl'
CUT = Z / '尺寸指导/切入图尺寸.tsv'
ORIG = Path('工具/五源素材索引/asset-index.sqlite3')
OTP = Path('工程/我们没有翅膀 前奏诗')
PREGAL = OTP / '解包/SCRIPT/gallery.sob'
PRENOTE = OTP / '交接/Prelude缺件核对-r01/图像/README.md'
H = ART / '清单_CG背景.tsv'
GUIDE = R / '美术/背景CG编目.md'
OTV_NOTES = R / '美术/otv素材内容判读.tsv'
EARLY = ART / '统一说明_CG背景.md'
CREDITS = R / '片尾/片尾说明.md'
EC_VIEW = R / '片尾/片尾清单.tsv'
AUDIT = Path('工程记录/2026-09-19_对于我们没有翅膀格雷塔迦露德与柳木原美术交付整理与素材补回的修改.md')
OLD = Path('工程记录/2026-12-06_对于六源Godot原图鉴赏与场景回想的修改.md')
OLDG = Path('临时/流程图贴纸74-20261206/鉴赏/r04-final/source-readback.json')
CURRENT = F / 'gallery-catalog/index.json'
DELTA = OUT / 'ota-delta.jsonl'
PROFILE = F / 'age-rating-r01.json'
PRE_SCENE = R / '剧本/scene_otp.jsonl'
PRE_CUE = R / '演出/演出_otp.tsv'
PRE_PHOTO = OTP / '交接/Prelude缺件核对-r01/图像/逐键核对.jsonl'
BG71 = TMP.parent / 'scenery/excluded.json'
INS = Q / 'inserts/observations.tsv'
GEO = TMP.parent / 'scenery/legacy-geometry.json'
PLATES = Q / 'inserts/plate-extrema.jsonl'
PIN_GEO = 'eee99d36a2e34c2ac519bb95f46b4d066451837d9fef4bd302ee139e7d5f680d'
PIN_PLATES = '40dbe30a018b574861cd86a6d269417691f8dd1eef756598d1d909ccfe55d566'
PIN_LINKS = '06b3828aa1ad11427ac0762f56cc937abf3de2a0bc23927496b034a31df4cef1'
PIN_CALLS = '49c76eecdd0577815e5889618311c70193edc1e24a21fd6f798a3d0f452aaaad'
MOTION = W / 'UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/全量制作/cg/coverage.jsonl'
PIN_GALLERY = '77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'
PIN_OLD = 'ebd9a57b684d6f2866943fac43cbec254e51bcb80d79c42a740bfadd28fde655'
PIN_CUT = 'ae69eb9a659d8d65b01e40f0ea2c17914f15406a8581ba6003747c3d9d34eded'
PIN_DELTA = '71c51a5da4d9e6ca8756f2964a9be0cff61a7404a247360d539177b740393956'


def read(path):
    return (ROOT / path).read_text('utf-8-sig')


def sha(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def records(path):
    return [json.loads(line) for line in read(path).splitlines()]


def table(path):
    with (ROOT / path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def ref(path, locator):
    return f'{path.as_posix()}#{locator}'


def compact(row):
    return json.dumps(row, separators=(',', ':'), ensure_ascii=False)


def enumerated(rows, key, offset=1):
    rows = list(rows)
    data = {key(r): (n, r) for n, r in enumerate(rows, offset)}
    assert len(data) == len(rows)
    return data


def filenames(first, last, prefix, digits=2):
    return {prefix + str(n).zfill(digits) for n in range(first, last + 1)}


# Closed memberships from the exact inventories cited in each rule. A new or
# unknown filename never enters these cases by a leading-letter test.
CIN_SHOTS = filenames(1, 3, 'cin', 3)
CIN_CLOSE = filenames(4, 8, 'cin', 3)
CIN_PLACES = filenames(21, 39, 'cin', 3) | {'cin035a'}
CIN_PAPER = {'cin074' + s for s in ['', *'abcdefghi']}
CIN_CRAYON = filenames(81, 93, 'cin', 3) | {'cin084a'}
CIN_TV = filenames(100, 117, 'cin', 3)
CIN_FACES = {f'cin{i}{s}' for i in range(150, 161) for s in 'ab'}
CIN_MISC = (filenames(41, 73, 'cin', 3) | {'cin044a', 'cin044b', 'cin064a'} |
            filenames(201, 205, 'cin') | filenames(221, 225, 'cin') |
            filenames(234, 239, 'cin') | {'cin309'})
CIN_LEGACY = {'h:cg_cin152a', 'h:cin025', 'h:cin030', 'h:cin032',
              'h:cin047', 'h:cin074d', 'h:cin155b', 'h:cin202'}
MASK = {'h:cin_red', 'h:cin_red2', 'h:cin_blk2'}
STILLS = {'zz_02', 'zz_03', 'zz_04', 'zz_05'}
EC_OT = (filenames(1, 19, 'ec') | filenames(21, 29, 'ec'))
EC = {'OT': EC_OT, 'OTA': filenames(1, 12, 'ec', 3),
      'OTR': EC_OT | filenames(31, 33, 'ec'),
      'NP': {'ec01', 'ec28'}, 'OTV': {'ec10', 'ec21', 'ec28', 'ec34', 'ec35', 'ec37'},
      'Prelude': filenames(1, 29, 'ec')}
STAFF = {f'h:sr{k}_{n:02d}' for k, end in enumerate([16, 15, 15, 16, 19])
         for n in range(1, end + 1)}
CRED_CARD = {'h:sr2_c'+s for s in ['01', '02', '03', '11', '12', '13']}
LYRIC = filenames(1, 7, 'h:sr2_t')
SL = {'sl_01', 'sl_02', 'sl_03'}
UI = {'h:cit001_altota'} | {f'h:cit{i:03d}' for lo,hi in [(2,8),(11,14),(21,34),(41,45),(51,52),(61,62)]
                             for i in range(lo,hi+1)}
BLOOD = {f'bld{i}{s}' for i in range(1, 7) for s in '01'}
BOARD = {f'bg{n}{s}_{j}' for n in ('06', '07') for s in ['', 'a', 'b'] for j in range(8)}
BURU = {'bg99'+s for s in ['', *'abcde']}
FLASH = {'bg_black', 'bg_white', 'bgi03067', 'bgi1083945'}
LEGACY_ROOM = {'h:bg83a': ('BG83E','教室'), 'h:bg87': ('BG87A','教学楼走廊'),
               'h:bg88a': ('BG88','商业街'), 'h:bg89a': ('BG89','唱片店')}
WIPE = {'h:wipe_'+s for s in ('06', '07', '08', '09', '11', '12', '13', '15', '18')}
GALLERY_ROLE = {'OT':'gallery_viewer_layer', 'OTR':'gallery-full-image',
                'NP':'gallery_image', 'OTV':'listed-gallery-cg'}
ROLE_SCENES = {'OT':'gallery.sob','OTR':'gallery.sob','OTA':'gallery',
               'OTV':'@system/cg-gallery','NP':'np-v101-bgi1539:data01100.arc:setupforomake'}
SET_ROLE = {'stage-background', 'staged-picture', 'stage-sprite', 'background_image', 'background',
            'gallery_composite_background', 'gallery-composition-background', 'gallery_composition_background',
            'bg_prepare', 'shot_numbered', 'background_absolute', 'scene_main', 'named_scene_image',
            'numbered_background', 'background_prepare', 'background_pan_motion'}


class Sources:
    def __init__(self):
        assert sha(CURRENT) == PIN_GALLERY and sha(OLDG) == PIN_OLD
        assert sha(CUT) == PIN_CUT and sha(DELTA) == PIN_DELTA
        assert sha(LINKS)==PIN_LINKS and sha(CALLS)==PIN_CALLS
        self.links = records(LINKS)
        self.calls = records(CALLS)
        self.bykey = enumerated(self.links, lambda r:r['key'])
        self.byjob = {r['job_ids'][0]:r for r in self.links if r['key'].startswith('a:')}
        self.gallery = json.loads(read(CURRENT))['pictures']
        self.baseline = {r['id']:r for r in json.loads(read(OLDG))['photos']}
        self.hd = enumerated(table(H), lambda r:'h:'+Path(r['统一名']).stem.casefold(), 2)
        self.jobs = enumerated([r for r in records(JOB)], lambda r:r['job_id'])
        self.events = enumerated(records(X), lambda r:r['id'])
        self.cut = enumerated(table(CUT), lambda r:r['工单'], 2)
        self.delta = enumerated(records(DELTA), lambda r:r['key'])
        self.age = json.loads(read(PROFILE))
        self.old_cue={r['统一名']:n for n,r in enumerate(table(R/'美术/4比3待重制清单.tsv'),2)}
        self.otv_pic = {Path(x['otv原名']).stem.removeprefix('otv_').lower():i for i,x in
                        enumerate(table(ART/'otv_pic_119溯源.tsv'),2) if x.get('PSV相对路径')}
        self.notes = {x['label'].casefold():x for x in table(INS)
                      if x['label'].casefold() in CIN_PAPER and '手机' in x['content']}
        assert set(self.notes)==CIN_PAPER-{'cin074d'}
        for note in self.notes.values():
            assert self.gallery[int(note['picture_index'])]['label']==note['label']
        excluded={r['index']:r for r in json.loads(read(BG71)) if r['index'] in {434,1054}}
        for idx in [434,1054]:
            assert self.gallery[idx]['image']['sha256']==excluded[idx]['sha256']
            assert self.gallery[idx]['label']=='BG71' and '光团' in excluded[idx]['reason']
        cue=table(PRE_CUE)
        s19=records(PRE_SCENE)[18]
        assert s19['scene_id']=='otp_03_02b'
        byline={r['seq']:r for r in s19['lines']}
        assert '说唱' in str(byline[263]) and '麦克风' in str(byline[262])
        assert '空手' in str(byline[305]) and '中央' in str(byline[303])
        for n,name,seq in [(1705,'yy_19',304),(1691,'yy_20',263)]:
            r=cue[n-2]
            assert r['scene_id']==s19['scene_id'] and r['target']==f'otp/pic/otp_{name}.png'
            assert int(r['seq'])==seq and r['confidence']=='exact'
        for name,idx in [('yy_19',222),('yy_20',223)]:
            source=records(PRE_PHOTO)[idx-1]
            assert source['source_asset_key']==f'Prelude:PIC.LPK/{name}.elg'
            assert 'g:picture:800x600:'+source['source']['rgba8_sha256'] in self.bykey
        self.ec = {Path(r['交付文件名']).stem.removeprefix('otr_').lower():i
                   for i,r in enumerate(table(EC_VIEW),2) if r['用途']=='结局卡'}
        self.labels = {Path(r['out_relpath']).stem.removeprefix('otv_').lower():(i,r)
                       for i,r in enumerate(table(OTV_NOTES),2) if r['usage']=='eyecatch'}
        self.pre = (ROOT/PREGAL).read_bytes()
        self.gallery_proof = {}
        self.ota_thumbs = {}
        self.motion = {r['id']:r for r in records(MOTION) if r['id'] in {'cg:kob18b','cg:kob18c'}}
        assert '纸牌' in self.motion['cg:kob18b']['reason'] and '空门' in self.motion['cg:kob18c']['reason']
        self.location = {}
        self.receipts = {}
        self.check_metrics()
        self.gallery_queries()
        self.review_receipts()
        self.verify_input()

    def check_metrics(self):
        assert sha(GEO)==PIN_GEO and sha(PLATES)==PIN_PLATES
        self.plates=enumerated(records(PLATES),lambda r:r['key'])
        assert len(self.plates)==6
        for key,(n,r) in self.plates.items():
            v=self.bykey[key][1]
            assert r['sha256']==v['sha256'] and r['mode']=='RGB'
            assert (r['size']==[v['width'],v['height']])
            varied=any(lo!=hi for lo,hi in r['extrema'])
            assert varied==key.startswith('a:')
        self.geom={}
        for i,r in enumerate(json.loads(read(GEO))):
            key=r['key']
            v=self.bykey[key][1]
            assert v['link_status']=='legacy_only' and not v['source_keys'] and not v['job_ids']
            assert v['legacy_record']['archive']=='PIC.LPK'
            assert r['original_locator']=='ota:pic.lpk:'+v['legacy_record']['original_name']
            assert r['sha256']==v['sha256'] and r['path']==v['path']
            assert r['age_gate']==v['age_gate']=='unknown' and r['preview_ok'] is False
            assert r['hd_mean_abs']<12 and r['hd_over48']<.05
            for c in r['comparisons']:
                match=self.bykey[c['picture']][1]
                assert match['gallery_index']==c['index'] and match['label']==c['label']
                assert match['sha256']==c['sha256'] and c['scene'] in match['visits']
            positives=[c for c in r['comparisons'] if c['reference']]
            negatives=[c for c in r['comparisons'] if not c['reference']]
            assert len(positives)>=2 and len(negatives)==3
            assert all(c['stable_regions']==0 for c in negatives)
            assert all(c['stable_regions']>c['occupied_regions']*.5 for c in positives)
            match=max(positives,key=lambda c:c['signed_dice'])
            assert match['label']==LEGACY_ROOM[key][0] and match['signed_dice']>.92
            assert match['stable_regions']>match['occupied_regions']*.84
            self.geom[key]=(i,match)
        assert set(self.geom)==set(LEGACY_ROOM)

    def gallery_queries(self):
        # Use source + archive-qualified asset, never basename on its own.
        conn = sqlite3.connect((ROOT/ORIG).resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
        try:
            for src, scene in ROLE_SCENES.items():
                sql = ("SELECT use_id,asset_key,record_json FROM asset_use "
                       "WHERE source=? AND scene=? AND kind='image' ORDER BY use_id")
                for uid,key,raw in conn.execute(sql,(src,scene)):
                    if not key:
                        continue
                    row=json.loads(raw)
                    role=row.get('role')
                    if src=='OTA' and role=='system.gallery_scene_thumb':
                        assert key.startswith('ota:sys.lpk:')
                        self.ota_thumbs.setdefault(key,uid)
                    elif role==GALLERY_ROLE.get(src) and role:
                        if src=='OT' and not key.startswith('OT:PIC.LPK/'):
                            continue
                        self.gallery_proof.setdefault((src,key),(uid,role,row.get('site')))
                    elif role in {'gallery_composite_background','gallery-composition-background',
                                  'gallery_composition_background'}:
                        self.location[(src,key)]=uid
        finally:
            conn.close()

    def review_receipts(self):
        for path in sorted((ROOT/D/'lanes').glob('background-wave*/receipts.jsonl')):
            rel=path.relative_to(ROOT)
            for i,row in enumerate(records(rel),1):
                job=row['job_id']
                if job not in self.byjob or job in self.events:
                    continue
                src=row.get('source')
                key=src['key'] if isinstance(src,dict) else src
                if key not in self.byjob[job]['source_keys']:
                    continue
                message=row.get('visual_review') or row.get('reason')
                if message:
                    self.receipts[job]=(rel,i,message)
        # Content evidence is bound to the original job even if the handoff
        # records defects in the optional historical wider versions.
        assert len(self.receipts)>170

    def verify_input(self):
        assert Counter(r['key'][0] for r in self.links)==Counter(g=1159,h=1361,a=1022)
        assert len(self.byjob)==1022 and len(self.events)==758 and len(self.cut)==156
        assert set(self.byjob)=={k for k,(i,m) in self.jobs.items() if m['category'] in {'cg','background'}}
        assert len(self.gallery)==len(self.baseline)==1159
        assert len(self.ota_thumbs)>=120
        for r in self.links:
            assert len(r['job_ids'])<=1
            tag=r['key'][:2]
            if tag=='g:':
                g=self.gallery[r['gallery_index']]
                assert r['key']=='g:'+g['id'] and r['old_kind']==g['kind']
                orig=self.baseline[g['id']]['members']
                assert {(m['source'],m['asset_key']) for m in orig}=={
                    (m['source'],m['asset_key']) for m in r['origins']}
            if tag=='h:':
                src=self.hd[r['key']][1]
                assert r['old_kind_raw']==src['判读类别']
                assert Path(src['选中原名']).stem.casefold().endswith(
                    '_'+Path(r['legacy_record']['original_name']).stem.casefold())
            if tag=='a:':
                j=self.jobs[r['job_ids'][0]][1]
                assert r['key']=='a:'+(Z/j['selected_paths'][0]).as_posix()
            assert {self.calls[n]['asset_key'] for n in r['call_rows']}==set(r['source_keys'])
            for i in r['call_rows']:
                c=self.calls[i]
                assert any(c['source']==a['source'] and c['asset_key']==a['asset_key'] for a in r['origins'])

    def preload_slot(self,name):
        token=name.upper().encode('ascii')+b'\0'
        offset=self.pre.upper().find(b'\0'+token)
        if offset<0:
            return None
        # This checks the exact NUL-delimited operand, without decoding the game script.
        return offset+1

    def plot_slot(self,origins):
        for a in origins:
            source,key=a['source'],a['asset_key']
            proof=self.gallery_proof.get((source,key))
            if proof:
                return ref(ORIG,f'asset_use={proof[0]}'),proof[1],source
        for a in origins:
            name=Path(a['name']).stem.lower()
            if a['source']=='OTA' and a['asset_key'].startswith('ota:pic.lpk:'):
                root=re.sub(r'(?<=\d)[a-d]\Z','',name)
                for s in dict.fromkeys([name,root]):
                    sys='ota:sys.lpk:'+s+'.elg'
                    if sys in self.ota_thumbs:
                        return ref(ORIG,'asset_use='+str(self.ota_thumbs[sys])),(
                            'system.gallery_scene_thumb' if s==name else 'system.gallery_scene_thumb:family'),'OTA'
            if a['source']=='Prelude' and a['asset_key'].startswith('Prelude:PIC.LPK/'):
                offset=self.preload_slot(name)
                if offset is not None:
                    return ref(PREGAL,f'file+{offset}'),'gallery.sob:operand','Prelude'
        return None


def classify(s,n,v):
    key=v['key']
    tier=key[:2]
    job=v['job_ids'][0] if v['job_ids'] else None
    origins=v['origins']
    terms={(a['source'],Path(a['name']).stem.lower()) for a in origins}
    if tier=='h:':
        terms.add((v['sources'][0],Path(v['legacy_record']['original_name']).stem.lower()))
    names={name for _,name in terms}
    assert names
    ev=[ref(LINKS,n)]
    if tier=='g:':
        ev.append(ref(CURRENT,'pictures/'+str(v['gallery_index'])))
    elif tier=='h:':
        ev.append(ref(H,s.hd[key][0]))
    else:
        ev.append(ref(JOB,s.jobs[job][0]))
    roles=set()
    for i in v['call_rows']:
        c=s.calls[i]
        roles.update(a for values in c['research_roles'].values() for a in values)
        roles.update(b[1] for values in c['calls'].values() for b in values)
    if v['call_rows']:
        ev.append(ref(CALLS,','.join(str(i+1) for i in v['call_rows'])))
    flags=[]
    if len(names)>1:
        flags.append('different_original_names')
    if v.get('link_status')=='legacy_only':
        flags.append('legacy_only')
        ev.append(ref(R/'krkr素材库'/v['legacy_record']['entry_source']/'_清单.json',
                      'entry='+str(v['legacy_record']['entry'])))
    if job in s.events:
        ev.append(ref(X,s.events[job][0]))
    if job in s.cut:
        ev.append(ref(CUT,s.cut[job][0]))
    if job in s.receipts:
        path,idx,_=s.receipts[job]
        ev.append(ref(path,idx))
    if key in s.delta:
        ev.append(ref(DELTA,s.delta[key][0]))
        flags.append('ota_omitted_gallery_family')

    def decision(kind,subtype,rule,reason,*more,confidence='high',review=False):
        if key in CIN_LEGACY-{'h:cg_cin152a'} and confidence=='high':
            confidence='medium'
        return dict(key=key,kind=kind,subtype=subtype,confidence=confidence,
                    evidence=list(dict.fromkeys([*ev,*more])),reason=reason,review=review,
                    old_kind=v['old_kind'],changed=v['old_kind']!=kind,rule=rule,flags=flags)

    # Stage and gallery can legitimately use the same object. Specific visual
    # findings precede the source role. No use or rating data are modified.
    if names & {'kob18b','kob18c'} and job in s.events:
        id0='kob18c' if 'kob18c' in names else 'kob18b'
        observed='人物离开后的门窗空镜，仍属于这个镜头的差分。' if id0=='kob18c' else '纸牌占据窄窗，构图的主体是字迹和手指局部。'
        flags.append('event_sequence_detail')
        if tier=='a:':
            flags.append('cross_version_composition')
        return decision('cutin','空镜差分' if id0=='kob18c' else '道具特写','window_variant',observed,
                        ref(MOTION,'id=cg:'+id0))
    if names & STILLS and job in s.events:
        flags.append('gallery_still_life')
        return decision('cutin','桌面道具特写','desk_detail',
                        '旧目视记录为桌面、电脑、申请表或演算本的俯视特写。原鉴赏保留了这组静物，按道具插片检索。',
                        ref(GUIDE,176),ref(OLD,24))
    if names & SL and ('Prelude' in v['sources']):
        return decision('other','片尾商标页' if 'sl_03' in names else '片尾名单页','prelude_staff',
                        '前奏诗 staff.sob 调用，画面叠有演职员名单或制作商标，按片尾页归档。',
                        ref(GUIDE,211))
    if key in STAFF | CRED_CARD | LYRIC:
        subtype='片尾人物卡' if key in CRED_CARD else '片尾歌词条' if key in LYRIC else '片尾名单页'
        return decision('other',subtype,'credit_elements',
                        '原作片尾编排使用的'+subtype+'，保留各页、各角色和取景差分。',
                        ref(GUIDE,'175,190-192'))
    if key in {'h:end_staff','h:end_bg'}:
        if key=='h:end_bg':
            return decision('background','片尾景物底图','np_ending_bg',
                            '原图为樱花散景，单独作片尾衬底，人员名单另有图层。',ref(GUIDE,218))
        return decision('other','片尾名单长条','np_ending_text',
                        '片尾测量与绘制单独读取这张透明名单长条。',ref(GUIDE,218))
    if key in UI:
        return decision('other','小游戏界面条','wingquest_ui',
                        '541×42 的小游戏战斗界面条，独立于剧情插图和站姿。',ref(EARLY,'§八'),ref(GUIDE,407))
    if key in MASK:
        return decision('other','转场遮罩','transition_overlay',
                        '旧目视确认暗角或红色遮罩，保留带透明渐变和实色的区别。',ref(GUIDE,154))
    if 'bg71' in names and job=='background-388a18580fd6d6c3':
        flags.append('effect_used_as_background')
        return decision('other','光晕效果','radiant_effect',
                        '本篇与 PSV 两个原图均为品红色光团、圆环和放射线，保留原作铺底用法。',
                        ref(BG71,'index=434,1054'))
    if names & FLASH:
        assert job in s.receipts
        if tier=='a:' and key in s.plates:
            line,plate=s.plates[key]
            rgb='、'.join(f'{lo}–{hi}' for lo,hi in plate['extrema'])
            flags.append('nonconstant_rgb')
            return decision('other','近实色底板','solid_plate',
                            f'现行过场色幕的 RGB 三通道范围分别为 {rgb}。原件保留细微色差，不用常量替换。',
                            ref(PLATES,line),ref(D/'背景生产与编号审阅.md',6))
        if names & {'bgi03067','bgi1083945'}:
            assert 'RGBA=' in s.receipts[job][2]
            msg='整张画布为同一颜色，原任务逐件记录实色值。'
        else:
            msg='黑白过场色幕，在剧情中可作为全屏底层或精灵。'
        if 'wipe_18' in names:
            flags.append('np_credit_black')
        return decision('other','实色底板','solid_plate',msg,ref(D/'背景生产与编号审阅.md',6))
    if key in WIPE:
        if key=='h:wipe_18':
            ev.append(ref(EARLY,217))
        return decision('other','实色底板' if 'wipe_18' in names else '转场遮罩','np_wipe',
                        '片尾使用的黑色底板，另与 OTV 黑幕共用同一工单。' if 'wipe_18' in names
                        else 'NP 原脚本按 scene_wipe 读取的转场专用图。',ref(GUIDE,35))
    if names & BLOOD:
        return decision('other','飞溅叠加纹理','splash_effect',
                        '六对深浅底飞溅纹理用于叠加或滤色。各版保留自己的调用与底色。',ref(GUIDE,176),ref(EARLY,'§八'))
    if job in s.events and (s.events[job][1]['class']=='独立光效' or
                            (('OT','ef10') in terms and 'overlay_effect' in roles)):
        return decision('other','光效与转场图形','light_effect',
                        '原作叠加效果用点或逐图光效核对记录证实画面用途。',ref(OLD,24))
    if key=='h:ef05':
        return decision('other','效果图','prelude_effect',
                        '前奏诗背景准备槽载入的独立效果，原图鉴赏回读另列排除。',ref(OLDG,'excluded_effects'))
    if 'eye-mode1-left-panel' in roles and names.intersection(s.labels):
        label=next(iter(sorted(names.intersection(s.labels))))
        idx,record=s.labels[label]
        return decision('cutin','眼幕场景裁片','otv_eye_panel',
                        '原作用作眼幕左侧 352×517 裁片。'+record['content_note']+'。',ref(OTV_NOTES,idx))
    if any(name in EC.get(src,set()) for src,name in terms):
        for src,name in sorted(terms):
            if src in {'OT','OTR'} and name in s.ec:
                ev.extend([ref(EC_VIEW,s.ec[name]),ref(CREDITS,'71,91,105')])
        for source,tag in sorted(terms):
            if source=='OTV' and tag in s.otv_pic:
                ev.append(ref(ART/'otv_pic_119溯源.tsv',s.otv_pic[tag]))
        if any(t in names for t in ['ec01','ec10','ec28']):
            ev.append(ref(ART/'交付统计.md','§八'))
        if 'OTA' in v['sources']:
            entry=next((t+'.png' for src,t in sorted(terms) if src=='OTA'),None)
            if entry in s.old_cue:
                ev.append(ref(R/'美术/4比3待重制清单.tsv',s.old_cue[entry]))
        if tier=='h:' and v['sources']==['NP']:
            msg='NP 原脚本以 eye 调用配套过场卡，保留本版独有的场景底图。'
        elif 'eye-mode0-halves' in roles:
            msg='原版眼幕按半屏分层使用这张过场图。'
        else:
            msg='片头、场间或结局使用的过场卡。保留版本不同的底图和原作用点。'
        return decision('cutin','过场卡','eyecatch_card',msg,ref(OLD,24))
    if job in s.cut or key in CIN_LEGACY:
        names2={t.removeprefix('st_') for t in names}
        if key=='h:cg_cin152a':
            assert 'h:cin152a' in v['related_keys']
            ev.append(ref(EARLY,'§10.4'))
        ev.append(ref(GUIDE,154))
        if names2 & CIN_PLACES:
            return decision('cutin','场景插片','place_inset',
                            '内容为局部场所画面。原始规格是小窗或透明外框，按场景插片检索。')
        if names2 & CIN_SHOTS:
            return decision('cutin','群像插片','group_inset',
                            '原作横向群像演出条，原图保留独立摆位。')
        if names2 & (CIN_CLOSE | CIN_FACES):
            return decision('cutin','人物局部特写','face_inset',
                            '原作演出特写，横条、竖条和不同版本的取景各自保留。')
        if names2 & CIN_PAPER:
            name=next(iter(names2 & CIN_PAPER))
            if name in s.notes and key in {'g:'+s.gallery[int(s.notes[name]['picture_index'])]['id'],
                                           s.notes[name]['also_checked']}:
                flags.append('corrected_old_description')
                return decision('cutin','手机备忘录','phone_note',
                                '局部手机备忘录，保留显示项目、完成标记及滚动差分。',
                                ref(INS,'picture_index='+s.notes[name]['picture_index']))
            return decision('cutin','文字特写','note_inset',
                            '同组独立文字插片，保留本版差分，画中文字内容未直接核实。')
        if names2 & CIN_CRAYON:
            flags.append('gallery_prop_sequence')
            return decision('cutin','图画插片','drawing_inset',
                            '白底图画连续展示，PC 与 PSV 画布不同。原鉴赏收录的整屏插画仍保留原访问条件。',
                            ref(AUDIT,55),ref(Z.parent/'验收/独审-切入图与背景补块尺寸指导.md',17))
        if names2 & CIN_TV:
            return decision('cutin','电视画面插片','screen_inset',
                            '屏幕演出插片，逐张保留画面内容、边框与摆位。')
        if names2 & CIN_MISC:
            return decision('cutin','剧情插片','object_inset',
                            '独立的剧情插片，保留原图尺寸与不同版本的摆位。')
        raise AssertionError(('cutin_unlisted',key,names))
    if names & BOARD:
        assert any(m['source'] in {'OT','OTA','OTR','Prelude'} for m in origins)
        return decision('background','广告牌街景差分','billboard',
                        '同一地点在三个时段的街景。屏幕广告和行人有变化，每张仍是完整背景。',ref(EARLY,'§1.4'))
    if names & BURU and 'Prelude' in v['sources']:
        return decision('background','前奏诗电视房','prelude_room',
                        '小剧场的电视房，底板和不同状态按原场分开。',ref(PRENOTE,17))
    if key in LEGACY_ROOM:
        idx,c=s.geom[key]
        flags.append('same_location_only')
        if key=='h:bg87':
            flags.append('sys_thumbnail_is_different')
            ev.append(ref(R/'剧本/Godot正式剧本/逐场演出/OTA/各场/gallery.md',609))
            ev.append(ref(R/'游戏资源库/原始媒体/manifest-OTA.jsonl',1865))
        msg=(f"旧 PIC 原件与 {c['scene']} 的 {c['label']}（{LEGACY_ROOM[key][1]}）作同坐标边缘比对，"
             f"{c['stable_regions']}/{c['occupied_regions']} 块高度一致，强边有向 Dice 为 {c['signed_dice']:.5f}。"
             "三个异场对照均为 0 块。仅据此判为同地点的背景差分，"
             "未证本件的剧情调用或分级，不互换、不开放预览。")
        if key=='h:bg87':
            msg+='画廊 SYS 缩略图与 PIC 原件分开。'
        return decision('background','场景底图差分','legacy_location',msg,
                        ref(GEO,'index='+str(idx)),ref(CURRENT,'pictures/'+str(c['index'])),
                        ref(LINKS,s.bykey[c['picture']][0]),confidence='medium')
    if job in s.events:
        observed=s.plot_slot(origins)
        if observed:
            place,role,src=observed
            ev.append(place)
            if src=='OTA':
                if role.endswith(':family'):
                    flags.append('thumbnail_family')
                    msg='原作画廊登记了同组基础缩略图。剧情原键和事件工单保留该差分，背景槽只负责绘制。'
                else:
                    msg='后日谈原画廊有对应的场景缩略图，剧情图另见事件工单。按事件原画检索。'
                if (s.events[job][1]['source_key']=='CG.cpk::YY_32.png'):
                    msg='后日谈浮岛群像与 R 版及 PSV 的 YY_32 同画。与本篇 YY_01 同名异图。'
                    flags.append('ota_different_title')
                return decision('cg','剧情事件图','ota_gallery_event',msg)
            if src=='OTV':
                return decision('cg','剧情事件图','otv_gallery_event',
                                'PSV 原版 CGMODE 逐差分登记，原作用点与同画工单相互印证。')
            if src=='OTR':
                return decision('cg','剧情事件图','otr_gallery_event',
                                'R 版原鉴赏登记了整图，剧情与鉴赏保留各自用途。')
            if src=='NP':
                if 'xxx02a' in names:
                    return decision('cg','片尾人物特写','np_ending_portrait',
                                    '原鉴赏登记的人物面部特写，片尾和菜单都可复用该图。',ref(GUIDE,218))
                return decision('cg','剧情事件图','np_gallery_event',
                                '原版 BCS139 登记为鉴赏整图，剧情场景绘制时同一张图可作整屏底图。',ref(OLD,24))
            if src=='OT':
                return decision('cg','剧情事件图','ot_gallery_event',
                                '本篇原画廊 PIC 图层与事件工单对应。实际调用和解锁条件单独保留。')
            if src=='Prelude':
                return decision('cg','剧情事件图','prelude_gallery_event',
                                '前奏诗原版 gallery.sob 有这张差分的完整图名，剧情另有具名调用。')
    if terms == {('Prelude','yy_19')} or terms == {('Prelude','yy_20')}:
        is19='yy_19' in names
        flags.append('separate_original')
        return decision('cg','剧情事件图','prelude_special',
                        '前奏诗在'+('人群中央摆空手道架势' if is19 else '拿麦克风说唱')+
                        '的动作段落插入专用画面。与本篇同名原图的像素不同，保留这一版的独立身份。',
                        ref(PRE_CUE,1705 if is19 else 1691),
                        ref(PRE_SCENE,'19/seq='+('303-305' if is19 else '262-263')),
                        ref(PRE_PHOTO,222 if is19 else 223))
    if not job and 'Prelude' in v['sources'] and s.plot_slot(origins):
        place,role,src=s.plot_slot(origins)
        assert role=='gallery.sob:operand'
        return decision('cg','剧情事件图','prelude_gallery_event',
                        '前奏诗原版 gallery.sob 留有完整图名，与本版剧情具名画面对应。',place)
    if job in s.byjob and job not in s.events:
        approved=s.byjob[job]
        jobnames={Path(a['name']).stem.lower() for a in approved['origins']}
        assert names & jobnames or set(v['source_keys']) & set(approved['source_keys'])
        if tier!='a:':
            ev.append(ref(LINKS,s.bykey[approved['key']][0]))
        role2=set(roles)
        for i in approved['call_rows']:
            c=s.calls[i]
            role2.update(a for values in c['research_roles'].values() for a in values)
        for a in origins:
            loc=s.location.get((a['source'],a['asset_key']))
            if loc:
                ev.append(ref(ORIG,'asset_use='+str(loc)))
                break
        if job in s.receipts or SET_ROLE.intersection(role2):
            ev.append(ref(D/'背景生产与编号审阅.md','本轮交接'))
            if 'bg70' in names:
                return decision('background','气氛底图','atmosphere',
                                '深红地面与远处灯光组成的场景气氛底图。')
            reason='普通背景工单有匹配的原件记录和地点画面核对。保留时段、灯光和行人差分。'
            if job not in s.receipts:
                reason='非事件的场景工单与原场或同画版本的底图调用相符，保留本版原画幅。'
            return decision('background','场景底图','location',reason)
    if not job and terms.intersection({('Prelude',name) for name in ['bg10b','bg11b','bg17','bg40','bg47']}):
        assert roles.intersection(SET_ROLE)
        return decision('background','场景底图','prelude_location',
                        '本版按场景底图预备或编号装载，有独立画幅。片尾复用场景底图时不含名单文字。',ref(GUIDE,65))
    return decision('uncertain','待核','pending','证据不足，保留原始归类供复核。',confidence='low',review=True)


def run():
    if not __debug__:
        raise RuntimeError('Run without -O, checks rely on assertions.')
    parser=argparse.ArgumentParser(description='按原作调用和既有画面记录重建归类，默认只读核对。')
    parser.add_argument('--emit',choices=['test','publish'])
    args=parser.parse_args()
    s=Sources()
    rows=[classify(s,n,v) for n,v in enumerate(s.links,1)]
    output=''.join(compact(r)+'\n' for r in rows).encode('utf-8')
    print('sha256',hashlib.sha256(output).hexdigest())
    assert len(rows)==3542
    assert not any(r['review'] for r in rows)
    assert {r['key'] for r in rows if r['rule']=='legacy_location'}==set(LEGACY_ROOM)
    print('entries',len(rows),'changed',sum(r['changed'] for r in rows),'review',sum(r['review'] for r in rows))
    print(Counter((r['key'][0],r['kind']) for r in rows))
    if args.emit:
        dst=ROOT/(TMP if args.emit=='test' else OUT)
        dst.mkdir(exist_ok=True,parents=True)
        target=dst/'kinds.jsonl'
        if args.emit=='publish' and target.exists():
            if target.read_bytes()!=output:
                raise ValueError('Published deliverable differs. Use a new review revision.')
        else:
            target.write_bytes(output)
    else:
        assert output==(ROOT/OUT/'kinds.jsonl').read_bytes()


if __name__=='__main__':
    run()

