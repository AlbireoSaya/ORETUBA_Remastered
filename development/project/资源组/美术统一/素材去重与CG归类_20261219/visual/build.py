"""Reconcile inspected originals with the independently approved source frames.
Run in the project root. All image access is read-only. No assets are generated.
"""
from pathlib import Path
from collections import Counter
import json, hashlib, sys

W = Path('工程/我们没有翅膀——格雷塔迦露德与柳木原')
P = W/'UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/全量制作'
F = Path('成品/我们没有翅膀 重制版/formal_data')
R = W/'资源组'
OUT = Path(__file__).resolve().parent
Q = OUT.parent
TAGS = dict(zip('渡来明日香 山科京 玉泉日和子 凤鸣 香田亚衣 羽田小鸠 林田美咲'.split(),
                'asuka kyo hiyoko naru ai kobato misaki'.split()))
def read(p): return json.loads(p.read_text('utf-8-sig'))
def rows(p): return [json.loads(line) for line in p.read_text('utf-8-sig').splitlines()]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def encode(items): return ''.join(json.dumps(obj, ensure_ascii=False, separators=(',', ':'))+'\n' for obj in items)
def require(ok, msg):
    if not ok: raise ValueError(msg)

cat = {v['id']:v for v in rows(P/'catalog/cg.jsonl')}
dec = {v['id']:v for v in rows(P/'cg_review/decisions.jsonl')}
coverage = {v['id']:v for v in rows(P/'cg/coverage.jsonl')}
approved = read(P/'cg/approved_visual.json')
rating = read(F/'age-rating-r01.json')
require(rating['gallery_catalog_sha256'] == sha(F/'gallery-catalog/index.json'), 'stale rating')
pictures = {x['id']:x for x in read(F/'gallery-catalog/index.json')['pictures']}
observed={(k,group):digest for k,group,digest in read(OUT/'inspected.json')}
def gate(k, independent=False):
    raw, decision, visual = cat[k], dec[k], coverage[k]
    require(k in approved and raw['eligible'] is True and decision['decision']=='ordinary', k)
    require(visual['mode'] in ('motion','static'), k)
    scene = decision['evidence'].split()[0]
    gid = decision['evidence'].split()[-1]
    require(gid in raw['gallery_ids'] and raw['art_id'] in decision['evidence'], k)
    p = pictures[gid]
    require(gid in rating['all_ages_gallery_entries'] and gid not in rating['gallery_entries'], gid)
    require(scene in p['visits'] and scene not in rating['scenes'], scene)
    require(not ({m['asset_key'] for m in raw['members']} & set(rating['gallery_assets'])), k)
    if not independent:
        require(not ((set(raw['visits'])|set(p['visits'])) & set(rating['scenes'])), k)
    return raw, decision, visual, p, scene

def rendered(key, path, expected, origin, detail, age, note, kind, primary, others, quality, count=None, hold=None):
    people = primary + others
    require(len(people)==len(set(people)) and all(people),key)
    if count is None: count = len(people)
    require(count>=len(people), key)
    require(path.is_relative_to('.') and '..' not in path.parts, path)
    if not hold:require(sha(path)==expected,path)
    result = dict(key=key, path=path.as_posix(), sha256=expected, kind=kind, people=people,
                  primary=primary, companions=others, person_count=count,
                  routes=list(dict.fromkeys(TAGS[n] for n in people if n in TAGS)) or (['other'] if kind=='cg' else []),
                  evidence=[origin,detail], reason=note, review=bool(hold), age_gate='all_ages',
                  age_evidence=age, inspection=quality)
    if hold:result['review_reason']=hold
    else:
        result['preview_ok']=True
    return result

