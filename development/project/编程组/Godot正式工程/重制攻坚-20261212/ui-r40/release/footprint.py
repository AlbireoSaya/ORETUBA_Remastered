"""Measure regular-file NTFS allocation in this task's temporary workspace, without following redirects."""
import argparse, collections, json, os, stat
from publish import allocation, facts, DOC_BACKUP
from r40paths import RUNS, PACK, R10, GAME, HERE, ROOT, name, emit

def measure(root):
    assert root.resolve(strict=True)==root and root.is_relative_to(ROOT)
    links={}
    entries=collections.defaultdict(list)
    def walk(folder):
        for p in folder.iterdir():
            meta=p.lstat()
            if meta.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                links[str(p.relative_to(root))]='skipped'
            elif p.is_dir():
                walk(p)
            elif p.is_file():
                assert p.resolve(strict=True)==p
                entries[meta.st_dev,meta.st_ino].append((p,meta))
            else:
                raise RuntimeError('Unknown file type')
    walk(root)
    costs=collections.defaultdict(lambda:{'logical':0,'allocated':0,'files':0,'records':0})
    top=collections.defaultdict(lambda:{'logical':0,'allocated':0,'files':0,'records':0})
    for matches in entries.values():
        p,meta=matches[0]
        assert len(matches)<=meta.st_nlink
        first=p.relative_to(root).parts[0]
        if len(matches)<meta.st_nlink:
            category='shared_hardlinks'
        elif p.name==PACK:
            category='candidate_pcks'
        elif p.name.endswith('-overlays.zip') or p.name=='module-packs.zip':
            category='reconstruction_deltas'
        elif first=='host' or p.parent==RUNS/'host':
            category='reusable_host'
        elif p.suffix.lower() in {'.jpg','.png'} and 'roaming' not in p.relative_to(root).parts:
            category='screenshots'
        elif 'roaming' in p.relative_to(root).parts:
            category='private_profiles'
        else:
            category='other_evidence'
        amount=allocation(p)
        rows=[costs[category]]
        if category!='shared_hardlinks':
            rows.append(top[first if len(p.relative_to(root).parts)>1 else 'root'])
        for cost in rows:
            cost['logical']+=meta.st_size
            cost['allocated']+=amount
            cost['files']+=len(matches)
            cost['records']+=1
    totals={k:sum(row[k] for tag,row in costs.items() if tag!='shared_hardlinks')
            for k in ('logical','allocated','files','records')}
    assert totals=={k:sum(row[k] for row in top.values()) for k in totals}
    return {'scope':str(root.relative_to(ROOT)), 'private_files':totals,'classes':dict(costs),
            'owner':dict(top) if root==RUNS.parent else {},'ignored_redirects':links}

def report(label):
    assert not (RUNS/'host'/PACK).exists()
    reclaimed={}
    for file in RUNS.glob('*-overlays.reclaimed.json'):
        snapshot=json.loads(file.read_bytes())
        assert snapshot['allocated_recovered']==sum(v['allocated'] for v in snapshot['removed'].values())
        assert not set(reclaimed)&set(snapshot['removed'])
        reclaimed.update(snapshot['removed'])
    modules=json.loads((RUNS/'module-packs.reclaimed.json').read_bytes())
    assert all(not (RUNS.parent/path).exists() for path in modules['removed'])
    assert all(not (RUNS/key/PACK).exists() for key in reclaimed)
    result={'temporary':measure(RUNS),'all_temporary':measure(RUNS.parent),'tools':measure(HERE),
            'removed_module_packs':{'count':len(modules['removed']),'logical':modules['removed_bytes'],
                                    'allocated':modules['removed_allocation']},
            'removed_exploratory':{
                'count':len(reclaimed),'logical':sum(row['bytes'] for row in reclaimed.values()),
                'allocated':sum(row['allocated'] for row in reclaimed.values())},
            'r10_preexisting':facts(R10),'document_backup':facts(DOC_BACKUP) if DOC_BACKUP.is_file() else None,
            'current_game_pck':facts(GAME/PACK)}
    result['allocated_recovered']=result['removed_module_packs']['allocated']+result['removed_exploratory']['allocated']
    result['allocated_recovered_less_archives']=(result['allocated_recovered']
            -result['temporary']['classes']['reconstruction_deltas']['allocated'])
    emit(RUNS/(name(label)+'-footprint.json'),result)
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('label')
    report(cli.parse_args().label)

