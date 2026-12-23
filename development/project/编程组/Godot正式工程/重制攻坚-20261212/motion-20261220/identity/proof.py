"""Read the pinned dispatch source and compare each runtime identity to its real site."""
from attribute import *
SOURCE_PINS={
    C/'freeze.json':'b50bc2965a7bb791148541a432a681ea7d11ba3e2a59aa964701fa7c64c68352',
    S/'project/motion/portraits/index.json':'36dce44be302f613d7c499f788b68580ea20f0bdb06d945ca576267683951b98',
    S/'project/motion/catalog/index.json':'8fa832d5cbce9fcd248abfebc0a2a3826dd838d93dbc951a5eb9285ec300c355',
    U/'project/motion/faces/lids.json':'e7d51005338037d42b09975ecea4e5a69c2333849594062fe222ff35dacb3503',
    U/'project/motion/faces/speech.json':'8b4c52392c06159e787c05443cee7e1b0fdb2f7d1fc6e18ebcc9f881036bdbdd',
    U/'project/motion/faces/joins.json':'298e4976676a594cf0138d3e0a04d009e5c1fc4d773883d07ed4738e8989116c',
    L/'r21-aki02-source-and-physical-r01.json':'6fd7883b52ac28d0fca0911a1cfabf1f18298e97fcc08202010f99c082f3f46a',
}
def pin_source():
    assert __debug__
    pins=SOURCE_PINS.copy()
    for p,d in pins.items():assert sha(p)==d,p
    manifests=load(C/'freeze.json')['artifacts']
    for name in ['formal-summary.json','formal-assets.jsonl','references.jsonl.gz','aliases.jsonl','portraits.jsonl','portraits.extra.jsonl','portraits.prelude.jsonl','fallbacks.jsonl.gz']:
        p=C/name
        pins[p]=manifests[p.relative_to(root).as_posix()]
        assert sha(p)==pins[p],p
    assert load(I/'base/root.json')['Wingless.pck']['sha256']=='ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0'
    summary=load(C/'formal-summary.json')
    for q,d in summary['scripts'].items():
        p=B/'formal'/(q+'.gd')
        assert sha(p)==d,p
        pins[p]=d
    for q,d in summary['pins'].items():
        p=G/q
        assert sha(p)==d,p
        pins[p]=d
    return {p.relative_to(root).as_posix():v for p,v in pins.items()}

