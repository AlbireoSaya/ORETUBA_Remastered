"""Read released event metadata and compare with B1. No image files are opened."""
import argparse, csv, hashlib, json, struct, sys
from pathlib import Path
from collections import Counter, defaultdict

assert __debug__ and sys.dont_write_bytecode and sys.flags.isolated, "python -B -I -X utf8 census.py"
HERE = Path(__file__).resolve().parent
ROOT = next(q for q in HERE.parents if (q/'Galgame.md').is_file())
P = HERE.parents[4]
D = ROOT/'成品/我们没有翅膀 重制版/formal_data'
R = P/'资源组/美术统一/素材去重与CG归类_20261219'
A = P/'资源组/审计/分级场景规模_20261218'
IL = D/'image-library'
PRE = D/'prelude-image-admission'
HIST = R.parent/'1080p批量超分/本地超分交接/全角色事件CG盘点/全覆盖及原场索引.jsonl'
PACK = ROOT/'临时/Wingless-Gallery-20261220/release/gallery02/Wingless.pck'
B = HERE.parent/'motion'
parser=argparse.ArgumentParser()
parser.add_argument('--write',action='store_true',help='create only absent, frozen v1 work products')
parser.add_argument('--coverage',type=Path,default=B/'coverage-r01.json',help='new per-call coverage, prints summary only')
arg=parser.parse_args()
fixed = arg.coverage.resolve()==(B/'coverage-r01.json').resolve()
assert fixed or not arg.write
pins={}
def sha(data):return hashlib.sha256(data).hexdigest()
def data(path,pin=None):
    b=path.read_bytes()
    if pin:assert sha(b)==pin,path
    else:pins[path.relative_to(ROOT).as_posix()]=sha(b)
    return b
