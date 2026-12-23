"""Metadata + byte digest audit only. No image decoding, game or user profile access."""
import hashlib, json, re, sys
from collections import Counter
from pathlib import Path

here=Path(__file__).resolve().parent
Y=here.parents[1]
root=Path.cwd()
D=root/'成品/我们没有翅膀 重制版/formal_data'
library=D/'image-library'
npdir=D.parent/'np-media'
ota=D/'ota-compiled-r01'
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
assert __debug__ and sys.flags.isolated
def sha(data):
    return hashlib.sha256(data).hexdigest()
def signed(data,digest):
    assert sha(data)==digest, digest
    return data
def meta(path,token):
    return json.loads(signed(path.read_bytes(),token))

pin='95bf49de2aab279d98bfa649040407098a46a64bc289067433157b4239b7c53b'
pack=parse(signed((D.parent/'Wingless.pck').read_bytes(),pin))
def gd(name):
    return pack['formal/'+name+'.gd'].decode()
P='formal/np_r10_data/'
nc=json.loads(signed(pack[P+'index.json'],'0b640a57111918dbf94c0444b477222e9a9835737f7a91b7596859c8ff7b844b'))
oi=meta(ota/'manifest.json','bc41552563c262275ab58e3ba0c4b319dff0d8f7f886e9cca6a36aab5da9b7ca')
catalog=meta(D/'gallery-catalog/index.json','77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059')
age=meta(D/'age-rating-r01.json','550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf')
lib=meta(library/'index.json','0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d')
old=meta(D/'presentation-media-index-visual-v2.json','3e216c7446b1c0e277ac2f5e9ad181964fa21b3485ceeec00faf7fbdb5961f63')
pc=meta(library/'pc-native-portraits-r16.json','07962911179862b1f39583550d58e3b304501bffe147a3a213dd843f34f05659')
media=meta(npdir/'index.json','72f7e56ec0384a2de70df035b249c258356fcc4971b7f333fb3f669352cda92b')['by_use_id']
express=meta(npdir/'np-original-expression.json','5324508a76aef270626962641eaca7997f3eda5573ea317700c2ee2e4b968ed1')
native=meta(npdir/'native-face-267.json','e76c61400510957923f5d052673a34429d3d32917a943cb8b9ff93a0e95ed903')
otable=json.loads(gd('ota_gallery_rows').split('const ENTRIES := ',1)[1].replace(',\n}', '\n}'))
assert 'flags["267"] = 1' in gd('ota_gallery_entry') and '(condition != 0) != inverted' in gd('ota_control_ops')
assert '"entry_tag": ""' in gd('np_r10_control') and 'edges.if_true if local[predicate[0]] == predicate[1]' in gd('np_r10_control')
literals={v:k.lower() for k,v in re.findall(r'const (WHITE|BLACK)_LITERAL := "([a-f0-9]{64})"',gd('np_r10_presentation'))}
out={'base':pin,'cases':[],'byte_verified':{},'legacy_jpg':[]}
role_count=Counter()
routes=Counter()

def verify(path,digest,size=None):
    rel=path.relative_to(D.parent).as_posix()
    if rel not in out['byte_verified']:
        # File digest only. No raster library, preview, extraction or conversion.
        with path.open('rb') as f:
            value=hashlib.file_digest(f,'sha256').hexdigest()
        out['byte_verified'][rel]=[value,path.stat().st_size]
    got=out['byte_verified'][rel]
    assert got[0]==digest and (size is None or got[1]==size),rel
    return digest

def part(o):
    key=o['sha256']
    assert o['path']==f'objects/{key[:2]}/{key}.png'
    return verify(library/o['path'],key,o['bytes'])

def one(rows):
    a=list(rows)
    assert len(a)==1,len(a)
    return a[0]

def piece(index,r):
    return one(x for x in index['scenes'] if (x['source'],x['scene'])==(r['source'],r['scene']))

