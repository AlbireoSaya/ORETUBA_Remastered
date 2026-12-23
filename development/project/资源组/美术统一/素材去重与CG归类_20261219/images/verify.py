"""Cross-check the published denominator, exact redirects, protections and allocation totals."""
from scope import *
from lookup import Index
from build import ORDER
import argparse

def audit(full=False):
    report=load(HERE/'summary.json')
    for path,digest in report['inputs'].items():check(sha(Path(path))==digest,path)
    frozen=HERE/'SHA256SUMS'
    if frozen.exists():
        for line in frozen.read_text(encoding='utf-8').splitlines():
            expected,path=line.split('  ',1)
            check(sha(HERE/path)==expected,path)
    idx=Index();claimed=plan()
    check(set(idx.paths)=={p.as_posix().casefold() for p in claimed},'scope mismatch')
    for path,item in claimed.items():
        row=idx.paths[path.as_posix().casefold()]
        check(row['roles']==item['roles'] and row['sha256']==item.get('expected',row['sha256']),path)
        check(idx.identify(path=path)==row['sha256'],'lookup path')
    del claimed
    physical={row['physical_id']:row for row in rows(HERE/'physical.jsonl')}
    check(len(physical)==report['physical_count'],'physical count')
    n=Counter();objects=defaultdict(set);used=set();alias_total=0
    for row in idx.paths.values():
        p=Path(row['path']);h=row['sha256'];fid=row['physical_id'];obj=idx.objects[h];meta=physical[fid]
        check(meta['bytes']==obj['bytes']==row['bytes'] and meta['sha256']==h,p)
        st=(ROOT/p).lstat()
        check(stamp(st)==(fid,row['bytes'],meta['mtime_ns'],meta['nlink'],meta['attributes']),('file identity changed',p))
        if full and fid not in used:check(sha(p)==h,('file content drift',p))
        used.add(fid);objects[h].add(fid);n[fid]+=1;alias_total+=row['bytes']
    check(used==set(physical) and set(objects)==set(idx.objects),'unmapped content')
    outside=Counter()
    for fid,meta in physical.items():
        check(n[fid]==meta['path_count'] and n[fid]+meta['outside_link_count']==meta['nlink'],fid)
        check(idx.paths[meta['canonical_path'].casefold()]['physical_id']==fid,fid)
        outside[meta['sha256']]+=int(meta['outside_link_count']>0)
    upper=0
    for h,ids in objects.items():
        obj=idx.objects[h]
        check(len(ids)==obj['physical_count'] and len(idx.aliases[h])==obj['path_count'],h)
        check(idx.identify(path=obj['canonical_path'])==h,h)
        check(obj['duplicate_bytes']==(len(ids)-1)*obj['bytes'],h)
        upper+=max(0,len(ids)-max(1,outside[h]))*obj['bytes']
    physical_total=sum(row['bytes'] for row in physical.values())
    unique=sum(row['bytes'] for row in idx.objects.values())
    measured=dict(path_count=len(idx.paths),physical_count=len(physical),object_count=len(idx.objects),
           logical_bytes=alias_total,physical_bytes=physical_total,object_bytes=unique,
           hardlink_logical_bytes=alias_total-physical_total,duplicate_bytes=physical_total-unique,
           allocation_bytes=sum(row['allocation_bytes'] for row in physical.values()),
           outside_aware_duplicate_bytes=upper)
    for key,value in measured.items():check(report[key]==value,key)
    check(len(idx.keys)==3542,'keys')
    for item in rows(HERE/'keys.jsonl'):
        check(idx.identify(key=item['key'])==idx.identify(path=item['path'])==item['sha256'],item['key'])
    for j in rows(HERE/'sources.jsonl'):check(j['sha256'] in idx.objects,'source')
    pixels=Counter();variant_totals=Counter()
    for row in rows(HERE/'variants.jsonl'):
        members=[idx.objects[h] for h in row['sha256s']]
        check(len(set(row['sha256s']))==len(members)>1,'variant identities')
        variant_totals[row['basis']]+=1
        if row['basis']=='same_rgba8':
            check(row['reuse']=='review_only','pixel redirect')
            for field in ('width','height','rgba8_sha256'):
                check(row[field] and {x[field] for x in members}=={row[field]},field)
            check(all(x['depth']==8 and x['format']=='png' and 'acTL' not in x['side_chunks'] for x in members),'depth or animation')
            same=len({(x['png_type'],x['side_sha256']) for x in members})==1
            check(same==row['matching_png_layout_and_side_chunks'],'PNG configuration')
            pixels['layout_same' if same else 'layout_or_metadata_different']+=1
        else:check(row['reuse']=='preserve_versions','cross-version rewrite')
    check(variant_totals==report['variants_by_basis'],'variant totals')
    receipts=list(rows(HERE/'archive-receipts.jsonl'))
    check(len(receipts)==198 and all((r['sha256'] in idx.objects)==r['loose_match'] for r in receipts),'receipt mismatch')
    tested=set()
    for format_name in ('png','jpeg','lag'):
        sample=next(h for h,obj in idx.objects.items() if obj['format']==format_name and (obj['physical_count']>1 or format_name=='lag'))
        tested.add(sample)
    for role in ORDER:
        tested.add(next(j['sha256'] for j in idx.paths.values() if role in j['roles']))
    # Include an existing hard link, a separate same-content copy and a key-bound alias.
    tested.add(next(h for h,o in idx.objects.items() if o['physical_count']<o['path_count']))
    tested.add(idx.identify(key='h:bg70'))
    for h in tested:
        check(idx.identify(sha256=h.upper())==h,h)
        with idx.open_verified(h) as fp:check(fp.tell()==0 and not fp.writable(),h)
    invalid=[dict(path='../not-a-path'),dict(path='X:/unknown.png'),dict(key='h:not-in-scope'),dict(sha256='a'*7),
             dict(path='irrelevant',key='h:bg70'),dict(sha256='0'*64)]
    for bad in invalid:
        try:idx.identify(**bad)
        except ValueError:pass
        else:raise AssertionError(bad)
    h=idx.identify(key='h:bg70')
    orig=idx.objects[h]['canonical_path'];other=next(k for k in tested if k!=h)
    idx.objects[h]['canonical_path']=idx.objects[other]['canonical_path']
    try:
        with idx.open_verified(h):raise AssertionError('bad representative accepted')
    except ValueError:pass
    finally:idx.objects[h]['canonical_path']=orig
    return dict(**measured,keys=len(idx.keys),variant_groups=dict(variant_totals),pixel_groups=dict(pixels),
                canonical_rehashes=len(tested),all_files_rehashed=full,
                invalid_queries_rejected=len(invalid),wrong_representative_rejected=True,
                path_identity_checks=len(idx.paths),receipt_checks=len(receipts),status='pass')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--full',action='store_true',help='额外重读所有独立实体的文件 SHA-256')
    parser.add_argument('--record',action='store_true')
    opts=parser.parse_args()
    result=audit(opts.full);print(compact(result))
    if opts.record:write_rows(HERE/'selftest.json',[result])
