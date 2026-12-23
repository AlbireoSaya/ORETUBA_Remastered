"""WINGS-ART-01. Source metadata for the 76 unresolved background records only."""
from bg88e import (ROOT,Q,L,DATA,F,R,U,RATING,GALLERY,E,HERE,case,read,lines,sha,
                   check,save,compact,database,FIVE)
from build import encode
from collections import Counter,defaultdict
import argparse
import json

OT_PAGES=Q/'original_ot/pages.jsonl'
OTA_SLOTS=Q/'original_ota/slots.jsonl'
HD=L/'hd-provenance.jsonl'
KIND=Q/'kinds/kinds.jsonl'
ART=U/'1080p批量超分/ledger/background-review-index.jsonl'
SCOPE=R/'游戏资源库/收录范围/场景.jsonl'
WAVES=U/'1080p批量超分/lanes'
RESULT=E/'evidence.jsonl'

# Anchors verified against the OTV rows of five-source asset_use. A single example
# per exact selected archive member suffices for placement, not for rating.
V_SITES={
    'BG01':86759,'BG01A':92629,'BG01B':85391,'BG03':93214,
    'BG09B':93294,'BG09C':93606,'BG11B':86093,'BG15C':85414,
    'BG16B':89609,'BG17':85802,'BG17B':93195,'BG23':86613,
    'BG36':86663,'BG39D':85424,'BG40D':85442,'BG41F':85835,
}

# Location descriptions only for prior, item-bound non-image records.
PLACES={
 'bg01':'俯瞰城景，街道及大楼','bg01a':'黄昏俯瞰城景','bg01b':'夜间俯瞰城景',
 'bg02c':'低角度街景，店招与暗屏','bg03':'有行人的街道','bg07c':'街道暗屏与行人',
 'bg09b':'招牌和街边行人','bg09c':'深夜路面、树木及人物','bg11b':'带招牌的外景',
 'bg14':'街巷、商店与行人','bg14a':'黄昏街道和橱窗','bg15c':'天桥栏杆、人群及街道',
 'bg16b':'车站列车与三名人物','bg16c':'暗场空闸机','bg17':'车站人群和闸机','bg17b':'车站闸机、人群及顶灯',
 'bg23':'室内音响和矮柜','bg28':'浴室瓷砖墙面','bg32b':'夜间房间、沙发及茶几','bg33':'室内电视与木地板',
 'bg35c':'暗室拱门、铠甲和床柜','bg36':'街巷墙面、树叶和路沿','bg37a':'街道店铺与遮阳棚',
 'bg39b':'亮窗与暗楼体','bg39c':'深夜校门','bg39d':'有行人的外景',
 'bg40c':'暗场楼梯、吊灯和水池','bg40d':'大厅楼梯与行人','bg41b':'室内近景椅背',
 'bg41c':'暗调教室、桌椅与黑板','bg41f':'有学生的教室','bg45':'临街建筑及店名',
 'bg48':'咖啡店桌椅与人物','bg57':'街道路缘与店面','bg57a':'街边路面与广告柱',
 'bg81a':'黄昏礼拜堂外景','bg83':'教室灯管和桌椅','bg86a':'黄昏球场','bg88e':'黄昏商街',
}
LEGACY={'bg83a':'教室','bg87':'教学楼走廊','bg88a':'商业街','bg89a':'唱片店'}


def numbered(p):
    return enumerate(lines(p),1)


def one_record(db,uid,source,key,role):
    fields=db.execute("""SELECT source,asset_key,scene,site_json,json_extract(record_json,'$.role')
                        FROM asset_use WHERE use_id=? AND resolved=1 AND kind='image'""",
                      (int(uid),)).fetchone()
    check(fields and (fields[0],fields[1],fields[4])==(source,key,role),('use identity',uid))
    return dict(use_id=int(uid),scene=source+':'+fields[2],site=json.loads(fields[3]),role=role,
                reference=FIVE.as_posix()+'#asset_use/'+str(uid))


