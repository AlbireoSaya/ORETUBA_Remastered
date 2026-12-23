"""Release the reproducible crosswalk and run independent checks on the selected files."""
from assemble import *
from verify_stage import verify_stages
from publish import proof_file
from final_release import join as reviewed_join
from check_cg import APPROVED
from verify_update import reviews
from collections import Counter,defaultdict
def unique(rows,key='id'):
    out={}
    for r in rows:
        assert r[key] not in out,r[key]
        out[r[key]]=r
    return out
def sorted_counts(x):return dict(sorted(Counter(x).items()))
def stable_counts(files):
    return dict(records=len(files),ids=len(set(f['id']for f in files)),sha256=len(set(f['sha256']for f in files)),
                bytes=sum({f['sha256']:f['bytes']for f in files}.values()))
def files_check(cat,pack,base,verify):
    flat=[x for k in ('portraits','cg')for x in cat[k]]
    requested={}
    origin=defaultdict(set)
    for r in flat:
        b=base[r['id']]
        assert r['eligible'] is True and b['eligible'] is True
        assert r['source']==b.get('selected_source',b['source']) and r['asset_key']==b.get('selected_asset_key',b['asset_key'])
        if 'parts' in r:
            assert 'file' not in r and len(r['parts'])==len(b['parts'])==2
            assert r['recipe_id']==sha(js([[p['sha256'],p['op'],p['offset']]for p in r['parts']]).encode())
            for n,(p,u) in enumerate(zip(r['parts'],b['parts'])):
                assert p['op']==u['op']==('base'if n==0 else'replace')
                assert p['offset']==u['offset'] and all(0<=k and k+d<=z for k,d,z in zip(p['offset'],p['size'],r['size']))
        for p,u in zip(r.get('parts',[r]),b.get('parts',[b])):
            assert p['eligible'] is True and u['eligible'] is True
            assert (p['id'],p['size'],p['bytes'],p['sha256'])==(u['id'],u['size'],u['bytes'],u['sha256'])
            assert p['file']=='res://motion/assets/'+p['sha256']+'.blob'
            first=requested.setdefault(p['id'],p)
            assert all(first[k]==p[k] for k in ('size','bytes','sha256','file'))
            origin[p['id']].add(u['file'])
    index=unique(pack)
    assert set(index)==set(requested)
    for k,r in index.items():
        p=requested[k]
        assert all(r[t]==p[t] for t in ('sha256','size','bytes')) and r['uri']==p['file'] and r['file'] in origin[k]
        source=ROOT/r['file']
        assert source.resolve().is_relative_to((W/'资源组').resolve()) and source.stat().st_size==p['bytes']
        if verify:
            status=pic(source)
            assert all(status[t]==r[t] for t in ('sha256','size','bytes','file')),k
    return dict(in_pack=stable_counts(pack),parts=stable_counts([r for r in pack if r['id'].startswith('part:')]),
                source_path_repetitions=sum(len(v)-1 for v in origin.values()),raw_hash_reread=verify)
