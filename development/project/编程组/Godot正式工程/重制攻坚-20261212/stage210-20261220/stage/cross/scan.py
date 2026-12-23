"""Other-source metadata comparison; no loading textures or changing production."""
import sys,json,hashlib,gzip,re
from pathlib import Path
from collections import defaultdict,Counter
out=Path(__file__).resolve().parent
sys.path.insert(0,str(out.parent))
from build import DATA as f,sha,Y,files
from audit import j
r=f/'执行稿/r07'
base=files()
def dump(name,b):
    p=out/name
    if '--record'in sys.argv and not p.exists():
        with p.open('xb') as g:g.write(b)
    assert p.read_bytes()==b,p
    print(name,sha(b))
def compact(d):return (json.dumps(d,sort_keys=True,separators=(',',':'))+'\n').encode()
# Flow, dispatch and restore entry conditions. Check the exact baseline methods.
anchors={'session.gd':['trial_ota_store.gd','legacy_superseded(_reference','_otr_aya06.supersedes(_reference','omit_legacy_if_otv_stage_pilot'],
    'trial_ota_store.gd':['Compiled.read_index','_scene_files.OTA[name] = index.scenes[name]'],
    'presentation.gd':['("OT" if location.get("source") is String and location.source == "OT" else "")','_otr_actor_target_preview.run','_ota_stage().apply'],
    'otv_full_scene_view.gd':['omit_legacy_if_otv_stage_pilot','begins_with("stage.")'],
    'otr_visual_live_session.gd':['legacy_replacements_after_receipt','suppressed.erase(ref.get("step"))'],
    'otr_aya06_program.gd':['func supersedes(','scene.stock.has(step)','_supersedes_source_cue(ref, stock_step)']}
for file,terms in anchors.items():
    for term in terms:assert term.encode() in base['formal/'+file],(file,term)
hold=defaultdict(set)
ota=f/'ota-compiled-r01'
assert sha((ota/'manifest.json').read_bytes()).encode() in base['formal/ota_compiled_program.gd']
ota_index={}
for sc in j(ota/'manifest.json')['scenes']:
    b=(ota/sc['file']).read_bytes();assert sha(b)==sc['sha256']
    doc=json.loads(b);ota_index[sc['scene']]={s['id']:s.get('omit_legacy_cue')for s in doc['steps']}
assert len(ota_index)==187
otv=j(f/'stage-program.candidate.json')
assert sha((f/'stage-program.candidate.json').read_bytes()).encode()in base['formal/otv_route_owner.gd']
pilot={s['scene']for s in otv['scenes']}
assert len(pilot)==27 and pilot=={s['scene']for s in j(f/'character-program.candidate.json')['scenes']}
for sc in j(f/'presentation-otr-stage-span-cues-v1.json')['scenes']:
    for v in sc['span_suppress']:hold[v['id']].add('span_receipt')
for p in [*f.glob('presentation-otr-live-visual-r*.json'),f/'presentation-otr-aya-native-visual-r01.json']:
    for scene,item in j(p)['scenes'].items():
        src=f/p.stem/item['file'];assert sha(src.read_bytes())==item['sha256']
        for op in j(src)['programs']:
            for k in op.get('legacy_replacements_after_receipt',[]):hold[k].add('live_receipt')
aya=j(f/'presentation-otr-aya06-r01.json')['scenes']
chapter=f/'presentation-otr-aya06c-opening-r05.json'
assert sha(chapter.read_bytes()).encode()in base['formal/otr_aya06_program.gd']
aya['s03c_06c.tob']=j(chapter)['program']
for sc,program in aya.items():
    for k in program['stock']:hold[k].add('aya06c_stock'if sc=='s03c_06c.tob'else 'aya06_stock')
for v in j(f/'presentation-otr-actor-target-preview-v1.json')['rows']:
    hold[v['legacy_pin']['id']].add('target_preview')
# Required original source, not just same spelling in another game.
claims=Y.parents[1]/'统一素材索引/art-claims.jsonl'
known=defaultdict(set)
for line in claims.read_bytes().splitlines():
    d=json.loads(line)
    for v in d.get('members',[]):
        key=v.get('key','').lower()
        if not key.startswith(('ota:chr.lpk:','otr:chr.lpk:')) or not v.get('original_asset_anchor') or not v.get('size'):continue
        known[(v['source'],key.split(':')[-1].split('.')[0])].add(tuple(v['original_asset_anchor']+v['size']))