def resolve():
    placement=case()
    check(read(E/'bg88e.json')==placement,'placement sidecar mismatch')
    frozen=list(lines(DATA))
    gallery=read(GALLERY)['pictures']
    links={x['key']:x for x in lines(L/'links.jsonl')}
    calls={x['asset_key']:(n,x) for n,x in numbered(L/'calls.jsonl')}
    kinds={x['key']:(n,x) for n,x in numbered(KIND)}
    old={x['key']:(n,x) for n,x in numbered(HD)}
    art={x['job_id']:(n,x) for n,x in numbered(ART)}
    ot={x['asset_key']:(n,x) for n,x in numbered(OT_PAGES)}
    scopes={(x['source'],x['scene']):(n,x) for n,x in numbered(SCOPE)}
    rating=read(RATING)
    slots=[(n,x) for n,x in numbered(OTA_SLOTS)
           if (x.get('base') or {}).get('asset_key')=='ota:pic.lpk:bg83.elg']
    wave={}
    for p in sorted((ROOT/WAVES).glob('background-wave*/receipts.jsonl')):
        for n,x in numbered(p):
            desc=x.get('reason') or x.get('visual_review')
            if desc:
                wave[x['job_id']]=(p.relative_to(ROOT).as_posix()+'#L'+str(n),desc)

    data=[]
    with database(FIVE) as db:
        # A historical projection can describe a location, never pass on a rating.
        projections={}
        for k,gid,representative,mapping in db.execute(
            "SELECT m.asset_key,m.art_id,g.canonical_key,m.mapping_json "
            "FROM art_member m JOIN art_group g ON g.art_id=m.art_id "
            "WHERE m.source='OTV' AND m.asset_key LIKE 'CG.cpk::BG%'"):
            proof=json.loads(mapping)
            projections[k]=(gid,representative,proof)
        for i,input_row in enumerate(frozen,1):
            key=input_row['key']
            q=links[key]
            check((q['path'],q['sha256'])==(input_row['path'],input_row['sha256']),key)
            name=q['label'].casefold()
            k=q.get('selected_source_key') if not key.startswith('g:') else q['source_keys'][0]
            jid=q['job_ids'][0] if q['job_ids'] else None
            kindn,kind=kinds[key]
            check(kind['kind']=='background' and not q['rating_hits'],key)
            out=dict(key=key,label=q['label'],path=q['path'],sha256=q['sha256'],
                     line=i,original_reason=input_row['reason'],job_id=jid,
                     source_key=k,source=q.get('selected_source',q['sources'][0]),
                     native_identity=None,original_sha256=None,preview_ok=False,
                     placement_status='metadata_only',location=None,location_scope='unresolved',
                     references=[KIND.as_posix()+'#L'+str(kindn)],
                     gallery_indices=input_row['gallery_indices'],sites=[],excluded_visits=[])
            data.append(out)
            if key.startswith('h:'):
                hn,proof=old[key]
                check(proof['sha256']==q['sha256'] and proof['bytes_equal'] and proof['recovered_source_key']==k,key)
                out['references'].append(HD.as_posix()+'#L'+str(hn))
                out['input_sha256']=proof['input_sha256']
            if not k:
                check(name in LEGACY and LEGACY[name] in kind['reason'] and
                      q['legacy_record']['archive']=='PIC.LPK' and
                      q['legacy_key']==f'ota:pic.lpk:{name}.elg','legacy archive')
                out.update(category='legacy_pic_only',legacy_locator=q['legacy_key'],
                           location=LEGACY[name],location_scope='prior_geometry_only',
                           reason='旧提取件与实际超分输入相符。已有边缘对照只支持地点判断，缺本版原场与鉴赏资格，不采用其他时段或 SYS 档。')
                continue
            source=out['source']
            exact,=[m for m in q['origins'] if m['asset_key']==k and m['source']==source]
            native=exact['native_identity']
            out.update(native_identity=native,original_sha256=exact['original_sha256'])
            db_entry=db.execute("SELECT raw_sha256,json_extract(record_json,'$.visual_sha256') "
                                "FROM asset WHERE source=? AND asset_key=? AND kind='image'",(source,k)).fetchone()
            check(db_entry==(exact['original_sha256'],native.split(':')[-1]),('native original',key))
            cn,use=calls[k]
            check(use['source']==source and cn-1 in q['call_rows'],('use row',key))
            out['references'].append((L/'calls.jsonl').as_posix()+'#L'+str(cn))
            if jid:
                an,a=art[jid]
                check(a['kind']=='background_master',jid)
                out['references'].append(ART.as_posix()+'#L'+str(an))
                addr=a['source_addr'].split(' · ')[-1]
                native_match=a['original_preview']['sha256']==native.split(':')[-1]
                out['ledger_source']=addr
                out['ledger_native_match']=native_match
                if addr==k:
                    check(native_match,('ledger mismatch',jid))
                    basis='direct_original'
                elif native_match:
                    check(name=='bg39b' and source=='OTA' and addr=='OT:PIC.LPK/bg39b.elg',jid)
                    basis='same_native_other_source'
                else:
                    check(source=='OTV',key)
                    gid,canonical,proof=projections[k]
                    check(canonical==addr and proof['raw_sha256']==exact['original_sha256']
                          and proof['index_rgba_sha256']==native.split(':')[-1],('variant',key))
                    basis='other_edition_same_art'
                    out['art_relation']=dict(id=gid,canonical=canonical,proof=proof['proof'])
                    out['references'].append(FIVE.as_posix()+'#art_member/'+gid)
                if name in PLACES:
                    note,desc=wave[jid]
                    check(desc,('historical review',jid))
                    out['references'].append(note)
                    out.update(location=PLACES[name],location_scope=basis)
                else:
                    check(name=='bg88f' and a['status']=='prior',jid)

            if source=='OT':
                n,p=ot[k]
                check(p['tab']==7 and p['label']=='背景' and not p['review'] and p['via']=='ot_gallery_direct_picture'
                      and set(use['calls'])=={'OT:gallery.sob','OT:main.sob'},key)
                out['references'].append(OT_PAGES.as_posix()+'#L'+str(n))
                for pos in p['positions']:
                    role={'viewer':'gallery_viewer_layer','composite_base':'gallery_composite_background'}[pos['role']]
                    site=one_record(db,pos['use_id'],source,k,role)
                    check(site['site']==pos['viewer_pc'] and site['scene']=='OT:gallery.sob',key)
                    site.update({f:pos[f] for f in ('page','slot','tab','store_pc')})
                    out['sites'].append(site)
                check(any(x['tab']==7 and x['role']=='gallery_viewer_layer' for x in out['sites']),key)
                out.update(category='ot_background_slot',
                           reason='OT 原生鉴赏背景页有独立槽和查看指令。该原键只有系统调用，缺普通剧情调用。')
                if name=='bg39b':
                    out['excluded_visits']=['OTA:sc_05']
                    out['reason']+='同原生指纹的 OTA 另一来源只见于整场分级场次。'
            elif source=='OTV':
                check(not use['calls'],('OTV in product',k))
                pos=one_record(db,V_SITES[name.upper()],source,k,'stage-background')
                sn=pos['scene'].split(':',1)[1]
                scope_n,scope=scopes[source,sn]
                check(scope['status'] in {'excluded','candidate'} and
                      'stage-background' in use['research_roles'][pos['scene']],('scope',k))
                pos.update(product_scope=scope['status'],scope_role=scope['role'])
                out['references'].append(SCOPE.as_posix()+'#L'+str(scope_n))
                out['sites']=[pos]
                out.update(category='otv_research_placement',
                           reason='本件在 OTV 原始舞台有底图指令，当前收录范围仅候选或研究。缺本原键的独立全年龄鉴赏与收录场次。')
                if input_row['gallery_indices']:
                    other=[gallery[g]['id'] for g in input_row['gallery_indices']]
                    out['different_gallery_native']=['rgba8:'+t.split(':')[1]+':1:'+t.split(':')[2] for t in other]
                    check(native not in out['different_gallery_native'],('unexpected pixel identity',k))
                    out['reason']+='相邻鉴赏条目与选用原件的画布或原生指纹不同。'
            elif source=='NP':
                site=one_record(db,718294,source,k,'ending_scene')
                check(name=='end_bg' and site['scene'] in use['calls'],key)
                out.update(sites=[site],category='ending_only',location='樱花散景片尾衬底',
                           location_scope='ending_layer',reason='片尾使用点可核对，未独立收作地点鉴赏，不据片尾用途放开。')
            elif source=='OTA' and name=='bg83':
                n,slot=slots[0]
                check(len(slots)==1 and slot['kind']=='portrait_on_background' and list(use['calls'])==['OTA:gallery'],k)
                site=one_record(db,83721,source,k,'system.gallery_cg_large_picture')
                site.update(page=slot['page'],slot=slot['slot'],base_pc=slot['base']['code_pc'])
                out['sites']=[site]
                out['references'].append(OTA_SLOTS.as_posix()+'#L'+str(n))
                out.update(category='ota_gallery_base',
                           reason='原版鉴赏人物合成槽使用本教室底图。只有图库用点，没有独立的普通场次。')
            elif source=='OTA':
                gal,=input_row['gallery_indices']
                original=gallery[gal]
                check(original['id'] in rating['all_ages_gallery_entries'] and original['sources']==[source] and
                      original['kind']=='background' and set(use['calls'])==set(original['visits']),key)
                for sn,sites in use['calls'].items():
                    for location,role,uid,where in sites:
                        site=one_record(db,uid,source,k,'background_image')
                        check((sn,location,role)==(site['scene'],site['site'],site['role']),('location',key))
                        site.update(record=where)
                        out['sites'].append(site)
                if name=='bg88e':
                    check(gal==835 and key in {t['key'] for t in placement['targets']},key)
                    out.update(category='partial_scene_after_resume',placement_status='scoped_call_verified',
                               placement_scope=placement['placement_scope'],
                               reason='正式鉴赏明示全年龄，两个原生用点和对应的两次舞台换景都在最后恢复点之后。限列出的静态背景用点，构图另审。')
                    out['references'].append((E/'bg88e.json').as_posix())
                else:
                    check(gal in {816,829,836} and all(rating['scenes'][sc]['full'] for sc in use['calls']),key)
                    out.update(category='all_uses_full_scene',excluded_visits=sorted(use['calls']),
                               reason='本件虽列于全年龄鉴赏，全部剧情调用都命中整场分级，缺独立的普通场次。')
            else:
                raise ValueError(key)
    return data