def confirmed(k, sources, leads, extras, note, kind='cg', count=None, hold=None):
    raw, decision, visual, p, scene = gate(k)
    for role in sources:
        age = dict(picture=p['id'], scene=scene, art_id=raw['art_id'])
        is_h = role=='h'
        if is_h:
            path = Path(raw['file'])
            key = 'h:'+path.stem.lower()
            expected = raw['sha256']
            require(key=='h:'+k[3:], k)
            src=selected[key]
            require(src['selected_gate']=='all_ages' and 'g:'+p['id'] in src['selected_gallery_keys'],key)
            use_scene=next(v for v in src['selected_unrated_visits'] if v in p['visits'] and v not in rating['scenes'])
            age.update(source_key=raw['asset_key'],selected_source_key=src['selected_source_key'],scene=use_scene,context_scene=scene)
        else:
            require(role=='g',role)
            path = F/p['image']['file']
            key = 'g:'+p['id']
            expected = p['image']['sha256']
        require(observed[k,role]==expected,k)
        detail = f"{k} · 已核构图 {visual['origin']} · 直接查看原图并按画面与场次确认，逐件文件指纹见 inspected.json。"
        yield rendered(key,path,expected,decision['evidence'],detail,age,note,kind,leads.split(),extras.split(),'original',count,hold)

links = {x['key']:x for x in rows(Q/'links/links.jsonl')}
def extra():
    sup = {x['id']:x for x in rows(Q/'links/supplement.jsonl')}
    for tag,names,note,*reason in read(OUT/'supplement.json'):
        k='cg:'+tag
        row=sup[k]
        target=links[row['key']]
        gid=row['gallery_ids'][0]
        p=pictures[gid]
        context=row['sites'][0]['scene']
        require(row['decision']=='ordinary' or bool(reason), k)
        require(all(row[s]==target[s] for s in ('path','sha256','key')), k)
        require(row['job_id'] in target['job_ids'], k)
        require(context in p['visits'] and context not in rating['scenes'],k)
        require(gid in rating['all_ages_gallery_entries'] and gid not in rating['gallery_entries'], k)
        for dst in ([target] if reason else [target,links['g:'+gid]]):
            require(dst['age_gate']=='all_ages' and not dst['rating_hits'] and not dst['rating_scene_hits'], k)
            require(observed[k,'target' if dst is target else 'g']==dst['sha256'],k)
            fields=dict(art_id=row['job_id'],picture=gid,scene=context,source_key=row['source_key'],
                        selected_source_key=dst.get('selected_source_key') or (row['selected_source_key'] if dst is target else row['source_key']))
            if k=='cg:ota_yy_01':
                fields.update(inspected_sha256=dst['sha256'], original_picture_sha256=p['image']['sha256'],
                              object_checked='OTV CG.cpk::YY_32.png' if dst is target else 'OTA ota:pic.lpk:yy_01.elg')
                if dst is target:
                    require(fields['selected_source_key']=='CG.cpk::YY_32.png' and fields['source_key']=='ota:pic.lpk:yy_01.elg',k)
                    require(dst['sha256']=='083e9d73a18c29a571b5670836c407d33221ac4a6d1955dc9038067b31886261',k)
                    fields.update(selected_gate=selected[dst['key']]['selected_gate'], selected_source='OTV',
                                  exception='independent_original_inspection',
                                  selected_visual='直接核对现行 OTV 实图。空岛群像，中央人物手提橙色收录机，左侧银发眼罩，下方围巾，后排有圆环吊坠和毛领。五人均为普通衣着，构图和 OTA 两处实际调用对应，独立核准。')
                else:
                    fields['selected_visual']='直接核对 OTA 原鉴赏实图。五人、空岛、橙色收录机、围巾与毛领可见。'
            yield rendered(dst['key'],Path(dst['path']),dst['sha256'],row['evidence'],
                f"{k} · 逐键实图核对，来源 {fields['selected_source_key']}",fields,note,'cg',names.split(),[],
                'original',hold=(reason[0] if reason else None))


