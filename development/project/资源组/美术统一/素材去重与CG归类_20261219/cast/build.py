"""WINGS-ART-01. Build the cast index without reading any images or game dialogue.

Run from the project root with Python 3.10+. Every published line is tied to an
exact links key. Gallery page, scene context and screen identity stay separate.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sqlite3
from affiliations import NativeAffiliations, ORDER as PCK_ORDER, THEMES, R_PAGES, direct_keys
from group_evidence import actor_table,roster_evidence,variant_hints
from collections import Counter, defaultdict
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file())
C = Path(__file__).resolve().parent.relative_to(ROOT)
Q, U = C.parent, C.parents[2]
W = U.parent
T = Path('临时/Wingless-Assets-20261219/cast')
P = W/'UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/全量制作'
F = Path('成品/我们没有翅膀 重制版/formal_data')
GALLERY = F/'gallery-catalog/index.json'
RATING = F/'age-rating-r01.json'
LINKS = Q/'links/links.jsonl'
KINDS = Q/'kinds/kinds.jsonl'
VISUAL = Q/'visual/visual.jsonl'
PLAN = U/'美术统一/1080p超分试制_20261125/原画排单.jsonl'
CALLS = U/'美术统一/1080p批量超分/本地超分交接/全角色事件CG盘点/全覆盖及原场索引.jsonl'
CHAPTERS = U/'05_章节总表.tsv'
CHART = U/'01_剧情流程图.md'
CAT = P/'catalog/cg.jsonl'
REVIEW = P/'cg_review/decisions.jsonl'
LAYOUT = P/'cg/coverage.jsonl'
APPROVED = P/'cg/approved_visual.json'
TITLE = P.parent/'十五景试演任务书.md'
POSE = P.parent/'模块说明/十四景姿态.md'
RECALLS = U/'审计/分级场景规模_20261218/鉴赏图.tsv'
AUDIT_MAIN=Path('工程记录/2026-12-06_对于六源Godot原图鉴赏与场景回想的修改.md')
AUDIT_PASS=Path('工程记录/2026-12-06_对于六源Godot原图鉴赏与场景回想的修改-02.md')
SUPPLEMENT = Q/'links/supplement.jsonl'
PERSONAL_CONTEXT = Q/'personal_evidence/delta.jsonl'
DB = Path('工具/五源素材索引/asset-index.sqlite3')
ROLES = dict(zip('asuka kyo hiyoko naru ai kobato misaki'.split(),
                 '渡来明日香 山科京 玉泉日和子 凤鸣 香田亚衣 羽田小鸠 林田美咲'.split()))
TITLE_RECORD = P.parent/'证据/十四景/原画来源.json'
TITLE_HASHES = P.parent/'证据/十四景/冻结清单.sha256'
TITLE_TASK = P.parent/'试验任务书.md'
ROUTE_FOCUS = {
    's01 鹰志线':'羽田鹰志', 's02 鹫介线':'千岁鹫介', 's03 隼人线':'成田隼人',
    's03c 亚衣线':'成田隼人', 'M/P03 美咲线':'羽田鹰志', 'np 涅布明日香篇':'羽田鹰志',
    'AS 对决羽田鹰志':'羽田鹰志', 'AS 对决千岁鹫介':'千岁鹫介',
    'AS 对决成田隼人':'成田隼人', 'AS 对决羽田小鹰志':'羽田小鹰志',
    '前奏诗 02 邂逅·鹫介':'千岁鹫介', '前奏诗 03 邂逅·隼人':'成田隼人',
    '前奏诗 p01 明日香篇':'渡来明日香', '前奏诗 p02 山科京篇':'山科京',
    '前奏诗 p03 美咲篇':'林田美咲', '前奏诗 p04 轻部狩男篇':'轻部狩男',
}
NAMES = {'春惠':'春日春惠','纪奈子':'望月纪奈子'}
EXPECTED = Counter(g=1159, h=1361, a=1022)
GAL_HASH = '77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'

def require(ok, message):
    if not ok: raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def unique(values):
    return list(dict.fromkeys(values))

def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))

def tags(people):
    return [route for route in PCK_ORDER if ROLES[route] in people]

def ref(path, line):
    return f'{path.as_posix()}#{line}'

class Sources:
    """Bind the exact bytes read for each input. No text or image payloads in the index."""
    def __init__(self):
        self.hashes = {}

    def raw(self, path):
        data = path.read_bytes()
        self.hashes[path.as_posix()] = sha(data)
        return data.decode('utf-8-sig')

    def lines(self, path):
        for n,line in enumerate(self.raw(path).splitlines(), 1):
            yield n,json.loads(line)

    def index(self, path, name):
        dst = {}
        for n,row in self.lines(path):
            require(row[name] not in dst, (path,n,row[name]))
            dst[row[name]] = dict(row, _line=n)
        return dst

    def gallery_pages(self):
        """Read only original gallery metadata from indexed scene rows, never media."""
        uri = DB.resolve().as_uri()+'?mode=ro&immutable=1'
        db = sqlite3.connect(uri, uri=True)
        records = []
        try:
            for source,scene in [('OTV','@system/cg-gallery'), ('OTR','gallery.sob'),
                                 ('OTA','gallery'), ('NP','np-v101-bgi1539:data01100.arc:setupforomake')]:
                sql = ('select use_id, record_json from asset_use where source=? and scene=? '
                       'and kind="image" order by use_id')
                for ident,raw in db.execute(sql, (source,scene)):
                    d = json.loads(raw)
                    if d['role'] in ('cg-gallery-page-theme','listed-gallery-cg','gallery-full-image',
                                     'system.gallery_scene_thumb','gallery_image'):
                        records.append((source,ident,d))
        finally:
            db.close()
        self.hashes[ref(DB,'asset_use/selected')] = sha(encode(records).encode())
        themes = {d['bindings']['page']:(THEMES[d['name']],i) for s,i,d in records
                  if s=='OTV' and d['role']=='cg-gallery-page-theme'}
        require(sorted(themes)==list(range(8)), 'OTV native tabs changed')
        pages = defaultdict(list)
        for s,i,d in records:
            key=d['key']
            if s=='OTV' and d['role']=='listed-gallery-cg':
                slot=d['bindings']['page']
                route,theme=themes[slot]
                pages[key].append((s,slot,route,i,theme))
            elif s=='OTR':
                slot=d['variant']['gallery_page']
                pages[key].append((s,slot,R_PAGES[slot],i,None))
            elif s=='NP':
                pages[key].append((s,d['variant']['tab'],None,i,None))
            elif s=='OTA':
                # A thumbnail confirms registration only. It never proves who is visible.
                pages[key].append((s,None,None,i,None))
        return pages,records

def native_for(keys, direct, pages, proof):
    result=[]
    for key in keys:
        pagekey=key
        if key.startswith('ota:pic.lpk:'):
            thumbnail='ota:sys.lpk:'+key.split(':')[-1]
            if thumbnail in pages:pagekey=thumbnail
        for source,page,route,ident,theme in pages.get(pagekey,[]):
            obj = dict(source=source, page=page, route=route, use_id=ident, asset_key=key)
            if theme is not None: obj['theme_use_id']=theme
            if pagekey!=key:
                obj['scope']='registered_thumbnail_only'
                obj['thumbnail_key']=pagekey
            if key not in direct: obj['via']='other_plan_member'
            if obj not in result: result.append(obj)
    if result: proof.append(ref(DB,'asset_use/use_id='+','.join(str(v['use_id']) for v in result)))
    return result

def context(visit_keys, chapters, proof):
    hits=[]
    for visit in visit_keys:
        source,_,suffix=visit.partition(':')
        scene=suffix.split(':')[-1].split('.')[0].lower()
        src={'Prelude':'otp'}.get(source,source.lower())
        row=chapters.get((src,scene))
        if row and row not in hits: hits.append(row)
    routes=unique(row['route'] for row in hits if row['route'])
    if hits:
        proof.append(ref(CHAPTERS,'L'+','.join(str(row['line']) for row in hits)))
    narrative=unique(ROUTE_FOCUS[r] for r in routes if r in ROUTE_FOCUS)
    if narrative: proof.append(ref(CHART,'L234-241,279-286,413'))
    return (routes, narrative)

def read_chapters(inputs):
    chapter={}
    for n,row in enumerate(csv.DictReader(inputs.raw(CHAPTERS).splitlines(),delimiter='\t'),2):
        script=row['script'].lower()
        code=row['源代号']
        route=row['route'].strip()
        if code=='ota' and not route and script.startswith(('22_', '23_')):
            route='AS 番外 '+script[:2]
        k=code,script
        require(k not in chapter, ('ambiguous chapter', k))
        chapter[k]=dict(line=n, route=route)
    return chapter

def listed_profiles(inputs, plans):
    """The permit list restricts motion evidence to independently approved ordinary compositions."""
    catalog=inputs.index(CAT,'id')
    review=inputs.index(REVIEW,'id')
    layout=inputs.index(LAYOUT,'id')
    approved=set(json.loads(inputs.raw(APPROVED)))
    title=inputs.raw(TITLE).splitlines()
    pose=inputs.raw(POSE).splitlines()
    profiles={}
    for key in sorted(approved):
        if key not in catalog or key not in review: continue
        c, d, l=catalog[key],review[key],layout[key]
        if not (c['eligible'] and d['decision']=='ordinary' and l['mode'] in ('motion','static')):
            continue
        origin=d['evidence'].split()[-1]
        require(origin in c['gallery_ids'] and c['art_id'] in d['evidence'],key)
        refs=[ref(path, 'L'+str(row['_line'])) for path,row in ((CAT,c),(REVIEW,d),(LAYOUT,l))]
        actor=NAMES.get(l['actor'],l['actor'])
        people=[actor] if actor in {*ROLES.values(),*NAMES.values()} else []
        # Explicitly named posture and title materials supersede the scene's viewpoint.
        anchors=[]
        selected=plans.get(c['art_id'],{}).get('source',{})
        title_key=Path(selected.get('name','')).stem.upper()
        for n,line in enumerate(title,1):
            if not line.startswith('|') or len(line.split('|'))<6: continue
            who,names=[x.strip() for x in line.split('|')[2:4]]
            if who in ROLES.values() and title_key in names.split('、'):
                anchors.append(who)
                refs.append(ref(TITLE,'L'+str(n)))
        for n,line in enumerate(pose,1):
            if line.startswith('| HIY09 |') and '归鹫介' in line and title_key=='HIY09':
                anchors=['玉泉日和子','千岁鹫介']
                refs.append(ref(POSE,'L'+str(n)))
        if anchors: people=anchors
        # The actor field in static compositions is a routing hint only. Zero means
        # animated subjects, never a blanket assertion of zero depicted people.
        if l['mode']=='static': people=[]
        profiles['h:'+key[3:]]=dict(
            id=key, job=c['art_id'], source_key=c['asset_key'], gallery='g:'+origin,
            galleries=['g:'+gid for gid in c['gallery_ids']],
            member_keys={m['asset_key'] for m in c['members']}, refs=refs,
            people=people, primary=people[:1], count=l['people'] if l['mode']=='motion' else None,
            mode=l['mode'], anchor=bool(anchors), group=c['group'], title_key=title_key)
    return profiles

def title_confirmations(inputs,links):
    """16 exact current masters match the signed title source (14 poses and 2 expressions)."""
    title={}
    master={row['sha256']:key for key,row in links.items() if key.startswith('a:')}
    tasks=inputs.raw(TITLE_TASK).splitlines()
    freeze=inputs.raw(TITLE_HASHES).splitlines()
    for n,r in enumerate(json.loads(inputs.raw(TITLE_RECORD))):
        key=master.get(r['sha256'])
        require(key and Path(key[2:]).name==Path(r['src']).name, ('title SHA',r['id']))
        title[key]=[ref(TITLE_RECORD,n),ref(POSE,'L5,23-34')]
    names={'project/art/asuka.png':'ASU20','project/art/summer.png':'ASU21',
           'project/art/summer_a.png':'ASU21A','project/art/summer_b.png':'ASU21B'}
    for n,line in enumerate(freeze,1):
        h,_,name=line.partition('  ')
        if name not in names:continue
        key=master.get(h)
        require(key and links[key]['label'].upper()==names[name], ('title file',name))
        ns=[i for i,s in enumerate(tasks,1) if Path(key[2:]).name in s]
        require(len(ns)==1, ('title task',name))
        title[key]=[ref(TITLE_HASHES,'L'+str(n)),ref(TITLE_TASK,'L'+str(ns[0]))]
    require(len(title)==16,'title source coverage')
    return title

def index_info(links, plans, profiles, visual):
    by_gallery=defaultdict(list)
    by_job=defaultdict(list)
    vis_by_job=defaultdict(list)
    for k,p in profiles.items():
        require(p['source_key'] in links[k]['source_keys'], ('profile source', k))
        require(p['gallery'] in links, ('profile gallery',k))
        for g in p['galleries']: by_gallery[g].append(p)
        by_job[p['job']].append(p)
    for k,v in visual.items():
        l=links[k]
        require(l['sha256']==v['sha256'], ('visual bytes', k))
        require(l['path']==v['path'], ('visual path', k))
        require(set(v['primary'])<=set(v['people']),('visual primary',k))
        require(len(v['people'])<=v['person_count'], ('visual count', k))
        require(l['age_gate']!='restricted', ('visual protected',k))
        for j in l['job_ids']:
            a=v['age_evidence']
            if a['art_id']=='' and a.get('selected_art_id') and v['kind']=='background':
                # A Prelude gallery witness can have no work order. In this
                # case require both original keys to share the exact RGBA ID
                # and the actual master to match its own selected job.
                source=l.get('selected_source_key')
                native=a['native_identity']
                signed=links['g:'+a['picture']]
                require(j in plans and j==a['selected_art_id'] and l['old_kind']=='background'
                        and source==a['source_key']==a['selected_source_key']
                        and any(x['asset_key']==source and x['native_identity']==native for x in l['origins'])
                        and any(x['asset_key']==a['gallery_source_key'] and x['source']=='Prelude'
                                and x['native_identity']==native for x in signed['origins'])
                        and not v['people'] and not v['routes'] and v['person_count']==0,
                        ('background selected job',k))
            else:require(j in plans and j==a['art_id'],('visual job',k))
            vis_by_job[j].append(v)
    return by_gallery,by_job,vis_by_job

def plan_identity(row, plans, calls, proof):
    keys=list(row['source_keys'])
    membership={}
    site=None
    if row['job_ids']:
        require(len(row['job_ids'])==1, ('cross job',row['key']))
        job=row['job_ids'][0]
        p=plans[job]
        membership={m['key']:m['relation'] for m in p['source_members']}
        require(set(keys)&membership.keys(),('unanchored source',row['key']))
        proof.append(ref(PLAN,'L'+str(p['_line'])))
        if job in calls:
            site=calls[job]
            require(site['source_key']==p['source']['key'], ('call identity',job))
            proof.append(ref(CALLS,'L'+str(site['_line'])))
    # Pages for other ports are contextual evidence only. The membership decision
    # comes from the original plan's art/exact/source links, never from file names.
    return unique(keys+list(membership)), site

def local_profile(row, profiles, by_gallery, by_job):
    k=row['key']
    if k in profiles: return dict(profiles[k], cross_port=False)
    if k.startswith('g:') and by_gallery.get(k): pool=by_gallery[k]
    elif k.startswith('a:') and row['job_ids']: pool=by_job[row['job_ids'][0]]
    else: return None
    if not pool: return None
    target=set(row['source_keys'])
    selected=row.get('selected_source_key')
    good=[p for p in pool if p['source_key'] in target and p['job'] in row['job_ids']]
    if selected:
        good=[p for p in good if p['source_key']==selected]
    cross_port=not good
    if not good:
        # Both keys belong to the same *specific frame* in the plan, not merely a family.
        good=[p for p in pool if p['job'] in row['job_ids'] and p['member_keys'] & target]
    if not good: return None
    if len({(tuple(p['people']),p['count'],p['mode']) for p in good})!=1: return None
    return dict(good[0],cross_port=cross_port)

def related_observation(row, links, vis_by_job, plans):
    """Use a verified physical identity or an explicitly registered art group.

    A related picture supplies cast metadata only. It cannot grant preview,
    unlock or all-ages status. Siblings in one pose or label group are ineligible.
    """
    if not row['job_ids'] or row['age_gate']!='all_ages': return None, None
    j=row['job_ids'][0]
    target={row['selected_source_key']} if row.get('selected_source_key') else set(row['source_keys'])
    p=plans[j]
    members={m['key']:m['relation'] for m in p['source_members']}
    options=[]
    for v in vis_by_job[j]:
        vk=v['key']
        if vk not in row['related_keys']:continue
        other=links[vk]
        if other['age_gate']!='all_ages':continue
        ref_keys=({other['selected_source_key']} if other.get('selected_source_key')
                  else set(other['source_keys']))
        if target & ref_keys:
            score=0
        elif target & members.keys() and ref_keys & members.keys() and all(
                members[k] in ('art','exact') for k in (target|ref_keys) & members.keys()):
            score=1
        else:
            continue
        options.append((score,v))
    if not options:return None, None
    level=min(s for s,_ in options)
    selected=[v for s,v in options if s==level]
    if len({(tuple(v['people']),tuple(v['primary']),v['person_count'],v['kind'],
             bool(v.get('person_count_is_lower_bound'))) for v in selected})!=1:
        return None, 'conflicting_observations'
    selected.sort(key=lambda v:(v['review'],v['key']))
    return selected[0], 'same_source' if level==0 else 'same_art'

def classify(row, *, links, kinds, plans, calls, chapters, profiles, by_gallery, by_job,
             vis_by_job, visual, pages, old_by_asset, recalls, supplement, collisions,titles):
    k=row['key']
    proof=[ref(LINKS,'L'+str(row['_line']))]
    keys,site=plan_identity(row,plans,calls,proof)
    native=native_for(keys,row['source_keys'],pages,proof)
    native_tags=unique(v['route'] for v in native if v['route'])
    story,narrative=context(row['visits'],chapters,proof)
    supplements=[supplement[job] for job in row['job_ids'] if job in supplement]
    for r in supplements: proof.append(ref(SUPPLEMENT,'L'+str(r['_line'])))
    base=kinds[k]
    kind=base['kind']
    proof.append(ref(KINDS,'L'+str(base['_line'])))
    profile=local_profile(row,profiles,by_gallery,by_job)
    if profile:proof.extend(profile['refs'])
    if k in titles:proof.extend(titles[k])
    obs=visual.get(k)
    via='direct' if obs else None
    if not obs:
        obs,via=related_observation(row,links,vis_by_job,plans)
    flags=[]
    if k in collisions:flags.append('same_label_distinct_jobs')
    if via=='conflicting_observations':flags.append('conflicting_observations')
    # An artwork group can include different framings, and carries no individual
    # identity or number of depicted figures to an unexamined port. Preserve
    # those facts only as candidates. The selected title masters have
    # explicit evidence for this separate version in the pose notes.
    candidate_port=[]
    observed_key=obs['key'] if obs else None
    if obs: proof.append(ref(VISUAL,'L'+str(obs['_line'])))
    if via=='same_art':
        candidate_port.extend(obs['people'])
        if obs['people']:flags.append('cross_version_metadata')
        obs=None
    if profile and profile['cross_port']:
        if (k in titles and profile['people']
                and row['selected_source_key']==plans[profile['job']]['source']['key']):
            # 14 chosen title masters and two alternate faces. Four documented pairs.
            count=2 if profile['title_key'] in ('HIY09','AI_36A','AI_38','MIS74A') else 1
            profile=dict(profile,count=count,cross_port=False,actual_title=True)
        else:
            candidate_port.extend(profile['people'])
            flags.append('cross_version_metadata')
            profile=None
    if obs:
        if base and obs['kind']!=kind: flags.append('kind_vs_visual')
        kind=obs['kind']
    # Previous scope is recorded but its routes do not become people.
    old_routes=list(row['old_routes'])
    raw_gallery=[]
    for source_key in keys:
        for key,member in old_by_asset.get(source_key,[]):
            if (key,member) not in raw_gallery: raw_gallery.append((key,member))
    old_basis=unique(m['route_basis'] for _,m in raw_gallery)
    relevant=[recalls[key] for key in unique(g for g,_ in raw_gallery) if key in recalls]
    recall_routes=unique(tag for rec in relevant for tag in rec['routes'])
    if relevant:
        proof.append(ref(RECALLS,'L'+','.join(str(r['line']) for r in relevant)))
        proof.append(ref(GALLERY,'recalls/'+','.join(str(r['id']) for r in relevant)))
    borrowed_tags=unique(t for _,m in raw_gallery for t in m['routes'] if t in ROLES)
    if raw_gallery and k[0]!='g':
        proof.append(ref(LINKS,'L'+','.join(str(links[g]['_line']) for g in unique(x[0] for x in raw_gallery))))
    if len(native_tags)>1:flags.append('native_pages_differ')
    if 'original_picture_asuka_and_hiyokos_recorded_voice' in old_basis:
        flags.append('voice_not_visual_evidence')
    if native_tags and (old_routes or borrowed_tags) and kind=='cg' and not set(old_routes or borrowed_tags)&set(native_tags):
        flags.append('original_page_differs')
    people=[];primary=[];candidates=[];person_count=None
    review=True;confidence='low';basis='unconfirmed'
    if obs:
        people=obs['people']
        primary=obs['primary']
        person_count=obs['person_count']
        basis=via
        review=bool(obs['review']) or 'kind_vs_visual' in flags
        if via=='direct':
            reason={'original':'原图核对。','signed_visual_and_zones':'已核构图及人物区域记录。',
                    'source_pixel_check':'既有像素校验。'}.get(obs.get('inspection'),'逐键核对。')+obs['reason']
        elif via=='same_source':
            reason='同一来源原键的实核画面。'+obs['reason']
        confidence='medium' if review else 'high'
        if obs.get('review_reason'):
            reason+=' '+obs['review_reason']
        if profile and profile['count'] is not None and profile['count']!=person_count:
            flags.append('motion_count_differs')
        if profile and profile['people'] and not set(profile['people'])<=set(people):
            flags.append('motion_anchor_differs')
    elif kind!='cg':
        if kind=='uncertain':
            reason='用途尚待核实。暂不挂入个人鉴赏。'
        else:
            basis='not_personal_cg'
            review=bool(base and base['review'])
            confidence='medium' if review else 'high'
            reason={'cutin':'演出插片不分配个人鉴赏标签。',
                    'other':'辅助素材不分配个人鉴赏标签。',
                    'background':'场景底图不分配个人鉴赏标签。'}.get(kind,'不分配个人鉴赏标签。')
        if profile and profile['mode']=='static':
            flags.append('static_insert')
            if profile['id']=='cg:kob18c':
                person_count=0
                reason='构图记录确认窗内人物已经离开，空门差分不继承小鸠标签。'
        if old_routes:flags.append('old_routes_on_non_cg')
    elif profile and profile['mode']=='motion' and row['age_gate']=='all_ages':
        person_count=profile['count']
        if profile['people'] and profile['id']!='cg:ai_37':
            people=profile['people'];primary=profile['primary']
            basis='approved_composition'
            reviewed_count=len(people)==person_count
            confidence='high' if reviewed_count else 'medium'
            review=not reviewed_count
            reason='普通剧情原场与已核构图明确标注'+ '、'.join(people)+'。'
            if profile['anchor']: reason+='标题选图或姿态说明另有身份依据。'
            if profile.get('actual_title'): reason='本版标题选图与姿态说明明确标注'+'、'.join(people)+'。'
            if not reviewed_count: reason+='其余画中人仅记人数，姓名待核。'
        else:
            confidence='medium'
            basis='composition_count_only'
            reason='已核构图可确定出镜人数。群组名称和人物身份分开记录，未核姓名不入人物筛选。'
    elif profile and profile['mode']=='static':
        basis='static_composition'
        flags.append('static_insert')
        reason='照片、屏幕或局部构图未完整标注身份。静止项零动作不代表画面无人。'
        if profile['id']=='cg:kob18c':
            reason='构图记录确认人物已离开，空门差分不继承小鸠标签。'
            person_count=0
            flags.append('empty_frame_as_cg')
    elif 'original_picture_male_reflection' in old_basis:
        person_count=None
        basis='documented_reflection'
        reason='原图审定为男性倒影。明确没有可挂入七位角色的出镜证据，个人身份留空。'
        confidence='high';review=False
    else:
        # Original galleries and route tables can provide search candidates only.
        reason='只有原档、鉴赏页或原场关联，不能据此断定画中人。'
        if 'reviewed_original_asuka_picture_family' in old_basis:
            reason='已有明日香图组审定，尚缺逐张构图身份依据。'
        elif recall_routes:
            reason='原图有回想关联，另存回想人物线。不能据此确认画面中的个人。'
        if row['age_gate']!='all_ages':reason+='仅核既有元数据。'
    if kind=='cg' and not people and person_count!=0 and basis not in ('documented_reflection','static_composition'):
        candidates=unique(ROLES[t] for t in native_tags if t in ROLES)
        if not candidates:
            candidates=unique(ROLES[t] for t in [*borrowed_tags,*recall_routes] if t in ROLES)
        if via=='conflicting_observations': candidates=[]
    if candidate_port and kind=='cg' and not obs and via!='conflicting_observations':
        extras=[n for n in unique(candidate_port) if n not in people]
        if extras and (person_count is None or person_count>len(people)):
            candidates.extend(extras)
            reason+='同工单其他原档出现的人物只列候选。'
            if basis=='unconfirmed':
                basis='same_art'
                confidence='medium'
    if via=='conflicting_observations' and kind=='cg':
        reason='同一工单的多个已核版本在人数或构图上有差别，本版出镜待核。'
        for witness in vis_by_job[row['job_ids'][0]]:
            if witness['key'] in row['related_keys']:
                proof.append(ref(VISUAL,'L'+str(witness['_line'])))
        review=True
    if 'kind_vs_visual' in flags:
        confidence='medium';review=True
    if row['age_gate']!='all_ages' and not obs and people:
        raise ValueError(('unexpected identification', k))
    routes=[]
    if kind=='cg':
        routes=tags(people)
        if not routes and ((people and person_count==len(people)) or basis=='documented_reflection'
                           or (obs and not review and obs.get('routes')==['other'])):
            routes=['other']
    if k.startswith('g:') and routes and set(routes)!=set(old_routes):
        flags.append('confirmed_route_change' if not review else 'partial_route_change')
    if kind!='cg' and old_routes:flags.append('old_routes_on_non_cg')
    if person_count is not None and person_count>1 and person_count>len(people):
        flags.append('incomplete_names')
    if review and (old_routes or borrowed_tags) and not people and not routes and kind=='cg':
        flags.append('unverified_route_identity')
    companions=[name for name in people if name not in primary]
    count_source=None
    if person_count is not None:
        if obs:count_source='inspected_frame'
        elif profile and profile.get('actual_title'):count_source='selected_title_record'
        elif profile and profile['mode']=='static':count_source='explicit_empty_frame'
        else:count_source='documented_composition'
    return dict(key=k,sha256=row['sha256'],kind=kind,people=people,primary=primary,
                companions=companions,person_count=person_count,count_source=count_source,routes=routes,
                unidentified_count=None if person_count is None else person_count-len(people),
                person_count_is_lower_bound=bool(obs and obs.get('person_count_is_lower_bound')),
                candidates=unique(candidates),candidate_evidence=[],pov=[],narrative=narrative,story_routes=story,
                recall_routes=recall_routes,
                old_routes=old_routes,old_basis=old_basis,native_gallery=native,
                confidence=confidence,basis=basis,review=review,flags=unique(flags),
                evidence=unique(proof),reason=reason,
                observed_key=observed_key,observation_type=obs.get('inspection') if obs else None)

def reviewed_np(inputs,links):
    # This signed r04 audit addresses all 48 NP picture memberships. It is not
    # evidence for the visible cast, the original tab name or any media gate.
    main=inputs.raw(AUDIT_MAIN).splitlines()[23]
    passed=inputs.raw(AUDIT_PASS).splitlines()[12]
    require('ORE09A/B' in main and '男性倒影' in main and GAL_HASH in passed and
            '48 幅' in passed and '58 个演出用点' in passed and '46 幅' in passed,'NP review receipt')
    known={}
    for g,x in links.items():
        if not g.startswith('g:') or x['old_kind']!='cg' or x['sources']!=['NP']:continue
        member,=x['gallery_members']
        a=member['asset_key']
        require(a not in known and member['routes']==x['old_routes'],'NP reviewed member')
        known[a]=(x['old_routes'],ref(LINKS,'L'+str(x['_line'])))
    require(Counter(tuple(tags) for tags,_ in known.values())==
            {('asuka',):44,('asuka','hiyoko'):2,('other',):2},'NP reviewed totals')
    return known

def bind_np(record,link,reviewed):
    hits=[reviewed[k] for k in sorted(direct_keys(link)) if k in reviewed]
    record['reviewed_gallery']=[]
    if not hits:return
    require(len(hits)==1 and record['kind']=='cg','NP source collision')
    record['reviewed_gallery']=hits[0][0]
    record['evidence']=unique(record['evidence']+[ref(AUDIT_MAIN,'L24'),ref(AUDIT_PASS,'L13'),hits[0][1]])
    if not record['people'] and record['basis']!='documented_reflection':
        record['reason']+='旧版鉴赏归属经逐图复核，当前无独立出镜名单。'

def personal_cg(record,visual):
    """Limit the personal-CG entry point to subjects and independently documented assignments."""
    if record['kind']!='cg':return [],'not_cg'
    if record['primary']:
        leaders=tags(record['primary'])
        return (leaders,'primary') if leaders else ([], 'primary_non_hero')
    cited=record['personal_gallery']
    audited=record['reviewed_gallery']
    witness=visual.get(record['observed_key'])
    # An ordinary mixed/other tab may coexist with a later port's personal
    # page. It is not a positive claim for a different heroine.
    conflict=(bool(set(record['flags']) & {'kind_vs_visual','conflicting_observations',
              'empty_frame_as_cg','gallery_multi_assignment','motion_anchor_differs'})
              or (cited and audited and set(cited)!=set(audited))
              or (cited and record['gallery_candidates'])
              or (cited and witness and witness['primary'] and not set(cited) & set(tags(witness['primary'])))
              or (cited and set(tags(record['companions'])) & set(cited))
              or (cited and record['person_count']==0))
    if conflict:return [],'conflicting'
    if cited:return cited,('original_selected' if record['personal_gallery_selected'] else 'original_same_native')
    if audited==['other']:return [],'reviewed_np_other'
    if audited:return audited,'reviewed_np'
    return [],'unconfirmed'

def hint_sources(record,visual):
    """Account for every candidate separately. A gallery tag can only justify a hint."""
    covered={name for note in record['candidate_evidence'] for name in note['people']}
    witness=visual.get(record['observed_key'])
    for name in record['candidates']:
        if name in covered:continue
        tag=next((t for t,display in ROLES.items() if display==name),None)
        refs=[]
        if witness and name in witness['people']:
            via='same_work_order_other_port'
            refs=[ref(VISUAL,'L'+str(witness['_line']))]
        elif tag and tag in record['reviewed_gallery']:
            via='reviewed_np_gallery'
            refs=[ref(AUDIT_PASS,'L13'),record['evidence'][0]]
        elif tag and any(d['route']==tag for d in record['gallery_evidence']):
            via='original_gallery_member'
            refs=unique(d['reference'] for d in record['gallery_evidence'] if d['route']==tag)
        else:
            # Retain named hints from the old register or a distinct port's
            # approved art record without authorizing a picture-level label.
            via='old_register_or_composition'
            refs=[s for s in record['evidence'] if any(s.startswith(p.as_posix()+'#')
                  for p in (LINKS,LAYOUT,RECALLS))]
        require(refs,('untraced candidate',record['key'],name))
        record['candidate_evidence'].append(dict(people=[name],via=via,refs=refs))

def add_context_notes(inputs,records,links,draft):
    """Attach the 35 independently rechecked original keys without changing cast or navigation."""
    if draft and not PERSONAL_CONTEXT.exists():return dict(rechecked=0)
    table=inputs.index(PERSONAL_CONTEXT,'key')
    missing={r['key']:r for r in records if 'personal_old_unconfirmed' in r['flags']}
    require(table.keys()==missing.keys() and len(table)==35,'personal follow-up scope')
    with_action=0
    for key,row in table.items():
        link=links[key]
        rec=missing[key]
        require(key.startswith('g:') and rec['kind']=='cg' and row['sha256']==rec['sha256']
                and row['label']==link['label'] and row['old_routes']==rec['old_routes'],
                ('personal follow-up binding',key))
        require(set(row['source_keys'])=={o['asset_key'] for o in row['origins']}==set(link['source_keys']),
                ('personal follow-up version',key))
        require(not row['can_identify_screen'] and not row['people'] and not row['primary'] and
                not row['personal_routes'] and row['confidence']=='low' and row['review'] is True and row['evidence'],
                ('changed scope requires independent assessment',key))
        require(set(row['candidates'])==set(rec['candidates']) and row['candidates'] and
                isinstance(row['action_candidates'],list) and all(isinstance(w,str) and w for w in row['action_candidates']),
                ('unbound candidates',key))
        anchor=ref(PERSONAL_CONTEXT,'L'+str(row['_line']))
        rec['evidence'].append(anchor)
        rec['candidate_evidence'].append(dict(people=row['candidates'],via='original_action_context',
                refs=[anchor],action_candidates=row['action_candidates'],confidence='low',review=True))
        if row['action_candidates']:with_action+=1
        rec['reason']+='原版演出调用已另核，场内动作仍不足以确认该图的画面主角。'
    return dict(rechecked=len(table),with_action_hints=with_action,screen_additions=0,personal_additions=0)

def original_crosswalk(rows):
    # Verify the R-page names on independently registered OTV themes via exact
    # plan membership. Misaki's dedicated OTV page has no equivalent on R.
    votes=defaultdict(Counter)
    for row in rows:
        if not row['key'].startswith('a:'):continue
        source={p['source']:p for p in row['native_gallery']}
        if 'OTV' in source and 'OTR' in source:
            votes[source['OTR']['page']][source['OTV']['route']]+=1
    for page in range(7):
        require(votes[page].most_common(1)[0][0]==R_PAGES[page],('R crosswalk',page))
        exceptions=set(votes[page])-{R_PAGES[page]}
        require(not exceptions or (page==6 and exceptions=={'misaki'}),('R exception',page))
    return {str(i):dict(votes[i]) for i in sorted(votes)}

def build(draft=False):
    inputs=Sources()
    links=inputs.index(LINKS,'key')
    require(Counter(k[0] for k in links)==EXPECTED,'link universe')
    kinds=inputs.index(KINDS,'key')
    require(kinds.keys()==links.keys(),'kinds universe')
    visual=inputs.index(VISUAL,'key')
    plans=inputs.index(PLAN,'job_id')
    calls=inputs.index(CALLS,'id')
    chapters=read_chapters(inputs)
    inputs.raw(CHART)
    pages,native_records=inputs.gallery_pages()
    affiliation=NativeAffiliations(inputs,links,native_records,plans,PLAN,draft)
    profiles=listed_profiles(inputs,plans)
    titles=title_confirmations(inputs,links)
    supplement=inputs.index(SUPPLEMENT,'job_id')
    catalog=json.loads(inputs.raw(GALLERY))
    rating=json.loads(inputs.raw(RATING))
    require(inputs.hashes[GALLERY.as_posix()]==rating['gallery_catalog_sha256']==GAL_HASH,'gallery baseline')
    old_by_asset=defaultdict(list)
    recall_data={r['id']:r for r in catalog['recalls']}
    recalls={}
    for n,row in enumerate(csv.DictReader(inputs.raw(RECALLS).splitlines(), delimiter='\t'),2):
        galkey='g:'+row['picture_id']
        require(links[galkey]['sha256']==row['image_sha256'], ('recall mismatch',galkey))
        r=recall_data[row['recall_id']]
        recalls[galkey]=dict(id=r['id'],routes=r['routes'],line=n)
    split=defaultdict(list)
    for x in links.values():
        if x['key'].startswith('g:') and x['old_kind'] in ('cg','background'):
            split[x['label']].append(x)
    collisions={r['key'] for rows in split.values() if len(rows)>1
                and len({tuple(r['job_ids']) for r in rows})>1 for r in rows}
    for picture in catalog['pictures']:
        row=links['g:'+picture['id']]
        require(row['old_routes']==picture['routes'] and row['visits']==picture['visits']
                and row['sha256']==picture['image']['sha256'],'gallery mapping')
        for member in row['gallery_members']:
            old_by_asset[member['asset_key']].append((row['key'],member))
    by_gallery,by_job,vis_by_job=index_info(links,plans,profiles,visual)
    out=[]
    for row in links.values():
        out.append(classify(row,links=links,kinds=kinds,plans=plans,calls=calls,
                            chapters=chapters,profiles=profiles,by_gallery=by_gallery,by_job=by_job,
                            vis_by_job=vis_by_job,visual=visual,pages=pages,old_by_asset=old_by_asset,
                            recalls=recalls,supplement=supplement,collisions=collisions,titles=titles))
    reviewed=reviewed_np(inputs,links)
    roles=actor_table(inputs,plans,PLAN)
    roster_evidence(inputs,out,links,roles)
    variant_hints(inputs,out,links,affiliation)
    for item in out:
        link=links[item['key']]
        bind_np(item,link,reviewed)
        origin_keys=unique(link['source_keys']+[m['key'] for j in link['job_ids'] for m in plans[j]['source_members']])
        archive,proposed,detail=affiliation.label(link,origin_keys,item['kind'])
        owned=archive if item['kind']=='cg' else []
        if archive and item['kind']!='cg':
            item['flags'].append('archived_as_personal_insert')
            item['reason']+='原作个人页位置保留，插片不加入个人 CG。'
        selected=[t for t in owned if any(e['route']==t and e['confirmed'] and e['scope']=='selected' for e in detail)]
        item.update(archival_gallery=archive,personal_gallery=owned,personal_gallery_selected=selected,
                    gallery_candidates=proposed,gallery_evidence=detail)
        hint_sources(item,visual)
        if owned and not selected: item['flags'].append('identical_native_page_elsewhere')
        if item['kind']=='cg' and item['old_routes'] and any(
                e['scope']=='selected' and e['route'] and e['route'] not in item['old_routes']
                and not e['review'] and e['confidence']=='high' for e in detail):
            item['flags'].append('selected_original_group_differs')
        if item['people'] and owned and not set(item['routes']) & set(owned):
            item['flags'].append('gallery_subject_differs')
        if len(owned)>1:item['flags'].append('gallery_multi_assignment')
        personal,decision=personal_cg(item,visual)
        item.update(personal_routes=personal,personal_basis=decision)
        if item['kind']=='cg' and set(tags(item['companions']))-set(personal):
            item['flags'].append('companion_outside_personal')
        if decision=='conflicting':item['flags'].append('personal_assignment_conflict')
        if item['key'][0]=='g' and item['kind']=='cg' and set(personal)!={x for x in item['old_routes'] if x in ROLES}:
            item['flags'].append('personal_navigation_change' if decision!='unconfirmed' else 'personal_old_unconfirmed')
    extra=add_context_notes(inputs,out,links,draft)
    flags=Counter(f for r in out for f in r['flags'])
    anomalies=[dict(key=r['key'],label=links[r['key']]['label'],flags=r['flags'],
                    old_routes=r['old_routes'],routes=r['routes'],people=r['people'],
                    primary=r['primary'],companions=r['companions'],personal_routes=r['personal_routes'],
                    personal_basis=r['personal_basis'],
                    candidates=r['candidates'],person_count=r['person_count'],review=r['review'],
                    personal_gallery=r['personal_gallery'],gallery_candidates=r['gallery_candidates'],
                    archival_gallery=r['archival_gallery'],reviewed_gallery=r['reviewed_gallery'],
                    gallery_evidence=r['gallery_evidence'],
                    evidence=r['evidence'],reason=r['reason']) for r in out if r['flags']]
    urgent={'confirmed_route_change','original_page_differs','partial_route_change',
            'kind_vs_visual','old_routes_on_non_cg','empty_frame_as_cg','motion_count_differs',
            'motion_anchor_differs','conflicting_observations','same_label_distinct_jobs',
            'voice_not_visual_evidence','native_pages_differ','gallery_subject_differs','gallery_multi_assignment',
            'selected_original_group_differs','archived_as_personal_insert','personal_assignment_conflict',
            'personal_navigation_change','personal_old_unconfirmed','companion_outside_personal'}
    conflicts=[r for r in anomalies if set(r['flags']) & urgent]
    def summary(rows):
        return dict(total=len(rows),with_people=sum(bool(r['people']) for r in rows),
                    with_two_names=sum(len(r['people'])>1 for r in rows),
                    with_multiple_people=sum((r['person_count'] or 0)>1 for r in rows),
                    reviewed_later=sum(r['review'] for r in rows),
                    in_personal_gallery=sum(bool(r['personal_gallery']) for r in rows),
                    in_archival_gallery=sum(bool(r['archival_gallery']) for r in rows),
                    personal_cg_count=sum(bool(r['personal_routes']) for r in rows),
                    personal_cg_routes=dict(Counter(k for r in rows for k in r['personal_routes'])),
                    personal_cg_basis=dict(Counter(r['personal_basis'] for r in rows)),
                    in_reviewed_np_gallery=sum(bool(r['reviewed_gallery']) for r in rows),
                    with_count_lower_bound=sum(r['person_count_is_lower_bound'] for r in rows),
                    in_selected_personal_gallery=sum(bool(r['personal_gallery_selected']) for r in rows),
                    known_personal_gallery_without_screen_names=sum(
                        bool(r['personal_gallery']) and not r['people'] for r in rows),
                    original_gallery_memberships=dict(Counter(k for r in rows for k in r['personal_gallery'])),
                    candidates_only=sum(bool(r['candidates']) and not r['people'] for r in rows),
                    by_basis=dict(Counter(r['basis'] for r in rows)),
                    by_confidence=dict(Counter(r['confidence'] for r in rows)),
                    route_memberships=dict(Counter(x for r in rows for x in r['routes'])))
    gallery_changes=Counter()
    for r in out:
        if not r['key'].startswith('g:'):continue
        before=set(r['old_routes']) & set(PCK_ORDER)
        after=set(r['personal_routes'])
        if before:gallery_changes['old_personal_cg']+=1
        if after:gallery_changes['current_personal_cg']+=1
        if before==after:continue
        if not before:reason='gained_personal_entry'
        elif not after:reason='removed_to_'+r['personal_basis']
        elif before<after:reason='added_co_subjects'
        else:reason='changed_subjects'
        gallery_changes[reason]+=1
    summary_rows={code:summary([r for r in out if r['key'][0]==code]) for code in 'gha'}
    result=dict(task='WINGS-ART-01/cast',version='candidate' if draft else 'r01',
                total=summary(out),scopes=summary_rows,flags=dict(flags),
                visual_rows=len(visual),approved_layout_count=len(profiles),has_kinds=bool(kinds),
                original_page_crosswalk=original_crosswalk(out),priority_conflicts=len(conflicts),
                original_member_rows=dict(affiliation.counts),gallery_personal_changes=dict(gallery_changes),
                supplementary_context=extra)
    body={'cast.jsonl':''.join(encode(r)+'\n' for r in out),
          'identities.json':json.dumps(roles,ensure_ascii=False,indent=2)+'\n',
          'pages.jsonl':''.join(encode(r)+'\n' for r in affiliation.local),
          'anomalies.jsonl':''.join(encode(r)+'\n' for r in anomalies),
          'conflicts.jsonl':''.join(encode(r)+'\n' for r in conflicts),
          'summary.json':json.dumps(result,ensure_ascii=False,indent=2)+'\n',
          'inputs.json':json.dumps(inputs.hashes,ensure_ascii=False,indent=2,sort_keys=True)+'\n'}
    return {k:v.encode('utf-8') for k,v in body.items()},result

def main():
    require(Path.cwd().resolve()==ROOT,'Run in the project root')
    parser=argparse.ArgumentParser()
    choice=parser.add_mutually_exclusive_group(required=True)
    for s in ('check','draft','publish'):
        choice.add_argument('--'+s,action='store_true')
    args=parser.parse_args()
    inputs,counts=build(draft=args.draft)
    out=T if args.draft else C
    if not args.draft and (C/'cg-lock.json').exists():
        from seal import ensure
        ensure(inputs['cast.jsonl'])
    out.mkdir(exist_ok=True,parents=True)
    for name,data in inputs.items():
        path=out/name
        if args.check:require(path.read_bytes()==data, ('stale output',name))
        elif args.publish and (C/'freeze.sha256').exists():
            require(path.is_file() and path.read_bytes()==data, ('published outputs are frozen',name))
        else:
            path.write_bytes(data)
    print(encode(dict(scope=counts['total'], flags=counts['flags'], cast_sha256=sha(inputs['cast.jsonl']))))

if __name__=='__main__':main()
