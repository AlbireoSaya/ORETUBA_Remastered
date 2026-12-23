"""Apply only confirmed menu labels after admission, composition checks and exact-source deduplication."""
from inventory import *
from publish import STAGE,RUNTIME_INDEX,check_lock,load_rules,projection,proof_file,verify_permissions,composer,inventory_paths,inventory_all,generate
from assemble import RUNTIME,DELTA,SUPPLEMENT,GALLERY_GAPS,SELECTION,LEGACY
from check_cg import APPROVED,Q2
from lock_portraits_r3 import LOCK
from verify_update import reviews
from actor_labels import apply,CAST,EVIDENCE,REFERENCE
DIFF=HERE/'actor-delta.json'
def join(partial=False,check=False,phase=False):
    assert not partial
    folder=HERE/'phase03'if phase else HERE
    output=folder/'index.json' if phase else RUNTIME_INDEX
    manifest=(STAGE if phase else Q2/'library')/'manifest.json'
    source=manifest.with_name('entries.jsonl')
    signed=read(manifest)
    seen=proof_file(signed)
    assert digest(source)==signed['outputs']['entries.jsonl']
    evidence=reviews()
    pts=RUNTIME/'portraits/index.json';cards=RUNTIME/'cg/index.json'
    assert evidence['current_cg_sha256']=='52fff99bc3103bf4c5c6a813ca561666cf1b4a3da6218037acd9f71e45966986'
    sources=inventory_paths()+[LOCK,pts,cards,P/'cg_review/decisions.jsonl',P/'cg/approved_visual.json',DELTA,SUPPLEMENT,seen,LEGACY,
        Q2/'images/keys.jsonl',HERE/'formal-assets.jsonl',SELECTION,source,manifest,P/'cg/coverage.jsonl',RUNTIME/'faces/lids.json',
        GALLERY_GAPS,APPROVED,HERE/'publish.py',HERE/'check_cg.py',HERE/'assemble.py',HERE/'actor_labels.py',HERE/'release.py',
        HERE/'verify_update.py',EVIDENCE,REFERENCE/'assembly.json']
    if not phase:sources.append(CAST)
    stamps={p:digest(p)for p in sources}
    for p,h in stamps.items():
        if rel(p)in signed['inputs']:assert h==signed['inputs'][rel(p)],p.name
    if phase:assert stamps[manifest]=='75267442b2958e2815049b56b41799dc1ac34fd7a05772faf796df8a9ceb23dc'
    base=inventory_all(); allowed=list(lines(APPROVED))
    keys={r['key']for r in allowed}
    assert len(keys)==len(allowed)==254
    context,visual=load_rules(base,seen)
    access={k:r for k,r in composer.access_index(base,source).items() if r['key']in keys}
    assert len(access)==len(keys)
    result,pack,aliases=generate(read(pts)['portraits'],read(cards)['items'],context,base,visual,access)
    assert projection(result,pack,aliases)==read(LOCK)['projection']
    stats=verify_permissions(allowed,source,aliases,result)
    changes=apply(result,aliases,live=not phase)
    assert pack==list(lines(REFERENCE/'pack.jsonl'))
    previous={r['id']:r for r in lines(REFERENCE/'aliases.jsonl')}
    assert previous.keys()=={r['id']for r in aliases}
    for r in aliases:
        prior=previous[r['id']]
        assert all(prior.get(k)==r.get(k)for k in ('main_id','asset_key','gallery','geometry_key')),r['id']
    assert all(digest(path)==h for path,h in stamps.items())
    files={output:(js(result)+'\n').encode(),folder/'pack.jsonl':''.join(js(x)+'\n'for x in pack).encode(),
           folder/'aliases.jsonl':''.join(js(x)+'\n'for x in aliases).encode()}
    delta=(js(changes)+'\n').encode()
    if phase:files[DIFF]=delta
    else:
        assert DIFF.read_bytes()==delta
        stamps[DIFF]=digest(DIFF)
        assert read(HERE/'phase03/index.json')==result
        stamps[HERE/'phase03/assembly.json']=digest(HERE/'phase03/assembly.json')
    pins={rel(p):h for p,h in stamps.items()}
    pins.update({rel(p):sha(buf) for p,buf in files.items()})
    info=dict(schema='wings-approved-assembly/3',stage='phase03' if phase else'release',sample=phase,library=rel(source),visual=rel(seen),
              pins=pins,approved=stats,phase02=dict(index_same_except_cg_labels=True,changed_cg_items=changes['changed'],changed_eye_keys=evidence['changed_cg_eye_keys'],
                                                unchanged_cg_items=changes['unchanged'],unchanged_groups=changes['groups'],file_map_equal=True))
    files[folder/'assembly.json']=(js(info)+'\n').encode()
    if check:
        for path,blob in files.items():assert path.read_bytes()==blob,path.name
    else:
        if phase:assert not any(f.exists()for f in files)
        else:assert not (HERE/'freeze.json').exists()
        for path,blob in files.items():save(path,blob)
    print(info['stage'],changes['actors'],'labels',changes['changed'],'changed, index',digest(output))
    return result,pack,aliases
if __name__=='__main__':
    assert __debug__
    join(check='--check'in sys.argv,phase='--phase03'in sys.argv)
