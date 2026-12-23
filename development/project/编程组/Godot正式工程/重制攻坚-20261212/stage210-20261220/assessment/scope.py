"""S3 scope audit: reads metadata only. Never opens any external image payload."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,struct,hashlib,json,re
assert __debug__ and sys.flags.isolated and sys.dont_write_bytecode
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
C=HERE.parents[1]/'cg-breath-20261220/census'
D=ROOT/'成品/我们没有翅膀 重制版/formal_data'
P=ROOT/'临时/Wingless-CGBreath-20261220/release/breath01/Wingless.pck'
digest=lambda b:hashlib.sha256(b).hexdigest()
pins={}
def pinned(p,sha):
    b=p.read_bytes()
    assert digest(b)==sha,p.name
    return b
def doc(p,sha):
    pins[p.name if p.name!='index.json' else p.parent.name]=sha
    return json.loads(pinned(p,sha))
seal=doc(C/'seal.json','c7985df6d6216564dabc2a62c1a74241521ffd095a68103d87e6a5e93aa2c5c7')
summary=doc(C/'summary.json',seal['outputs']['summary.json'])
e=[json.loads(x) for x in pinned(C/'events.jsonl',seal['outputs']['events.jsonl']).splitlines()]
a=doc(D/'age-rating-r01.json',summary['pins'][(D/'age-rating-r01.json').relative_to(ROOT).as_posix()])
g=doc(D/'gallery-catalog/index.json',a['gallery_catalog_sha256'])
im=doc(D/'image-library/index.json',summary['pins'][(D/'image-library/index.json').relative_to(ROOT).as_posix()])
pins['pack']='f483d94b663512c9415f2f26e34bdab879681396f5d1ac634d66f0d487f88221'
assert digest(P.read_bytes())==pins['pack']
# Only fetch specifically named code and metadata members.
def member(name):
    assert name.endswith(('.json','.gd'))
    with P.open('rb')as f:
        h=f.read(112);assert h[:4]==b'GDPC' and struct.unpack_from('<5IQ',h,4)==(4,4,7,2,2,112)
        f.seek(struct.unpack_from('<Q',h,32)[0])
        for _ in range(struct.unpack('<I',f.read(4))[0]):
            s=f.read(struct.unpack('<I',f.read(4))[0]).rstrip(b'\0').decode()
            off,n,md5,flags=struct.unpack('<QQ16sI',f.read(36))
            if s==name:
                f.seek(off+112);raw=f.read(n);assert not flags and hashlib.md5(raw).digest()==md5
                pins[name]=digest(raw)
                return raw.decode()
    raise ValueError(name)
def table(name,field):
    return json.loads(member(name).split('const '+field+' := ',1)[1].strip().replace(',\n}', '\n}'))
ot={z['scene']:z for z in table('formal/ot_gallery_replay_table.gd','TABLE')if z['admitted']}
ota=table('formal/ota_gallery_rows.gd','ENTRIES')
router=member('formal/gallery_recall.gd')
np=json.loads(router.split('const NP_SCENES := ')[1].split('\n}')[0].rstrip().rstrip(',')+'}')
assert set(a['recall_entries'])=={r['id']for r in g['recalls']} and a['all_ages_recall_entries']==[]
assert 'value.recalls.append(coda)' in member('formal/gallery_catalog.gd')
assert 's03_24.sob' in ot and len(ot)==14 and any(r['kind']=='background' and r['label']=='BG70' and 'OT:s03_24.sob'in r['visits'] for r in g['pictures'])
assert 'OT:s03_24.sob' not in a['scenes'] and 'recall:OT:s03_24.sob' not in a['recall_entries']
for r in g['recalls']:
    scene=r['scene'];src=r['source']
    assert r['id']=='recall:'+src+':'+scene and src+':'+scene in a['scenes']
    if src=='OT':
        p=ot[scene]
        assert r['title_gate']==[p['page'],p['index'],p['H699_action']]
        expected=p['entry']['entry_pc'],p['return']['ret_pc'],[['ot_flags',p['G_flag']]]
    elif src=='OTA':
        p=ota[scene];expected=p['start'],p['ret']['site'],[['side_ota',p['flag']]]
    else:
        assert src=='NP' and r['original_unlock_bridge']=='np_r10_completed_chapters'
        left,right=np[scene.split(':')[-1]]
        expected=left,int(right.split('/')[-1]),[]
    assert (r['start'],r['return_site'],r['gates'])==expected
    assert (D/r['image']['file']).stat().st_size>0
for file,needles in {
    'formal/age_rating.gd':['scene.full and intervals.is_empty()','_safe_recalls.has(entry_id)'],
    'formal/ui/gallery.gd':['_allowed_by_rating(row) and _originals.entitled','_rating.allows_gallery_entry'],
    'formal/player.gd':['not _age_rating.allows_gallery_entry(id,"recall")','_age_rating.stage_has_protected_asset'],
    'motion/bridge.gd':['_clear("protected")','not _host._age_rating.protected_interval(ref).is_empty()'],
    'formal/ot_stage_cg_span.gd':['cg_span_wait_without_shot','cg_span_shot_endpoint_mismatch'],
    'formal/ota_original_stage.gd':['_set_background(_page(values[1]), {}, _rgb(int(values[0])))'],
    'formal/np_r10_presentation.gd':['_flash.color = Color.TRANSPARENT','_clear_captured()']}.items():
    script=member(file)
    assert all(k in script for k in needles)
links=json.loads(member('motion/events/links.json'))
cards=json.loads(member('motion/events/index.json'))['items']
rset={r['id'][7:]:r for r in g['recalls']}
def info(c):
 q=c['request']; source,scene,site=q['source'],q['scene'],q['site']; ref=source+':'+scene
 if source=='OT':step=f'ot-approx:{scene}:{site}'
 elif source=='OTA':step=f'ota:{scene}:'+site.split(':')[-1]
 elif source=='NP':step=scene.split(':')[-1]+'/CODE/'+str(site['offset'])
 else:return ref, '-', 'other'
 rule=a['scenes'].get(ref)
 if not rule:z='other'
 elif rule.get('full') and not rule.get('ranges'):z='full'
 elif any(step in [r['start']]+r.get('steps',[])for r in rule['ranges']):z='range'
 else:z='outside'
 return ref,step,z
rr=[(x,c)for x in e if x['gate']=='restricted' for c in x['calls']]
protected={x['id']:x for x,c in rr}
assert protected.keys()==set(a['gallery_entries']) and len(protected)==219 and len(rr)==369
assert not set(protected)&(set(links['gallery'])|set(a['all_ages_gallery_entries']))
assert len({c['request']['use_id']for x,c in rr})==369
raster={c['part']for x,c in rr}
catalog={x['catalog_sha']for x,c in rr}
assert len(raster)==len(catalog)==219 and not raster&catalog
assert not (raster|catalog)&{v['sha256']for v in cards.values()}
pic={p['id']:p for p in g['pictures']}
for k,x in protected.items():
    p=pic[k]
    assert p['kind']=='cg' and p['image']['sha256']==x['catalog_sha'] and (D/p['image']['file']).stat().st_size>0
hist=Counter(h['label']for x in protected.values()for h in x['historical'])
assert hist==summary['age_history']
docs={}
stats=Counter()
scenes=defaultdict(Counter)
for x,c in rr:
    ref,_,key=info(c)
    assert c['reason']=='no-action-link' and c['new']==x['new_gallery']=='still'
    assert c['request']['asset_key'] in a['gallery_assets'] and str(c['request']['use_id']) not in links['story']
    i=c['scene_index'];d=im['scenes'][i]
    if i not in docs:docs[i]=json.loads(pinned(D/'image-library'/d['file'],d['sha256']))
    v=docs[i]['selections'][c['selection_index']]
    assert v['request']==c['request'] and v['status']=='admitted_rendition'
    assert v['gate_policy']=={'kind':'exact_original_dispatch','requires_original_gate':True}
    part,=v['rendition']['parts']
    assert part['sha256']==c['part'] and part['raster_size']==c['raster']
    assert (D/'image-library'/part['path']).stat().st_size==part['bytes']
    stats[key]+=1
    scenes[ref][key]+=1
assert stats=={'full':56,'range':312,'other':1}
assert [c['request']['use_id']for x,c in rr if info(c)[2]=='other']==[51581]
main=[(x,c)for x,c in rr if info(c)[0] in rset]
mixed=[(x,c) for x in e if x['gate']=='all_ages' for c in x['calls'] if c['rated_script']]
assert len(mixed)==55 and len(main)==350
assert all(c['new']=='still' for x,c in mixed if info(c)[2]in ('range','full'))
def count(rows):
    return {'images':len({x['id']for x,c in rows}),'requests':len(rows),'groups':len({x['group']for x,c in rows}),'scenes':len({info(c)[0]for x,c in rows})}
fields={'rating':sorted(a),'scene':sorted({k for v in a['scenes'].values()for k in v}),'recall':sorted({k for r in g['recalls']for k in r}),'picture':sorted({k for p in pic.values() for k in p}),'card':sorted({k for r in cards.values()for k in r}),'selection':sorted({k for d in docs.values() for r in d['selections']for k in r})}
out={'pins':pins,'fields':fields,'all':count(rr),'by_source':{s:count([(x,c)for x,c in rr if c['request']['source']==s])for s in ['OT','OTA','NP']},
     'by_history':hist,'marked':count([(x,c)for x,c in rr if x['positive_h_label']]),'pending':count([(x,c)for x,c in rr if not x['positive_h_label']]),
     'address_crosscheck':stats,'outside_rating_request':51581,'same_script_as_recall':count(main),
     'all_ages_in_rated_scripts':count(mixed),'all_ages_at_rated_coordinate':count([(x,c)for x,c in mixed if info(c)[2]in ('range','full')]),
     'group_total':len(set(x['group']for x,c in rr)),'control':{'recall_table':len(rset),'shared_background_slot':1,'safe_recall_allowlist':0,'gallery_rating_keys':len(a['gallery_assets']),'known_safe_general_recall':0},
     'motion':{'index':len(cards),'links':{k:len(links[k])for k in ['story','gallery']},'restricted_links':0,'digest_overlap':0},
     'scenes':[{'key':k,'ranges':len(v.get('ranges',[])),'full_rule':bool(v.get('full')),'recall':k in rset,'requests':sum(scenes[k].values())} for k,v in sorted(a['scenes'].items())]}
blob=(json.dumps(out,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
target=HERE/'audit.json'
if sys.argv[1:]==['--create']:
    target.open('xb').write(blob)
else:
    assert len(sys.argv)==1 and target.read_bytes()==blob
print('verified',digest(blob),out['all'],out['address_crosscheck'])

