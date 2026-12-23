"""Measure the actual candidate, incoming PCK and same-revision pre-clean build."""
import argparse, collections, json
from pck40 import UID, parse, original, uid_entries, logical, overlay
from publish import DOC_SOURCE, facts
from r40paths import HERE, R10, RUNS, candidate, digest, emit, name, sha

def compare(full, clean, manifest):
    pre_path,pre_pin=candidate(full)
    final_path,final_pin=candidate(clean)
    before=json.loads((pre_path.parent/'delta.json').read_bytes())
    after=json.loads((final_path.parent/'delta.json').read_bytes())
    policy_file=HERE/(name(manifest)+'.json')
    policy=json.loads(policy_file.read_bytes())
    assert not before['removed'] and after['removed']==policy['removed'] and after['removed']
    assert policy['preclean']==pre_pin and policy['revision']==full
    assert policy['overlay']==before['overlay']==after['overlay']=={k:sha(v) for k,v in overlay([],[]).items()}
    assert before['added']==after['added'] and not any(v[k] for v in (before,after) for k in ('includes','excludes'))
    assert before['builder']==after['builder']==digest(HERE/'pck40.py')
    assert set(after['changed'])-set(before['changed'])=={UID}
    assert all(after['changed'][k]==v for k,v in before['changed'].items())
    baseline=original()[1]
    old=parse(pre_path.read_bytes())
    new=parse(final_path.read_bytes())
    deleted=set(after['removed'])
    assert new.keys()==old.keys()-deleted
    assert all(old[k]==v for k,v in new.items() if k!=UID)
    assert sum(len(old[k]) for k in deleted)==policy['raw_bytes']
    gone={logical(k) for k in deleted}
    assert uid_entries(new[UID])==[r for r in uid_entries(old[UID]) if r[1] not in gone]
    assert all(new[k]==baseline[k] for k in new.keys()&baseline.keys()-after['changed'].keys())
    stats={k:{**facts(path),'items':count} for k,path,count in (
            ('r10',R10,len(baseline)),('preclean',pre_path,len(old)),('candidate',final_path,len(new)))}
    saved={k:{field:stats[k][field]-stats['candidate'][field] for field in ('bytes','allocated','items')}
           for k in ('r10','preclean')}
    report={'inputs':stats,'manifest':policy_file.name,'manifest_sha256':digest(policy_file),'doc':facts(DOC_SOURCE),
            'saved':saved,'overlay':len(policy['overlay']),'changed':len(after['changed']),'added':len(after['added']),
            'unchanged':after['unchanged'],'removed':len(deleted),'removed_payload_bytes':policy['raw_bytes'],
            'removed_uids':len(after['uid_removed']),'uid_bytes':len(old[UID])-len(new[UID]),
            'unchanged_after_cleanup_excluding_uid':len(new)-1,'groups':policy['groups'],
            'verified_indices':{k:digest(p.parent/'delta.json') for k,p in ((full,pre_path),(clean,final_path))}}
    emit(final_path.parent/'compare.json',report)
    print(json.dumps({k:v for k,v in report.items() if k not in ('groups','verified_indices')},ensure_ascii=False))

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('preclean')
    cli.add_argument('clean')
    cli.add_argument('manifest')
    args=cli.parse_args()
    compare(args.preclean,args.clean,args.manifest)