lib=f/'image-library'
objects={x['sha256']:x for x in j(lib/'index.json')['objects']}
media={(v['source'],v['scene']):v['file']for v in j(f/'presentation-media-index-visual-v2.json')['scenes']}
result=[];by_source=defaultdict(Counter)
for s in j(r/'manifest.json')['scenes']:
    src=s['source']
    if src=='OT':continue
    scene=s['scene'];doc=json.loads((r/s['file']).read_bytes());count=by_source[src]
    count['manifest']+=1
    rows=j(f/media[(src,scene)])if (src,scene)in media else []
    products={(v['reference']['step_id'],v['reference'].get('product_asset')):v for v in rows if v.get('reason')=='explicit_product_fallback'}
    exact={(v['reference']['step_id'],v['reference'].get('product_asset')):v for v in rows if v.get('status')=='staged' and v.get('kind')=='image' and 'native_dependency'not in v and v.get('reason')!='explicit_product_fallback'}
    for step in doc['steps']:
        if step.get('command')!='stage.sprite_show':continue
        ix=step['id'];a=step['args'];rect=a['rect'];assert a['canvas']==[1920,1080] and step.get('priority')=='production_fallback' and step['origin']['system']=='legacy_production'
        classification='screen' if rect==[0,0,1920,1080] else ('bottom'if sum(rect[1::2])==1080 else 'independent')
        owner=sorted(hold[ix])
        if scene in aya and ix in aya[scene]['stock']:
            pin=aya[scene]['stock'][ix]
            assert pin and all(step[k]==v for k,v in pin.items())
        if src=='OTA':
            assert scene in ota_index
            if ix in ota_index[scene]:
                assert ota_index[scene][ix] is True
                owner=['compiled_omit_legacy']
            else:owner=['compiled_replacement']
        if src=='OTV'and scene in pilot:owner=['normal_route_pilot']
        if src=='NP':owner=['np_source_or_stock']
        product=step['media']['product_asset'];key=product.split('__')[-1].split('.')[0]
        v=products.get((ix,product),{});digest=Path(v.get('files',{}).get('main','')).stem
        raster=v.get('geometry',{}).get('raster_size',[])
        obj=objects.get(digest,{})
        if obj and (lib/obj['path']).is_file():where='object'
        elif digest and any((f/path/digest[:2]/(digest+'.png')).is_file() for path in ('media','media/r05/objects','media/build16-fallback')):where='local'
        elif v.get('exact_product_actor_recipe'):where='recipe'
        else:where='not_direct'
        selected=exact.get((ix,product),{})
        relation=selected.get('reason','old_product')
        if selected:
            assert src=='OTR' and relation=='exact_original_media_legacy_timing_projection'
            parts=[Path(p).stem for p in selected['files'].values()]
            where='exact_parts' if parts and all(d in objects and (lib/objects[d]['path']).is_file() for d in parts)else 'exact_not_direct'
        native=sorted(known[(src,key)])
        if selected.get('geometry',{}).get('native_origin') and selected['geometry'].get('native_size'):
            gg=selected['geometry'];native=[tuple(gg['native_origin']+gg['native_size'])]
        ok=bool(classification=='bottom' and len(native)==1 and native[0][1]+native[0][3]==600
                and raster==[q*2 for q in native[0][2:]]and max(abs(x-y*1.8) for x,y in zip(rect[2:],native[0][2:]))<=.51)
        direct=where in ('object','local','exact_parts')
        count['legacy_total']+=1;count[classification]+=1
        count['bottom_'+where]+=int(classification=='bottom')
        if classification=='bottom':
            count['bottom_known_pc_grid']+=int(len(native)==1)
            count['bottom_known_grid_direct']+=int(len(native)==1 and direct)
            count['bottom_matches_OT_dimensions']+=int(ok)
            count['bottom_matches_and_direct']+=int(ok and direct)
            count['bottom_no_cover']+=int(not owner)
            count['bottom_no_cover_direct']+=int(not owner and direct)
            count['bottom_no_cover_direct_match']+=int(not owner and direct and ok)
            count['bottom_owner_'+'+'.join(owner or ['none'])]+=1
        result.append({'source':src,'scene':scene,'id':ix,'key':key,'op':a['operation'],'rect':rect,'basis':classification,
            'fallback_sha':digest,'media_route':relation,'availability':where,'native':native,'raster':raster,'expected_scale_and_origin':ok,
            'potential_owner':owner,'selected_parts':selected.get('files',{})})
special=[v for v in result if v['source']=='OTR' and v['basis']=='bottom' and v['potential_owner']==['aya06c_stock']]
assert len(special)==12 and all(v['availability']=='exact_parts' for v in special)
assert {int(v['id'].split('[')[1][:-1])for v in special}=={30,31,32,34,36,37,39,40,43,44,45,46}
assert not any(v['basis']=='bottom' and not v['potential_owner'] for v in result)
assert len(result)==8176
sample={}
pg=aya['s03c_06c.tob']
for line in (57,59,65,81,87):
    frame=pg['lines']['line-%d'%line]['frame']
    layers=pg['frames'][frame]['layers']
    assert set(layers)=={'0'} and sum(layers['0']['rect'][1::2])==600
    sample[line]={'slot':0,'frame':frame,'source_rect':layers['0']['rect'],'asset_key':layers['0']['asset']['asset_key']}
for src in by_source:
 print(src,by_source[src]['legacy_total'],by_source[src]['bottom'],by_source[src]['bottom_no_cover'])
if '--record'in sys.argv or (out/'coverage.json').exists():
    ordered=b''.join(compact(x)for x in result)
    dump('other-sources.jsonl.gz',gzip.compress(ordered,mtime=0))
    summary={'scripts':sha(Path(__file__).read_bytes()),'rows':sha(ordered),'anchors':sha(claims.read_bytes()),'by_source':by_source,
             'aya06c_uncovered_before_stock':[v['id']for v in special],'aya06c_source_samples':sample,'scope':'metadata only; coverage predicates do not establish a live receipt'}
    dump('coverage.json',(json.dumps(summary,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