def otv_yy20():
    """Only the OTV proportional master. The trial catalog is a separate, unchanged set."""
    import sqlite3
    record=read(OUT/'otv_yy20.json')
    key=record['key']
    source=selected[key]
    obj=links[key]
    native=record['native']
    gid=record['picture']
    scene=record['scene']
    require(source['selected_source']=='OTV' and source['selected_source_key']==native=='CG.cpk::YY_20.png',key)
    require(record['sha256']==obj['sha256']==source['sha256'] and record['path']==obj['path']==source['path'],key)
    require(source['selected_gate']=='unknown' and source['link_gate']=='all_ages' and not obj['rating_hits'] and not obj['rating_scene_hits'],key)
    require(gid in rating['all_ages_gallery_entries'] and gid not in rating['gallery_entries'] and 'g:'+gid in obj['all_ages_evidence'],key)
    require(native not in rating['gallery_assets'] and scene in pictures[gid]['visits'] and not set(pictures[gid]['visits']) & set(rating['scenes']),key)
    require(obj['master_representation']=='proportional_master' and [obj['width'],obj['height']]==[1934,1450],key)
    require(obj['job_ids']==[record['job_id']] and obj['source_canvas']==[967,725],key)
    origin=next(r for r in obj['origins'] if r['asset_key']==native)
    require(origin['native_identity']=='rgba8:967x725:1:'+record['rgba'] and origin['original_sha256']==record['raw_sha256'],key)
    index=rows(R/'游戏资源库/美术/索引.jsonl')[1011]
    window=rows(R/'美术统一/1080p批量超分/等比超分/裁剪/窗口清单.jsonl')[1011]
    review=next(r for r in rows(R/'美术统一/1080p批量超分/lanes/background-wave15/receipts.jsonl') if r['job_id']==record['job_id'])
    require(index['asset_key']==window['source_key']==review['source']['key']==native,key)
    require(index['origin_sha256']==index['sha256']==record['sha256']!=review['output_sha256'],key)
    require(window['source_rgba_sha256']==review['source']['rgba_sha256']==record['rgba'],key)
    require('原双人' in review['reason'] and '旁观人脸' in review['reason'],key)
    db=Path('工具/五源素材索引/asset-index.sqlite3').absolute().as_uri()+'?mode=ro'
    with sqlite3.connect(db,uri=True) as conn:
        sql="SELECT use_id,record_json FROM asset_use WHERE source='OTV' AND asset_key=? AND use_id IN (?,?)"
        pair={num:json.loads(row) for num,row in conn.execute(sql,(native,record['image_use'],record['gallery_use']))}
    actual=pair[record['image_use']]
    listing=pair[record['gallery_use']]['bindings']
    require(actual['scene']=='S03_02B' and actual['status']=='direct' and actual['site']=='Task6310:L8152',key)
    require((listing['page'],listing['list'],listing['file_id'])==(7,48,record['texture']) and actual['requested_id']==record['texture'],key)
    script=Path(record['native_script']).read_bytes()
    require(hashlib.sha256(script).hexdigest()==record['native_script_sha256']==actual['source_sha256'],key)
    lines=script.decode('cp932').splitlines()
    require('YY_20' in lines[8156] and 'Task6620' in lines[8404] and 'バニィＤ' in lines[8337] and 'カズマ森里' in lines[8371],key)
    age=dict(art_id=record['job_id'],picture=gid,scene=scene,source_key='OT:PIC.LPK/yy_20.elg',
             selected_source_key=native,inspected_sha256=record['sha256'],original_picture_sha256=pictures[gid]['image']['sha256'],
             object_checked='OTV '+native,selected_gate=source['selected_gate'],selected_source='OTV',
             exception='independent_original_inspection',selected_visual=record['selected_visual'],
             native_scene=record['native_scene'],native_site=actual['site'],native_use=record['image_use'],
             native_gallery_use=record['gallery_use'],native_identity=origin['native_identity'])
    result=rendered(key,Path(record['path']),record['sha256'],*record['evidence'][:2],age,record['selected_visual'],
                    'cg',record['people'],[],'original',record['person_count'])
    result['evidence'].append(record['evidence'][2])
    result['person_count_is_lower_bound']=record['person_count_is_lower_bound']
    result['trial_excluded']=record['trial_excluded']
    return result

