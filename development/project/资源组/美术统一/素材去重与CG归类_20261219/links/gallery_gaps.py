"""Account for the eight all-ages gallery CGs without a direct HD relation."""
from build import (ROOT, HERE, Q, R, F, PRIOR, RATING, read, table, lines,
                   sha, check, save, encode, compact)
from supplement import P, LINKS, CALLS, DECISIONS
import argparse
import hashlib

CHAPTERS=R/'剧本/章节简介.tsv'


def derive():
    byid={x['key']:x for x in lines(LINKS)}
    photos=[x for x in byid.values() if x['key'].startswith('g:') and x['old_kind']=='cg'
            and x['age_gate']=='all_ages' and not any(k.startswith('h:') for k in x['related_keys'])]
    check({x['label'] for x in photos}=={'HIY07','ASU53','ASU55','MIS52','MIS53','MIS55','YY_19','YY_20'}
          and len(photos)==8,'gallery gap set')
    calls={x['asset_key']:x for x in lines(CALLS)}
    scenes=read(F/'image-library/index.json')['scenes']
    gate=read(RATING)
    chapter=list(table(CHAPTERS))[148-2]
    check((chapter['来源'],chapter['脚本'])==('ot','s02_05h') and
          all(w in chapter['简介cn'] for w in ('休息','日和子','手册')),'chapter 148')
    frozen={x['id']:x for x in lines(DECISIONS)}
    old={x['id']:x for x in lines(P/'catalog/cg.jsonl')}
    legacy={x['统一名']:x for x in table(R/'美术统一/待复核_CG背景.tsv')}
    results=[]
    for g in photos:
        source,=g['sources']
        ref,=g['source_keys']
        label=g['label'].lower()
        rejected=sorted(set(g['visits']) & gate['scenes'].keys())
        ordinary=sorted(set(g['visits'])-set(rejected))
        sites=[]
        for scene in ordinary:
            for pos,role,uid,rec in calls[ref]['calls'][scene]:
                index,_,i=rec.split('/')
                d=scenes[int(index)]
                path=F/'image-library'/d['file']
                check(sha(path)==d['sha256'],('record',ref,scene))
                selection=read(path)['selections'][int(i)]
                req=selection['request']
                check((req['asset_key'],req['source']+':'+req['scene'],req['site'],req['role'],str(req['use_id']))
                      ==(ref,scene,pos,role,str(uid)),('identity',ref,pos))
                sites.append(dict(scene=scene,site=pos,use_id=uid,role=role,record=rec,file=path.as_posix(),
                                  rendition=[part['sha256'] for part in (selection.get('rendition') or {}).get('parts',[])]))
        check(sites,('missing site',g['key']))
        if source=='OT':
            id_='cg:ot_hiy07'
            key,=g['related_keys']
            target=byid[key]
            job,=target['job_ids']
            counterpart=byid['h:cg_hiy07']
            check(key.startswith('a:') and label=='hiy07' and target['selected_source_key']==ref and
                  target['age_gate']=='all_ages' and target['selected_source']=='OT' and
                  target['job_ids']==['cg-e244529f40a967fc'] and len(sites)==2 and
                  {v['site'] for v in sites}=={4176,17100} and
                  all(v['rendition']==[target['sha256']] and v['role']=='named_cg_or_overlay' for v in sites) and
                  ordinary==['OT:s02_05h.sob'] and rejected==['OT:s02_09a.sob'],'OT actual display')
            check(job not in {old[k]['art_id'] for k in frozen} and
                  target['sha256'] not in {old[k]['sha256'] for k in frozen} and
                  ref not in {m['asset_key'] for k in frozen for m in old[k]['members']} and
                  counterpart['job_ids']==['cg-e626c4e04512ce59'] and
                  not old['cg:cg_hiy07']['eligible'],'already included')
            prior=next(x for x in lines(PRIOR) if x['id']==job)
            check(prior['lane']=='普通事件CG' and prior['source_key']==ref,'prior OT use')
            for entry in sites:
                entry['chapter_line']=148
            decision='hold'
            reason='日和子打工休息时谈手册，两次调用均与现行 OT 文件一致。旧审阅只说明中央原画和接缝，缺具体构图证明。'
            evidence='章节简介.tsv 第 148 行，OT:s02_05h.sob 的 named_cg_or_overlay 4176、17100，均与现行文件同 SHA-256。排除分级场 s02_09a.sob。'
        else:
            check(source=='Prelude' and not g['related_keys'],('unexpected alias',g['key']))
            id_='cg:prelude_'+label
            key=g['key']
            target=g
            job=None
            counterpart=byid['h:'+label]
            decision='hold'
            if label in ('yy_19','yy_20'):
                mismatch=legacy[label+'.png']
                check(mismatch['分类']=='same_res_diff' and counterpart['selected_source']=='OT' and
                      'otp:otp_'+label+':' in mismatch['候选清单（源:原名:尺寸:md5前8）'] and
                      frozen['cg:'+label]['decision']=='ordinary','same size, distinct editions')
                reason='前奏诗与 OT 同场同名但来源指纹有差异。已有 OT 场面，前奏诗版未独立确认。'
                evidence='待复核_CG背景.tsv 标 same_res_diff，前奏诗与 OT 的来源、指纹及触发条件各自保留。'
            else:
                check(counterpart['selected_source']=='OTV' and
                      counterpart['legacy_record']['selection']=='diff_res_same_drawing','legacy variant')
                reason='原鉴赏用前奏诗版，高清表选了 OTV 同构版本，无独立的普通构图证据。'
                evidence='清单_CG背景.tsv 标 diff_res_same_drawing，不能仅据同名或旧版构图分组传递核准。'
        results.append(dict(id=id_,cg_id=id_,key=key,sha256=target['sha256'],path=target['path'],
                            decision=decision,source=source,source_key=ref,job_id=job,
                            selected_source=target.get('selected_source',source),
                            selected_source_key=target.get('selected_source_key',ref),
                            gallery_ids=[g['key'][2:]],visits=ordinary,excluded_visits=rejected,sites=sites,
                            other_edition=counterpart['key'],evidence=evidence+' '+g['key'][2:],reason=reason,
                            old_reason='no_matching_hd_source',preview_ok=False,requires_visual_check=True))
    return results


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--write',action='store_true')
    out=encode(derive())
    if ap.parse_args().write:
        save(Q/'links/gallery-gaps.jsonl',out)
    check((HERE/'gallery-gaps.jsonl').read_bytes()==out,'stale gap table')
    print(compact(dict(sha256=hashlib.sha256(out).hexdigest(),entries=8,ordinary=0,hold=8)))
