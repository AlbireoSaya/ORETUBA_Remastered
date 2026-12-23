"""Read-only triage of a stage ID; checks evidence and identity paths, never opens a picture."""
from inventory import *
from check_cg import Q2, APPROVED, confirm
import argparse
LOCK=HERE/'phase01-checks.json'
def indexed(path,key='id'):
    result={}
    for r in lines(path):
        assert r[key] not in result,(path.name,r[key])
        result[r[key]]=r
    return result
def identity_check(phase=True):
    folder=HERE/'phase01' if phase else HERE
    catalog=folder/'index.json' if phase else P/'project/motion/catalog/index.json'
    assembly=read(folder/'assembly.json')
    assert assembly['stage']==('phase01' if phase else 'release') and assembly['sample'] is phase
    evidence=Q2/'visual/coverage.jsonl'
    additions=Q2/'visual/supplement_coverage.jsonl'
    coverage=P/'cg/coverage.jsonl'
    required=[catalog,folder/'pack.jsonl',folder/'aliases.jsonl',coverage,HERE/'formal-assets.jsonl',HERE/'cg.jsonl',HERE/'cg.corrections.jsonl']
    for f in required:assert digest(f)==assembly['pins'][rel(f)],f.name
    tests=confirm(not phase)
    records=read(catalog)
    aliases=indexed(folder/'aliases.jsonl')
    permitted=indexed(APPROVED,'key')
    files=indexed(folder/'pack.jsonl')
    scores=indexed(coverage)
    decisions=indexed(evidence)
    additions_by_id=indexed(additions)
    missing=indexed(HERE/'unresolved.jsonl')
    extra=indexed(HERE/'portraits.extra.jsonl')
    candidates=indexed(HERE/'cg.jsonl')
    candidates.update(indexed(HERE/'cg.corrections.jsonl'))
    admitted={k for k,r in decisions.items()if r['decision']=='ordinary' and r['preview_ok'] is True and r['kind']=='cg'}
    admitted.update(k for k,r in additions_by_id.items()if r['decision']=='ordinary')
    assert admitted=={k for k in aliases if k.startswith('cg:')}
    # The browser resolves approved rows first and explicit same-kind alias IDs second.
    direct={x['id']:x for x in records['cg']+records['portraits']}
    resolve={k:k for k in direct};search=set()
    for k,row in direct.items():
        search.update(t.lower()for t in row['aliases'])
        for a in row['alias_ids']:
            assert a not in resolve and a.split(':')[0]==k.split(':')[0]
            resolve[a]=k
    assert resolve=={k:v['main_id']for k,v in aliases.items()}
    seen={x['sha256']:x['id']for x in records['cg']}
    linked=defaultdict(set)
    for x in lines(HERE/'formal-assets.jsonl'):
        if x['kind']=='cg' and x['status']in ('admitted_rendition','approved_original_only','stage_plan','conditional_preload'):
            linked[x['source'],x['asset_key']].update(x['source']+':'+s for s in x['scenes'])
    rejected=[]
    for k,x in candidates.items():
        code=x.get('sha256')
        if k in resolve or code not in seen:continue
        row=decisions[k];main=seen[code]
        assert row['preview_ok'] is False and row['decision']=='hold' and row['basis']=='only_restricted_visits'
        assert row['sha256']==scores[k]['sha256']==code==files[main]['sha256']
        assert row['selected_source_key']==x['asset_key'] and not row['selected_unrated_visits']
        scopes=linked[x['source'],x['asset_key']]
        assert scopes and scopes.issubset(A['scenes'])
        assert row['key'] not in permitted and k not in files and k not in aliases and k not in direct
        assert not search.intersection({k.lower(),x['variant'].lower(),x['asset_key'].lower()})
        assert resolve.get(k) is None and resolve[main]==main
        rejected.append(dict(id=k,result='blocked_same_bytes',same_file_approved_id=main,sha256=code,
                             evidence_key=row['key'],basis=row['basis'],marked_scope_count=len(scopes),ordinary_scope_count=0,
                             previous_layout=scores[k]['mode'],selectable=False,packed_under_this_id=False))
    assert {x['id']for x in rejected}=={k for k,v in decisions.items()if v['basis']=='only_restricted_visits'}
    static=[]
    for x in records['cg']:
        if x['mode']!='static':continue
        code=x['id']
        r=scores[code]
        assert r['mode']=='static' and r['reason'] and x['sha256']==files[code]['sha256']==r['sha256']
        assert decisions[code]['decision']=='ordinary' and decisions[code]['kind']=='cg'
        assert decisions[code]['key'] in permitted and aliases[code]['main_id']==code
        static.append(dict(id=code,result='approved_static',sha256=x['sha256'],reason=r['reason'],selectable=True,packed_under_this_id=True))
    absent=[]
    for k,m in missing.items():
        row=extra[k]
        assert not m['standalone'] and m['manifest_reason']=='outside_product_scope' and m['possible_face_bases']==0
        assert not row['eligible'] and row['reason']=='no_verified_standalone_or_replacement' and not row.get('file') and not row.get('parts')
        assert k not in files and k not in resolve and k not in aliases
        absent.append(dict(id=k,asset_key=m['asset_key'],result='not_selected_upstream',reason=m['reason'],
                           source=m['source'],manifest_reason=m['manifest_reason'],selectable=False,packed_under_this_id=False))
    assert len(absent)==len(static)==len(rejected)==6
    paths=required+[evidence,additions,APPROVED,HERE/'unresolved.jsonl',HERE/'portraits.extra.jsonl',folder/'assembly.json',
                    P/'project/motion/gateway/catalogue.gd',P/'project/motion/actors/slot.gd',P/'project/motion/actors/drawing.gd',
                    P/'project/motion/actors/components.gd',P/'project/motion/cg/stage.gd',P/'delivery/asset_io.gd',HERE/'diagnose.py']
    report=dict(schema='wings-identity-evidence/1',stage=assembly['stage'],direct_cg=tests,approved_portraits=len(records['portraits']),
                blocked_same_bytes=sorted(rejected,key=lambda x:x['id']),not_selected_upstream=sorted(absent,key=lambda x:x['id']),
                approved_static=sorted(static,key=lambda x:x['id']),source_pins={rel(path):digest(path)for path in paths})
    return report,resolve,direct
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--release',action='store_true',help='verify release rather than phase01')
    p.add_argument('--id',help='query the exact stage ID')
    p.add_argument('--freeze-phase01',action='store_true',help='write the initial comparison once')
    a=p.parse_args()
    report,resolve,direct=identity_check(not a.release)
    if a.freeze_phase01:
        assert not a.release and not LOCK.exists()
        save(LOCK,(js(report)+'\n').encode())
    if not a.release:assert read(LOCK)==report
    else:
        baseline=read(LOCK)
        for name in ('blocked_same_bytes','not_selected_upstream','approved_static'):assert baseline[name]==report[name]
    if a.id:
        key=a.id.lower()
        special={x['id']:x for name in ('blocked_same_bytes','not_selected_upstream','approved_static')for x in report[name]}
        if key in special:print(js(special[key]))
        elif key in resolve:
            main_id=resolve[key];row=direct[main_id]
            print(js(dict(id=key,main_id=main_id,result='approved_alias'if key!=main_id else'approved_primary',
                          mode=row.get('mode','portrait'),files=[part['id'] for part in row.get('parts',[row])])))
        else:print(js(dict(id=key,result='not_selectable',lookup='disposition.jsonl' if a.release else '原始台账与复核表')))
    else:
        print(js(dict(stage=report['stage'],cg_ids=report['direct_cg']['approved_ids'],static=len(report['approved_static']),
                      blocked=len(report['blocked_same_bytes']),missing=len(report['not_selected_upstream']),phase_sha256=digest(LOCK))))
if __name__=='__main__':
    assert __debug__
    main()