def joined():
    for name in ['inserts','scenery']:
        for x in rows(Q/name/'visual.jsonl'):
            require(x['kind'] in ['cutin','background','other','cg','uncertain'],x['key'])
            yield x

def validate(x, files):
    key=x['key']
    linked=links[key]
    require((x['sha256'],x['path'])==(linked['sha256'],linked['path']),key)
    require(key[:2] in ['g:','h:','a:'] and x['kind'] in ['cg','background','cutin','other','uncertain'],key)
    require('preview_ok' not in x or x['preview_ok'] is True,key)
    require(x['kind']!='uncertain' or x['review'] is True,key)
    require(type(x['person_count']) is int and type(x['unidentified_count']) is int,key)
    require(x['person_count']-len(x['people'])==x['unidentified_count'],key)
    require((key.startswith('g:'))==(key not in selected),key)
    require((x.get('preview_ok') is True)==(x['review'] is False),key)
    require(isinstance(x['review'],bool) and x['evidence'] and x['reason'],key)
    require(x['person_count']>=len(x['people'])==len(set(x['people'])), key)
    require(set(x['people'])==set(x['primary'])|set(x['companions']) and not set(x['primary'])&set(x['companions']),key)
    if x.get('preview_ok') is True:
        a=x['age_evidence']
        require('art_id' in a and 'scene' in a and 'picture' in a,key)
        require(x['age_gate']=='all_ages' and linked['age_gate']=='all_ages' and not linked['rating_hits'], key)
        require(a['picture'] in rating['all_ages_gallery_entries'] and a['picture'] not in rating['gallery_entries'],key)
        if key.startswith('g:'):
            require(key=='g:'+a['picture'],key)
        require(a['scene'] in pictures[a['picture']]['visits'],key)
        if a['scene'] in rating['scenes']:
            from bg88e import validate_excerpt
            validate_excerpt(x,linked,selected,calls)
        elif 'window' in a or a.get('exception')=='post_last_local_range':
            raise ValueError('unexpected excerpt '+key)
        elif key in selected:
            item=selected[key]
            require(item['path']==x['path'] and item['sha256']==x['sha256'],key)
            if x['kind']=='background' and a.get('gallery_source_key')!=a['source_key'] and x['inspection'] in ('source_pixel_check','source_region_check','screen_pixel_check'):
                # Some exact original rasters were selected from a differently named pack.
                require(item['selected_gate'] in ('all_ages','unknown') and item['link_gate']=='all_ages', key)
                require(a['gallery_source_key'] in links['g:'+a['picture']]['source_keys'],key)
                gallery_link=links['g:'+a['picture']]
                if not a['art_id']:
                    require(not gallery_link['job_ids'] and a['gallery_source_key'].startswith('Prelude:'),key)
                require(a.get('selected_art_id',a['art_id']) in linked['job_ids'] and a['source_key']==item['selected_source_key'],key)
                require(all(any(src['asset_key']==name and src['native_identity']==a['native_identity'] for src in origin['origins'])
                            for origin,name in ((linked,a['source_key']),(gallery_link,a['gallery_source_key']))),key)
                require(calls[a['call_row']]['asset_key']==a['source_key'] and calls[a['gallery_call_row']]['asset_key']==a['gallery_source_key'],key)
                require(a['scene'] in calls[a['gallery_call_row']]['calls'],key)
                if item['selected_gate']=='all_ages':
                    require('g:'+a['picture'] in item['selected_gallery_keys'],key)
                require(a['native_identity']=='rgba8:'+a['picture'].split(':',1)[1].replace(':',':1:'),key)
                if a.get('selected_scene'):require(a['selected_scene'] in item['selected_unrated_visits'],key)
            elif item['selected_gate']=='all_ages':
                require('g:'+a['picture'] in item['selected_gallery_keys'] and a.get('selected_scene',a['scene']) in item['selected_unrated_visits'], key)
            else:
                require(item['selected_gate']=='unknown' and item['selected_source_key'] in ('CG.cpk::YY_32.png','CG.cpk::YY_20.png')
                        and a.get('exception')=='independent_original_inspection'
                        and a['inspected_sha256']==x['sha256'] and a['selected_visual'],key)
                if item['selected_source_key']=='CG.cpk::YY_20.png':
                    require(a['native_use']==93771 and a['native_gallery_use']==550714 and x.get('trial_excluded') is True,key)
            require(a.get('selected_source_key',a.get('source_key'))==item['selected_source_key'],key)
    if files and not x['review']: require(sha(Path(x['path']))==x['sha256'],key)

