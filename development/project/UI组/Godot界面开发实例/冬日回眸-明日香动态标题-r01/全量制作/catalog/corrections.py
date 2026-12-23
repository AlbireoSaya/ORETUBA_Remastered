"""Correct only independently evidenced gallery misclassifications. Never edit the original ledger."""
from inventory import *
Q2=B/'素材去重与CG归类_20261219'
DELTA=Q2/'kinds/ota-delta.jsonl'
SUPPLEMENT=Q2/'links/supplement.jsonl'
GALLERY_GAPS=Q2/'links/gallery-gaps.jsonl'
SEEN=Q2/'visual/visual.jsonl'
LIBRARY=Q2/'library/entries.jsonl'
def supplements():
    lookup={x['id']:x for x in lines(HERE/'cg.jsonl')}
    physical={a['key']:a for a in lines(Q2/'images/keys.jsonl')}
    byid={g['id']:g for g in gallery}
    art={a['id']:a for a in lines(E)}
    hd={stem(x['统一名']):x for x in table(B/'清单_CG背景.tsv')}
    current={a['job_id']:a for a in lines(W/'资源组/游戏资源库/美术/索引.jsonl') if a.get('status')=='selected'}
    stage=defaultdict(set)
    for s in read(I/'index.json')['scenes']:
        if s['source']!='OTA':continue
        doc=read(I/s['file'])
        for item0 in doc['selections']:
            r=item0['request']
            if r.get('role')=='background_image' and item0['status']=='admitted_rendition':
                stage[r['asset_key']].add('OTA:'+r['scene'])
    for d in lines(DELTA):
        if d['old_reason'] not in ('no_all_ages_cg','no_matching_hd_source'):continue
        if d['source']!='OTA' or d['kind']!='cg' or d['old_kind']!='background':continue
        raw=d['asset_key'];scenes=stage[raw]
        gid=d['key'].removeprefix('g:')
        g=byid[gid]
        assert g['kind']=='background' and g['sources']==['OTA'] and g['label']==d['label']
        assert d['all_ages_entry'] is True and gid in gallery_allow and gid not in gallery_block
        assert scenes and scenes==set(g['visits'])==set(d['visits']) and not scenes.intersection(A['scenes'])
        job=d['support']['job_id']
        a=art[job]
        assert a['class'] in {'已有 1920×1080','普通画面'} and a['reason'] and d['support']['composition_metadata']==a['reason']
        assert raw in d['support']['source_members'] and not any(k.casefold() in blocked for k in d['support']['source_members'])
        assert current[job].get('content_review',{}).get('classification')!='adult_confirmed'
        # Additional scene review veto. Do not open, digest, or offer this image.
        if d['hd_key'] in {'h:xx_61','h:xx_66'}:
            r=lookup[d['cg_id']].copy()
            r.update(eligible=False,reason='withheld_chapter_context',previous_reason=d['old_reason'],library_key=d['hd_key'],
                     correction='OTA_background_image_to_event',gallery_ids=[gid],visits=sorted(scenes),origin_role='background_image')
            yield r
            continue
        if d['hd_key']:
            r=lookup[d['cg_id']].copy()
            assert r['source']=='OTA' and r['reason']==d['old_reason'] and r['asset_key']==raw and r['art_id']==job
            assert 'h:'+r['variant']==d['hd_key'] and r['art_class']=='CG'
            lib=d['hd_key']
            key=physical[lib]
            assert key['path']==rel(HD/'CG背景'/hd[r['variant']]['统一名'])
            info=dict(file=key['path'],sha256=key['sha256'],bytes=key['bytes'],size=[key['width'],key['height']])
            if r['size']!=info['size']:r['historical_size']=r['size']
        else:
            # OTA YY_01 is an actual alternate, catalogued as OTV YY_32. OT YY_01 is a different object.
            lib=d['current_key']
            assert raw=='ota:pic.lpk:yy_01.elg' and job=='background-0be79295fcedc6e9'
            rec=current[job]
            path=W/'资源组/游戏资源库/美术'/rec['path']
            assert lib=='a:'+rel(path) and rec['path'].startswith('现行/')
            assert rec['asset_key'] in d['support']['source_members']
            key=physical[lib]
            assert key['path']==rel(path)
            info=dict(file=key['path'],sha256=key['sha256'],bytes=key['bytes'],size=[key['width'],key['height']])
            assert info['sha256']==rec['sha256'] and info['size']==[rec['width'],rec['height']] and info['bytes']==rec['bytes']
            assert info['sha256']!=lookup['cg:yy_01']['sha256']
            r=dict(id='cg:ota_yy_01',asset_key=raw,source='OTA',art_id=job,art_class='CG',group='ota_yy_01',variant='ota_yy_01',
                   selected_name=path.name,selected_asset_key=rec['asset_key'],selected_source=rec['source'],
                   sources=sorted(set(m['source']for m in a['members'])),members=[dict(source=m['source'],asset_key=m['key'])for m in a['members']])
        r.update(eligible=True,reason='',previous_reason=d['old_reason'],library_key=lib,correction='OTA_background_image_to_event',
                 gallery_ids=[gid],visits=sorted(scenes),origin_role='background_image',**info)
        yield r