def raw_check():
    pinned=pin_source()
    requests={}
    dispatch=defaultdict(Counter)
    rated=load(D/'age-rating-r01.json')['scenes']
    src=defaultdict(dict)
    for s in lines(C/'references.jsonl.gz'):
        r=formal[s['id']]
        if r['kind']!='portrait':continue
        source=r['source']
        if r['reason']: reason=r['reason']
        elif r['id'] in pict:reason='secondary_face' if s['request']['role']=='synchronized_face_crop' else 'whole'
        elif source=='Prelude':reason='duplicate_plain_library'
        else:reason=s['status']
        dispatch[source][reason]+=1
        if r['id'] not in pict:continue
        q=s['request']
        assert source+':'+q['scene'] not in rated
        index=(s['channel'],s['record'][0])
        addr=tuple(s['record'][1:])
        assert addr not in src[index] and small(q) not in requests
        requests[small(q)]=s
        src[index][addr]=s
    pcs={small(q['request']):q for q in pc['rows']}
    expr=load(G/'np-media/np-original-expression.json')
    assert len(pcs)==len(pc['rows'])
    total=0
    live=Counter()
    for channel,parent in [('library',L),('prelude',D/'prelude-image-admission')]:
        for rec in load(parent/'index.json')['scenes']:
            p=parent/rec['file']
            data=p.read_bytes()
            assert hashlib.sha256(data).hexdigest()==rec['sha256']
            expected=src.pop((channel,rec['file']),{})
            if not expected:continue
            obj=json.loads(data)
            for idx,s in expected.items():
                origin=pict[s['id']]
                site=(obj['selections'][idx[0]] if channel=='library' else obj['calls'][idx[0]]['rows'][idx[1]])
                assert site['request']==s['request']
                req=site['request']
                assert req['source']==origin['source'] and req['asset_key']==origin['asset_key'] and req['scene']==rec['scene']
                a=pcs.get(small(req))
                if a:
                    view=pc['views'][a['recipe']]
                    assert origin['geometry']==dict(native_size=a['native_size'],native_origin=a['native_origin'],hd_rect=view['hd_rect'],hd_size=view['hd_size'])
                    layers=view['parts']+view['fragments'].get(a['original_sha256'],[])
                    assert origin['composition']['patch_rect']==view.get('replace_rect')
                    assert s['meta']['r16']['original_sha256']==a['original_sha256']
                    if channel=='library':
                        assert site['rendition']['parts'][0]['sha256']==a['original_sha256']
                    else:
                        assert {t['sha256'] for t in site['parts'].values()}=={t['sha256']for t in layers}
                    live['r16']+=1
                    if s['meta']['r16']['synthesized']:live['ota_synthesis']+=1
                elif channel=='prelude':
                    assert site['geometry']==origin['geometry'] and site['operation']==origin['operation']
                    layers=list(site['parts'].values())
                    assert site.get('patch_rect')==origin['composition'].get('patch_rect')
                elif origin['operation']=='np_expression':
                    t=expr['rows'][str(req['use_id'])]
                    assert req['source']=='NP' and all(t['request'][k]==req[k] for k in req if k!='source')
                    recipe=expr['recipes'][t['recipe']]
                    assert all(recipe[k]==origin['composition'][k]for k in ('rect','exact_core'))
                    layers=[recipe['master'],recipe['piece']]
                else:
                    ren=site['rendition']
                    assert ren['operation']==origin['operation'] and site['status']=='admitted_rendition'
                    c=ren.get('composition') or site.get('composition')or{}
                    assert c.get('patch_rect')==origin['composition'].get('patch_rect')
                    layers=ren['parts'][:]
                    for key in ('native_detail_parts','native_edge_parts'):
                        more=site.get('otv_native_view',{}).get(key,[])
                        layers+=more
                        if more:live[key]+=1
                    if site.get('otv_native_view'):
                        assert all(site['otv_native_view'][k]==v for k,v in origin['composition']['otv_native_view'].items())
                    if site.get('source_crop'):assert site['source_crop']==origin['composition']['source_crop']
                def signature(v):return (v['path'],v['sha256'],v['bytes'])
                assert sorted(map(signature,layers))==sorted(map(signature,origin['parts'])),req
                total+=1
    assert not src and total==len(requests)
    media=[x for x in load(D/'media-resources.json')['assets'] if x['kind']=='image' and 'product_asset' in x['reference']]
    for l in legacy_data:
        ref=l['reference']
        if l.get('withheld'):
            dispatch[ref['source']]['legacy_'+l['withheld']]+=1
            continue
        assert ref['source']+':'+ref['scene']not in rated
        real=media[l['record']]
        assert real['reference']==ref and real['geometry']==l['geometry'] and real['operation']==l['operation']
        assert real['status']=='staged' and real['reason']=='explicit_product_fallback' and real.get('runtime_binding')is None
        assert real.get('exact_product_actor_recipe')==l['actor_recipe']
        assert real['files']=={k:'res://media/'+v['sha256'][:2]+'/'+v['sha256']+'.png' for k,v in l['parts'].items()}
        dispatch[ref['source']]['legacy_'+l['operation']]+=1
    write(II/'source.json',dict(pins=pinned,dispatch=dispatch,views=live,verified=total,r16_rows=len(pcs)))
    print(total,live,dict(dispatch))
if __name__=='__main__':raw_check()
