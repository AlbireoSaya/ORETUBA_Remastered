"""Independent addendum to cg_review r4. No changes to the trial or original files."""
from build import (Q, R, HERE, ROOT, PRIOR, RATING, F, read, lines, table, sha, check,
                   compact, encode, save)
from collections import Counter
import argparse
import hashlib

P = R.parent/'UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/全量制作'
DECISIONS=P/'cg_review/decisions.jsonl'
DELTA=Q/'kinds/ota-delta.jsonl'
LINKS=Q/'links/links.jsonl'
CALLS=Q/'links/calls.jsonl'
ORDINARY={
    'AKI61':'后日谈傍晚相遇，人物持书近景。',
    'AKI61A':'同一傍晚相遇，持书人物的表情差分。',
    'AKI61B':'同一傍晚相遇，手势和书本的差分。',
    'XX_62':'校园番外四场复用的教室双人图，保留桌椅和人物手势。',
    'XX_63':'校园番外黄昏场，夕照下的制服双人图。',
    'XX_64':'校园番外活动场，建筑前四人的位置和手势有旧构图记录。',
    'XX_67':'两条番外支线共用的双人图，旧构图记录可核对动作与衣着。',
    'YY_01':'后日谈引言与剧场终幕的浮岛群像。现行工单另选 OTV 的 YY_32，禁用 OT 同名图。'
}


def derive():
    check(sha(DECISIONS)=='ae24f56df57bafeb94875b39396c82e9915089830de197f000bb82efbab02e66','cg_review r4')
    check(sha(DELTA)=='71c51a5da4d9e6ca8756f2964a9be0cff61a7404a247360d539177b740393956','delta changed')
    issued={x['id'] for x in lines(DECISIONS)}
    previous={x['id']:x for x in lines(P/'catalog/cg.jsonl')}
    check(len(issued)==365,'frozen decisions')
    duplicate_jobs={previous[k]['art_id'] for k in issued}
    duplicate_bytes={previous[k]['sha256'] for k in issued}
    used_assets={m['asset_key'] for k in issued for m in previous[k]['members']}
    physical={x['key']:x for x in lines(LINKS)}
    calls={x['asset_key']:x for x in lines(CALLS)}
    prior={x['id']:x for x in lines(PRIOR)}
    chapters={x['script']:n for n,x in enumerate(table(R/'05_章节总表.tsv'),2) if x['源代号']=='ota'}
    gate=read(RATING)
    all_ages=set(gate['all_ages_gallery_entries'])
    blocked={k.casefold() for k in gate['gallery_assets']}
    raw={x['scene']:x for x in read(F/'image-library/index.json')['scenes'] if x['source']=='OTA'}
    results=[]
    for x in lines(DELTA):
        label=x['label']
        id_=x['cg_id'] or 'cg:ota_yy_01'
        key=x['hd_key'] or x['current_key']
        target=physical[key]
        gallery=physical[x['key']]
        job=x['support']['job_id']
        source=x['asset_key']
        item=prior[job]
        check(id_ not in issued and job not in duplicate_jobs and target['sha256'] not in duplicate_bytes and
              not set(target['source_keys'])&used_assets,('previously covered',id_))
        check(target['job_ids']==gallery['job_ids']==[job] and source in target['source_keys'] and
              gallery['source_keys']==[source] and x['key'] in target['related_keys'],('archive mismatch',id_))
        check(x['key'][2:] in all_ages and not (set(k.casefold() for k in target['source_keys']) & blocked),
              ('rating asset',id_))
        check(gallery['old_kind']=='background' and x['kind']=='cg' and x['source']=='OTA',('category',id_))
        if x['hd_key']:
            check(previous[id_]['art_id']==job and not previous[id_]['eligible'] and
                  previous[id_]['reason']==x['old_reason'],('old intake',id_))
        else:
            check(label=='YY_01' and target['selected_source_key']=='CG.cpk::YY_32.png' and
                  'h:yy_01' not in target['related_keys'] and
                  physical['h:yy_01']['sha256']!=target['sha256'],('YY_01 collision',id_))
        product=calls[source]['calls']
        check(set(product)==set(x['visits'])==set(gallery['visits']),('visit coverage',id_))
        sites=[]
        for scene,uses in product.items():
            sc=scene.removeprefix('OTA:')
            rec=raw[sc]
            path=F/'image-library'/rec['file']
            check(sha(path)==rec['sha256'],('formal record drift',sc))
            selected=read(path)['selections']
            for pos,role,uid,record in uses:
                req=selected[int(record.rsplit('/',1)[1])]['request']
                check((req['source'],req['scene'],req['asset_key'],req['site'],req['role'],str(req['use_id']))
                      ==('OTA',sc,source,pos,'background_image',uid) and role=='background_image',('instruction',id_,pos))
                sites.append(dict(scene=scene,site=pos,role=role,use_id=uid,record=record,
                                  chapter_line=chapters[sc],file=path.as_posix()))
        check(sites,('no matching original instruction',id_))
        allowed=label in ORDINARY
        if allowed:
            check(gallery['age_gate']==target['age_gate']=='all_ages' and not target['rating_hits'] and
                  not set(product)&gate['scenes'].keys() and item['lane']=='背景调用的事件图' and
                  item['class']=='已有 1920×1080' and x['support']['composition_metadata'] and
                  x['admission']=='requires_independent_context_and_visual_check',('further review',id_))
            reason=ORDINARY[label]
        elif label=='XX_61':
            reason='唯一调用场的章节记录有敏感语境，不能仅据群像构图授予普通场景资格。'
        elif label=='XX_66':
            check(len(sites)==1 and sites[0]['scene']=='OTA:41_5' and sites[0]['site']=='tob:12662','XX_66')
            reason='构图组补核第 73 至 79 行与实际在图时段重合，语境存疑，停止使用。'
        else:
            check(item['class']=='边界或待判' and x['admission']=='hold_uncertain',('unreviewed',id_))
            reason='旧原场记录注明边界或待判，缺明确的普通构图依据。'
        evidence='，'.join(f"{s['scene']} {s['site']}" for s in sites)
        evidence+=f"。background_image，{job}，原场索引第 {x['support']['event_inventory_line']} 行，{x['key'][2:]}"
        results.append(dict(key=key,id=id_,cg_id=id_,decision='ordinary' if allowed else 'hold',
                            source='OTA',source_key=source,sites=sites,job_id=job,
                            selected_source=target['selected_source'],selected_source_key=target['selected_source_key'],
                            gallery_ids=[x['key'][2:]],visits=gallery['visits'],old_reason=x['old_reason'],
                            path=target['path'],sha256=target['sha256'],reason=reason,evidence=evidence,
                            preview_ok=False,requires_visual_check=True))
    check(len({v['id'] for v in results})==17 and len({v['sha256'] for v in results})==17,'supplement identities')
    check(sum(x['decision']=='ordinary' for x in results)==len(ORDINARY),'unexpected additions')
    return results


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--write',action='store_true')
    args=ap.parse_args()
    rows=derive()
    result=encode(rows)
    if args.write:
        save(Q/'links/supplement.jsonl',result)
    check((HERE/'supplement.jsonl').read_bytes()==result,'stale supplement')
    print(compact(dict(sha256=hashlib.sha256(result).hexdigest(),decisions=Counter(x['decision'] for x in rows),
                       sites=sum(len(x['sites']) for x in rows))))