def get(path,pin=None):return json.loads(data(path,pin))
def lines(path):return [json.loads(row) for row in data(path).splitlines() if row.strip()]
def table(path):return list(csv.DictReader(data(path).decode('utf-8-sig').splitlines(),delimiter='\t'))
def encode(obj):return (json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()
files={}
def emit(name,blob):
    files[name]=sha(blob)
    if not fixed:return
    if arg.write:
        with (HERE/name).open('xb') as dst:dst.write(blob)
    else:assert (HERE/name).read_bytes()==blob,name
def inventory(doc):return {k:dict(Counter(v)) for k,v in doc.items()}

import struct
def pck_json(pack):
 out={}
 with pack.open('rb') as fd:
  header=fd.read(112);assert header[:4]==b'GDPC' and struct.unpack_from('<5IQ',header,4)==(4,4,7,2,2,112)
  ix,=struct.unpack_from('<Q',header,32);fd.seek(ix)
  for i in range(struct.unpack('<I',fd.read(4))[0]):
   name=fd.read(struct.unpack('<I',fd.read(4))[0]).rstrip(b'\0').decode()
   off,n,chk,flags=struct.unpack('<QQ16sI',fd.read(36))
   assert not flags and off+n+112<=ix and name not in out
   if name.endswith(('.json','.gd','.jsonl')):out[name]=(off+112,n,chk)
 return out
def pck_data(pack,info,name):
 off,n,chk=info[name]
 with pack.open('rb') as fd:
  fd.seek(off);raw=fd.read(n);assert hashlib.md5(raw).digest()==chk
 return raw

assert sha(data(PACK))=='ee3da3d4bde423151a3f83be020f01bd94bb0460a60d211aab50b6692a32d5de'
contents=pck_json(PACK)
def pck(name):return pck_data(PACK,contents,name)
def npdoc(name):return json.loads(pck('formal/np_r10_data/'+name+'.json'))
motion=json.loads(pck('motion/events/links.json'))
assert pck('motion/events/links.json')==data(HERE.parents[1]/'gallery-20261220/mapping/project/motion/events/links.json')
cov=get(arg.coverage)
if fixed:
    assert sha(arg.coverage.read_bytes())=='8747c851946836a468bbe4d9be3535ca7ea65cbcb74ec9e065bf17f80727f9dd'
    r01=get(B/'r01.json')
    contract=data(B/'project/motion/events/contract.gd',r01['hashes']['motion/events/contract.gd']).decode()
    blink=json.loads(contract.split('const BLINK_ONLY := ')[1].splitlines()[0])
for lane in ['gallery','story']:
    assert set(cov[lane])==set(motion[lane])
    for ident,change in cov[lane].items():
        link=motion[lane][ident]
        assert change['id']==link['id'] and change['mode'] in ('still','both','eyes','breath')
        if fixed:
            score=(link['mode']=='motion')+2*(link['id'] not in blink)
            assert ('still','eyes','breath','both')[score]==change['mode']
    if fixed:assert Counter(row['mode'] for row in cov[lane].values())==r01[lane]

rules=get(D/'age-rating-r01.json')
catalog=get(D/'gallery-catalog/index.json',rules['gallery_catalog_sha256'])
pins['gallery-catalog:paired']=rules['gallery_catalog_sha256']
picture={row['id']:row for row in catalog['pictures']}
art=lines(R/'library/entries.jsonl')
gallery={row['id']:row for row in art if row['key'].startswith('g:')}
assert len(gallery)==len(picture)==1159 and gallery.keys()==picture.keys()
key_id={key:e['id'] for e in gallery.values() for key in e['source_keys']}
assert len(key_id)==sum(len(e['source_keys']) for e in gallery.values())==1544
all_art={k for e in art if e['kind']=='cg' for k in e['source_keys']}
for ident,e in gallery.items():
    p=picture[ident]
    assert e['old_kind']==p['kind'] and e['label']==p['label'] and e['sha256']==p['image']['sha256']
    assert (e['gallery_gate']=='restricted')==(ident in rules['gallery_entries'])
    assert (e['gallery_gate']=='all_ages')==(ident in rules['all_ages_gallery_entries'])
    assert (D/p['image']['file']).stat().st_size==e['bytes']
events={k:e for k,e in gallery.items() if e['kind']=='cg'}
assert len(events)==655
age_map={e['picture_id']:e for e in table(A/'鉴赏图.tsv')}
assert age_map.keys()==set(rules['gallery_entries']) and age_map.keys()<=events.keys()
assert set(q['recall_id'] for q in age_map.values())==set(rules['recall_entries'])
assert len(set(q['group'] for q in age_map.values()))==len(table(A/'画组.tsv'))==62
for ident,row in age_map.items():
    assert row['asset']==events[ident]['label'] and row['image_sha256']==events[ident]['sha256']
protected_assets={k.casefold() for k in rules['gallery_assets']}
exact_assets={k for k in key_id if k.casefold() in protected_assets}
assert {key_id[k] for k in exact_assets}==age_map.keys()
assert all(k.casefold().replace('ota:pic.lpk/','ota:pic.lpk:') in {x.casefold() for x in exact_assets} or k.startswith('legacy_game:') for k in rules['gallery_assets'])
prior={r['id']:(n,r)for n,r in enumerate(lines(HIST),1)}
exroot=D/'执行稿/r07'
execution={r['source']+':'+r['scene']:r for r in get(exroot/'manifest.json')['scenes']}
prelude={r['scene']:get(PRE/r['file'],r['sha256'])for r in get(PRE/'index.json')['scenes']}
host=pck('formal/prelude_original_pictures.gd')
assert b'verified_source_picture_part' in host and b'stage_method' in host
images=get(IL/'index.json')
grouped=defaultdict(list)
held=[]
other=Counter()
candidate=[]
ending=[]
all_requests=0
ignored=Counter()
used=set()
seen_keys=set()
assert not set(motion['gallery'])-events.keys()
for i,meta in enumerate(images['scenes']):
    scene_doc=get(IL/meta['file'],meta['sha256'])
    for j,s in enumerate(scene_doc['selections']):
        all_requests+=1
        q=s['request'];key=q['asset_key'];source=q['source'];scene=q['scene'];role=q['role'];uid=str(q['use_id'])
        assert (source,scene)==(meta['source'],meta['scene'])
        native=s.get('evidence',{}).get('native_identity') or ''
        parts=native.split(':')
        nid='picture:'+parts[1]+':'+parts[-1] if len(parts)==4 and parts[0]=='rgba8' else None
        ident=key_id.get(key)
        state=s['status']; fullscene=source+':'+scene
        entry={'request':q,'scene_index':i,'selection_index':j,'status':state,'native':nid}
        if ident not in events:
            if nid in events:
                assert state=='held_unresolved_source_media'
                held.append(entry|{'reason':'native-match-held'})
            elif not ident and nid not in gallery:
                other[(source,role,state)]+=1
                if key in all_art:
                    if state=='admitted_rendition':
                        assert source=='NP' and role=='ending_scene' and q['use_id']==718292
                        ending.append(entry)
                    else:
                        assert state=='held_unresolved_source_media'
                        candidate.append(entry|{'reason':'art-job-only-no-accepted-image'})
            continue
        assert ident==nid,(key,nid,ident)
        if role=='gallery_viewer_layer':
            ignored[role]+=1
            continue
        if state=='held_unresolved_source_media':
            held.append(entry|{'reason':'catalog-member-held'})
            continue
        if source=='Prelude':
            assert state=='held_prelude_activation' and q['use_id'] is None
            call=prelude[scene]['calls'][str(q['site']['pc'])]
            item,=[x for x in call['rows'] if x['request']['asset_key']==key and x['request']['site']==q['site']]
            assert item['request']['scene']==scene and item['stage_method']==role==call['method']
            assert item['scope']=='same_owner_active_original_call' and item['operation']=='file'
            assert item['random_index'] is None and not call['held']
            part=item['parts']['main']
            entry['adapter']=item['proof']
        else:
            assert fullscene in execution and state=='admitted_rendition'
            assert s['rendition']['operation']=='file' and len(s['rendition']['parts'])==1
            part=s['rendition']['parts'][0]
        assert fullscene in events[ident]['visits']
        assert part['path']=='objects/'+part['sha256'][:2]+'/'+part['sha256']+'.png'
        assert (IL/part['path']).stat().st_size==part['bytes']
        seen_keys.add(key)
        entry.update({'part':part['sha256'],'raster':part['raster_size'],'rated_script':fullscene in rules['scenes'],
                      'old':'still','new':'still','reason':'no-action-link'})
        if uid in motion['story']:
            link=motion['story'][uid]
            assert uid not in used and q==link['request'] and ident in motion['gallery']
            assert link['sha']==part['sha256'] or (uid=='82595' and link['sha'].encode() in pck('formal/ota_original_stage.gd'))
            used.add(uid)
            entry.update({'old':link['mode'],'new':cov['story'][uid]['mode'],'action':link['id'],'reason':cov['story'][uid]['reason']})
        grouped[ident].append(entry)
assert used==motion['story'].keys() and exact_assets<=seen_keys and len(ending)==1

# Resolve the sole accepted, positively classified event outside the current gallery.
end=ending[0]
piece,=[e for e in art if e['key']=='h:xxx02a']
assert piece['kind_rule']=='np_ending_portrait' and piece['selected_source_key']==end['request']['asset_key']
assert end['request']['scene'].endswith(':end_oretuba') and end['request']['site']['CODE']==616
end_node=next(r for r in npdoc('end_oretuba')['steps'] if r['id']=='end_oretuba/CODE/616')
assert 718292 in end_node['np_node']['semantics']['asset_uses']
assert b'1160, 616:' in pck('formal/np_r10_presentation.gd') and b'await _credit_picture' in pck('formal/np_r10_presentation.gd')
end_item=get(IL/images['scenes'][end['scene_index']]['file'])['selections'][end['selection_index']]
end_part=end_item['rendition']['parts'][0]
assert (IL/end_part['path']).stat().st_size==end_part['bytes']
end.update({'label':'XXX02A','part':end_part['sha256'],'grade':'unrated-ending-portrait','new':'still','old':'still'})
# Verify exact NP production graph calls for the rating discrepancy.
np_start=next(n for n in npdoc('start_oretuba')['steps'] if n['id']=='start_oretuba/CODE/812')
assert np_start['np_node']['control']['callee']=='a01_b0'
np_b=npdoc('a01_b0')
np_nodes={n['id']:n['np_node'] for n in np_b['steps']}
curr=np_b['entry'];walk=[]
while curr is not None:
    assert curr not in walk
    walk.append(curr);curr=np_nodes[curr]['next']
assert len(walk)==len(np_nodes)==427
classes=Counter()
ledger=[]
def state(calls,field):
    if not calls:return 'not_in_story'
    active=sum(c[field]!='still' for c in calls)
    return 'none' if active==0 else 'full' if active==len(calls) else 'partial'
def group(row):return row['group']
for ident,e in events.items():
    rows=grouped[ident]
    in_age=ident in age_map
    gallery_mode=motion['gallery'].get(ident,{}).get('mode','still')
    after=cov['gallery'].get(ident,{}).get('mode','still')
    evidence=[]
    for job,grade in e['review_labels'].items():
        number,h=prior[job]
        assert grade==h['class']
        exact=h['source_key'] in e['source_keys'] and h['rgba']==ident.rsplit(':',1)[-1]
        evidence.append({'line':number,'job':job,'label':grade,'source_and_native_match':exact})
    mark=any(o['label']=='画面可确认 H' and o['source_and_native_match'] for o in evidence)
    grade='restricted' if in_age else 'conflict' if mark else 'general'
    uses=[r for r in rows if r['rated_script']]
    entry={'id':ident,'label':e['label'],'group':e['gallery_group'],'original_kind':e['old_kind'],
           'classification':e['kind_rule'],'gate':e['gallery_gate'],'grade':grade,'historical':evidence,
           'positive_h_label':mark,'catalog_sha':e['sha256'],'source_keys':e['source_keys'],
           'calls':rows,'old_story':state(rows,'old'),'new_story':state(rows,'new'),
           'old_gallery':gallery_mode,'new_gallery':after,'calls_in_rated_scripts':len(uses)}
    if in_age:
        assert rows and uses and entry['old_story']==entry['new_story']=='none' and gallery_mode==after=='still'
        entry.update({k:age_map[ident][k] for k in ['recall_id','relation','outside','extra_visits']})
    if grade=='conflict':
        one,=rows
        rq=one['request']
        site='a01_b0/CODE/'+str(rq['site']['CODE'])
        node=np_nodes[site];sem=node['semantics']
        assert site in walk and node['operation']=='np.call._DrawScene'
        assert rq['use_id'] in sem['asset_uses'] and sem['source_push_order'][0]==e['label']
        assert not uses and rq['role']=='scene_main' and entry['old_story']==entry['new_story']=='none'
        assert rq['asset_key'] not in protected_assets and gallery_mode==after=='still'
        entry['np_graph']={'chapter':'start_oretuba/CODE/812','step':site,'position':walk.index(site),
          'statement':'_DrawScene','historical_disposition':h['disposition'],'independent_rejection':h['生成记录'],
          'same_scene_evidence':h['同场佐证']}
    if not rows:assert e['label']=='HIY25'
    ledger.append(entry)
assert len(grouped)==655 and sum(bool(e['calls'])for e in ledger)==654
assert len([e for e in ledger if e['grade']=='conflict'])==3
assert sum(r['label']=='KOB21C' and bool(r['outside']) for r in ledger if r['grade']=='restricted')==1
story=[row for row in ledger if row['calls']]
def total(seq):
    all_calls=[call for r in seq for call in r['calls']]
    return {'images':len(seq),'groups':len({group(r)for r in seq}),'calls':len(all_calls),
            'scenes':len({(c['request']['source'],c['request']['scene'])for c in all_calls}),
            'old_images':dict(Counter(r['old_story']for r in seq)),'new_images':dict(Counter(r['new_story']for r in seq)),
            'old_calls':dict(Counter(c['old']for c in all_calls)),'new_calls':dict(Counter(c['new']for c in all_calls)),
            'old_gallery':dict(Counter(r['old_gallery']for r in seq)),'new_gallery':dict(Counter(r['new_gallery']for r in seq))}
def source_total(s):
    rows=[]
    for row in story:
        sub=[x for x in row['calls'] if x['request']['source']==s]
        if sub:rows.append(row|{'calls':sub,'old_story':state(sub,'old'),'new_story':state(sub,'new')})
    return {'cg':total(rows),'restricted':total([x for x in rows if x['grade']=='restricted'])}
restricted=[e for e in ledger if e['grade']=='restricted']
outside=[r for r in restricted if any(not x['rated_script'] for x in r['calls'])]
assert [r['label'] for r in outside]==['KOB21C']
rated_ordinary=[r for r in story if r['grade']!='restricted' and r['calls_in_rated_scripts']]
confirmed=[e for e in restricted if e['positive_h_label']]
summary={
 'story':total(story),'with_ending':{'images':len(story)+1,'old_none':total(story)['old_images']['none']+1,'new_none':total(story)['new_images']['none']+1},
 'gallery_event':total(ledger),'in_all_ages_catalog':total([r for r in story if r['grade']!='restricted']),
 'general_except_conflicts':total([r for r in story if r['grade']=='general']),
 'conflict':total([r for r in story if r['grade']=='conflict']),
 'restricted':total(restricted),'historical_positive_restricted':total(confirmed),
 'restricted_without_positive':total([r for r in restricted if not r['positive_h_label']]),
 'restricted_script_exclusive':total([r for r in restricted if r not in outside]),
 'positive_script_exclusive':total([r for r in confirmed if r not in outside]),
 'age_assets':{'records':len(rules['gallery_assets']),'direct_keys':len(exact_assets),
               'aliases_ota':sum(k.startswith('OTA:PIC.LPK/') for k in rules['gallery_assets']),
               'legacy_keys':sum(k.startswith('legacy_game:') for k in rules['gallery_assets'])},
 'age_history':dict(Counter(h['label']for r in restricted for h in r['historical'])),
 'rated_script_ordinary':{'images':len(rated_ordinary),'calls':sum(r['calls_in_rated_scripts'] for r in rated_ordinary)},
 'by_source':{s:source_total(s)for s in ['OT','OTA','OTR','OTV','NP','Prelude']},
 'reverse':{'scan':all_requests,'scene_files':len(images['scenes']),'held':len(held),
            'outside_held_keys':len({x['request']['asset_key']for x in candidate}),'outside_held_calls':len(candidate),
            'outside_positive':ending,'excluded':dict(ignored)},
 'catalog':dict(Counter(e['kind'] for e in gallery.values())),
 'catalog_reclass':dict(Counter(e['original_kind'] for e in ledger)),
 'new_story_only':[r['label'] for r in story if r['new_story']!='none' and r['new_gallery']=='still'],
 'pins':pins}
if fixed:
    emit('events.jsonl',b''.join(map(encode,ledger)))
    emit('reverse.json',encode({'outside_event':ending,'held_known':held,'held_unmapped_cg_jobs':candidate,
             'all_outside_by_role':[[*k,v] for k,v in sorted(other.items())]}))
    emit('summary.json',encode(summary))
    manifest={'source':sha(Path(__file__).read_bytes()),'outputs':files}
    emit('seal.json',encode(manifest))
print(json.dumps({k:summary[k] for k in ('story','with_ending','new_story_only')},ensure_ascii=False))
