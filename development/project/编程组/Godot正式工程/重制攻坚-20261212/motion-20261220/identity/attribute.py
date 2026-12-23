"""Derive ID from registered sources and numeric agreement; no name matching."""
from geometry import *
legacy_data=[v for v in lines(C/'fallbacks.jsonl.gz') if v['reference']['product_asset'].split('/')[-1].startswith('chr__')]
def assign():
    by={}
    for k,i,t,d,m in load(II/'samples.json'):
        by[k,i]=[t,d,m]
    for k,i,t,d,m,before in load(II/'refined.json'):
        by[k,i]=[t,d,m]
    result={}
    for k,row in pict.items():
        candidates=[]
        for i in row['raw_membership']:
            t,d,m=by[k,i]
            j=aliases[i]
            assert catalog[j]['character_id']==row['character_id']
            auth=(row['asset_key'],row['source'])==(art[i]['asset_key'],art[i]['source'])
            score=d[0]+d[2]
            if m=='identical':score=-100
            if auth:score-=3
            if m not in ('identical','probes','normalized') and reg[j]['camera']=='特写':score+=1
            candidates.append((score,i,j,t,d,m))
        _,i,j,t,d,m=min(candidates)
        result[k] = dict(id=j,member=i,master_transform=t,error=d,basis=m)
    return result
def fallback_sources():
    # The risk-reviewed legacy list identifies canonical objects, not file basenames.
    a=load(L/'r21-aki02-source-and-physical-r01.json')['independent_12_complete_RGBA_rebuilds']
    lookup={r['asset_key']:k for k,r in pict.items() if r['source']=='OTA' and r['character_id']=='aki'}
    seen={}
    for l in legacy_data:
        if l.get('withheld'):continue
        proof=l['actor_recipe']
        if proof:
            check=a[proof['old_sha256']]
            assert check['after_composition_rgba8_sha256']==proof['approved_rgba8_sha256']
            k=lookup[check['asset_key']]
            r=pict[k]
            assert r['operation']=='replace_rgba'
            assert r['composition']['patch_rect']==l['geometry']['patch_rect']
            for p in r['parts']:
                assert p['sha256']==l['parts'][p['role']]['sha256']==check[p['role']+'_sha256']
            [i]=r['raw_membership']
            ident=aliases[i]
            seen[l['record']]=(ident,k)
        else:
            assert l['operation']=='file'
            a0=l['parts']['main']
            [ident]={aliases[x] for x in a0['matches_selected_hd']}
            assert catalog[ident]['sha256']==a0['sha256'] and catalog[ident]['size']==l['geometry']['raster_size']
            seen[l['record']]=(ident,None)
    return seen
def preliminary():
    mapping=assign()
    seen=fallback_sources()
    ids={r['id'] for r in mapping.values()} | {v[0] for v in seen.values()}
    dep=dependencies(ids)
    write(II/'first.json',dep)
    write(II/'assignment.json',mapping)
    print('links',len(mapping),len(seen),len(ids),{k:len(v) for k,v in dep.items()})
    for k,v in sorted(mapping.items(),key=lambda x:-x[1]['error'][2])[:14]:
        print(pict[k]['asset_key'],v['id'],v['error'])
if __name__=='__main__':preliminary()