def disposition(cat,aliases,base,partial):
    alias=unique(aliases)
    cards=read(RUNTIME/'cg/index.json')['items']
    rigs=unique(read(RUNTIME/'portraits/index.json')['portraits'])
    shown=unique(iter(cat['portraits']+cat['cg']))
    proof=unique(lines(HERE/'bindings.jsonl'))
    rights=access_index(base) if LIBRARY.is_file() else None
    visual_path=proof_file(read(LIBRARY.with_name('manifest.json')))if LIBRARY.is_file() else SEEN
    visual={r['key']:r for r in lines(visual_path)}
    allowed_keys={r['key']for r in lines(APPROVED)}
    context=unique(lines(P/'cg_review/decisions.jsonl'))
    context.update(unique(lines(SUPPLEMENT)))
    if GALLERY_GAPS.is_file():context.update({r['id']:r for r in lines(GALLERY_GAPS) if r.get('id')=='cg:ot_hiy07'})
    approved=set(read(P/'cg/approved_visual.json'))
    assert set(aliases0:=[k for x in shown.values() for k in [x['id']]+x['alias_ids']])==set(alias)
    assert len(aliases0)==len(set(aliases0))
    assert len({a['geometry_key']for a in aliases if 'geometry_key'in a})==len(cat['portraits'])
    calls=direct_scenes()
    approvals_by_file=defaultdict(list)
    for shown_key,x in shown.items():
        if shown_key.startswith('cg:'):approvals_by_file[x['sha256']].append(shown_key)
    decisions=[]
    for code,b in sorted(base.items()):
        is_cg=code.startswith('cg:')
        main=alias.get(code,{}).get('main_id')
        r={'id':code,'source':b['source'],'asset_key':b['asset_key'],'main_id':main,
           'pool':'corrected' if b.get('correction') else 'cg' if is_cg else 'prelude' if code.startswith('portrait:extra_pre_') else 'extra' if code.startswith('portrait:extra_') else 'portraits',
           'direct_addresses':len(proof[code]['direct_plan_addresses'])}
        if is_cg:
            scopes=calls[b['source'],b['asset_key']]
            r['ordinary_scope_count']=len(scopes-set(A['scenes']))
            r['marked_scope_count']=len(scopes.intersection(A['scenes']))
            r['initial_kind']=b['art_class']
            if rights is not None:
                entry=rights[code]
                r.update(library_key=entry['key'],library_kind=entry['kind'],subtype=entry['subtype'],review=entry['review'],
                         preview_allowed=entry['preview_ok'],preview_reason=entry['preview_reason'],age_gate=entry['age_gate'],
                         original_source=entry.get('selected_source'),original_asset_key=entry.get('selected_source_key'))
        if not b['eligible']:why=b['reason']
        elif not is_cg:why='' if rigs.get(code,{}).get('eligible')is True else 'no_approved_rig'
        else:
            k=b.get('library_key','h:'+b['variant'])
            q=context.get(code,{})
            v=visual.get(k,{})
            r.update(library_key=k,context=q.get('decision'),composition=code in approved,mode=cards.get(code,{}).get('mode'),
                     visual_admitted=visual_admitted(b,v),reviewed_kind=v.get('kind'),
                     library_admitted=library_admitted(b,rights.get(code,{})) if rights else None)
            if r['marked_scope_count'] and not r['ordinary_scope_count']:why='only_marked_scopes_at_selected_source'
            elif not (q.get('decision')=='ordinary' and q.get('evidence')):why='no_positive_context'
            elif code not in approved or code not in cards:why='no_approved_scene_layout'
            elif not partial and not visual_admitted(b,v):why='no_direct_visual_permission'
            elif not partial and not library_admitted(b,rights.get(code,{})):why='no_direct_library_permission'
            elif k not in allowed_keys:why='not_in_signed_performance_scope'
            elif partial and not main:why='pending_full_intersection'
            else:why=''
        if main:
            assert not why and main in shown and alias[code]['asset_key']==b.get('selected_asset_key',b['asset_key'])
            master=shown[main]
            if code!=main:assert code in master['alias_ids'] and code in master['aliases']
            if is_cg:
                assert b['sha256']==master['sha256']==cards[code]['sha256'] and b['size']==master['size']
                assert b['gallery_ids'] and set(b['gallery_ids'])<=gallery_allow-gallery_block
                assert {g['id']for g in alias[code]['gallery']}==set(b['gallery_ids'])
                if not partial:
                    assert alias[code]['library']['key']==r['library_key']
                    if b.get('correction'):assert positive_delta(b,context[code],visual[r['library_key']])
                r['reason']=cards[code].get('reason','')
            else:
                assert b['character_id']==master['character_id']==rigs[code]['character_id']
                assert alias[code]['geometry_key']==alias[main]['geometry_key']
                assert b.get('sha256',b.get('recipe_id'))==master.get('sha256',master.get('recipe_id'))
            r['status']='display'if code==main else'alias'
        else:
            assert why,code
            r.update(status='excluded',reason=why)
            if is_cg and b.get('sha256')in approvals_by_file:
                r['same_file_no_access_transfer']=approvals_by_file[b['sha256']]
        decisions.append(r)
    return decisions
