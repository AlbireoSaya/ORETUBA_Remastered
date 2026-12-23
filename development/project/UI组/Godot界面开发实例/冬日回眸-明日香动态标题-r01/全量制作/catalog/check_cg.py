"""Check the fixed direct-source CG permissions and every original access field."""
from inventory import *
Q2=B/'素材去重与CG归类_20261219'
APPROVED=Q2/'library/cg-admission.jsonl'
def check(records,source,ledger,runtime):
    permit={r['key']:r for r in records}
    assigned={a['library']['key']:a['id'] for a in ledger if a['id'].startswith('cg:')}
    assert len(permit)==len(records)==len(assigned) and permit.keys()==assigned.keys()
    assert {k for row in runtime['cg']for k in [row['id'],*row['alias_ids']]}==set(assigned.values())
    entries={e['key']:e for e in lines(source) if e.get('key') in permit and e.get('kind')=='cg' and e.get('preview_ok')is True}
    assert set(entries)==set(permit)
    for key,row in permit.items():
        assert row['preview_ok'] is True and row['review'] is False and row['kind']=='cg'
        assert entries[key]['path']==row['path'] and all(entries[key].get(k)==v for k,v in row.items()),key
    return dict(approved_ids=len(permit),source_keys=Counter(k.split(':')[0]for k in permit),
                unique_sha256=len({r['sha256'] for r in permit.values()}),masters=len(runtime['cg']),
                aliases=sum(len(row['alias_ids']) for row in runtime['cg']),modes=Counter(row['mode']for row in runtime['cg']))
def confirm(release=False):
    assert digest(APPROVED)=='cfee0ce3d25fd08371147dd4274ac17812e016bd35e752471428e5f9cd833b7a'
    phase=HERE/'phase01'
    pin=read(phase/'assembly.json')
    source=ROOT/pin['library']
    assert digest(source)==pin['pins'][rel(source)]
    approved=list(lines(APPROVED))
    report=check(approved,source,list(lines(phase/'aliases.jsonl')),read(phase/'index.json'))
    if release:
        final=check(approved,Q2/'library/entries.jsonl',list(lines(HERE/'aliases.jsonl')),read(P/'project/motion/catalog/index.json'))
        assert report==final
    return dict(license=rel(APPROVED),sha256=digest(APPROVED),matched_full_release=release,**report)
if __name__=='__main__':
    assert __debug__
    print(js(confirm('--release'in sys.argv)))