def ota_walk(steps,rec):
    name=rec['scene']
    table=otable[name]
    assert rec['gates']==[['side_ota',table['flag']]] and rec['start']==table['start'] and rec['return_site']==table['ret']['site']
    key=f"ota:{name}:{rec['start']}"
    lookup={s['id']:n for n,s in enumerate(steps)}
    assert steps[lookup[key]]['origin']['site']['record_sha256']==table['entry_record']
    path=[]; decisions=[]
    while True:
        assert key not in path
        path.append(key)
        n=lookup[key]; x=steps[n]
        if x['kind']=='return':
            assert key==table['ret']['step'] and table['ret']['record_sha256']==x['origin']['site']['record_sha256']
            assert x['args']['native_site']['rule']=='caller_pop'
            return [steps[lookup[k]] for k in path],decisions
        if x['kind']=='dispatch':
            node=x['args']['native_site']
            assert node['rule']=='local_relative'
            cond=node['predicate']
            assert (cond,node['invert_gate']) in [({'kind':'always'},False),({'kind':'g0_index','index':267,'element':0},True)]
            choice='target' if (True!=node['invert_gate']) else 'fallthrough'
            dest=node[choice]
            key=f"ota:{name}:{dest['original_offset']}"
            assert dest['scene']==name and key in [q['step']for q in x['candidates']]
            decisions.append([node['offset'],cond['kind'],choice,dest['original_offset']])
        else:
            assert x['kind'] in ('line','action')
            perf=x.get('args',{}).get('performance') or {}
            assert perf.get('state_write',{}).get('destination',{}).get('index')!=267
            key=steps[n+1]['id']

def np_walk(steps,rec):
    byid={s['id']:s for s in steps}
    key=rec['start']
    assert key.endswith('/CODE/0') and rec['chapter_id']=='NP:'+rec['scene']
    path=[];decisions=[]
    while True:
        x=byid[key];z=x['np_node'];ctrl=z.get('control',{})
        assert key not in path
        path.append(key)
        if ctrl:
            kind=ctrl['kind']
            if kind=='return':
                assert key.endswith('/CODE/'+str(rec['return_site'])) and key in gd('gallery_recall')
                return [byid[k]for k in path],decisions
            if kind=='branch':
                assert ctrl['predicate']=={'eq':['entry_tag','']}
                target=ctrl['edges']['if_true']
            else:
                assert kind=='goto'
                target=ctrl['edges']['target']
            assert target in [c['step']for c in x['candidates']]
            decisions.append([z['site']['CODE'],kind,int(target.rsplit('/',1)[1])])
            key=target
        else:
            key=z['next']
            if x['kind']=='jump':
                assert key==x['target']['step']

