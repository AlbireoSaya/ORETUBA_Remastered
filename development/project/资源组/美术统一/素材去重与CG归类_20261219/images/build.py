"""Emit row-oriented objects, aliases, physical identities and source metadata."""
from evidence import *
import argparse
ORDER=('art_current','hd','screen_patch','unified_original','delivery_wide','delivery',
       'dev_r05','pair_r25','native_fallback','gallery','product_plan','product',
       'approved_texture','approved_base','approved_composite','patch_inputs','current_origin')
def sort_key(pathrow):
    path=pathrow['path']
    return (min(ORDER.index(r) for r in pathrow['roles']),path.casefold(),path)
def emit(out):
    check(not load(T/'probe-status.json')['errors'],'resolve all inventory errors first')
    probes={row['physical_id']:row for row in rows(T/'physical-probes.jsonl')}
    path_rows=list(rows(T/'path-probes.jsonl'))
    by_path={Path(r['path']):probes[r['physical_id']] for r in path_rows}
    check(len(path_rows)==len(by_path),'Windows path alias collision')
    seen=defaultdict(list);h_by_fid=defaultdict(set);group=defaultdict(list)
    content={}
    for item in path_rows:
        fid=item['physical_id']
        physical=probes[fid]
        h=physical['sha256']
        check(item.get('expected',h)==h,item['path'])
        check(content.setdefault(h,physical)['bytes']==physical['bytes'],h)
        h_by_fid[h].add(fid)
        group[h].append(item)
        seen[fid].append(item)
    check(set(probes)==set(seen),'stale probe journal')
    keys=defaultdict(list)
    for row in rows(HERE/'keys.jsonl'):
        check(row['sha256']==by_path[Path(row['path'])]['sha256'],row['key'])
        keys[row['path']].append(row['key'])
    meta_rows,variants,sources,archived,metrics=evidence(content,by_path)
    physical_rows=[]
    for fid,items in sorted(seen.items()):
        p=probes[fid]
        check(p['nlink']>=len(items),fid)
        physical_rows.append({k:p[k] for k in ('physical_id','sha256','bytes','allocation_bytes',
            'nlink','mtime_ns','attributes','compressed_size_api_bytes')} | dict(
            path_count=len(items),canonical_path=min(items,key=sort_key)['path'],
            outside_link_count=p['nlink']-len(items),
            sparse=bool(p['attributes']&stat.FILE_ATTRIBUTE_SPARSE_FILE),
            compressed=bool(p['attributes']&stat.FILE_ATTRIBUTE_COMPRESSED)))
    objects=[];aliases=[];caps=Counter();roles=defaultdict(list)
    fields=('physical_id','mtime_ns','attributes','nlink','compressed_size_api_bytes','allocation_bytes')
    for h,items in sorted(group.items()):
        ordered=sorted(items,key=sort_key)
        canonical=ordered[0]['path'];ids=h_by_fid[h]
        p=content[h];e=meta_rows[h]
        independent_bytes=len(ids)*p['bytes']
        outlinks=[fid for fid in ids if probes[fid]['nlink']>len(seen[fid])]
        allocated=sum(probes[fid]['allocation_bytes'] for fid in ids)
        removable=max(0,len(ids)-max(1,len(outlinks)))
        caps['outside_aware_duplicate_bytes']+=removable*p['bytes']
        caps['outside_aware_duplicate_files']+=removable
        if len(ids)>1:
            caps['duplicate_physical_objects']+=1
            caps['duplicate_allocation_upper_bound']+=allocated-min(probes[fid]['allocation_bytes'] for fid in ids)
        obj={k:v for k,v in p.items() if k not in fields}
        obj.update(canonical_path=canonical,path_count=len(items),physical_count=len(ids),
                   duplicate_bytes=independent_bytes-p['bytes'],outside_linked_physical_count=len(outlinks),
                   rgba8_sha256=next(iter(e['pixels'])) if e['pixels'] and p['format']=='png' else None,
                   pixel_evidence=sorted(e['proof']) if p['format']=='png' else [],
                   source_key_count=len(e['native']),dev_geometry_count=len(e['uses']),
                   art_geometry_count=len(e['geom']),roles=sorted({r for item in items for r in item['roles']}))
        objects.append(obj)
        for item in ordered:
            path=item['path'];fid=item['physical_id']
            rec=dict(path=path,sha256=h,bytes=p['bytes'],physical_id=fid,role=item['roles'][0],
                     roles=item['roles'],keys=keys.get(path,[]))
            aliases.append(rec)
            for role in rec['roles']:roles[role].append(rec)
    n=len(aliases)
    total=sum(row['bytes'] for row in aliases)
    independent=sum(p['bytes'] for p in physical_rows)
    unique=sum(row['bytes'] for row in objects)
    summary=dict(schema='wingless-image-content/1',path_count=n,physical_count=len(physical_rows),
        object_count=len(objects),logical_bytes=total,physical_bytes=independent,object_bytes=unique,
        allocation_bytes=sum(row['allocation_bytes'] for row in physical_rows),
        hardlink_alias_count=n-len(physical_rows),hardlink_logical_bytes=total-independent,
        duplicate_bytes=independent-unique,alias_logical_difference_bytes=total-unique,
        reclaimed_bytes=0,copied_media_bytes=0,deleted_paths=0,created_links=0,
        sparse_files=sum(p['sparse'] for p in physical_rows),compressed_files=sum(p['compressed'] for p in physical_rows),
        outside_linked_physical_count=sum(bool(p['outside_link_count']) for p in physical_rows),
        repeated_path_objects=sum(o['path_count']>1 for o in objects),
        content_formats=dict(Counter(o['format'] for o in objects)),
        variants_by_basis=dict(Counter(v['basis'] for v in variants)),
        pixel_decodes=0,cross_encoding_redirects=0,**metrics,**caps)
    summary['by_role_overlapping']={role:dict(path_count=len(records),object_count=len({r['sha256'] for r in records}),
                physical_count=len({r['physical_id'] for r in records}),logical_bytes=sum(r['bytes'] for r in records))
               for role,records in sorted(roles.items())}
    summary['classification_scope']=dict(key_count=sum(len(v) for v in keys.values()),path_count=len(keys),
             object_count=len({by_path[Path(p)]['sha256'] for p in keys}),
             physical_count=len({by_path[Path(p)]['physical_id'] for p in keys}))
    summary['inputs']={p.as_posix():sha(p) for p in (*INPUTS,IDX)}
    for name,values in (('aliases',aliases),('objects',objects),('physical',physical_rows),
                        ('variants',variants),('sources',sources),('archive-receipts',archived)):
        write_rows(out/(name+'.jsonl'),values)
    write_rows(out/'summary.json',[summary])
    print(compact({k:v for k,v in summary.items() if k not in ('inputs','by_role_overlapping')}))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--publish',action='store_true',help='write once to the images package, never replace existing output')
    args=parser.parse_args()
    out=HERE if args.publish else T/'repro'
    out.mkdir(exist_ok=True,parents=True)
    emit(out)
