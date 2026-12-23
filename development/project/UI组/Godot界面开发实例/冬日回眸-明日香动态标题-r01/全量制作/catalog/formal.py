"""Compare current choices, compiled calls and assembled recipes without exporting source content."""
from inventory import *
import struct
def pack_sources():
    data=(F/'Wingless.pck').read_bytes()
    assert hashlib.sha256(data).hexdigest()=='bd3931450894688f8fdb2d2ac0e537cfa96db8c0e788df930cca94e0706d6827'
    assert data[:4]==b'GDPC' and struct.unpack_from('<5IQ',data,4)==(4,4,7,2,2,112)
    idx=struct.unpack_from('<Q',data,32)[0]
    p=idx+4
    scripts={}
    for _ in range(struct.unpack_from('<I',data,idx)[0]):
        n=struct.unpack_from('<I',data,p)[0]
        name=data[p+4:p+4+n].rstrip(b'\0').decode()
        p+=4+n
        off,size,md5,flags=struct.unpack_from('<QQ16sI',data,p)
        p+=36
        if name.endswith('.gd'):
            dst=data[off+112:off+112+size]
            assert hashlib.md5(dst).digest()==md5
            scripts[name]=dst.decode('utf-8-sig')
    assert p==len(data)
    return scripts
scripts=pack_sources()

def walk(data):
    if isinstance(data,dict):
        yield data
        for v in data.values():
            if type(v) in (dict,list):yield from walk(v)
    elif isinstance(data,list):
        for v in data:
            if type(v) in (dict,list):yield from walk(v)
def archive(p,stream):
    # No scenario text, voice IDs or pixel payloads. Sorted keys and no embedded timestamp.
    raw=io.BytesIO()
    with gzip.GzipFile(fileobj=raw,mode='wb',mtime=0,compresslevel=6,filename='') as f:
        for row in stream:f.write((js(row)+'\n').encode())
    save(HERE/p,raw.getvalue())
def pinned(p,rec):
    b=(p/rec['file']).read_bytes()
    assert sha(b)==rec['sha256'] and len(b)==rec.get('bytes',len(b)),rec['file']
    return json.loads(b)
def reduced(r,*keys):return {k:r[k] for k in keys if r.get(k) is not None}
def key(src,sn,use):return src,sn,str(int(use) if isinstance(use,float) and use.is_integer() else use)
def cleanup(g):return reduced(g or {},'native_origin','native_size','raster_size','base_size','patch_rect','texture_scale','composition')
def addref(extra,k,v):
    if v not in extra[k]:extra[k].append(v)
