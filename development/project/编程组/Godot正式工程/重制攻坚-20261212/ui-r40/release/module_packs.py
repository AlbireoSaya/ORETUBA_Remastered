"""Archive and verify the 23 r40 headless overlays. No filesystem discovery during removal."""
from datetime import datetime
import argparse, hashlib, json, stat, struct, zipfile
from publish import facts
from r40paths import RUNS, ROOT, name, emit, digest, sha

BASE=RUNS.parent
ARCHIVE=RUNS/'module-packs.zip'
INDEX=RUNS/'module-packs.json'
RECEIPT=RUNS/'module-packs.reclaimed.json'
ITEMS=('reading/check.pck','collection/check.pck','collection/gallery-test.pck',
       'routes/delta.pck','options/delta.pck',
       *('routes/checks-20261218-'+k+'/overlay.pck' for k in (
           '041227-131','041237-262','042021-281','042246-912','042329-905','042335-184')),
       *('options/module-20261218-'+k+'/delta.pck' for k in (
           '035948027','040219903','040444028','040449119','040559794','040926220','040937024',
           '041103621','041251439','041513073','041848718','041934512')))
assert len(set(ITEMS))==len(ITEMS)==23

def target(relative):
    assert relative in ITEMS
    file=ROOT
    for part in ('临时','r40native',*relative.split('/')):
        file=file/part
        metadata=file.lstat()
        assert not metadata.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
    assert file==BASE/relative and file.resolve(strict=True)==file and stat.S_ISREG(metadata.st_mode)
    assert metadata.st_nlink==1 and file.suffix=='.pck'
    created=datetime.fromtimestamp(metadata.st_birthtime if hasattr(metadata,'st_birthtime') else metadata.st_ctime)
    assert datetime(2026,12,18,3,30)<created<datetime(2026,12,18,4,29)
    return file

def segments(d):
    assert d[:4]==b'GDPC' and struct.unpack_from('<5I',d,4)==(4,4,7,2,2)
    start,index=struct.unpack_from('<QQ',d,24)
    assert start==128 and start<index<len(d)
    count=struct.unpack_from('<I',d,index)[0]
    assert 1<=count<=100
    pos=index+4
    paths=set()
    for _ in range(count):
        k=struct.unpack_from('<I',d,pos)[0]
        text=d[pos+4:pos+4+k].rstrip(b'\0').decode()
        assert text and text not in paths
        paths.add(text)
        pos+=4+k
        off,size,checksum,flags=struct.unpack_from('<QQ16sI',d,pos)
        pos+=36
        assert not flags and size>0 and start+off+size<=index
        content=d[start+off:start+off+size]
        assert hashlib.md5(content).digest()==checksum
        yield start+off,content
    assert pos==len(d)

def recover(store,entry):
    d=bytearray(store.read(entry['template']))
    for offset,key in entry['ranges']:
        payload=store.read(key)
        assert sha(payload)==key and not any(d[offset:offset+len(payload)])
        d[offset:offset+len(payload)]=payload
    assert sha(d)==entry['file']['sha256'] and len(d)==entry['file']['bytes']
    assert len(list(segments(d)))==len(entry['ranges'])
    return bytes(d)

def archive():
    assert not INDEX.exists() and ARCHIVE.parent.resolve(strict=True)==RUNS
    table={}
    contents=set()
    with zipfile.ZipFile(ARCHIVE,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as store:
        def add(data):
            key=sha(data)
            if key not in contents:
                store.writestr(key,data)
                contents.add(key)
            return key
        for relative in ITEMS:
            file=target(relative)
            source=file.read_bytes()
            partial=bytearray(source)
            ranges=[]
            for start,block in segments(source):
                ranges.append((start,add(block)))
                partial[start:start+len(block)]=bytes(len(block))
            table[relative]={'file':facts(file),'template':add(partial),'ranges':ranges}
        store.writestr('index.json',json.dumps(table,sort_keys=True))
    with zipfile.ZipFile(ARCHIVE) as store:
        assert store.testzip() is None
        for relative,entry in table.items():
            assert recover(store,entry)==target(relative).read_bytes()
    report={'archive':facts(ARCHIVE),'files':table,'unique_records':len(contents),
            'original_bytes':sum(v['file']['bytes'] for v in table.values()),
            'original_allocation':sum(v['file']['allocated'] for v in table.values())}
    emit(INDEX,report)
    print(len(table),len(contents),report['archive'],report['original_bytes'],report['original_allocation'])

def validate():
    report=json.loads(INDEX.read_bytes())
    assert ARCHIVE.resolve(strict=True)==ARCHIVE and facts(ARCHIVE)==report['archive']
    with zipfile.ZipFile(ARCHIVE) as store:
        assert json.loads(store.read('index.json'))==report['files']
        assert set(ITEMS)==set(report['files'])
        for relative in ITEMS:
            row=report['files'][relative]
            file=target(relative)
            assert facts(file)==row['file'] and recover(store,row)==file.read_bytes()
    return report

def restore(relative,replica):
    assert relative in ITEMS
    assert name(replica).startswith('replica-')
    report=json.loads(INDEX.read_bytes())
    assert facts(ARCHIVE)==report['archive']
    with zipfile.ZipFile(ARCHIVE) as store:
        content=recover(store,report['files'][relative])
    output=RUNS/(replica+'.pck')
    with output.open('xb') as f:
        f.write(content)
    assert digest(output)==sha(content)
    print(output,digest(output))

def reclaim():
    assert not RECEIPT.exists()
    report=validate()
    removed={}
    for relative in ITEMS:
        p=target(relative)
        assert facts(p)==report['files'][relative]['file']
        p.unlink()
        assert not p.exists()
        removed[relative]=report['files'][relative]['file']
    data={'archive':report['archive'],'index_sha256':digest(INDEX),'removed':removed,
          'removed_bytes':sum(r['bytes'] for r in removed.values()),
          'removed_allocation':sum(r['allocated'] for r in removed.values())}
    emit(RECEIPT,data)
    print(len(removed),data['removed_bytes'],data['removed_allocation'])

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action',choices=['archive','verify','reclaim','restore'])
    cli.add_argument('args',nargs='*')
    args=cli.parse_args()
    if args.action=='archive':archive()
    elif args.action=='verify':validate()
    elif args.action=='reclaim':reclaim()
    elif args.action=='restore':restore(*args.args)

