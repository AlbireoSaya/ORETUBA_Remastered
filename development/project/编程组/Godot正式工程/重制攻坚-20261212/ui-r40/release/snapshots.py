"""Keep exact exploratory PCK reconstruction data without repeated base packs."""
import argparse, io, json, re, zipfile
from pck40 import encode, original, parse, overlay
from r40paths import GAME, HERE, PACK, PIN, R10, RUNS, candidate, digest, emit, name, sha

def location(batch):
    return RUNS/(name(batch)+'-overlays.zip')

def manifest(label):
    assert re.fullmatch(r'a[0-9]{2,3}',label)
    folder=RUNS/label
    assert folder.resolve(strict=True)==folder
    meta=json.loads((folder/'delta.json').read_bytes())
    assert meta['base']==PIN and not meta['removed'] and not meta['uid_removed']
    return meta

def render(head,old,meta,source):
    contents={**old}
    for k,h in meta['overlay'].items():
        item=source(h)
        assert sha(item)==h
        contents[k]=item
    result=encode(head,contents)
    assert len(result)==meta['bytes'] and sha(result)==meta['pck']
    return result

def restore(batch,label,new_label):
    target=RUNS/name(new_label)
    assert not target.exists() and new_label.startswith('replica-')
    head,old=original()
    with zipfile.ZipFile(location(batch)) as z:
        refs=json.loads(z.read('index.json'))
        meta=manifest(label)
        assert refs[label]==digest(RUNS/label/'delta.json')
        contents=render(head,old,meta,z.read)
    target.mkdir()
    with (target/PACK).open('xb') as stream:
        stream.write(contents)
    emit(target/'delta.json',meta)
    assert candidate(new_label)[1]==meta['pck']
    print(new_label,meta['pck'])

def archive(batch,labels):
    head,old=original()
    labels=sorted(set(labels))
    assert len(labels)>0
    dest=location(batch)
    assert not dest.exists()
    stored=set()
    idx={}
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for label in labels:
            meta=manifest(label)
            path,pin=candidate(label)
            idx[label]=digest(path.parent/'delta.json')
            current=parse(path.read_bytes())
            for k,h in meta['overlay'].items():
                assert sha(current[k])==h
                if h not in stored:
                    stored.add(h)
                    z.writestr(h,current[k])
        z.writestr('index.json',json.dumps(idx,sort_keys=True))
    report={'archive':dest.name,'archive_sha256':digest(dest),'bytes':dest.stat().st_size,
            'baseline':PIN,'distinct_members':len(stored),'revisions':{}}
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        for label in labels:
            meta=manifest(label)
            render(head,old,meta,z.read)
            report['revisions'][label]={'delta_sha256':idx[label],'pck':meta['pck'],'bytes':meta['bytes']}
    emit(dest.with_suffix('.json'),report)
    print(batch,len(labels),report['bytes'],len(stored),'reconstructed and matched')

def reclaim(batch,labels):
    from publish import facts
    dest=location(batch)
    approved=json.loads(dest.with_suffix('.json').read_bytes())
    assert dest.resolve(strict=True)==dest and digest(dest)==approved['archive_sha256']
    assert approved['baseline']==PIN and set(labels)==approved['revisions'].keys() and len(labels)==len(set(labels))
    head,old=original()
    inputs={}
    report={'archive_sha256':digest(dest),'retained_archive_allocation':facts(dest)['allocated'],'removed':{}}
    assert not (RUNS/'host'/PACK).exists() and RUNS.resolve(strict=True)==RUNS
    with zipfile.ZipFile(dest) as z:
        for label in labels:
            meta=manifest(label)
            expected=approved['revisions'][label]
            path,pin=candidate(label)
            assert digest(path.parent/'delta.json')==expected['delta_sha256'] and pin==expected['pck']
            assert not path.samefile(R10) and not path.samefile(GAME/PACK)
            assert path==RUNS/label/'Wingless.pck' and path.stat().st_nlink==1
            assert render(head,old,meta,z.read)==path.read_bytes()
            inputs[path]=facts(path)
    receipt=dest.with_suffix('.reclaimed.json')
    assert not receipt.exists()
    for path,identity in inputs.items():
        assert path.resolve(strict=True)==path and path.parent.parent==RUNS and facts(path)==identity
        path.unlink()
        assert not path.exists()
        report['removed'][path.parent.name]=identity
    report['allocated_recovered']=sum(x['allocated'] for x in inputs.values())
    emit(receipt,report)
    print('reclaimed exploratory PCK allocation',report['allocated_recovered'])

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('command',choices=['archive','restore','reclaim'])
    cli.add_argument('batch')
    cli.add_argument('labels',nargs='+')
    args=cli.parse_args()
    if args.command=='restore':
        restore(args.batch,*args.labels)
    elif args.command=='archive':
        archive(args.batch,args.labels)
    else:
        reclaim(args.batch,args.labels)