selected={x['key']:x for x in rows(Q/'links/selected.jsonl')}
calls=rows(Q/'links/calls.jsonl')
cards=read(P/'project/motion/cg/index.json')['items']
fixed=read(OUT/'anchors.json')
def measured_head_zones(path, card):
    from inspect_pixels import inspect_frame
    data=inspect_frame(path, card['size'])
    rx,ry,rw,rh=card['rect']
    height,width=data.shape[:2]
    scores=[]
    for person in card['people']:
        zones=person.get('head') or person.get('coat') or person.get('arm')
        require(zones, path)
        cx,cy,xr,yr=zones[0][:4]
        x1=max(0,int((cx-xr-rx)*width/rw))
        y1=max(0,int((cy-yr-ry)*height/rh))
        x2=min(width,int((cx+xr-rx)*width/rw))
        y2=min(height,int((cy+yr-ry)*height/rh))
        require(x1<x2 and y1<y2, path)
        zone=data[y1:y2,x1:x2,:3]
        lo=int(zone.min()); hi=int(zone.max())
        require(hi-lo>16, path)
        scores.append([x1,y1,x2,y2,lo,hi])
    return scores

def signed(age_cache, refresh):
    for flags,leads,extras,note,*details in read(OUT/'signed.json'):
        count=details[0] if details else len((leads+' '+extras).split())
        for stem in flags.split():
            k='cg:'+stem
            key='h:'+stem
            row,decision,visual,p,scene=gate(k,independent=True)
            src=selected[key]
            card=cards[k]
            path=Path(src['path'])
            require(row['file']==src['path'] and row['sha256']==src['sha256']==card['sha256']==links[key]['sha256'],k)
            require(row['size']==card['size'] and row['variant']==card['variant'],k)
            require(card['mode']==visual['mode']=='motion' and sha(path)==card['sha256'],k)
            require(card['origin']==fixed[k]['origin'] and card['size']==fixed[k]['size'] and len(card['people'])==len(fixed[k]['people']),k)
            require(len(card['people'])==visual['people'] and (count==visual['people'] or (k=='cg:ai_07' and count==3) or (k=='cg:yy_20' and count==7)),k)
            require(src['selected_gate']=='all_ages' and src['selected_unrated_visits'],k)
            require(src['selected_source_key']==row['asset_key'] and links[key]['age_gate']=='all_ages' and not links[key]['rating_hits'],k)
            candidates=[(g[2:],s) for g in src['selected_gallery_keys'] for s in src['selected_unrated_visits']
                        if s in pictures[g[2:]]['visits'] and s not in rating['scenes'] and g[2:] in rating['all_ages_gallery_entries']]
            require(candidates, k)
            gid,used=next((a for a in candidates if a==(p['id'],scene)), candidates[0])
            fields=dict(art_id=row['art_id'],picture=gid,scene=used,source_key=row['asset_key'],
                        selected_source_key=src['selected_source_key'], context_picture=p['id'], context_scene=scene)
            if links[key]['rating_scene_hits']:
                fields.update(independent_visit=True, excluded_visits=len(links[key]['rating_scene_hits']))
            code=fixed[k]['card']
            previous=age_cache.get(key)
            if refresh or previous is None or previous['card']!=code or previous['sha256']!=card['sha256']:
                age_cache[key]=dict(sha256=card['sha256'],card=code,zones=measured_head_zones(path,fixed[k]))
            require(len(age_cache[key]['zones'])==visual['people'],key)
            z=rendered(key,path,card['sha256'],decision['evidence'],f"{k} · 已核原图构图 {card['origin']} · 复测 {len(fixed[k]['people'])} 处人物区域。",
                    fields,note,'cg',leads.split(),extras.split(),'signed_visual_and_zones',count)
            if stem in ('asu69','asu69a','hiy11','hiy11a','hiy11b'):
                z['evidence'][1]=f"{k} · 已核原图构图 {card['origin']} · 道具和动作按当前视觉记录更正。"
            z['evidence'].append(f"{src['selected_source_key']} · {used} · {gid} · 原文件与构图表指纹一致，实测各人物区域见 zones.json。")
            yield z

