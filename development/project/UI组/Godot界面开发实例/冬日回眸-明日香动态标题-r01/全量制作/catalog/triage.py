"""Current menu triage; keep the original phase01 certificate immutable."""
from inventory import *
from diagnose import identity_check, LOCK
import argparse
FROZEN=HERE/'phase03-checks.json'
GROUPS=('blocked_same_bytes','not_selected_upstream','approved_static')
def current(release=False):
    baseline=read(LOCK)
    assert digest(LOCK)=='0d8f6da57c053f8e61430d72554c0977e457cd11dac973393557b02e497a0db7'
    result,_,_=identity_check(not release)
    for k in GROUPS:assert result[k]==baseline[k],k
    stage=HERE if release else HERE/'phase03'
    record=read(stage/'assembly.json')
    assert record['stage']==('release'if release else'phase03') and record['sample'] is not release
    if not release:assert digest(stage/'assembly.json')=='2866bc7258c22f5327910d4e10ec0cea4a92be7ccf7c1b2220d6414438d87bf1'
    index=P/'project/motion/catalog/index.json' if release else stage/'index.json'
    for f in (index,stage/'aliases.jsonl',stage/'pack.jsonl'):
        assert digest(f)==record['pins'][rel(f)]
    expected=read(HERE/'phase03/index.json')
    if release:
        from search_patch import extend,DELTA
        assert extend(expected)==read(DELTA)
    assert read(index)==expected and (stage/'pack.jsonl').read_bytes()==(HERE/'phase01/pack.jsonl').read_bytes()
    active=read(index)
    cards={r['id']:r for r in active['portraits']+active['cg']}
    paths={k:r['id'] for r in cards.values()for k in [r['id'],*r['alias_ids']]}
    assert paths=={r['id']:r['main_id'] for r in lines(stage/'aliases.jsonl')}=={r['id']:r['main_id']for r in lines(HERE/'phase01/aliases.jsonl')}
    assert set(paths)=={r['id'] for r in cards.values()}|{a for r in cards.values()for a in r['alias_ids']}
    text_terms={t.lower()for c in active['cg']for t in c['aliases']}
    for x in result['blocked_same_bytes']:
        assert x['id']not in paths and x['id']not in text_terms and x['id'][3:] not in text_terms
        assert cards[x['same_file_approved_id']]['sha256']==x['sha256']
    for x in result['approved_static']:assert cards[x['id']]['mode']=='static'and cards[x['id']]['sha256']==x['sha256']
    for x in result['not_selected_upstream']:assert x['id'] not in paths
    changed=[]
    for path,prior in baseline['source_pins'].items():
        if not path.endswith('.gd'):continue
        now=digest(ROOT/path)
        if now!=prior:changed.append(dict(file=path,before=prior,now=now))
    return dict(schema='wings-menu-regressions/3',phase01=digest(LOCK),stage=record['stage'],
                assembly=digest(stage/'assembly.json'),index=digest(index),runtime_source_updates=changed,
                confirmed_groups={k:result[k]for k in GROUPS},source=rel(HERE/'triage.py'),source_hash=digest(HERE/'triage.py')),paths,cards
def main():
    args=argparse.ArgumentParser()
    args.add_argument('--id');args.add_argument('--release',action='store_true');args.add_argument('--write',action='store_true')
    a=args.parse_args()
    report,paths,cards=current(a.release)
    if a.write:
        assert not a.release and not FROZEN.exists()
        save(FROZEN,(js(report)+'\n').encode())
    original=read(FROZEN)
    assert original['confirmed_groups']==report['confirmed_groups']
    assert original['index']==digest(HERE/'phase03/index.json')
    assert report['index']==(digest(HERE/'phase03-search/index.json') if a.release else original['index'])
    if not a.release:assert original['assembly']==report['assembly']
    if report['runtime_source_updates']!=original['runtime_source_updates']:
        print('Runtime source versions changed after phase03. Recheck the runtime fallback independently of the metadata results.')
    if a.id:
        k=a.id.lower()
        cases={x['id']:x for rows0 in report['confirmed_groups'].values()for x in rows0}
        if k in cases:print(js(cases[k]))
        elif k in paths:
            chosen=paths[k];x=cards[chosen]
            print(js(dict(id=k,main_id=chosen,result='approved_primary' if k==chosen else'approved_alias',
                     actor=x['actor'],mode=x.get('mode','portrait'),files=[r['id']for r in x.get('parts',[x])])))
        else:print(js(dict(id=k,result='not_selectable')))
    else:print(js(dict(stage=report['stage'],cases={k:len(v)for k,v in report['confirmed_groups'].items()},evidence=digest(FROZEN))))
if __name__=='__main__':
    assert __debug__
    main()