def inspect(rec,slot):
    source=rec['source'];name=rec['scene'];after=source=='OTA'
    assert rec['id'] in age['recall_entries'] and rec['id'] not in age['all_ages_recall_entries']
    image=rec['image']
    verify(D/image['file'],image['sha256'])
    cm=piece(oi,rec) if after else nc['scenes'][name]
    chapter=meta(ota/cm['file'],cm['sha256']) if after else json.loads(signed(pack[P+cm['file']],cm['sha256']))
    steps=chapter['steps']
    walk,choices=(ota_walk if after else np_walk)(steps,rec)
    reached={x['id']for x in walk}
    shard=piece(lib,rec)
    selections=meta(library/shard['file'],shard['sha256'])['selections']
    legacy=(D/piece(old,rec)['file']).read_bytes()
    rows=json.loads(legacy)
    if isinstance(rows,dict):rows=rows['assets']
    for row in rows:
        if row.get('kind')!='image':continue
        for f in row.get('files',{}).values():
            if not f.endswith('.jpg'):continue
            rid=row['reference']['step_id']
            assert row['reason']=='explicit_product_fallback' and rid.startswith('g08:') and rid not in reached
            out['legacy_jpg'].append([slot,rid,f,(D/f[6:]).exists()])
    result=dict(slot=slot,scene=name,start=rec['start'],end=rec['return_site'],gates=rec['gates'],
                chapter=cm['sha256'],library=shard['sha256'],presentation=sha(legacy),branches=choices,
                trace=[],resources=[],skipped_visual=[],first_line='',lines=0)
    out['cases'].append(result)
    source_by_id={x['id']:x for x in steps}
    by_site={}
    for row in selections:
        req=row['request'];uid=req['use_id'];role=req['role']
        pos=int(req['site'].split(':')[1]) if after else req['site']['CODE']
        assert req['scene']==name and req['source']==source and row['gate_policy']['requires_original_gate']
        role_count[source+'/'+role]+=1
        if after:
            sid=f'ota:{name}:{pos}'
            instr=source_by_id[sid]
            ref=one(q for q in instr['args']['resources'] if q['use_id']==uid)
            assert all(ref[k]==v for k,v in req.items())
            actual=one(o for o in rows if o['reference'].get('use_id')==uid)
            assert actual['kind']=='image' and actual['status']=='staged' and actual['reference']['step_id']==sid
            assert all(actual['reference'][k]==v for k,v in req.items() if k!='role')
            assert actual['native_dependency']['when']['resource_role']==role
            assert actual['r05_canonical_id']==ref['asset_binding']['canonical_id']
        else:
            mat=media[str(uid)];sid=mat['node']
            assert all(mat[k]==v for k,v in req.items()) and sid in reached
            assert mat['selection_status'] in ['selected_hd','selected_original']
        path='direct'
        if uid in (67020,67101):
            view=one(q for q in pc['rows'] if q['request']==req)
            assert view['recipe']=='ban01a' and view['original_sha256']==row['rendition']['parts'][0]['sha256']
            assert actual['files']['main'].endswith(view['original_sha256']+'.png')
            recipe=pc['views'][view['recipe']]
            parts=recipe['parts']+recipe['fragments'][view['original_sha256']]
            path='BAN01A_native'
        elif row['status']=='held_np_original_expression_sidecar':
            expression=express['rows'][str(uid)]
            assert all(mat[k]==v for k,v in expression['request'].items())
            recipe=express['recipes'][expression['recipe']]
            parts=[recipe['master'],recipe['piece']]
            path='np_original_expression'
        else:
            assert row['status']=='admitted_rendition'
            parts=row['rendition']['parts']
            if role=='synchronized_face_crop':
                policy=row['gate_policy']
                assert mat['asset_key']==policy['expected_active_key'] and policy['expected_rgba']==mat['parts'][0]['image']['rgba8_sha256']
                if policy['kind']=='np_active_original_raster_zero_overlay':
                    assert policy['expected_face_overlay_selector']==0
                    path='np_face_zero_overlay'
                else:
                    fallback=native['rows'][str(uid)]
                    assert fallback['request']==req and fallback['alpha_mask'] in native['masks']
                    path='np_face_conditional'
            elif uid==67099:
                assert row['gate_policy']['kind']=='ota_lr201_shared_native_crop' and row['source_crop']['parent_sha256']==parts[0]['sha256']
                path='lr201_crop'
            else:
                assert row['gate_policy']['kind']=='exact_original_dispatch'
        digests=[part(q)for q in parts]
        routes[path]+=1
        result['resources'].append(dict(at=pos,use=uid,role=role,path=path,reached=sid in reached,parts=digests))
        if role in ['background_image','named_scene_image','scene_main']:
            assert pos not in by_site
            by_site[pos]=(uid,digests[0])
    if after:
        for x in steps:
            if x.get('command')!='ota.chapter_visual':continue
            assert x['args']['guard']['kind']=='always' and x['args']['guard']['value']==1
            if x['id'] not in reached:result['skipped_visual'].append(x['origin']['site']['offset'])
    for x in walk:
        if x['kind']=='line':
            if not result['first_line']:result['first_line']=x['id']
            result['lines']+=1
        if after:
            if x.get('command')!='ota.chapter_visual':continue
            at=x['origin']['site']['offset']
            op=x['origin']['site']['opcode']
            word=[p.get('signed') for p in x['args']['parameters']]
            event={'at':at,'op':op,'line_before':result['lines']}
            if op in (34,101):
                event['use'],event['sha']=by_site[at]
            if op==35:event['solid']={0:'black',16777215:'white'}[word[0]]
            if op==97:event['end_black']=word[0]
        else:
            z=x['np_node'];op=z['operation'];at=z['site']['CODE']
            if op=='np.call._PlayVoice':
                sem=z['semantics']
                assert sem['rule']=='voice_first_miss'
                assert media[str(sem['voice']['use_id'])]['reason']=='np_verified_absent_original_voice'
                result['voice_first_miss']=result.get('voice_first_miss',0)+1
            if op not in ['np.call._Flash','np.call._SetTimeZone','np.call._DrawScene','np.call._FadeScene']:continue
            sem=z['semantics']
            word=sem['source_push_order']
            event={'at':at,'op':op,'line_before':result['lines']}
            if op=='np.call._DrawScene':
                items=[media[str(u)] for u in sem['asset_uses']]
                assert all(y['node']==x['id'] for y in items) and len(word)==9
                if at in by_site:
                    event['use'],event['sha']=by_site[at]
                    assert one(y for y in items if y['role']=='scene_main')['use_id']==event['use']
                else:
                    one(y for y in items if y['role']=='generated_solid_scene')
                    event['solid']=literals[word[0]['sha256']]
            elif op=='np.call._Flash':
                assert word[1]==16777215
                event['flash_ms']=word[4]
            elif op=='np.call._SetTimeZone':
                assert word==[0]
            else:
                assert word==[0,2,1000]
                event['end_black']=word[2]
        result['trace'].append(event)
    tr=result['trace']
    first=next(e for e in tr if 'use' in e)
    change=next(e for e in tr if 'use' in e and e['sha']!=first['sha'])
    assert first['line_before']==0
    if after:
        prefix=[e['op'] for e in tr if e['line_before']==0]
        assert prefix[0]==34 and 93 in prefix and 91 in prefix
    else:
        assert first['at']==192 and result['first_line']==rec['first_line']
    result['first']=first;result['next_different']=change
    for n,e in enumerate(tr):
        if 'solid' not in e:continue
        next_pic=next((a for a in tr[n+1:]if 'use'in a),None)
        e['next_picture']=next_pic['at'] if next_pic else None
        e['lines_to_picture']=(next_pic['line_before'] if next_pic else result['lines'])-e['line_before']
    print(slot,name.split(':')[-1],first['use'],change['use'],change['line_before'],result['lines'],
          len(tr),[(e['solid'],e['at'],e['lines_to_picture']) for e in tr if 'solid'in e])

for slot,rec in enumerate(catalog['recalls'],1):
    if rec['source'] in ('OTA','NP'):
        inspect(rec,slot)
assert [x['slot']for x in out['cases']]==list(range(14,27))
out['roles']=dict(role_count)
out['paths']=dict(routes)
out['counts']={src:dict(Counter(e.get('solid','other') for row in out['cases'] if (row['slot']<24)==(src=='OTA') for e in row['trace'])) for src in ('OTA','NP')}
assert sum(role_count.values())==262 and len(out['legacy_jpg'])==171
payload=(json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
print(out['roles'],out['paths'],out['counts'],len(out['byte_verified']),sha(payload))
if sys.argv[1:]==['--write']:
    with (here/'audit.json').open('xb') as f:f.write(payload)
else:
    assert sys.argv[1:]==['--check'] and (here/'audit.json').read_bytes()==payload