def static(observations):
    from inspect_pixels import metrics
    # Independently approved static originals. A zero motion-anchor count does not mean an empty photo.
    pairs={'asu73':'asu73','cg_asu02':'cg_asu02','e_asu02':'cg_asu02','hiy26':'hiy26',
           'yy_72':'yy_72','yy_73':'yy_73'}
    for stem, ref in pairs.items():
        key='h:'+stem
        k='cg:'+stem
        raw,decision,visual,p,scene=gate(k)
        src=selected[key]
        card=cards[k]
        require(raw['file']==src['path'] and raw['sha256']==src['sha256']==card['sha256']==links[key]['sha256'], k)
        require(card['mode']==visual['mode']=='static' and not card['people'] and sha(Path(raw['file']))==card['sha256'],k)
        require(src['selected_source_key']==raw['asset_key'] and src['selected_gate']=='all_ages',k)
        reference=next(v for v in observations if v['key']=='g:'+p['id'])
        require(reference.get('preview_ok') and observed['cg:'+ref,'g']==reference['sha256'], k)
        selected_pair=next((g[2:],s) for g in src['selected_gallery_keys'] for s in src['selected_unrated_visits']
                           if s in pictures[g[2:]]['visits'] and s not in rating['scenes'])
        metric=metrics(Path(reference['path']),Path(raw['file']),raw,p)
        require(metric['mean_abs']<=11 and metric['fraction_over_48']<0.025, k)
        age=dict(picture=selected_pair[0],scene=selected_pair[1],art_id=raw['art_id'],
                 context_picture=p['id'],context_scene=scene,source_key=raw['asset_key'],
                 selected_source_key=src['selected_source_key'],original_sha256=reference['sha256'])
        unit=rendered(key,Path(raw['file']),raw['sha256'],decision['evidence'],
                      f"{k} · 已核静态原图 {card['origin']} · 对照独立目视原画并量测全帧。",age,
                      reference['reason'],reference['kind'],reference['primary'],reference['companions'],
                      'signed_static_and_pixels',reference['person_count'])
        unit['pixel_check']=metric
        yield unit

def build():
    result = []
    for notes in read(OUT/'observations.json'):
        result.extend(confirmed(*notes))
    result.extend(list(static(result)))
    cache=OUT/'zones.json'
    stats=read(cache) if cache.is_file() else {}
    refresh='--check' in sys.argv
    fresh=list(signed(stats, refresh))
    result.extend(fresh)
    signals={x['key']:stats[x['key']] for x in fresh}
    require(signals==read(cache) and set(fixed)=={'cg:'+k[2:] for k in signals},'zone stats drift')
    result.extend(extra())
    # Preserve references into the initial release and into the single additional OTV record.
    pinned=rows(OUT/'r01/visual.jsonl')
    original_keys={x['key'] for x in pinned}
    joined_rows=list(joined())
    ordered={x['key']:x for x in joined_rows}
    require(len(ordered)==len(joined_rows),'duplicate upstream keys')
    result.extend(ordered[x['key']] for x in pinned if x['key'] in ordered)
    require([x['key'] for x in result]==[x['key'] for x in pinned], 'r01 key order changed')
    result.append(otv_yy20())
    result.extend(x for x in joined_rows if x['key'] not in original_keys)
    for x in result:
        x.setdefault('unidentified_count',x['person_count']-len(x['people']))
        if x['key'] in ('h:yy_20','h:e_yy_20') or '身后至少五位围观者' in x['reason']:x['person_count_is_lower_bound']=True
        validate(x,'--check' in sys.argv)
    require(len({x['key'] for x in result})==len(result),'duplicate key')
    return result