def stats(cat,aliases,base,verify,physical,dispo):
    bypool=defaultdict(Counter)
    admitted=defaultdict(Counter)
    origin=defaultdict(Counter)
    reason=defaultdict(Counter)
    visible={r['id']:r for k in ('portraits','cg')for r in cat[k]}
    actor=defaultdict(Counter)
    for r in dispo:
        b=base[r['id']];pool=r['pool']
        bypool[pool][r['status']]+=1
        if r['status']=='excluded':reason[pool][r['reason']]+=1
        else:
            stage='recorded_address'if r['direct_addresses']else'no_direct_address'
            admitted[pool][stage]+=1
            origin['cg'if r['id'].startswith('cg:')else'portraits'][b.get('selected_source',b['source'])]+=1
            if r['id'].startswith('portrait:'):
                counter=actor[b['character_id']]
                counter[r['status']]+=1
                counter[stage]+=1
                counter[b.get('representation','hd')]+=1
    rows0=cat['portraits']
    initial=list(lines(HERE/'portraits.jsonl'))
    extras=list(lines(HERE/'portraits.extra.jsonl'))
    cards=list(lines(Q/'主图分组.jsonl'))
    hp=[x for x in initial if x['eligible']]
    coverage={x.get('group')for x in initial+extras if x['eligible'] and x['group']}
    used=[x for x in base.values() if x['id'].startswith('portrait:') and x['eligible']]
    archive=unique(lines(LEGACY))
    assert {x['id']for x in hp if x['asset_key'].startswith('legacy:')}==set(archive)
    assert all(visible[k]['original_asset_key']==v['original_asset_key']for k,v in archive.items())
    cg=cat['cg']
    gallery_set={g['id'] for x in aliases for g in x.get('gallery',[])}
    rig=read(RUNTIME/'portraits/index.json')['portraits']
    cc=read(RUNTIME/'cg/index.json')['items']
    inventory=[d for d in dispo if d['id'].startswith('cg:') and 'library_kind'in d]
    hd=[d for d in inventory if d['library_key'].startswith('h:')]
    changes={d['id']:d['reason'] for d in inventory if d['id']in cc and d['status']=='excluded'}
    if verify:assert len(inventory)==1363 and len(hd)==1361
    return dict(schema='wings-motion-crosswalk/1',verified_raw_files=verify,states=bypool,eligible_address_match=admitted,
        reasons=reason,accepted_source_ids=origin,art_resources=physical,by_character=actor,
        corrected_hd_kinds=sorted_counts(d['library_kind']for d in hd),
        corrected_hd_subtypes=sorted_counts('/'.join((d['library_kind'],d['subtype']or 'uncertain'))for d in hd),
        approved_layouts_removed_in_intersection=changes,
        all_addresses=dict(original_pose_groups=len(cards),original_cards=sum(len(g['reference_cards'])for g in cards),
                           original_keys=sum(len(c['original_members'])for g in cards for c in g['reference_cards']),
                           linked_members=len({(m['source'],m['asset_key'])for x in initial if x.get('card')for m in x['members']}),
                           selected_historical_archive_keys=sorted_counts(a['source']for a in archive.values()),
                           extra_members=len({(m['source'],m['asset_key'])for x in extras for m in x['members']}),
                           hd_actor_ids=len(initial),additional_cards=len(extras),supplemental_groups=len({r['group']for r in extras if r['eligible']and r['group_unrepresented']}),
                           groups_with_display_or_alias=len(coverage),cg_hd_records=sum(1 for x in lines(HERE/'cg.jsonl')),
                           cg_hd_corrections=sum(x['library_key'].startswith('h:')for x in lines(HERE/'cg.corrections.jsonl')),
                           cg_current_sources=sum(x['library_key'].startswith('a:')for x in lines(HERE/'cg.corrections.jsonl'))),
        portraits=dict(approved_ids=sum(a['id'].startswith('portrait:')for a in aliases),display=len(rows0),characters=len(actor),
                       unique_body_configurations=len({js(x['body']) for x in rig if x['id'] in visible}),
                       distinct_pose_ids=len({(x['character_id'],x['pose_id'])for x in rows0}),
                       combinations=sum('parts'in x for x in rows0),individual_files=sum('parts'not in x for x in rows0),
                       approved_representations=sorted_counts(x.get('representation','hd')for x in used),
                       original_group_uses=sorted_counts(x.get('identity_basis','') for x in hp)),
        cg=dict(approved_ids=sum(a['id'].startswith('cg:')for a in aliases),display=len(cg),modes=sorted_counts(x['mode']for x in cg),
                groups=len(set(x['group']for x in cg)),files=len(set(x['sha256']for x in cg)),gallery_ids=len(gallery_set),
                static_why={x['id']:cc[x['id']]['reason']for x in cg if x['mode']=='static'},
                corrections=[x['id']for x in aliases if x.get('correction')]),catalog_records=len(dispo))
