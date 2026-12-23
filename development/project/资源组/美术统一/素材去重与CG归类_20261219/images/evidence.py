"""Use existing RGBA8 digests bound to actual encoded SHA. No raster extraction."""
from scope import *
from itertools import groupby
IDX=D/'image-library/index.json'
def digest(value):
    return hashlib.sha256(compact(value).encode()).hexdigest()
def source_pair(j):
    return j.get('source'),j.get('asset_key')
def evidence(probes,by_path):
    info=defaultdict(lambda:dict(pixels=set(),proof=set(),uses=set(),native=set(),geom=set()))
    families=defaultdict(set);native=defaultdict(set);frames=defaultdict(set)
    art_sources=defaultdict(set);counters=Counter();archives=[]
    def mark(sha256,rgba,dim,proof):
        obj=probes[sha256]
        if dim:check(dim==[obj.get('width'),obj.get('height')],('wrong size',proof,sha256,dim))
        if rgba:
            check(len(rgba)==64 and int(rgba,16)>=0,(sha256,proof))
            info[sha256]['pixels'].add(rgba)
            info[sha256]['proof'].add(proof)
    def path_sha(p):
        return by_path[Path(p)]['sha256']
    def register(sha256,source,name,kind):
        if source and name:
            info[sha256]['native'].add((source,name))
            native[source,name].add(sha256)
            art_sources[source,name,sha256].add(kind)
    # The raw manifest preserves aliases that already point at the same blob.
    for j in rows(RAW):
        if j['kind']!='image' or j['status']!='available':continue
        h=j['sha256'];register(h,*source_pair(j),'native')
        mark(h,j.get('rgba8_sha256'),[j['width'],j['height']] if 'width' in j else None,'native')
        if j.get('bindings') and j.get('frame_count')==1:
            frames[h].add(digest(j['bindings']))
        else:frames[h].add('unknown')
        counters['native_keys']+=1
    for row in load(G)['pictures']:
        prefix,dims,rgba=row['id'].split(':')
        check(prefix=='picture' and dims=='%dx%d'%tuple(row['image']['size']),row['id'])
        mark(row['image']['sha256'],rgba,row['image']['size'],'gallery_id')
    for p,proof in ((PORT,'product_plan'),(LATEST,'pair_r25')):
        pin=load(IDX)['portable_objects_plan']['sha256'] if p==PORT else load(S/'图像闭包/r25/paired-snapshot.json')['plan_sha256']
        check(sha(p)==pin,(p,'plan drift'))
        for j in load(p)['objects']:
            check(j['bytes']==probes[j['sha256']]['bytes'],p)
            mark(j['sha256'],j.get('rgba8_sha256'),j['raster_size'],proof)
    for j in rows(ART):
        h=j['sha256']
        if h not in probes:continue
        # Historical *metadata* only for a byte-identical materialized file, never
        # follow the canonical_path into an archived or a proposed asset tree.
        if j['bytes']!=probes[h]['bytes']:raise ValueError(('size',h))
        mark(h,j['rgba_sha256'],[j['width'],j['height']],'art_index')
        if not j['path'].startswith('现行/'):continue
        info[h]['geom'].add(digest([j['category'],j['geometry'],j['representation']]))
        register(h,*source_pair(j),'art')
        for ident in j['source_identities']:
            rel=ident.get('relation')
            if rel in ('selected_source','component_target','exact'):
                register(h,*source_pair(ident),rel)
    for j in rows(ADOPT):
        for tag in ('base','texture','composite'):
            obj=j[tag];h=obj['sha256']
            if h not in probes:continue
            mark(h,obj['rgba_sha256'],obj['size'],'approved_component')
            info[h]['geom'].add(digest([tag,j['placement'],j['base']['sha256']]))
    for j in tsv(PATCH/'屏内贴图.tsv'):
        h=j['透明补块PNG_SHA256']
        mark(h,j['透明补块RGBA_SHA256'],[int(j['画布宽']),int(j['画布高'])],'screen_patch')
        info[h]['geom'].add(digest([j['母版PNG_SHA256'],j['母版半开框'],j['贴回方式']]))
    for j in tsv(RETURNS):
        h=j['返图PNG_SHA256'];original=j['原PNG_SHA256']
        if original in probes:mark(original,j['原RGBA_SHA256'],None,'patch_source')
        present=h in probes
        if present:mark(h,j['返图RGBA_SHA256'],None,'receipt')
        # Logical member identities only. These are not added to the disk denominator.
        archives.append(dict(job=j['工单ID'],member=j['返图路径'],sha256=h,
                             bytes=int(j['返图字节']),original_sha256=original,
                             placement=j['母版半开框LTRB'],loose_match=present))
    with closing(dbopen()) as db:
        for j in db.execute("select * from object where kind='image'"):
            mark(j['sha256'],j['rgba_sha256'],[j['width'],j['height']],'dev_r05')
        # Query package roles via the selected recipe. Keep geometry and gating
        # independent. An identical byte source never authorizes a trigger or unlock.
        sql="""SELECT u.source,u.asset_key,u.role,u.geometry_json,u.source_crop_json,
         r.operation,r.composition_json,p.slot,p.object_sha256
         FROM original_use u JOIN recipe r USING(recipe_id) JOIN recipe_part p USING(recipe_id)
         JOIN object o ON p.object_sha256=o.sha256 WHERE u.kind='image' AND o.kind='image'"""
        for row in db.execute(sql):
            h=row['object_sha256']
            info[h]['uses'].add(digest(tuple(row)[2:8]))
            counters['development_use_parts']+=1
            if row['operation']=='file':register(h,row['source'],row['asset_key'],'dev_r05_primary')
    # Only explicitly listed version relations. Keep the unscaled image, HD
    # master, encoded delivery and commissioned widescreen edition independent.
    master_paths={}
    for j in tsv(X/'超分清单.tsv'):
        p=Path(j['类别'])/j['统一名']
        hs=[path_sha(BASE/p),path_sha(X/p)]
        families[p.as_posix()].update(hs)
    for j in tsv(DELIVERY/'交付清单.tsv'):
        base=Path(j['母版相对路径']);p=DELIVERY/j['交付相对路径']
        master_paths[p]=base.as_posix()
        check(path_sha(X/base) in families[base.as_posix()],base)
        families[base.as_posix()].add(path_sha(p))
    for j in tsv(WIDE/'交付清单.tsv'):
        p=R/j['原件交付层路径']
        families[master_paths[p]].add(path_sha(R/j['新件路径']))
    pixels=defaultdict(list)
    for h,obj in probes.items():
        entry=info[h]
        check(len(entry['pixels'])<=1,('rgba conflict',h,entry['proof']))
        if entry['pixels'] and obj['format']=='png' and obj['depth']==8 and 'acTL' not in obj['side_chunks']:
            pixels[(obj['width'],obj['height'],next(iter(entry['pixels'])))].append(h)
    variants=[]
    def equal_complete(sets):
        return bool(sets and all(sets) and all(s==sets[0] for s in sets))
    for (w,h,raster),group in sorted(pixels.items()):
        if len(group)<2:continue
        group=sorted(group)
        codec={(probes[o]['png_type'],probes[o]['depth'],probes[o]['side_sha256']) for o in group}
        # A matching native origin is useful evidence but does not settle actual
        # placement, clipping, operation, multiple roles or the version's gates.
        bindings=[frames[o] for o in group]
        native_equal=equal_complete(bindings) and 'unknown' not in bindings[0]
        use_equal=equal_complete([info[o]['uses'] for o in group])
        same_art=equal_complete([info[o]['geom'] for o in group])
        variants.append(dict(basis='same_rgba8',sha256s=group,rgba8_sha256=raster,width=w,height=h,
            matching_png_layout_and_side_chunks=len(codec)==1,matching_native_bindings=native_equal,
            matching_dev_recipe_geometry=use_equal,matching_art_geometry=same_art,reuse='review_only'))
    for k,hashes in sorted(families.items()):
        if len(hashes)>1:variants.append(dict(basis='declared_versions',sha256s=sorted(hashes),master=k,reuse='preserve_versions'))
    for (source,asset),hashes in sorted(native.items()):
        if len(hashes)>1:variants.append(dict(basis='native_identity',sha256s=sorted(hashes),source=source,asset_key=asset,reuse='preserve_versions'))
    sources=[dict(source=src,asset_key=k,sha256=h,relations=sorted(relations)) for (src,k,h),relations in sorted(art_sources.items())]
    counters.update(distinct_source_keys=len(native),source_key_links=len(sources),
                    archive_receipts=len(archives),receipt_loose_matches=sum(row['loose_match'] for row in archives),
                    rgba8_groups=sum(v['basis']=='same_rgba8' for v in variants),
                    png_rgba8_objects=sum(map(len,pixels.values())),declared_master_groups=len(families))
    return info,variants,sources,archives,counters
