"""Confirm phase and final admissions against the actual signed CG rows, also covering all aliases."""
from compose import *
from collections import Counter

def compare(production=True):
    admission=Q/'library/cg-admission.jsonl'
    keyset={row['key']:row for row in lines(admission)}
    assert len(keyset)==len(lines(admission))
    first=read(T/'phase01-approved.json')
    assert keyset.keys()==first['keys'].keys()
    result={'registered_keys':len(keyset),'admission_sha':sha(admission),'phases':{}}
    targets=[('phase01',EARLY,PHASE/'index.json',PHASE)]
    for tag in ('phase02','phase03'):
        other=P/'catalog'/tag
        if (other/'index.json').exists():
            targets.append((tag,EARLY.parent.parent/'phase02/entries.jsonl',other/'index.json',other))
    if production:
        targets.append(('formal',LIBRARY,P/'project/motion/catalog/index.json',P/'catalog'))
    for stage,lib,index,files in targets:
        previous=first['keys']
        current={row['key']:row for row in lines(lib) if row['key'] in keyset}
        assert current.keys()==keyset.keys()
        for k,row in current.items():
            assert all(key in row and row[key]==value for key,value in keyset[k].items()),k
            assert row['kind']=='cg' and row['preview_ok'] and not row['review']
        changed=Counter(key for k,item in current.items() for key in item.keys()|previous[k].keys() if item.get(key)!=previous[k].get(key))
        original=read(PHASE/'index.json')
        actual=read(index)
        assert actual['portraits']==original['portraits'] and actual['schema']==original['schema']
        base={item['id']:item for item in original['cg']}
        latest={item['id']:item for item in actual['cg']}
        assert base.keys()==latest.keys()
        diff={k:sorted({a for a in base[k].keys()|latest[k].keys() if base[k].get(a)!=latest[k].get(a)}) for k in base if base[k]!=latest[k]}
        assert all(set(d)<=set(['actor','people','aliases']) for d in diff.values()),diff
        assert lines(files/'pack.jsonl')==lines(PHASE/'pack.jsonl')
        if stage=='formal':
            assert not read(files/'assembly.json')['sample']
            assert sha(index)==sha(PROJ/'motion/catalog/index.json')
        else:
            approved=read(T/(stage+'-approved.json')) if (T/(stage+'-approved.json')).is_file() else None
            if approved:
                assert approved['keys']==current
                assert all(approved['inputs'][row.relative_to(R).as_posix()]==sha(row) for row in (index,lib,files/'pack.jsonl',files/'aliases.jsonl'))
        result['phases'][stage]=dict(library=sha(lib),index=sha(index),pack=sha(files/'pack.jsonl'),aliases=sha(files/'aliases.jsonl'),
            admission_rows=len(current),all_registered_fields_equal=True,other_library_fields=changed,metadata_changes=diff)
    return result

if __name__=='__main__':print(str(compare('--test' not in sys.argv))[:1100])