def guard_checks(cat,base):
    # Reject a second key even if its body, dimensions and SHA are the same.
    first=next(r for r in cat['cg']if r.get('alias_ids'))
    identity=first['id'];alias=first['alias_ids'][0];pair={identity,alias}
    meta=read(RUNTIME/'cg/index.json')['items']
    cards={k:meta[k]for k in sorted(pair)}
    permissions={k:dict(key='h:'+base[k]['variant'],kind='cg',review=False,preview_ok=True,sha256=base[k]['sha256'],
                        path=base[k]['file'],bytes=base[k]['bytes'],width=base[k]['size'][0],height=base[k]['size'][1])for k in pair}
    decisions=[dict(id=k,decision='ordinary',evidence='fixture')for k in pair]
    def trial(access,checks=decisions,positive=pair):
        result,pack,keys=generate([],cards,checks,base,positive,access)
        assert len(pack)==len(result['cg'])==1
        assert result['cg'][0]['id']==identity
        assert {x['id']for x in keys}=={identity}
    for change in (dict(preview_ok=False),dict(sha256=''),dict(path=''),dict(key=permissions[identity]['key']),dict(review=True),dict(kind='background')):
        trial({**permissions,alias:{**permissions[alias],**change}})
    trial({identity:permissions[identity]})
    trial(permissions,positive={identity})
    trial(permissions,[dict(id=k,decision='ordinary' if k==identity else 'hold',evidence='fixture')for k in pair])
    # Equal file bytes are not sufficient when composition controls differ.
    for field,setting in (('rect',[1,2,3,4]),('crop',[3,4,5,6]),('layers',['test']),('tint',[1.0,0.75,1.0])):
        variants={identity:cards[identity],alias:{**cards[alias],field:setting}}
        result,pack,keys=generate([],variants,decisions,base,pair,permissions)
        assert len(result['cg'])==len(pack)==len(keys)==2
        assert all(k['main_id']==k['id']for k in keys)
    return dict(denial=9,composition=4)
def phase_check(cat,pack,aliases):
    phase=HERE/'phase01'
    pin=read(phase/'assembly.json')
    assert pin['sample'] and pin['stage']=='phase01'
    assert digest(phase/'assembly.json')=='839468335fde77b2f70f50f7de2aeaa1de383899c2bbdc1b478984625e23bd84'
    for f in ('index.json','pack.jsonl','aliases.jsonl'):
        assert digest(phase/f)==pin['pins'][rel(phase/f)]
    snapshot=ROOT/pin['library']
    assert digest(snapshot)==pin['pins'][rel(snapshot)]
    old=read(phase/'index.json')
    old_rows=unique(lines(phase/'aliases.jsonl'))
    actual=unique(aliases)
    assert set(actual)==set(old_rows)
    for k,r in actual.items():
        prior=old_rows[k]
        assert r['main_id']==prior['main_id'] and r['asset_key']==prior['asset_key']
        if k.startswith('cg:'):
            assert r['library']['key']==prior['library']['key'] and r['gallery']==prior['gallery']
    assert pack==list(lines(phase/'pack.jsonl'))
    assert old['portraits']==cat['portraits']
    delta=[]
    for a,b in zip(old['cg'],cat['cg'],strict=True):
        diff={k for k in set(a)|set(b) if a.get(k)!=b.get(k)}
        assert diff<={'actor','aliases'},(a['id'],diff)
        if diff:delta.append(dict(id=b['id'],fields=sorted(diff)))
    return dict(index_matches=old==cat,pack_matches=True,alias_ids_match=True,
                phase_manifest_sha256=digest(phase/'assembly.json'),changed_metadata=delta)
