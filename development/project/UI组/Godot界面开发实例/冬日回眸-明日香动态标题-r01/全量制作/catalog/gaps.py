"""Check the six full-original cards that are not available as approved image files."""
from inventory import *
L=W/'资源组/游戏资源库'
CACHE=Path(r'X:\E盘暂存\codex借用\临时\five-source-used-assets-20261122\portrait-compaction\five-source-expressions/portrait-expression-plan.jsonl')
def run():
    extra=[r for r in lines(HERE/'portraits.extra.jsonl') if r['reason']=='no_verified_standalone_or_replacement']
    bykey={r['asset_key']:r for r in extra}
    assert len(extra)==len(bykey)==6
    records={}
    candidates=defaultdict(set)
    aliases=defaultdict(list)
    cardfile=Q/'主图分组.jsonl'
    for g in lines(cardfile):
        for c in g['reference_cards']:
            for m in c['original_members']:
                aliases[m['rgba_sha256']].append((m['source'],m['key']))
                if g['number'] in {x['group']for x in extra} and m['source']=='OT':
                    candidates[g['number']].add((m['key'],tuple(m['native_canvas'])))
            origin=c['source']; k=origin['key']
            if k not in bykey:continue
            item=bykey[k]
            assert c['card']==item['card'] and c['art_inventory_action']=='retain_own_full_original'
            assert item['script_scene_count']==0 and len(c['original_members'])==1
            archive,member=origin['original_locator'].split('::')
            records[k]=dict(id=item['id'],card=item['card'],asset_key=k,source=item['source'],group=item['group'],
                            canvas=item['native_size'],origin=item['native_origin'],locator=rel(Path(archive))+'::'+member,
                            rgba_sha256=origin['rgba_sha256'],direct_stage_uses=0,action=c['art_inventory_action'],
                            status='withheld_no_standalone_or_verified_recipe',standalone=False)
    assert set(records)==set(bykey)
    for r in records.values():
        assert aliases[r['rgba_sha256']]==[(r['source'],r['asset_key'])]
    for x in lines(HERE/'formal-assets.jsonl'):
        assert x['asset_key'] not in records
    originals={}
    ledger=[]
    for src in ('OT','OTR','OTA','OTV','NP'):
        manifest=L/'原始媒体'/('manifest-'+src+'.jsonl')
        ledger.append(manifest)
        for a in lines(manifest):
            k=a['asset_key']
            if k in records and src==records[k]['source']:
                assert a['status']=='unavailable' and a['reason']=='outside_product_scope' and not a['path']
                records[k].update(original_sha256=a['original_sha256'],manifest=rel(manifest),manifest_reason=a['reason'])
            if a['kind']=='image' and a['status']=='available':
                originals[a.get('original_sha256') or a.get('sha256')]=k
    checks=[L/'美术/索引.jsonl',I/'portable-objects-plan.json',F/'prelude-source/art-work/final-mapping.jsonl']
    for a in lines(checks[0]):
        if a['status']=='selected':
            for t in ('sha256','rgba_sha256','origin_sha256'):
                originals[a.get(t)]=a['asset_key']
    for a in read(checks[1])['objects']:
        for t in ('sha256','rgba8_sha256'):originals[a.get(t)]=a['path']
    for a in lines(checks[2]):
        for t in ('elg_sha256','png_sha256','rgba8_sha256'):originals[a['source'].get(t)]=a['source_asset_key']
    for f in ('portraits','portraits.extra','portraits.prelude'):
        for a in lines(HERE/(f+'.jsonl')):
            for t in a.get('parts',[a]):
                if t.get('sha256'):originals[t['sha256']]=a['id']
    raw_members=ROOT/'工具/五源素材索引/图片总目录/picture-members.jsonl'
    matched=set()
    for a in lines(raw_members):
        k=a['key']
        if k not in records:continue
        assert a['main']=={'source':records[k]['source'],'key':k} and a['entity']==records[k]['card']
        matched.add(k)
    assert matched==set(records)
    for a in lines(CACHE):
        k=a['master']['key']
        if k not in records:continue
        r=records[k]
        assert a['card']==r['card'] and a['representation']['type']=='full_png_unchanged' and a['possible_face_bases']==0
        r.update(archive_policy=a['representation'],pose_evidence=a['pose_evidence'],possible_face_bases=0)
    review=Q/'证据/pose-alpha-review.jsonl'
    for x in lines(review):
        k=x['left']['key']
        if k=='OTR:chr.lpk:mis02m.elg':
            assert x['not_new_reconstruction_claim'] and x['pair_measurement']['alpha_changed_pixels']>0
            records[k]['pose_review']=dict(peer=x['right']['key'],measurement=x['pair_measurement'],evidence=x['reason'])
    for k,r in records.items():
        assert r['possible_face_bases']==0 and r['original_sha256'] not in originals and r['rgba_sha256'] not in originals
        if r['source']=='OTV':
            other=[(address,list(size)) for address,size in candidates[r['group']] if stem(address.split('/')[-1])==stem(bykey[k]['selected_name'])[3:]]
            assert len(other)==1 and other[0][1]!=r['canvas']
            r.update(compare_with=other[0][0],other_canvas=other[0][1],reason='同组 OT 同图号的画布和源像素摘要不同，仅有同姿势依据，原清点要求保留独立原图。')
        elif 'pose_review' in r:
            r['reason']='与 OTA 同姿势图在脸部及透明度上有明确差异，缺可复用的原始差分和替换配方。'
        else:
            assert r['pose_evidence'].get('independent_native_body_matches')
            r['reason']='有相同身体的历史证据，无法证明只改动脸部或复用其他表情，原清点要求保留整图。'
    rows(HERE/'unresolved.jsonl',records.values())
    pins={rel(p):digest(p) for p in [raw_members,cardfile,review]+ledger+checks}
    pins[str(CACHE)]=digest(CACHE)
    save(HERE/'unresolved-sources.json',(js(pins)+'\n').encode())
    print('withheld',len(records),'including reviewed face changes',sum('pose_review'in r for r in records.values()))
if __name__=='__main__':
    assert __debug__
    run()
