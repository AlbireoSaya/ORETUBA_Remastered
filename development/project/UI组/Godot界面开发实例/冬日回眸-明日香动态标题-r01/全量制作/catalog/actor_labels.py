"""CG navigation only. The render rig, entitlement, admitted IDs and source pictures are immutable."""
from inventory import *
from check_cg import Q2
from copy import deepcopy
from unicodedata import normalize
CAST=Q2/'cast/cast.jsonl'
EVIDENCE=HERE/'actor-source.json'
REFERENCE=HERE/'phase02'
def facts(a):
    return {k:a[k]for k in ('key','sha256','people','primary','person_count','review','basis')}
def capture():
    wanted={x['library']['key']for x in lines(REFERENCE/'aliases.jsonl')if x['id'].startswith('cg:')}
    before=digest(CAST)
    accepted={x['key']:facts(x)for x in lines(CAST)if x['key']in wanted}
    assert set(accepted)==wanted and len(wanted)==254
    assert before==digest(CAST)
    assert not EVIDENCE.exists()
    save(EVIDENCE,(js(dict(basis=rel(CAST),sha256=before,accepted=accepted))+'\n').encode())
def choose(previous,cast):
    common=set.intersection(*(set(x['primary'])for x in cast))
    largest=max(x['person_count'] for x in cast)
    assert common and all(not x['review'] and x['basis']=='direct' and set(x['primary'])<=set(x['people']) for x in cast)
    if len(common)==1:
        return next(iter(common)),('short'if previous in ('春惠','纪奈子')else'single')
    if previous in common:return previous,'principal'
    if len(common)==2 and largest==2:
        # Use the same branch for both orderings of this verified pair.
        if common=={'羽田小鸠','吉川彰'}:return '羽田小鸠、吉川彰','pair'
        return '、'.join(x for x in cast[0]['primary'] if x in common),'pair'
    return '群像','ensemble'
def apply(result,aliases,live=False):
    original=read(REFERENCE/'index.json')
    byid={r['id']:r for r in original['cg']}
    assert result['portraits']==original['portraits']
    assert [x['id']for x in result['cg']]==list(byid)
    assert all(x['actor']==byid[x['id']]['actor']for x in result['cg'])
    evidence=read(EVIDENCE)['accepted']
    if live:
        now={x['key']:facts(x)for x in lines(CAST)if x['key']in evidence}
        assert now==evidence,'A cast identity changed. Review it before changing the approved 36 groups.'
    regs={a['id']:a for a in aliases if a['id'].startswith('cg:')}
    def cast_for(code):
        return evidence[regs[code]['library']['key']]
    groups=defaultdict(list)
    for r in result['cg']:groups[r['group']].append(r)
    edit=[]; counts=defaultdict(Counter)
    for group,rows in groups.items():
        old=rows[0]['actor']
        assert all(x['actor']==old and not x.get('actor_id')and not x.get('character_id')for x in rows)
        label,kind=choose(old,[cast_for(r['id'])for r in rows])
        if old!=label:
            counts[kind].update(groups=1,rows=len(rows))
            edit.append(dict(group=group,old=old,actor=label,rule=kind,ids=[x['id']for x in rows]))
        for r in rows:
            names=set()
            for k in [r['id'],*r['alias_ids']]:
                a=cast_for(k)
                assert r['sha256']==a['sha256'] and a['basis']=='direct' and a['review'] is False
                names.update(a['people'])
                if old!=label:regs[k]['actor']=label
            assert r['people']==cast_for(r['id'])['people']
            if old!=label:
                r['actor']=label
                codes={old,*names}
                r['aliases']=sorted(set(r['aliases'])|codes|{normalize('NFKC',x)for x in codes})
            assert names<=set(r['aliases'])
            assert r['id']==byid[r['id']]['id']
    assert len(edit)==36 and sum(len(x['ids'])for x in edit)==46
    return check(result,edit,counts)
def check(result,edit,counts):
    before=read(REFERENCE/'index.json')
    old=before['cg']; current=result['cg']
    verified=0; labels={}; name_hits=0; old_hits=0; number_hits=0
    branches=defaultdict(list); label_rows=defaultdict(list)
    for a,b in zip(old,current,strict=True):
        fields={k for k in set(a)|set(b)if a.get(k)!=b.get(k)}
        if fields:
            assert 'actor' in fields and fields<={'actor','aliases'},(a['id'],fields)
            assert set(a['aliases'])<=set(b['aliases']) and a['actor']in b['aliases']
            verified+=1
        assert labels.setdefault(b['group'],b['actor'])==b['actor']
        branches[b['actor'],b['group']].append(b['id'])
        label_rows[b['actor']].append(b['id'])
        # Same indexed input fields as gateway/catalogue.gd. Exact checks for names, codes, previous labels and permitted aliases.
        keywords=' '.join(str(b.get(k,''))for k in ('actor','group','variant','id','asset_key','source','sources','actor_id','aliases','alias_ids')).casefold()
        assert a['actor'].casefold()in keywords
        old_hits+=1
        for person in b['people']:
            assert person.casefold()in keywords
            name_hits+=1
        for key in [b['id'],*b['alias_ids']]:
            assert key.casefold()in keywords
            number_hits+=1
    assert verified==46 and len(current)-verified==196
    assert len({r['actor']for r in old})==20 and len(label_rows)==28 and len(labels)==len(branches)==139
    assert number_hits==254 and len(current)==242
    assert all(ids==[r['id'] for r in old if r['group']==g]for (name,g),ids in branches.items())
    return dict(changed_groups=edit,counts=counts,unchanged=196,changed=verified,groups=len(branches),previous_actors=20,
                actors=len(label_rows),by_actor=[dict(actor=name,first=rows[0],ids=rows)for name,rows in label_rows.items()],
                checks=dict(old_labels=old_hits,identified_people=name_hits,ids_including_aliases=number_hits))
if __name__=='__main__':
    assert __debug__
    if '--capture'in sys.argv:capture()
    cat=read(REFERENCE/'index.json'); aliases=list(lines(REFERENCE/'aliases.jsonl'))
    changes=apply(cat,aliases,True)
    print(changes['counts'],changes['checks'])