def review_tables(data):
    accepted={x['key']:x for x in data if x.get('preview_ok') is True}
    baseline=read(OUT/'baseline.json')
    require(len(baseline)==len(set(baseline))==267 and set(baseline)<=set(approved), 'CG baseline changed')
    pending={stem:(why,note) for names,why,note in read(OUT/'withholds.json') for stem in names.split()}
    prior=[]
    for k in baseline:
        stem=k[3:]
        key='h:'+stem
        row=cat[k]
        actual=selected[key]
        require(row['file']==actual['path']==links[key]['path'] and row['sha256']==actual['sha256']==links[key]['sha256'],k)
        require(row['eligible'] and dec[k]['decision']=='ordinary' and k in approved,k)
        found=accepted.get(key)
        require((stem in pending)!=(found is not None),k)
        if found:
            note,why=found['reason'],found['inspection']
        else:
            why,note=pending[stem]
            if why=='only_restricted_visits':
                require(actual['selected_gate']=='all_ages' and links[key]['rating_scene_hits'] and not actual['selected_unrated_visits'],key)
            if why=='unknown_selected':require(actual['selected_gate']=='unknown' and not actual['selected_unrated_visits'],key)
        prior.append(dict(id=k,key=key,path=row['file'],sha256=row['sha256'],kind=found['kind'] if found else None,
                preview_ok=bool(found),review=not found,decision='ordinary' if found else 'hold',
                basis=why,reason=note,selected_source_key=actual['selected_source_key'],
                selected_gate=actual['selected_gate'],selected_unrated_visits=actual['selected_unrated_visits'],
                approved_scene=found['age_evidence']['scene'] if found else None))
    require(set(pending)=={z['id'][3:] for z in prior if z['review']}, 'unmatched pending')
    supplements=[]
    for item in rows(Q/'links/supplement.jsonl'):
        key=item['key']
        found=accepted.get(key)
        require(not found or item['decision']=='ordinary',key)
        supplements.append(dict(id=item['id'],key=key,path=item['path'],sha256=item['sha256'],
            preview_ok=bool(found),review=not found,decision='ordinary' if found else 'hold',
            selected_source_key=item['selected_source_key'],selected_gate=selected[key]['selected_gate'],
            basis=found['inspection'] if found else 'context',reason=found['reason'] if found else item['reason']))
    return {'coverage.jsonl':prior,'supplement_coverage.jsonl':supplements}

def write_or_check(path, body):
    if sys.argv[1:]==['--check']:
        require(path.read_bytes()==body,path.name+' drift')
    elif sys.argv[1:]==['--write']:
        tmp=path.with_suffix(path.suffix+'.tmp')
        tmp.write_bytes(body)
        tmp.replace(path)
    else:raise SystemExit('Use --check or --write')

if __name__=='__main__':
    require(sys.argv[1:] in (['--check'],['--write']),'Use --check or --write')
    data=build()
    inputs=review_tables(data)
    for name,items in inputs.items():
        write_or_check(OUT/name,encode(items).encode('utf-8'))
    write_or_check(OUT/'visual.jsonl',encode(data).encode('utf-8'))
    print(len(data), Counter((x['key'][0],x['kind']) for x in data))
    for name,items in inputs.items():
        print(name,Counter(x['decision'] for x in items))