def run(write):
    records=resolve()
    check(len(records)==len({x['key'] for x in records})==76,'scope')
    check(all(not x['preview_ok'] for x in records),'no preview grant')
    payload=encode(records)
    stats=Counter(x['category'] for x in records)
    check(stats==dict(ot_background_slot=40,otv_research_placement=19,legacy_pic_only=4,ending_only=1,
                      ota_gallery_base=2,all_uses_full_scene=7,partial_scene_after_resume=3),stats)
    if write:
        save(RESULT,payload)
    check((ROOT/RESULT).read_bytes()==payload,'artifact drift')
    inputs=[DATA,E/'bg88e.json',E/'bg88e.py',E/'review.py',GALLERY,RATING,L/'calls.jsonl',L/'links.jsonl',
            OT_PAGES,OTA_SLOTS,HD,KIND,ART,SCOPE,RESULT]
    stats=dict(version='WINGS-ART-01/scenery-evidence-r1',keys=len(records),
               categories=stats,placement_status=Counter(x['placement_status'] for x in records),
               location_scope=Counter(x['location_scope'] for x in records),
               original_keys=len({x['source_key'] for x in records if x['source_key']}),
               input_reasons=Counter(x['original_reason'] for x in records))
    audit=dict(stats,sha256={p.as_posix():sha(p) for p in inputs})
    if write:
        save(E/'audit.json',(compact(audit)+'\n').encode())
    check(read(E/'audit.json')==audit,'receipt drift')
    print(compact(stats))
    print(sha(RESULT),sha(E/'audit.json'))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true')
    run(parser.parse_args().write)
