"""Publish the verified edition from a frozen joint review or the final artist register."""
from inventory import *
import assemble as composer
from assemble import generate,inventory_paths,inventory_all,RUNTIME,SELECTION,DELTA,SUPPLEMENT,GALLERY_GAPS,LEGACY
from check_cg import APPROVED,check as verify_permissions,Q2
from lock_portraits_r3 import LOCK,projection,build as check_lock
STAGE=ROOT/'临时/Wingless-Assets-20261219/library/phase02'
RUNTIME_INDEX=RUNTIME/'catalog/index.json'
def proof_file(manifest):
    current=Q2/'visual/visual.jsonl'
    expected=manifest['inputs'][rel(current)]
    for p in [current,Q2/'visual/r01/visual.jsonl',Q2/'visual/r02/visual.jsonl']:
        if p.is_file() and digest(p)==expected:return p
    raise AssertionError('The exact visual evidence used to sign the library is not available.')
def load_rules(base,seen):
    old=composer.SEEN
    try:
        composer.SEEN=seen
        return composer.rules(base,False)
    finally:composer.SEEN=old
def join(partial=False,check=False,phase=False):
    assert not partial
    folder=HERE/'phase02' if phase else HERE
    output=folder/'index.json' if phase else RUNTIME_INDEX
    registry=STAGE if phase else Q2/'library'
    library=registry/'entries.jsonl'; signed=registry/'manifest.json'
    manifest=read(signed)
    assert digest(library)==manifest['outputs']['entries.jsonl']
    assert digest(APPROVED)=='cfee0ce3d25fd08371147dd4274ac17812e016bd35e752471428e5f9cd833b7a'
    approved=list(lines(APPROVED)); keys={r['key']for r in approved}
    assert len(approved)==len(keys)==254
    seen=proof_file(manifest)
    pts=RUNTIME/'portraits/index.json'; cards=RUNTIME/'cg/index.json'
    inputs=inventory_paths()+[LOCK,pts,cards,P/'cg_review/decisions.jsonl',P/'cg/approved_visual.json',DELTA,SUPPLEMENT,
            seen,LEGACY,Q2/'images/keys.jsonl',HERE/'formal-assets.jsonl',SELECTION,library,signed,P/'cg/coverage.jsonl',
            RUNTIME/'faces/lids.json',GALLERY_GAPS,APPROVED,HERE/'publish.py',HERE/'check_cg.py',HERE/'assemble.py']
    stamps={p:digest(p)for p in inputs}
    for path,h in stamps.items():
        if rel(path) in manifest['inputs']:assert manifest['inputs'][rel(path)]==h,path.name
    if phase:
        assert stamps[cards]=='2767ec15c2e18e4c790272f6dbbfb253765d302a16b7a8828f9557dcb0c2bd3f'
        assert stamps[signed]=='75267442b2958e2815049b56b41799dc1ac34fd7a05772faf796df8a9ceb23dc'
    base=inventory_all()
    context,visual=load_rules(base,seen)
    access=composer.access_index(base,library)
    assert set(access)=={k for k in base if k.startswith('cg:')}
    # A newly approved picture in the separate research browser never enlarges the performance licence.
    access={k:r for k,r in access.items() if r['key']in keys}
    assert len(access)==len(keys)
    rows0=read(pts)['portraits']
    selected={r['id']:r for r in lines(SELECTION)}
    assert {k for k,b in base.items() if k.startswith('portrait:') and b['eligible']}=={r['id']for r in rows0 if r['eligible']}
    assert all(r['decision']=='include' and r['asset_key']==base[k]['asset_key']for k,r in selected.items())
    result,pack,aliases=generate(rows0,read(cards)['items'],context,base,visual,access)
    stats=verify_permissions(approved,library,aliases,result)
    assert projection(result,pack,aliases)==check_lock(False)
    first=HERE/'phase01'
    previous=read(first/'index.json')
    assert previous['portraits']==result['portraits']
    assert list(lines(first/'pack.jsonl'))==pack
    changed=[]
    for old,r in zip(previous['cg'],result['cg'],strict=True):
        fields=sorted(k for k in set(old)|set(r)if old.get(k)!=r.get(k))
        assert set(fields)<={'people','aliases'},(r['id'],fields)
        if fields:changed.append(dict(id=r['id'],fields=fields))
    before={r['id']:r for r in lines(first/'aliases.jsonl')}
    assert {r['id']for r in aliases}==set(before)
    for a in aliases:
        old=before[a['id']]
        assert all(old.get(k)==a.get(k)for k in ('main_id','asset_key','gallery')),a['id']
    assert all(digest(p)==h for p,h in stamps.items())
    artifacts={output:(js(result)+'\n').encode(),folder/'pack.jsonl':''.join(js(x)+'\n' for x in pack).encode(),
               folder/'aliases.jsonl':''.join(js(x)+'\n' for x in aliases).encode()}
    pins={rel(path):h for path,h in stamps.items()}
    pins.update({rel(path):sha(blob)for path,blob in artifacts.items()})
    stamp=dict(schema='wings-approved-assembly/2',stage='phase02'if phase else'release',sample=phase,library=rel(library),
               visual=rel(seen),pins=pins,approved=stats,phase01=dict(portraits_equal=True,file_map_equal=True,cg_label_diff=changed))
    artifacts[folder/'assembly.json']=(js(stamp)+'\n').encode()
    if check:
        for p,blob in artifacts.items():assert p.read_bytes()==blob,p.name
    else:
        if phase:assert not any(p.exists()for p in artifacts),'The evidence edition is frozen.'
        else:assert not (HERE/'freeze.json').exists(),'The production edition is frozen.'
        for p,blob in artifacts.items():save(p,blob)
    print('assembly',stamp['stage'],stats['approved_ids'],stats['masters'],len(pack),'changed text',len(changed))
    return result,pack,aliases
if __name__=='__main__':
    assert __debug__
    join(check='--check'in sys.argv,phase='--phase02'in sys.argv)