def gallery_gap():
    # Same label in R/V points at a different drawing. Use only the exact OT current source.
    job='cg-e244529f40a967fc'
    asset='OT:PIC.LPK/hiy07.elg'
    events=[x for x in lines(E) if x['id']==job]
    assert len(events)==1 and events[0]['source_key']==asset and events[0]['class']=='已有 1920×1080'
    gallery_hit=[x for x in gallery if x['label']=='HIY07' and x['sources']==['OT'] and x['kind']=='cg']
    assert len(gallery_hit)==1
    g=gallery_hit[0]
    assert g['id'] in gallery_allow-gallery_block and asset.casefold() not in blocked
    ordinary=set(g['visits'])-set(A['scenes'])
    marked=set(g['visits'])&set(A['scenes'])
    assert ordinary=={'OT:s02_05h.sob'} and marked=={'OT:s02_09a.sob'}
    call=next(s for s in read(I/'index.json')['scenes']if s['source']=='OT' and s['scene']=='s02_05h.sob')
    assert any(r['request']['asset_key']==asset and r['request']['role']=='named_cg_or_overlay' and
               r['status']=='admitted_rendition' for r in read(I/call['file'])['selections'])
    original=[r for r in lines(W/'资源组/游戏资源库/美术/索引.jsonl') if r['job_id']==job and r['status']=='selected']
    assert len(original)==1
    x=original[0]
    assert x['source']=='OT' and x['asset_key']==asset and x['path'].startswith('现行/事件CG/')
    assert x.get('content_review',{}).get('classification')!='adult_confirmed'
    path=W/'资源组/游戏资源库/美术'/x['path']
    # Index metadata only at this stage. The correction gets no runtime permission without both final reviews.
    yield dict(id='cg:ot_hiy07',asset_key=asset,source='OT',sources=['OT'],members=[dict(source='OT',asset_key=asset)],
               gallery_ids=[g['id']],art_id=job,art_class='CG',group='ot_hiy07',variant='ot_hiy07',selected_name=path.name,
               selected_asset_key=asset,selected_source='OT',library_key='a:'+rel(path),origin_role='named_cg_or_overlay',
               previous_reason='distinct_otr_otv_hd_selection',correction='gallery_source_different_from_hd',
               visits=sorted(ordinary),ignored_marked_visits=sorted(marked),reason='no_independent_scene_layout',eligible=False,
               size=[x['width'],x['height']])
def inventory_paths():
    return [HERE/(kind+'.jsonl') for kind in ('portraits','portraits.extra','portraits.prelude','cg','cg.corrections')]
def inventory_all():
    result={}
    for p in inventory_paths():
        for r in lines(p):
            k=r['id']
            if k in result:
                assert p.name=='cg.corrections.jsonl' and not result[k]['eligible'] and r['previous_reason']==result[k]['reason']
            result[k]=r
    return result
if __name__=='__main__':
    assert __debug__
    items=list(supplements())+list(gallery_gap())
    assert len(items)==len({x['id']for x in items})==11
    rows(HERE/'cg.corrections.jsonl',items)
    print('correction candidates',len(items),'including current-only',sum(i['library_key'].startswith('a:')for i in items))
