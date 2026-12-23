"""The only external payload is a byte-for-byte PNG library with a fixed 40-byte identity."""
from compose import *

def verify(path,table):
    assert physical(path) and path.stat().st_size==table['bytes']
    seen=set()
    ordered=sorted((int(entry[0]),uri,entry) for uri,entry in table['items'].items() if not entry[4])
    with path.open('rb') as f:
        assert f.read(8)==b'AWINGS01' and f.read(32).hex()==table['identity']
        for position,key,entry in ordered:
            assert position==f.tell() and key not in seen
            seen.add(key)
            b=f.read(entry[1])
            assert len(b)==entry[1] and key==f'res://motion/assets/{hashlib.sha256(b).hexdigest()}.blob'
            assert b[:8]==b'\x89PNG\r\n\x1a\n' and list(struct.unpack('>II',b[16:24]))==entry[2:4]
        assert not f.read(1)
    return len(seen)

def body_hash(file,limit):
    assert 40<limit<=file.stat().st_size
    digest=hashlib.sha256()
    with file.open('rb') as source:
        source.seek(40)
        while source.tell()<limit:
            digest.update(source.read(min(2**20,limit-source.tell())))
    return digest.hexdigest()

def stream(out,entries,sources):
    for key,entry in sorted(entries.items(),key=lambda p:p[1][0]):
        if entry[4] or entry[0]<out.tell():continue
        assert entry[0]==out.tell(),key
        p=Path(sources['paths'][key])
        assert permitted(p,Path(key).stem)
        data=p.read_bytes()
        assert len(data)==entry[1] and key==f'res://motion/assets/{hashlib.sha256(data).hexdigest()}.blob'
        out.write(data)

def build(tag):
    assert re.fullmatch('[a-z0-9_-]{1,40}',tag)
    verify_base()
    composition=read(T/'composition.json')
    portrait_only=tag=='portraits' and composition['cg']==0 and composition['portraits']==1667
    assert portrait_only or (composition.get('provisional') is False and composition['cg']>0)
    table=read(PROJ/'motion/asset_map.json')
    sources=read(T/'dev-inputs.json')
    assert hashlib.sha256(obj(table['items'])).hexdigest()==table['identity']==sources['identity']
    folder=T/'Windows'
    folder.mkdir(exist_ok=True)
    assert folder.resolve()==folder and not list(folder.glob('*.exe'))
    dest=folder/'AsukaMotion.assets'
    mib=1024**2
    n=table['bytes']
    free=shutil.disk_usage(T).free
    plan=dict(identity=table['identity'],keys=len(table['items']),png_files=len(sources['paths']),archive_bytes=n,
        share_original=len(table['items'])-len(sources['paths']),drive_free=free,additional_working_bytes=192*mib,
        peak_additional_bytes=n+192*mib,raw_bytes=n-40)
    assert free>plan['peak_additional_bytes']+1024*mib
    dump(T/(tag+'-space.json'),plan)
    print('Size check',plan,flush=True)
    prefix=None
    if dest.exists():
        assert physical(dest) and dest.stat().st_nlink==1
        with dest.open('rb') as f:header=f.read(40)
        if header!=b'AWINGS01'+bytes.fromhex(table['identity']):
            receipt=read(T/'active-assets.json')
            assert dest.stat().st_size==receipt['archive_bytes'] and sha(dest)==receipt['sha256']
            if receipt['tag'].startswith('pilot'):
                old=T/(receipt['tag']+'-sample.dat')
                assert not old.exists() and old.resolve().parent==T
                dest.rename(old)
            else:
                assert receipt['tag']=='portraits' and not portrait_only and receipt['archive_bytes']<n
                prefix=read(T/'portrait-map.json')
                assert header==b'AWINGS01'+bytes.fromhex(prefix['identity'])
                assert verify(dest,prefix)==receipt['png_files']
                assert all(table['items'][k]==v for k,v in prefix['items'].items())
                assert body_hash(dest,prefix['bytes'])==receipt['body']
                plan.update(preserved=prefix['bytes']-40,prefix=receipt['body'],previous_identity=prefix['identity'],
                    peak_additional_bytes=n-prefix['bytes']+192*mib)
                with dest.open('r+b') as out:
                    try:
                        out.seek(prefix['bytes'])
                        stream(out,table['items'],sources)
                        assert out.tell()==n
                        out.seek(8)
                        out.write(bytes.fromhex(table['identity']))
                        out.flush()
                        os.fsync(out.fileno())
                        assert verify(dest,table)==plan['png_files']
                        assert body_hash(dest,prefix['bytes'])==receipt['body']
                    except BaseException:
                        # Only undo our own failed append in the non-runnable working archive.
                        out.truncate(prefix['bytes'])
                        out.seek(0)
                        out.write(header)
                        raise
    if not dest.exists():
        partial=T/(tag+'.inprogress')
        with partial.open('xb') as out:
            out.write(b'AWINGS01'+bytes.fromhex(table['identity']))
            stream(out,table['items'],sources)
        assert verify(partial,table)==plan['png_files']
        partial.rename(dest)
    elif prefix is None:assert verify(dest,table)==plan['png_files']
    if portrait_only:
        assert not (T/'portrait-map.json').exists()
        dump(T/'portrait-map.json',table)
        plan.update(body=body_hash(dest,n))
    elif prefix:
        digest=hashlib.sha256()
        with dest.open('rb') as f:
            f.seek(prefix['bytes'])
            for block in iter(lambda:f.read(2**20),b''):digest.update(block)
        plan.update(appended=n-prefix['bytes'],cg_body=digest.hexdigest())
    plan.update(sha256=sha(dest),tag=tag)
    dump(T/(tag+'-artifact.json'),plan)
    dump(T/'active-assets.json',plan)
    print('Verified',plan['png_files'],plan['sha256'])
if __name__=='__main__':build(sys.argv[1])

