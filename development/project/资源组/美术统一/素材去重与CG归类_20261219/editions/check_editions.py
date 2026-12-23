"""Reconcile the frozen inputs, adverse cases, and all per-key display boundaries."""
from editions import *

def validate(out):
    summary=json.loads((out/'summary.json').read_text(encoding='utf-8'))
    check(file_hash(out/'groups.jsonl')==summary['groups_sha256'],'stale groups')
    pins=summary['inputs']
    for p,h in pins.items():check(file_hash(ROOT/p)==h,p)
    lib,=[ROOT/p for p in pins if p.endswith('/entries.jsonl')]
    check(file_hash(lib)==summary['library_sha256'],'stale library')
    keys=bykey(lib);links=bykey(LINKS/'links.jsonl')
    members=bykey(out/'members.jsonl')
    excluded=bykey(out/'excluded.jsonl')
    groups=list(table(out/'groups.jsonl'))
    groups_by_id={x['group_id']:x for x in groups}
    def group(k):return groups_by_id[members[k]['group_id']]
    check(set(members)==set(keys) and len(keys)==3542,'keys')
    check(len(groups)==len(groups_by_id)==summary['group_count'],'duplicate groups')
    check(set(excluded)=={k for k,x in members.items() if x['reasons']},'excluded')
    seen_k=set();seen_h=set();checks=Counter();negatives=[];active=set()
    for g in groups:
        ks=g['keys'];sha_set={keys[k]['sha256'] for k in ks}
        gid=g['group_id'];mode=g['mode']
        check(gid=='ed:'+digest(sorted(sha_set)),gid)
        check(set(ks)==set(g['preferred_keys']) and len(ks)==len(set(ks))==len(g['preferred_keys'])==g['key_count'],gid)
        check(g['sha256s']==sorted(sha_set) and len(sha_set)==g['object_count'],gid)
        check(not seen_k.intersection(ks) and not seen_h.intersection(sha_set),gid)
        check(all(group(k)==g and members[k]['sha256']==keys[k]['sha256'] and
                  members[k]['entry_sha256']==digest(keys[k]) for k in ks),gid)
        check(Counter(k for d in g['partitions'] for k in d['keys'])==Counter(ks),gid)
        seen_k.update(ks);seen_h.update(sha_set)
        if mode=='versions':
            check(len(sha_set)>=2 and len(g['partitions'])==1,gid)
            ref=g['anchor'];a=keys[ref]
            check(ref in ks and ref.startswith('g:') and sum(k.startswith('g:') for k in ks)==1,gid)
            native=f"rgba8:{a['width']}x{a['height']}:1:{ref.split(':')[-1]}"
            source_ids={(x['source'],x['asset_key']) for x in links[ref]['origins'] if x['native_identity']==native}
            for k in ks:
                x=keys[k];p=members[k]
                check(p['anchor']==ref and not p['reasons'] and p['source_rgba8']==native.split(':')[-1],k)
                check(x['age_gate']==a['age_gate'] in ('all_ages','restricted') and
                      x['age_gate']==(x['selected_gate'] or x['gallery_gate']),k)
                check(not x['conflicts'] and x['kind']==a['kind'] and x['review']==a['review'],k)
                check(x['preview_ok']==a['preview_ok'] and x['visual_age_gate']==a['visual_age_gate'],k)
                for attr in ('people','primary','companions','routes','rating_hits','rating_scene_hits','candidates'):
                    check(set(x[attr])==set(a[attr]),(k,attr))
                for field in ('personal_routes','personal_gallery'):
                    check(set(x.get(field,[]))==set(a.get(field,[])),field)
                check(x['width']*a['height']==a['width']*x['height'],k)
                if k!=ref:
                    check(x['selected_gallery_keys']==[ref] and (p['source'],p['asset_key']) in source_ids,k)
                    check(any((r['source'],r['asset_key'])==(p['source'],p['asset_key']) and
                        r['native_identity']==native for r in links[k]['origins']),k)
                    checks['direct_selected_versions']+=1
                    if k.startswith('h:'):check(x['width']==a['width']*2 and x['height']==a['height']*2,k)
            declared={tuple(sorted(keys[k]['personal_gallery_selected'])) for k in ks if keys[k].get('personal_gallery_selected')}
            check(len(declared)<=1,gid)
            checks['display_versions']+=1
            checks['restricted_version_groups']+=int(a['age_gate']=='restricted')
        elif mode=='aliases':
            check(len(sha_set)==1 and len(ks)>1 and all(len(d['keys'])==1 for d in g['partitions']),gid)
            checks['alias_only_groups']+=1
            checks['separate_ratings_same_file']+=int(len({(keys[k]['age_gate'],keys[k]['selected_gate']) for k in ks})>1)
        else:check(mode=='single' and len(ks)==1,gid)
        # Each filter may hide an arbitrary subset of siblings. The only lawful
        # preview choice is a member which survived all upstream predicates.
        for mask in range(1<<len(ks)):
            allowed={k for bit,k in enumerate(ks) if 1<<bit&mask and keys[k]['preview_ok'] is True and
                not keys[k]['review'] and not keys[k]['conflicts'] and
                keys[k]['age_gate']!='restricted' and keys[k]['selected_gate']!='restricted'}
            candidate=next((k for k in g['preferred_keys'] if k in allowed),None)
            check((not allowed and candidate is None) or candidate in allowed,gid)
            checks['selection_subsets']+=1
            if candidate:active.add(gid)
    check(seen_k==set(keys) and len(seen_h)==3509,'scope')
    for filename,expected in zip(('groups','members','excluded'),assemble(lib)):
        check(list(table(out/(filename+'.jsonl')))==expected,filename+' rebuild')
    # Fixed rejection and positive examples.
    def verify_distinct(case,ks):
        ids=[group(k)['group_id'] for k in ks]
        check(len(set(ids))==len(ids)>1,(case,ks))
        negatives.append(dict(case=case,keys=ks,group_ids=ids))
    yy=[k for k,j in links.items() if k.startswith('g:') and j['label']=='YY_01']
    check(len(yy)==2 and {links[k]['origins'][0]['source'] for k in yy}=={'OT','OTA'},'YY_01 sources')
    verify_distinct('OT 与 OTA 的同名 YY_01',yy)
    for label in ('ai_01','ai_03'):
        ks=[k for k,j in links.items() if j['label'].lower() in (label,'cg_'+label)]
        verify_distinct(label.upper()+' 的异画幅、异选源或分级未定项',ks)
        check('changed_canvas' in excluded['h:cg_'+label]['reasons'],label)
    verify_distinct('医院白昼、夕阳和夜景',['h:bg91','h:bg91a','h:bg91b'])
    verify_distinct('屏内广告差分',['h:bg06_0','h:bg06_1'])
    verify_distinct('表情差分',['h:aki61','h:aki61a'])
    cinn=group('h:cg_cin152a')
    check(cinn==group('h:cin152a') and cinn['mode']=='aliases' and len(cinn['partitions'])==2,'CIN isolation')
    ore=group('h:ore01a')
    check(ore['mode']=='versions' and ore['object_count']==3 and {k[0] for k in ore['keys']}=={'a','g','h'},'ORE01A')
    check(len({(keys[k]['width'],keys[k]['height']) for k in ore['keys']})==3,'ORE01A sizes')
    base=keys[ore['anchor']];candidate=keys['h:ore01a']
    for change in ({'people':['different person']},{'age_gate':'unknown'},{'preview_ok':not candidate['preview_ok']},
                   {'kind':'uncertain'},{'personal_routes':['inconsistent_test']},{'conflicts':['source mismatch']},{'rating_hits':['changed gate']}):
        check(qualification(candidate|change,base),change)
        checks['synthetic_changes_rejected']+=1
    if (out/'SHA256SUMS').exists():
        for line in (out/'SHA256SUMS').read_text(encoding='utf-8').splitlines():
            h,p=line.split('  ',1);check(file_hash(out/p)==h,p)
    return dict(status='pass',groups_sha256=summary['groups_sha256'],checked_keys=len(keys),files=len(seen_h),
        groups=len(groups),allowed_keys=sum(x['preview_ok'] for x in keys.values()),groups_with_allowed_keys=len(active),
        regression_cases=negatives,positive_example=ore['group_id'],**checks)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--trial')
    parser.add_argument('--record',action='store_true')
    opts=parser.parse_args()
    check(not opts.trial or opts.trial.isalnum(),'trial')
    out=T/'editions'/opts.trial if opts.trial else HERE
    result=validate(out)
    if opts.record:put(out/'selftest.json',[result])
    print(packed({k:v for k,v in result.items() if k!='regression_cases'}))