def main(partial,check):
    if not check:assert not (HERE/'freeze.json').exists()
    cat,pack,aliases=reviewed_join(partial,True)
    base=inventory_all()
    report=files_check(cat,pack,base,not partial)
    log=disposition(cat,aliases,base,partial)
    summary=stats(cat,aliases,base,not partial,report,log)
    summary['alias_tests']=guard_checks(cat,base)
    if partial:
        print('test only',summary['portraits']['display'],summary['cg']['display'],report)
        return
    for k,h in read(HERE/'historical-pins.json')['inputs'].items():assert digest(ROOT/k)==h
    for k,h in read(HERE/'unresolved-sources.json').items():assert digest(ROOT/k)==h
    summary['stage']=verify_stages()
    summary['phase01']=phase_check(cat,pack,aliases)
    summary['phase02']=reviews()
    summary['phase03_r6']=read(HERE/'phase03-r6.json')
    from menu_check import evaluate as menu_test
    summary['phase03']=menu_test(True)
    assert read(HERE/'menu-checks.json')==summary['phase03']
    from search_patch import verify as name_check,CHANGES
    summary['name_queries']=name_check(release=True)
    listed=summary['phase01']['changed_metadata']
    labels={k for group in read(HERE/'actor-delta.json')['changed_groups']for k in group['ids']}
    assert len(labels)==46 and not labels&set(CHANGES) and len(listed)==49
    assert {x['id']for x in listed if x['fields']==['aliases']}==set(CHANGES)
    assert {x['id']for x in listed if 'actor'in x['fields']}==labels
    from check_cg import confirm
    summary['direct_cg_permissions']=confirm(True)
    admitted={r['key'] for r in lines(APPROVED)}
    index_rows=list(lines(LIBRARY))
    if any('trial_cg_admitted' in row for row in index_rows):
        assert {row['key']for row in index_rows if row.get('trial_cg_admitted')is True}==admitted
        assert not any(row['key']in admitted and row.get('trial_excluded')is True for row in index_rows)
        summary['direct_cg_permissions']['review_flag_matches']=True
    from diagnose import identity_check,LOCK as regression
    cases,_,_=identity_check(False)
    prior=read(regression)
    for group in ('blocked_same_bytes','not_selected_upstream','approved_static'):
        assert prior[group]==cases[group]
    summary['regression_checks']={group:len(cases[group])for group in ('blocked_same_bytes','not_selected_upstream','approved_static')}
    from triage import current as triage_checks
    current_validation,_,_=triage_checks(True)
    assert current_validation['confirmed_groups']==read(HERE/'phase03-checks.json')['confirmed_groups']
    initial=[Q/'主图分组.jsonl',Q/'非人物用途.jsonl',W/'资源组/剧本/前奏诗_产出报告.md',D/'voice-roles.json',
             B/'清单_CG背景.tsv',B/'清单_立绘.tsv',HD/'超分清单.tsv',E]
    summary['source_indexes']={rel(p):digest(p)for p in initial}
    d=HERE/'disposition.jsonl'
    s=HERE/'audit.json'
    if check:assert list(lines(d))==log and read(s)==summary
    else:
        rows(d,log)
        save(s,(json.dumps(summary,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode())
    output=list(HERE.glob('*.py'))+list(HERE.glob('*.jsonl'))+list(HERE.glob('*.jsonl.gz'))+list(HERE.glob('*.md'))
    output.extend(HERE/k for k in ('assembly.json','historical-pins.json','unresolved-sources.json','formal-summary.json','stage-checks.json','audit.json'))
    output.append(RUNTIME/'catalog/index.json')
    output.extend(HERE/name for name in ('portrait-lock.json','portrait-lock-r2.json','portrait-r1-components.json','phase01-checks.json'))
    output.extend((HERE/'phase01').glob('*.*'))
    output.extend((HERE/'phase02').glob('*.*'))
    output.extend(HERE/k for k in ('portrait-lock-r3.json','actor-source.json','actor-delta.json','menu-checks.json'))
    output.extend((HERE/'phase03').glob('*.*'))
    output.append(HERE/'phase03-checks.json')
    output.append(HERE/'phase03-r6.json')
    output.extend((HERE/'phase03-search').glob('*.*'))
    output.extend((HERE/'phase03-sources').glob('*.py'))
    pins={rel(q):digest(q)for q in output}
    for p,h in read(HERE/'assembly.json')['pins'].items():assert digest(ROOT/p)==h
    package=dict(schema='wings-motion-catalog-freeze/1',artifacts=pins,source_commit='58438784',engine_tested_here=False)
    target=HERE/'freeze.json'
    if check:assert read(target)==package
    else:save(target,(js(package)+'\n').encode())
    print('freeze',digest(target),'portraits',summary['portraits']['display'],'CG',summary['cg']['display'])
if __name__=='__main__':
    assert __debug__
    main('--sample' in sys.argv,'--check'in sys.argv)
