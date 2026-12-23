"""Read back every stage request from its source ledger. No script text is emitted."""
from corrections import *
MEMBERS=ROOT/'工具/五源素材索引/图片总目录/picture-members.jsonl'
def compressed(name):
    with gzip.open(HERE/(name+'.jsonl.gz'),'rt',encoding='utf8') as f:
        for l in f:yield json.loads(l)
def verify_stages(write=False):
    summary=read(HERE/'formal-summary.json')
    assert digest(F/'Wingless.pck')==summary['pck_sha256']
    for p,h in summary['pins'].items():assert digest(F/p)==h,p
    nominal=list(lines(HERE/'formal-assets.jsonl'))
    actual={r['id']:r for r in nominal}
    assert len(nominal)==len(actual)==summary['asset_records']
    dispatch=Counter()
    frequency=Counter()
    src=defaultdict(set)
    used=defaultdict(set)
    plan={'operation','parts','geometry','composition'}
    for x in nominal:
        if x['reason']:assert not plan.intersection(x)
        else:
            assert x['part_count']==len(x['parts'])
            assert x['recipe']==sha(js({k:x[k] for k in plan}).encode())
        if 'prelude' in x['channels'] or x['status'] in ('admitted_rendition','approved_original_only','np_expression_sidecar'):
            if x['kind'] in {'portrait','portrait_icon','cg','other_actor_slot','other_event_slot'}:
                for id0 in x['raw_membership']:used[id0].add((x['source'],x['asset_key']))
    bindings={x['id']:x for x in lines(HERE/'bindings.jsonl')}
    assert set(bindings)==set(inventory_all())
    for k,x in bindings.items():
        assert {(r['source'],r['asset_key'])for r in x['direct_plan_addresses']}==used[k],k
    catalogs={'library':I,'prelude':D/'prelude-image-admission','prelude_control':D/'prelude-image-admission'}
    expected={ch:{s['file']:s for s in read(p/'index.json')['scenes']}for ch,p in catalogs.items()}
    last=None
    pointers=set()
    for r in compressed('references'):
        ch=r['channel'];k=r['id']
        asset=actual[k];req=r['request']
        assert ch in asset['channels'] and req['scene'] in asset['scenes']
        assert req['source']==asset['source'] and (req.get('role') or '') in asset['roles']
        assert (req.get('asset_key')or '')==asset['asset_key'] and r['status']==asset['status']
        path,*pos=r['record']
        signature=(ch,path,*pos)
        assert signature not in pointers
        pointers.add(signature)
        if last!=(catalogs[ch],path):
            last=(catalogs[ch],path)
            raw=(catalogs[ch]/path).read_bytes()
            assert sha(raw)==expected[ch][path]['sha256']
            doc=json.loads(raw)
        if ch=='library':ref=doc['selections'][pos[0]]
        elif ch=='prelude':ref=doc['calls'][pos[0]]['rows'][pos[1]]
        else:ref=doc['control_rows'][pos[0]]
        assert ref['request']==req
        frequency[k]+=1
        dispatch[asset['source'],ch,req.get('role')or '',asset['kind'],asset['status']]+=1
    assert sum(frequency.values())==len(pointers)==summary['reference_rows']
    assert frequency==Counter({k:r['refs']for k,r in actual.items()})
    assert dispatch==Counter({(d['source'],d['channel'],d['role'],d['kind'],d['status']):d['rows']for d in lines(HERE/'dispatch.jsonl')})
    fallbacks=[r['record']for r in compressed('fallbacks')]
    assert fallbacks==list(range(summary['legacy_product_fallback_fields']))
    current=inventory_all()
    assert not {x['asset_key']for x in lines(HERE/'unresolved.jsonl')} & {r['asset_key']for r in nominal}
    # Roles can be used for cut-ins and effects. Existing source inventory identifies those without filename guesses.
    member_rows={(r['source'],r['key']):r for r in lines(MEMBERS)}
    pre={x['source_asset_key']:x.get('approved_alias_evidence') or {}for x in lines(F/'prelude-source/art-work/final-mapping.jsonl')if x['source_original_verified']}
    decisions=[]
    categories=defaultdict(set)
    original_rgba={}
    for g in lines(Q/'主图分组.jsonl'):
        for c in g['reference_cards']:
            for m in c['original_members']:original_rgba[m['source'],m['key']]=m['rgba_sha256']
    assert set(original_rgba)=={(m['source'],m['asset_key']) for r in current.values() if r.get('card') for m in r['members']}
    for x in lines(F/'prelude-source/art-work/final-mapping.jsonl'):
        if x['source_original_verified']:original_rgba['Prelude',x['source_asset_key']]=x['source']['rgba8_sha256']
    main=set(); extra=set();unlinked=Counter()
    for b in current.values():
        if not b['id'].startswith('portrait:') or not b['eligible']:continue
        stamp=original_rgba.get((b['source'],b['asset_key']))
        if not stamp:unlinked[b['source']]+=1
        elif b['id'].startswith('portrait:extra_'):extra.add(stamp)
        else:main.add(stamp)
    assert len(extra)==256 and not extra.intersection(main)
    for x in nominal:
        if x['kind'] not in ('other_actor_slot','other_event_slot'):continue
        source=x['source'];key=x['asset_key']
        m=member_rows.get((source,key))
        link='original_members'
        if not m and source=='Prelude':
            t=pre.get(key,{})
            m=member_rows.get((t.get('source'),t.get('asset_key')))
            link='approved_prelude_alias'
        kind=(m or {}).get('category','unassigned')
        categories[(source,x['kind'],kind)].add(key)
        decisions.append(dict(id=x['id'],source=source,asset_key=key,slot=x['kind'],roles=x['roles'],category=kind,
                              basis=link if m else 'unassigned',matched_key=m['key']if m else None,matched_source=m['source']if m else None))
    report=dict(checked_requests=sum(frequency.values()),checked_asset_records=len(actual),checked_fallback_order=len(fallbacks),
                checked_bindings=len(bindings),source_member_pin=digest(MEMBERS),original_address_keys=len(original_rgba),supplement_original_rgba=len(extra),
                main_unknown_original_rgba=unlinked,other_slots={'/'.join(k):len(v)for k,v in categories.items()})
    if write:
        rows(HERE/'slot-evidence.jsonl',decisions)
        save(HERE/'stage-checks.json',(js(report)+'\n').encode())
    else:
        assert list(lines(HERE/'slot-evidence.jsonl'))==decisions and read(HERE/'stage-checks.json')==report
    return report
if __name__=='__main__':
    assert __debug__
    print(verify_stages('--write' in sys.argv))
