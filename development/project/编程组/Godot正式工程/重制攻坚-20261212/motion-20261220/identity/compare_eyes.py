"""Read-only revision check. Does not apply the candidate to signed production files."""
from selection import *

def check():
    path=I.parent/'speech/renderer/eyes/kur03'
    base=S/'project/motion/portraits/index.json'
    assert sha(path/'index.json')=='697bcac065933804bc2553fe16e13e0be2552aca6ee574e6a7555beb5648b568'
    assert sha(path/'fields.json')=='4ee317dc2a4a7ac931c9053b797c11a78168bb872305d5fc1148b882eab20465'
    tests=load(path/'fields.json')
    assert sha(base)==tests['source']
    candidate={row['id']:row for row in load(path/'index.json')['portraits']}
    assert candidate.keys()==reg.keys()
    dep=load(II/'dependencies.json')
    old=load(FI/'project/motion/identity/profile-kur.json')
    share={r['key']:r for r in tests['rows']}
    report={}
    for k,row in candidate.items():
        if reg[k]==row:continue
        assert row['character_id']=='kur' and {f for f in set(reg[k])|set(row) if row.get(f)!=reg[k].get(f)}=={'facial'}
        a=reg[k]['facial']
        b=row['facial']
        changed={f for f in set(a)|set(b) if a.get(f)!=b.get(f)}
        assert changed in ({'occlusion'},{'eyes','occlusion'})
        assert k in share and share[k]['activated']==('eyes'in changed)
        if 'eyes'in changed:
            assert len(a['eyes'])==len(b['eyes'])
            for x,y in zip(a['eyes'],b['eyes']):
                assert x.get('rect')==y.get('rect') and x.get('iris')==y.get('iris')
        main=k in dep['roots']
        if main:
            assert old[k]['facial']==a and old[k]['body']==row['body']
        report[k]=dict(active=main,covered_fields=sorted(changed),classification=share[k]['condition'],actor=reg[k]['character_id'])
    assert len(report)==25 and sum(v['active']for v in report.values())==24
    assert {k for k,v in report.items() if not v['active']}=={'portrait:kur03g'}
    assert sum('eyes'in v['covered_fields']and v['active']for v in report.values())==8
    first=path.parent/'kur01/lids.json'
    old_join=path.parent/'wide26/joins.json'
    add_join=path.parent/'kur02/joins.json'
    assert sha(first)=='c19f16943de55301dee86d7d38de8cef025b1c38ad7ce221c10d6b0cd9989ff0'
    assert sha(old_join)=='5addf51fa5525f194b3f11eb39b1dbaf84617d4074ac5913560436aa7e2159f4'
    assert sha(add_join)=='e6bff10ed7efaa4d5b729f1275c3e9a0fe2130de151edbf1613995ab652f1986'
    lids.clear()
    lids.update(load(first))
    joins.clear()
    joins.update(load(old_join))
    newer=load(add_join)
    for i,v in report.items():
        if 'eyes' in v['covered_fields']: joins[i]=newer[i]
    new_dep=dependencies(set(dep['roots']))
    impact={i:links for i,links in new_dep['links'].items() if dep['links'].get(i)!=links}
    added=sorted(set(new_dep['support'])-set(dep['support']))
    removed=sorted(set(dep['support'])-set(new_dep['support']))
    assert len(new_dep['roots'])==len(dep['roots']) and new_dep['roots']==dep['roots']
    write(II/'kur03-dependencies.preview.json',new_dep)
    print('donors',len(impact),added,removed,len(new_dep['files']),sha(II/'kur03-dependencies.preview.json'))
    print('changes',list(impact.items())[:16])
    summary=dict(registered=25,primary=24,primary_eyes=8,source=tests['source'],target=tests['candidate'],rows=report,
        production_changes=0,projection_changes=0,donors_pending=True,dependency_changes=impact,additional=added,removed=removed)
    write(II/'kur03-impact.json',summary)
    print(sha(II/'kur03-impact.json'))
if __name__=='__main__':check()