def evidence(image,scene_rows):
    # An executed branch is never inferred from a compiler reference.
    side=defaultdict(list)
    geo={}
    cross=defaultdict(Counter)
    manifests={}
    legacy=[]
    for prefix in ('执行稿/r07','ota-compiled-r01'):
        root=D/prefix
        man=read(root/'manifest.json')
        assert len({(x['source'],x['scene']) for x in man['scenes']})==len(man['scenes'])
        manifests[prefix]=[(x['source'],x['scene']) for x in man['scenes']]
        for r in man['scenes']:
            a=pinned(root,r)
            src,sn=r['source'],r['scene']
            assert a['source']==src and a['scene']==sn
            count=0
            for step in a['steps']+a['native_controls']:
                for v in walk(step):
                    if not v.get('asset_key') or v.get('use_id') is None:continue
                    k=key(src,sn,v['use_id'])
                    if k not in image:
                        if v.get('kind')=='image':cross[prefix]['extra_image_fields']+=1
                        continue
                    if image[k]['asset_key']!=v['asset_key']:
                        cross[prefix]['other_asset_at_use']+=1
                        continue
                    addref(side,k,[prefix,step.get('id'),step.get('command')])
                    count+=1
            cross[prefix]['exact_action_or_control_fields']+=count
    for x in read(D/'media-resources.json')['assets']:
        if x.get('kind')!='image':continue
        r=x['reference']
        if 'product_asset' in r:
            legacy.append(dict(reference=r,operation=x['operation'],geometry=cleanup(x['geometry']),files=x['files'],actor_recipe=x.get('exact_product_actor_recipe')))
            continue
        k=key(r['source'],r['scene'],r['use_id'])
        if k in image and image[k]['asset_key']==r['asset_key']:
            geo[k]=cleanup(x['geometry'])
            addref(side,k,['media-resources',r.get('step_id'),(x.get('native_dependency') or {}).get('command'),x.get('status')])
            cross['media-resources']['matched_image_fields']+=1
        else:cross['media-resources']['other_image_fields']+=1
    # OT action keys such as KUR01I are local map keys. Only use same-scene, same-PC matches.
    z=read(D/'presentation-ot-source-visual-program-v1.json')
    for s in z['scenes']:
        for a in s['actions']:
            for op in a['operations']:
                for name,x in (op.get('bindings') or {}).items():
                    if not isinstance(x,dict):continue
                    scene=s['scene']
                    pc=a['origin_site'].get('offset')
                    matches=[k for k in scene_rows.get(('OT',scene,pc),[]) if image[k]['asset_key']==x.get('asset_key') or
                        (op['method']=='actor' and image[k]['role'] in {'portrait_set','portrait_pose'} and
                         image[k]['asset_key'].split('/')[-1].split('.')[0].upper()==name.upper())]
                    if len(matches)!=1:cross['ot_source_program']['no_unique_field']+=1;continue
                    k=matches[0]
                    if x.get('geometry'):geo.setdefault(k,cleanup(x['geometry']))
                    addref(side,k,['ot_source_program',a.get('id'),op['method']])
                    cross['ot_source_program']['matched_fields']+=1
    for leaf in [f'presentation-otr-live-visual-r{i:02d}' for i in range(2,9)]+['presentation-otr-aya-native-visual-r01']:
        manifest=read(D/(leaf+'.json'))
        for sn,pin in manifest['scenes'].items():
            doc=pinned(D/leaf,pin)
            assert sn==doc['scene']
            for prog in doc['programs']:
                for row in prog['source_records']:
                    for req in row.get('source_resources',[]):
                        if req.get('kind')!='image':continue
                        k=key('OTR',sn,req['use_id'])
                        if k in image and image[k]['asset_key']==req['asset_key']:
                            addref(side,k,[leaf,prog['id'],row['origin_site']['start'],row['origin_site']['native']])
                            cross[leaf]['matched_fields']+=1
                        else:cross[leaf]['other_fields']+=1
    for sn,values in read(D/'presentation-otr-aya-picture-projections-r01.json')['scenes'].items():
        for call,x in values.items():
            req=x['request'];k=key('OTR',sn,req['use_id'])
            if k in image and image[k]==req:
                addref(side,k,['otr_aya_projection',call])
                cross['otr_aya_projection']['matches']+=1
            else:cross['otr_aya_projection']['other']+=1
    for pin in read(D/'presentation-otv-cg-program-v1.json')['pins']:
        k=key('OTV',pin['scene'],pin['asset_use_id'])
        if k in image and image[k]['asset_key']==pin['asset_key']:
            addref(side,k,['otv_cg',pin['action_id']])
            cross['otv_cg']['matches']+=1
        else:cross['otv_cg']['other']+=1
    for sn in read(D/'character-program.candidate.json')['scenes']:
        for req in walk(sn['rows']):
            if 'source_catalog_use_id' not in req:continue
            k=key('OTV',sn['scene'],req['use_id'])
            if k in image and image[k]['asset_key']==req['asset_key']:
                addref(side,k,['otv_character_candidate',req['source_catalog_use_id'],req['source_native_request']])
                cross['otv_character_candidate']['matches']+=1
            else:cross['otv_character_candidate']['other']+=1
    for uid,r in read(F/'np-media/index.json')['by_use_id'].items():
        if r.get('kind')!='image':continue
        k=key('NP',r['scene'],uid)
        if k in image and image[k]['asset_key']==r['asset_key']:
            addref(side,k,['np_index',r.get('node'),r.get('selection_status')])
            if r.get('geometry'):geo[k]=cleanup(r['geometry'])
            cross['np_index']['matches']+=1
        else:cross['np_index']['other']+=1
    assert set(manifests['ota-compiled-r01'])=={k for k in manifests['执行稿/r07'] if k[0]=='OTA'}
    return side,geo,cross,manifests['执行稿/r07'],legacy
