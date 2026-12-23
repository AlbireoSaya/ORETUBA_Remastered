"""Run original read-only story/route/stage validators and a delta-aware package check."""
from pathlib import Path
import argparse, json, struct, sys, time, traceback
from r40paths import BASE, ENGINE, GAME, HERE, PACK, PIN, R10, ROOT, RUNS, TASK, candidate, digest, emit, sha
sys.path.insert(0,str(ENGINE/'agent-checks'))
import desktop

def records(data):
    # Directory reader for package.inspect. Block bounds and padding are independently
    # validated by pck40.parse before calling the original agent-checks MD5/preload scan.
    index=struct.unpack_from('<Q',data,32)[0]
    pos=index+4
    entries={}
    for _ in range(struct.unpack_from('<I',data,index)[0]):
        n=struct.unpack_from('<I',data,pos)[0]
        key=data[pos+4:pos+4+n].rstrip(b'\0').decode()
        pos+=4+n
        off,size,md5,flags=struct.unpack_from('<QQ16sI',data,pos)
        assert not flags and key not in entries
        entries[key]=(112+off,pos+8,size,md5)
        pos+=36
    assert pos==len(data)
    return entries

def check_pack(check, label, installed):
    from pck40 import parse, original, overlay, verify_refs, UID, uid_entries, logical
    from retire import check_refs, verify_dynamic, mapper
    from package import inspect
    pack,pin=candidate(label)
    manifest=json.loads((pack.parent/'delta.json').read_bytes())
    assert manifest['base']==PIN and manifest['builder']==digest(HERE/'pck40.py')
    file=GAME/PACK if installed else pack
    assert digest(file)==pin
    assert not R10.samefile(file) and not R10.samefile(GAME/PACK)
    for key,expected in BASE.items():
        if key!=PACK and key!='成品说明.md':
            assert digest(GAME/key)==expected,key
    if not installed:
        assert digest(GAME/PACK)==PIN
    for name in ('licenses','formal_data','prelude-source','np-media','成品说明.md'):
        assert (GAME/name).resolve(strict=True)==GAME/name
    for name in ('probe.gd','r40_probe.gd','trace.gd','private_boot.tscn'):
        assert not (GAME/name).exists()
    data=file.read_bytes()
    members=parse(data)
    assert len(members)==manifest['items'] and len(data)==manifest['bytes']
    old=original()[1]
    assert check.pins['delta']['pck']==PIN
    for k,row in check.pins['delta']['changed'].items():
        assert sha(old[k])==row['after'] and digest(check.overlay/k)==row['after']
    stats=inspect(check,file,records(data),False)
    assert stats=={k:sha(v) for k,v in members.items()}
    overlays=overlay([],[])
    assert {k:sha(v) for k,v in overlays.items()}==manifest['overlay']
    updates,deleted=set(overlays),set(manifest['removed'])
    assert members.keys()==(old.keys()|updates)-deleted and not updates&deleted
    assert set(manifest['added'])==updates-old.keys()
    assert all(members[k]==v for k,v in overlays.items())
    assert all(members[k]==old[k] for k in members.keys()-updates-{UID})
    assert all(sha(old[k])==rule['sha256'] for k,rule in manifest['removed'].items())
    expected_uids=[row for row in uid_entries(old[UID]) if row[1] not in {logical(k) for k in deleted}]
    assert uid_entries(members[UID])==expected_uids
    assert {k for k in members.keys()&old.keys() if members[k]!=old[k]}==set(manifest['changed'])
    assert sum(members[k]==old[k] for k in members.keys()&old.keys())==manifest['unchanged']
    assert all(members[k]==old[k] for k in old if k.startswith('formal/np_r10_data/'))
    assert verify_refs(members)==manifest['references']
    assert not check_refs({**members,UID:old[UID]},deleted)
    mapping=mapper(members)
    dynamic=verify_dynamic(members)
    assert digest(file)==pin
    check.counts.update(pck=pin,bytes=len(data),changed=len(manifest['changed']),added=len(manifest['added']),
                        removed=len(deleted),unchanged=manifest['unchanged'],uid_count=len(expected_uids),
                        imported_and_exported=len(mapping),dynamic_paths=len(dynamic),r10_backend=len(check.pins['delta']['changed']))

def inside(folder, label, installed):
    from wingcheck import Check, restrict_writes
    assert folder.parent==RUNS/'checks' and folder.resolve(strict=True)==folder
    restrict_writes(folder)
    result={'desktop':desktop.private(),'revision':label,'installed':installed,'problems':[]}
    start=time.monotonic()
    try:
        from story import Catalog, corpus, manuscript, scripts
        from links import routes, stage
        c=Check()
        result.update(problems=c.problems,counts=c.counts)
        check_pack(c,label,installed)
        corpus(c)
        catalog=Catalog()
        manuscript(c,catalog)
        scripts(c,catalog)
        routes(c,catalog)
        stage(c,catalog)
        result['sources']={p.name:digest(p) for p in (ENGINE/'agent-checks').glob('*.py')}
        result['runner']=digest(HERE/'recheck.py')
    except Exception as exc:
        result['problems'].append({'type':type(exc).__name__,'detail':str(exc)[:320],
                                  'trace':[Path(t.filename).name+':'+str(t.lineno) for t in traceback.extract_tb(exc.__traceback__)]})
    result['summary']={'issues':len(result['problems']),'seconds':round(time.monotonic()-start,2)}
    emit(folder/'report.json',result)
    return int(bool(result['problems']))

if __name__=='__main__':
    desktop.RUNS=RUNS/'checks'
    if len(sys.argv)>2 and sys.argv[2]=='worker':
        sys.exit(inside(Path(sys.argv[1]),sys.argv[3],sys.argv[4]=='True'))
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('label')
    cli.add_argument('--installed',action='store_true')
    args=cli.parse_args()
    desktop.RUNS.mkdir(exist_ok=True)
    sys.exit(desktop.launch(HERE/'recheck.py',['worker',args.label,str(args.installed)]))
