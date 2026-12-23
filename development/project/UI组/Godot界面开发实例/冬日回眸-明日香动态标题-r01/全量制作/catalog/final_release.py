"""Re-evaluate the released art ledger against the fixed performance scope; refuse changed media."""
from inventory import *
from publish import composer,projection,proof_file,load_rules,verify_permissions,inventory_all,generate,RUNTIME_INDEX
from check_cg import Q2,APPROVED
from lock_portraits_r3 import LOCK
from actor_labels import apply,CAST
from check_r6 import STAMP,FOLDER,verify as eyes
from search_patch import INDEX,DELTA,SIGN,extend,verify as verify_names
def evaluate(official):
    correction=eyes(False)
    seed=read(FOLDER/'assembly.json')
    previous=ROOT/seed['library']
    control={seed['library'],rel(previous.with_name('manifest.json')),seed['visual'],correction['source']}
    stable={k:v for k,v in seed['pins'].items() if k not in control}
    for k,h in stable.items():assert digest(ROOT/k)==h,k
    source=official/'entries.jsonl'; manifest=official/'manifest.json'
    receipt=read(manifest); evidence=proof_file(receipt)
    assert digest(source)==receipt['outputs']['entries.jsonl']
    stamps=stable|{rel(f):digest(f) for f in [FOLDER/'assembly.json',FOLDER/'index.json',FOLDER/'aliases.jsonl',FOLDER/'pack.jsonl',
            source,manifest,evidence,CAST,ROOT/correction['source'],STAMP,HERE/'actor-delta.json',HERE/'menu-checks.json',
            HERE/'check_r6.py',HERE/'final_release.py',HERE/'menu_check.py',HERE/'triage.py',HERE/'phase03-checks.json',
            INDEX,DELTA,SIGN,HERE/'search_patch.py']}
    # A rehearsal may use the earlier full-library snapshot. Its cast predates the signed
    # 254-key facts. Live current facts are still checked below, and join() never writes it.
    rehearsal=official==ROOT/'临时/Wingless-Assets-20261219/library/phase02'
    if rehearsal:
        assert digest(manifest)=='75267442b2958e2815049b56b41799dc1ac34fd7a05772faf796df8a9ceb23dc'
        assert receipt['inputs'][rel(CAST)]=='a879fc83522678361410f303e39a8e91be8a597013b0ae840d66facdc66ad49d'
    else:
        assert official==Q2/'library'
        assert digest(source)=='1434045deee6f1ccad2db516058043ea3a08ea0132bc15dd2af705e8c3375fb9'
        assert digest(manifest)=='2d27d7701888ac8fd28cd4ff4b2bf3a3c1d223e6e647239a269007fe9fcd08b8'
        assert receipt['inputs'][rel(CAST)]==digest(CAST)
    for k,h in stamps.items():
        if rehearsal and k==rel(CAST):continue
        if k in receipt['inputs']:assert receipt['inputs'][k]==h,k
    approved=list(lines(APPROVED))
    keys={r['key']for r in approved}
    assert len(keys)==len(approved)==254
    assert digest(APPROVED)=='cfee0ce3d25fd08371147dd4274ac17812e016bd35e752471428e5f9cd833b7a'
    admission=list(lines(source))
    if not rehearsal or any('trial_cg_admitted'in r for r in admission):
        assert {r['key']for r in admission if r.get('trial_cg_admitted')is True}==keys
        assert not any(r.get('trial_excluded') is True and r['key']in keys for r in admission)
    base=inventory_all()
    access={k:v for k,v in composer.access_index(base,source).items()if v['key'] in keys}
    assert len(access)==len(keys)
    context,approved_layouts=load_rules(base,evidence)
    portraits=read(composer.RUNTIME/'portraits/index.json')['portraits']
    records=read(ROOT/correction['source'])['items']
    result,pack,aliases=generate(portraits,records,context,base,approved_layouts,access)
    assert projection(result,pack,aliases)==read(LOCK)['projection']
    stats=verify_permissions(approved,source,aliases,result)
    labels=apply(result,aliases,live=True)
    assert labels==read(HERE/'actor-delta.json')
    assert result==read(FOLDER/'index.json')
    assert digest(SIGN)=='9cf2e53feb499a82db31e4b7fdd366d591bbe62cc54aa1830317bb8c7dce317e'
    assert extend(result)==verify_names() and result==read(INDEX)
    assert sha((js(result)+'\n').encode())==digest(INDEX)
    assert list(lines(FOLDER/'pack.jsonl'))==pack
    origin={r['id']:r for r in lines(FOLDER/'aliases.jsonl')}
    assert origin.keys()=={r['id'] for r in aliases}
    for a in aliases:
        previous=origin[a['id']]
        assert all(previous.get(k)==a.get(k)for k in ('main_id','asset_key','gallery','geometry_key','actor')),a['id']
    assert all(digest(ROOT/k)==h for k,h in stamps.items())
    return result,pack,aliases,stats,stamps,source,evidence
def join(partial=False,check=False):
    assert not partial
    result,pack,aliases,stats,pins,source,evidence=evaluate(Q2/'library')
    files={RUNTIME_INDEX:(js(result)+'\n').encode(),HERE/'pack.jsonl':''.join(js(x)+'\n'for x in pack).encode(),
           HERE/'aliases.jsonl':''.join(js(x)+'\n'for x in aliases).encode()}
    for p,buf in files.items():pins[rel(p)]=sha(buf)
    stamp=dict(schema='wings-approved-assembly/3',stage='release',sample=False,approved=stats,
               phase03=dict(index_equal=False,search_index_equal=True,search_additions=read(DELTA)["added"],pack_equal=True,aliases_equal=files[HERE/'aliases.jsonl']==(FOLDER/'aliases.jsonl').read_bytes(),
                            updated_cg_eyes=read(STAMP)['changed_ids']),library=rel(source),visual=rel(evidence),pins=pins)
    files[HERE/'assembly.json']=(js(stamp)+'\n').encode()
    if check:
        for f,b in files.items():assert f.read_bytes()==b,f.name
    else:
        assert not (HERE/'freeze.json').exists()
        for f,b in files.items():save(f,b)
    print('release',stats['approved_ids'],'CG numbers',stats['masters'],'CG pictures',len(pack),'files',digest(RUNTIME_INDEX))
    return result,pack,aliases
if __name__=='__main__':
    assert __debug__
    import argparse
    parser=argparse.ArgumentParser()
    flags=parser.add_mutually_exclusive_group()
    flags.add_argument('--check',action='store_true')
    flags.add_argument('--rehearse',action='store_true')
    args=parser.parse_args()
    if args.rehearse:
        out,pack,aliases,stats,*_=evaluate(ROOT/'临时/Wingless-Assets-20261219/library/phase02')
        print('read-only rehearsal',stats,'portraits',len(out['portraits']),'files',len(pack))
    else:join(check=args.check)