def lib():
    assert digest(I/'index.json')=='0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d'
    idx=read(I/'index.json')
    image,by_scene={},defaultdict(list)
    selections=[];diags=Counter();key_map=Counter()
    for pin in idx['scenes']:
        doc=pinned(I,pin)
        assert len(doc['selections'])==pin['rows'] and len(doc['diagnostics'])==pin['diagnostics']
        assert all(doc[k]==pin[k] for k in ['scene','source'])
        for a in doc['diagnostics']:diags[doc['source']+'/'+str(a['request']['role'])]+=1
        for i,row in enumerate(doc['selections']):
            r=row['request'];k=key(r['source'],r['scene'],r['use_id'])
            assert r['scene']==doc['scene'] and r['source']==doc['source']
            if r.get('use_id') is not None:
                if k in image:assert image[k]==r,k
                image[k]=r
                if isinstance(r.get('site'),int):by_scene[k[0],k[1],r['site']].append(k)
            selections.append((pin['file'],i,row))
            key_map[r['source']]+=1
    print('selection fields',len(selections),len(image),flush=True)
    return idx,image,by_scene,selections,diags

def build():
    idx,image,by_scene,selections,diags=lib()
    side,geo,cross,manifest,legacy=evidence(image,by_scene)
    pc=pinned(I,idx['r16_pc_native_portrait_overlay'])
    pc_keys={js(r['request']):r for r in pc['rows']}
    assert len(pc_keys)==len(pc['rows'])
    pc_hits=set()
    expr=read(F/'np-media/np-original-expression.json')
    face={}
    for name in ('native-face-r18','native-face-267'):
        for uid,r in read(F/'np-media'/(name+'.json'))['rows'].items():
            if uid in face:assert face[uid][1]['request']==r['request']
            face[uid]=(name,r)
    source_sha=re.search(r'const SOURCE_SHA := "([a-f0-9]{64})"',scripts['formal/ota_ban_native_policy.gd'])[1]
    assert 'static func synthesize(' in scripts['formal/ota_ban_native_policy.gd']
    pre=D/'prelude-image-admission'
    stage=read(pre/'index.json')
    raw=defaultdict(dict)
    roles=defaultdict(Counter)
    details=Counter()
    files=set()
    usage=[]
    selected=defaultdict(set)
    addresses=defaultdict(set)
    groups=defaultdict(set)
    classified={}
    from corrections import inventory_all
    candidates=inventory_all()
    for item in candidates.values():
        for m in item['members']:
            addresses[m['source'],m['asset_key']].add(item['id'])
        if item.get('sha256'):selected[item['sha256']].add(item['id'])
    for g in lines(Q/'主图分组.jsonl'):
        for card in g['reference_cards']:
            for m in card['original_members']:
                k=m['source'],m['key']
                groups[k].add(g['number'])
                classified[k]=dict(kind='portrait',character_id=g['character_id'],actor=g['character'],
                                   group=g['number'],native_size=m['native_canvas'],native_origin=m['inherited_original_anchor']['origin_elg_or_embedded_anchor'])
    nonactors={(m['source'],m['key']) for a in lines(Q/'非人物用途.jsonl') for m in a['all_original_addresses']}
    for x in lines(E):
        for m in x['members']:
            classified[m['source'],m['key']]=dict(kind='cg',group=x['id'],
                restricted=x['class'] in {'画面可确认 H','同段剧情或同构图差分','边界或待判'})
    for i in candidates.values():
        if i.get('reason')!='icon' and i.get('actor') and i['asset_key'] and i['source']=='Prelude':
            classified['Prelude',i['asset_key']]=dict(kind='portrait',actor=i['actor'],character_id=i['character_id'],group=i.get('group',''))
    # Only the shipped exact-source alias table can connect the extra Prelude namespace.
    pre_alias=Counter()
    for x in lines(F/'prelude-source/art-work/final-mapping.jsonl'):
        original=x['source_asset_key']
        source_id=('Prelude',original)
        al=x.get('approved_alias_evidence') or {}
        k=(al.get('source'),al.get('asset_key'))
        pre_alias[x['status']]+=1
        if not x.get('source_original_verified'):continue
        if k in classified:
            classified[source_id]=dict(classified[k],native_size=x['source']['native_size'],native_origin=x['source'].get('native_origin'))
            addresses[source_id].update(addresses[k])
        if k in nonactors:nonactors.add(source_id)
    gallery_names=defaultdict(set)
    for g in gallery:
        if g['kind']=='cg':
            for s in g['sources']:gallery_names[s,g['label'].lower()].add(g['id'])
    # Prelude archive IDs and embedded anchors must come from the separate dispatch registry.
    def category(src,asset,role):
        k=(src,asset)
        if k in nonactors:return 'non_actor'
        if 'gallery' in role or role.startswith('preview-'):return 'gallery_or_preview'
        if role.startswith(('opening_','title_','credits_','startup_','system.credits','ending_','reel-')):return 'opening_title_or_credit'
        if k in classified:
            if any(candidates[i].get('reason')=='icon' for i in addresses[k]):return 'portrait_icon'
            return classified[k]['kind']
        if any(code.startswith('portrait:')for code in addresses[k]):return 'portrait'
        if src=='Prelude' and role in {'character_image','actor_pose_cross','actor_prepare'}:
            if not asset.startswith('Prelude:CHR.LPK/'):return 'other_actor_slot'
            return 'other_actor_slot'
        if src=='Prelude' and ':PIC.LPK/' in asset and gallery_names[src,stem(asset)]:return 'cg'
        if role in STAGE_ROLES:return 'other_actor_slot'
        if role in {'named_scene_image','named_cg_or_overlay','named_picture','staged-picture','shot_named'}:return 'other_event_slot'
        return 'other'
    def put(req,channel,pointer,status,operation,parts,shape,cmp,extra=(),meta=None):
        src,sn,role,asset=req['source'],req['scene'],req.get('role') or '',req.get('asset_key') or ''
        typ=category(src,asset,role)
        reason='rating' if asset.casefold() in blocked else 'restricted_or_uncertain' if classified.get((src,asset),{}).get('restricted') else ''
        scene_rated=src+':'+sn in A['scenes']
        if not reason and scene_rated:reason='script_contains_rating_rule'
        # A content signature includes all geometry, overlays, and view rectangles, not the basename.
        plan={'operation':operation,'parts':parts,'geometry':shape,'composition':cmp}
        recipe=sha(js(plan).encode())
        ident=sha(js([src,asset,typ,recipe,reason,status]).encode())[:24]
        if ident not in raw:
            info=classified.get((src,asset),{})
            if not info and addresses[src,asset]:
                info=candidates[sorted(addresses[src,asset])[0]]
            record=dict(id=ident,source=src,asset_key=asset,kind=typ,recipe=recipe,reason=reason,status=status,
                        actor=info.get('actor',''),character_id=info.get('character_id',''),group=info.get('group',''),
                        raw_membership=sorted(addresses[src,asset]),roles=set(),scenes=set(),refs=0,channels=set(),part_count=len(parts))
            if not reason:record.update(plan)
            raw[ident]=record
        rec=raw[ident]
        rec['roles'].add(role)
        rec['scenes'].add(sn)
        rec['channels'].add(channel)
        rec['refs']+=1
        roles[src+'/'+channel][(role,typ,status)]+=1
        if reason:details['withheld_fields']+=1
        if parts and not reason:
            for part in parts:
                if part.get('path','').startswith('objects/'):files.add((part['path'],part['sha256'],part['bytes'],tuple(part['raster_size'])))
        usage.append(dict(id=ident,channel=channel,record=pointer,request=req,status=status,meta=meta,links=extra))
    def adapt(req,shape,op,parts,cmp):
        k=js(req);row=pc_keys.get(k)
        if not row:return shape,op,parts,cmp,None
        pc_hits.add(k)
        orig=row['original_sha256']
        view=pc['views'][row['recipe']]
        if req['source']=='Prelude':
            assert {x['sha256'] for x in parts}=={x['sha256'] for x in view['parts']+view['fragments'].get(orig,[])},req
        else:
            assert orig in {x['sha256'] for x in parts},req
        if orig==source_sha:
            assert req['source']=='OTA' and row['recipe']=='ban01a' and req['asset_key']=='ota:chr.lpk:ban01a.elg' and req['role'] in {'portrait_image','foreground_image'}
            details['ota_synthesis']+=1
        geom=dict(native_size=row['native_size'],native_origin=row['native_origin'],hd_rect=view['hd_rect'],hd_size=view['hd_size'])
        parts=view['parts']+[dict(x,role='native_fragment_'+str(i))for i,x in enumerate(view['fragments'].get(orig,[]))]
        return geom,view['operation'],parts,dict(patch_rect=view.get('replace_rect')),dict(recipe=row['recipe'],original_sha256=orig,synthesized=orig==source_sha)
    for path,i,row in selections:
        r=row['request'];src=r['source']
        k=key(src,r['scene'],r['use_id'])
        info=classified.get((src,r.get('asset_key')),{})
        geo0=geo.get(k,{})
        if not geo0.get('native_size') and info.get('native_size'):geo0={**reduced(info,'native_origin','native_size'),**geo0}
        rend=row.get('rendition') or {}
        op,parts=rend.get('operation'),rend.get('parts',[])
        cmp=dict(rend.get('composition') or row.get('composition') or {})
        if row.get('source_crop'):cmp['source_crop']=row['source_crop']
        for field in ('otv_native_view','cross_name_native_view','solid_source_view','platform_native_view','coordinate_transform'):
            if not row.get(field):continue
            view=row[field].copy()
            for layer in ('native_edge_parts','native_detail_parts'):
                if layer in view:
                    details[layer]+=len(view[layer])
                    parts=parts+view.pop(layer)
            cmp[field]=view
        meta=dict(provider=rend.get('binding_provider'),gate=(row.get('gate_policy') or {}).get('kind'))
        geo0,op,parts,cmp,native=adapt(r,geo0,op,parts,cmp)
        if native:meta['r16']=native
        status=row['status']
        if src=='NP':
            uid=str(r['use_id'])
            if uid in face:
                name,supp=face[uid]
                assert supp['request']==r
                meta['face_source']=name
                meta['native_crop']=supp['native_crop']
                meta['mask_digest']=supp.get('alpha_mask')
                details[name]+=1
            if uid in expr['rows']:
                er=expr['rows'][uid]
                assert all(r[n]==er['request'][n]for n in ('asset_key','site','use_id','role','scene'))
                scheme=expr['recipes'][er['recipe']]
                assert status=='held_np_original_expression_sidecar'
                op='np_expression'
                parts=[dict(**reduced(scheme[x],'path','sha256','bytes'),role=x,raster_size=scheme[x]['image']['size'])for x in ['master','piece']]
                cmp=reduced(scheme,'rect','exact_core')
                meta['np_expression']=er['recipe']
                status='np_expression_sidecar'
                details['np_expression']+=1
        put(r,'library',[path,i],status,op,parts,geo0,cmp,side.get(k,[]),meta)
    for pin in stage['scenes']:
        doc=pinned(pre,pin)
        for site,call in doc.get('calls',{}).items():
            details['prelude_calls']+=1
            if not call['rows']:details['prelude_no_new_image_call']+=1
            for i,r in enumerate(call['rows']):
                req=r['request']
                assert req['source']=='Prelude' and req['scene']==pin['scene']
                parts=[dict(part,role=role) for role,part in r['parts'].items()]
                shape,op,parts,cmp,native=adapt(req,r['geometry'],r['operation'],parts,
                    reduced(r,'patch_rect','sampling'))
                meta=dict(method=call['method'],proof=r['proof'],step=call.get('step'),random_index=r['random_index'])
                if native:meta['r16']=native
                put(req,'prelude',[pin['file'],site,i],'conditional_preload' if r.get('random_index') is not None else 'stage_plan',
                    op,parts,shape,cmp,meta=meta)
        for i,r in enumerate(doc.get('control_rows',[])):
            put(r['request'],'prelude_control',[pin['file'],i],'control_reference_only',None,[],{}, {})
    assert pc_hits==set(pc_keys),len(set(pc_keys)-pc_hits)
    details['r16_exact_requests']=len(pc_hits)
    print('plans',len(raw),len(usage),len(files),details,flush=True)

    # The legacy fallback table carries old URI keys. The engine selects an exact request,
    # product rebind or a canonical part. A missing old URI is not a missing display proof.
    library_parts={r['sha256']:r for r in pinned(I,idx['portable_objects_plan'])['objects']}
    out_of_plan=Counter()
    for path,code,n,dims in sorted(files):
        assert path==f'objects/{code[:2]}/{code}.png'
        if code in library_parts:
            match=library_parts[code]
            assert match['path']==path and match['bytes']==n and tuple(match['raster_size'])==dims
        else:out_of_plan['unlisted_verified_path_and_length']+=1
        p=I/path
        assert p.stat().st_size==n,path
    print('physical pointers',len(files),out_of_plan,flush=True)
    preman=F/'prelude-source/integration/full-pack'
    prepack=read(preman/'manifest.json')
    assert {x['scene'] for x in prepack['scenes']}=={x['scene'] for x in stage['scenes'] if x['scope']=='registered_stage_scene'}
    for p in prepack['scenes']:
        doc=pinned(preman,p)
        assert doc['scene']==p['scene']
    legacy_cache={}
    fallbacks=Counter()
    def legacy_rows():
        for j,x in enumerate(legacy):
            r=x['reference'];source=r['source']
            address=r['product_asset']
            reason='rating' if address.casefold() in blocked else 'marked_scene' if source+':'+r['scene'] in A['scenes'] else ''
            if reason:
                fallbacks[reason]+=1
                yield dict(record=j,reference=r,withheld=reason)
                continue
            fields={}
            for role,uri in x['files'].items():
                if uri not in legacy_cache:
                    part=Path(uri).stem
                    if part in library_parts:kind='canonical_part'
                    elif (D/uri.removeprefix('res://')).is_file():kind='direct_media'
                    else:kind='requires_scoped_rebind_or_restore'
                    legacy_cache[uri]={'sha256':part,'path_kind':kind,'matches_selected_hd':sorted(selected[part])}
                fields[role]=legacy_cache[uri]
                fallbacks[fields[role]['path_kind']]+=1
            yield dict(record=j,reference=r,operation=x['operation'],parts=fields,geometry=x['geometry'],actor_recipe=x['actor_recipe'])
    # Verify the separate gallery by record and scope. It is not appended to in-story usage.
    gl=Counter()
    for g in gallery:
        assert (g['id'] in gallery_block)!=(g['id'] in gallery_allow)
        gl[g['kind']+'/'+('rated' if g['id'] in gallery_block else 'all_ages')]+=1
    assert not (gallery_block & gallery_allow)
    intro=read(D/'presentation-movies.json')
    r20=read(I/'r20-non-dispatch-gallery-and-ui.json')
    r27=read(I/'r27-prelude-eye-objects.json')
    lookup=Counter()
    raw_addrs=defaultdict(set)
    top=defaultdict(set)
    chosen_aliases=defaultdict(set)
    for acc in raw.values():
        for field in ('roles','scenes','channels'):acc[field]=sorted(acc[field])
        if acc['kind'] in {'portrait','cg','portrait_icon','other_actor_slot','other_event_slot'}:
            src=acc['source'];kind=acc['kind']
            raw_addrs[src,kind].add(acc['asset_key'])
            code=src+'/'+kind
            if 'prelude' in acc['channels'] or acc['status'] in {'admitted_rendition','approved_original_only','np_expression_sidecar'}:
                top[src,kind].add(acc['asset_key'])
                for i in acc['raw_membership']:chosen_aliases[i].add((src,acc['asset_key']))
                lookup[code+'/recorded_plan']+=acc['refs']
                if not acc['raw_membership']:lookup[code+'/no_direct_hd_card']+=acc['refs']
            elif acc['status']=='held_prelude_activation':lookup[code+'/superseded_prelude_selection']+=acc['refs']
            else:lookup[code+'/'+acc['status']]+=acc['refs']
    codes={x['id'] for x in usage}
    assert codes==set(raw)
    assert sum(x['refs'] for x in raw.values())==len(usage)
    authored_scripts=['presentation_catalog','unified_picture_store','otr_visual_live_session','otv_shared_portrait_view','pc_native_portrait_store',
        'np_r10_media_access','np_native_face_fallback','np_original_expression','prelude_original_pictures','ota_ban_native_policy','ot_picture_calls',
        'ot_approx_stage_host','ota_original_stage','otr_pc_portrait_bindings','aki02_product_actor']
    script_pins={name:sha(scripts['formal/'+name+'.gd'].encode()) for name in authored_scripts if 'formal/'+name+'.gd' in scripts}
    policies={'scripts':script_pins,'pck_sha256':digest(F/'Wingless.pck'),'metadata_only':True,
              'pins':{p.relative_to(F).as_posix():digest(p) for p in [I/'index.json',I/'portable-objects-plan.json',I/'pc-native-portraits-r16.json',D/'age-rating-r01.json',
                 D/'gallery-catalog/index.json',D/'media-resources.json',D/'执行稿/r07/manifest.json',D/'ota-compiled-r01/manifest.json',pre/'index.json',
                 preman/'manifest.json',F/'prelude-source/art-work/final-mapping.jsonl',F/'np-media/index.json',F/'np-media/np-original-expression.json',
                 F/'np-media/native-face-267.json',F/'np-media/native-face-r18.json']}}
    inventory=Counter()
    for x in candidates.values():
        k=('prelude_variants' if x['id'].startswith('portrait:extra_pre_') else 'extra' if x['id'].startswith('portrait:extra_') else x['id'].split(':')[0])
        if x['eligible']:inventory[k+'/active_address' if chosen_aliases[x['id']] else k+'/no_direct_active_address']+=1
    rows(HERE/'formal-assets.jsonl',raw.values())
    archive('references.jsonl.gz',usage)
    archive('fallbacks.jsonl.gz',legacy_rows())
    rows(HERE/'dispatch.jsonl',({'source':group.split('/')[0],'channel':group.split('/')[1],'role':role,'kind':kind,'status':status,'rows':count}
         for group,vals in sorted(roles.items()) for (role,kind,status),count in sorted(vals.items())))
    rows(HERE/'bindings.jsonl',({'id':i,'direct_plan_addresses':[dict(source=s,asset_key=a) for s,a in sorted(chosen_aliases[i])],
                                'eligible':q['eligible'],'reason':q['reason']}for i,q in sorted(candidates.items())))
    schema_set={(r['source'],r['scene']) for r in idx['scenes']}
    stat=dict(policies,main_by_source=Counter(s for s,n in manifest),prelude_scenes=len(prepack['scenes']),prelude_controls=len(stage['scenes'])-len(prepack['scenes']),
              library_scenes=len(idx['scenes']),library_scene_sources=Counter(r['source'] for r in idx['scenes']),main_without_library=sorted(set(manifest)-schema_set),
              library_selections=len(selections),diagnostics=diags,channels=Counter(r['channel'] for r in usage),
              unique_formal_recipes=len({r['recipe'] for r in raw.values() if r['part_count']}),asset_records=len(raw),reference_rows=len(usage),
              details=details,prelude_aliases=pre_alias,sidecar_matches=cross,checks_not_run=['engine','route_reachability','pixel_readback','sound'],
              bindings=inventory,roles=lookup,address_pool={'/'.join(k):len(v)for k,v in raw_addrs.items()},
              with_usable_plan={'/'.join(k):len(v)for k,v in top.items()},part_pointers_checked_by_path_and_size=len(files),outside_portable_plan=out_of_plan,
              legacy_product_fallback_fields=len(legacy),legacy_uri_kind=Counter(i['path_kind']for i in legacy_cache.values()),legacy_links=fallbacks,
              gallery=gl,r20_records=len(r20['items']),r20_explicit_disallow=sum(r.get('runtime_lookup_admitted') is False for r in r20['items'].values()),r27_prelude_eye_objects=len(r27['objects']),
              movies={k:len(intro[k]) for k in ('movies','unbound','permitted_original')})
    save(HERE/'formal-summary.json',(json.dumps(stat,indent=2,ensure_ascii=False,sort_keys=True)+'\n').encode())
    print('active',stat['with_usable_plan'],inventory,flush=True)
if __name__=='__main__':
    assert __debug__
    build()

