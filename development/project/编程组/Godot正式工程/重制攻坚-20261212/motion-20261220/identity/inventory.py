"""Crosswalk of every signed trial item. Counts describe source references, never visits."""
from attribute import *
def inventory():
    assigned=assign()
    legacy=fallback_sources()
    result={}
    dep=load(II/'dependencies.json')
    support=set(dep['support'])
    for i,record in sorted(catalog.items()):
        result[i]=dict(take(record,'id','actor','actor_id','character_id','variant','camera','outfit','pose_id','size','alias_ids'),
            primary=Counter(),fallback=Counter(),face_only=Counter(),other_candidates=set(),
            donor=i in support,mask=not bool(reg[i]['facial'].get('mouth')))
    for k,row in pict.items():
        i=assigned[k]['id']
        a=result[i]
        for ref in refs[k]:
            q=ref['request']
            a['face_only' if q['role']=='synchronized_face_crop' else 'primary'][q['source']]+=1
        for raw in row['raw_membership']:
            other=aliases[raw]
            if other!=i:result[other]['other_candidates'].add(i)
    for l in legacy_data:
        if l.get('withheld'):continue
        i,k=legacy[l['record']]
        result[i]['fallback'][l['reference']['source']]+=1
    totals=Counter()
    for i,v in result.items():
        v['other_candidates']=sorted(v['other_candidates'])
        v['status']='whole' if v['primary'] or v['fallback'] else 'secondary_only' if v['face_only'] else 'different_registered_view' if v['other_candidates'] else 'no_standing_dispatch'
        assert (i in dep['roots'])==(v['status']=='whole')
        totals[v['status']]+=1
    assert totals==dict(whole=1310,secondary_only=5,different_registered_view=128,no_standing_dispatch=224)
    write(II/'inventory.jsonl','\n'.join(map(small,result.values())))
    print(totals,sha(II/'inventory.jsonl'))
if __name__=='__main__':inventory()
