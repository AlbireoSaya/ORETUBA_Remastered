"""Link fixed native data objects to source identities, retaining runtime gaps.

This is an input to the existing U source executors, not a replacement VM or
an automatic cross-source dispatcher. Product mode refuses unresolved ports.
"""
from pathlib import Path
import argparse, collections, hashlib, importlib.util, json, sys
sys.dont_write_bytecode=True
ROOT=Path(r'E:\ZCode Workspace\Galgame')
BORROWED=Path(r'D:\E盘暂存\codex借用')
U=ROOT/'工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/统一运行底座'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb')as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()
def pin(p):
 p=Path(p);return {'path':str(p),'sha256':sha(p),'bytes':p.stat().st_size}
def read_pin(p):
 if sha(p['path'])!=p['sha256']:raise ValueError('PRODUCT_LINK_INPUT_PIN_DRIFT:'+p['path'])
 return json.loads(Path(p['path']).read_text('utf-8'))
def save(p,v):
 with Path(p).open('x',encoding='utf-8')as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def named(manifest,name):
 return next(p for p in manifest['files']if Path(p['path']).name==name)
def build(base_pin,increment_pin,continuation_pin):
 base=read_pin(base_pin);inc=read_pin(increment_pin)
 native=read_pin(named(base,'unit-results.json'))
 base_inventory=read_pin(native['fixed_inventory'])
 metadata={}
 for b in base_inventory['batches']:
  data=read_pin(b['inputs'])
  for u in data['units']:metadata[u['id']]=u
 rows={r['id']:r for r in native['units']}
 increment=read_pin(named(inc,'increment-results.json'))
 for u in increment['units']:
  metadata[u['id']]=u
  rows[u['id']]={'id':u['id'],'source':u['source'],'status':'compiled_data',
   'artifact':u['artifact'],'proof':u['native_proof'],'bytecode':u['bytecode'],'key':u['key']}
 objects={};linked={};aliases={};non_ready=[]
 for uid,row in rows.items():
  unit=metadata[uid]
  if row['status']!='compiled_data':
   non_ready.append({'id':uid,'source':row['source'],'status':unit['status'],
    'reason':unit.get('reason'),'product_compile_blocker':unit.get('product_compile_blocker')})
   continue
  key=row['key']
  if key not in objects:
   proof=read_pin(row['proof']);bc=proof['bytecode']
   if proof['status']!='compiled_data' or proof['identity']['source_sha256']!=row['artifact']['sha256']:
    raise ValueError('PRODUCT_LINK_NATIVE_PROOF_IDENTITY:'+uid)
   if bc!=row['bytecode']or sha(bc['path'])!=bc['sha256']:
    raise ValueError('PRODUCT_LINK_BYTECODE_PIN_DRIFT:'+uid)
   if proof['source_bodies_executed']is not False or not proof['process']['cleanup_ok']:
    raise ValueError('PRODUCT_LINK_NATIVE_PROOF_CONTROL:'+uid)
   objects[key]={'proof':row['proof'],'bytecode':bc}
  original=unit.get('source_original')
  module=Path(original['path']).name if original else unit.get('source_id',uid)
  span=unit.get('source_span')
  fragment=bool(span and uid.startswith('otr:mixed:'))
  item={'id':uid,'source':row['source'],'module':module,'original':original,
    'data_input':row['artifact'],'native_proof':row['proof'],'bytecode':row['bytecode'],
    'kind':'selected_source_fragment'if fragment else'compiled_source_data',
    'offset_space':span.get('offset_space')if fragment else('SOB_code_bytes'if row['source']=='ot'else'source_owner_coordinate'),
    'source_span':span if fragment else None,
    'entrypoints':unit.get('conditions',{}).get('actual_source_body_entrypoints',[])if fragment else[],
    'runtime_execution_enabled':False}
  linked[uid]=item
  for name in {module,Path(module).stem,uid}:
   k=row['source']+':'+name.casefold()
   aliases.setdefault(k,[]).append(uid)
 for key,ids in aliases.items():aliases[key]=sorted(set(ids))
 continuation=read_pin(continuation_pin)
 unresolved=[{'symbol':p['symbol'],'owner':p['owner'],'kind':'runtime_port',
    'reason':p.get('status')or'CORE_RUNTIME_NOT_RELEASED','evidence':continuation_pin}
    for p in continuation['ports']]
 unresolved += [
  {'symbol':'otr.fragment.install-original-offset/1','owner':2802,'source':'otr',
   'sites':[{'module':'s03c_01d2.tob','offset':1174},{'module':'s03c_01d2.tob','offset':1343}],
   'reason':'Original offsets are locators. A legal owned R world/history and full presentation services must bind them; never assign cold PC.'},
  {'symbol':'otr.D2.presentation-and-shared-continuation/1','owner':2802,'source':'otr',
   'reason':'CG/voice/effect/12-16 waits and one shared OT continuation require same-world ownership; choice-only factory cannot execute the fragment.'},
  {'symbol':'ot.GameReset.native667/431B00','owner':2921,'source':'ot','module':'gamereset.sob','source_offset':168,
   'reason':'Actual source prefix/H209 bound; target service beyond the fixed guard remains unattested. No fabricated natural RET.'},
  {'symbol':'ota.compiled-object.normal-loader/1','owner':2804,'source':'ota',
   'reason':'Normal parent/page/input and system capsule providers must consume CAS under a fixed accepted runtime profile.'},
  {'symbol':'otv.compiled-object.normal-loader/1','owner':2805,'source':'otv',
   'reason':'Selected M/connector data require the normal frontend and source-faithful actor/media ownership; component evidence is bounded.'},
  {'symbol':'np.compiled-object.natural-runtime/1','owner':2806,'source':'np',
   'reason':'Original natural loader/service/device/return chain remains separate from controlled BP diagnostics and data bytecode.'},
  {'symbol':'product.save-restore.cross-source/1','owner':2801,'reason':'Persistent save/load across source calls is not established.'},
  {'symbol':'product.full-version.unified-game-acceptance/1','owner':'Network','reason':'No whole fixed product executable and complete unified real-game acceptance.'}]
 d2='otr:mixed:s03c_01d2:1174-2332'
 if d2 not in linked:raise ValueError('PRODUCT_LINK_REQUIRED_D2_FRAGMENT_MISSING')
 sequence=[{'step':1,'source':'ot','module':'s03c_01d.sob','offset_space':'SOB_code_bytes','source_offset':12480,
  'operation':'retain_real_successful_OT_text_wait','runtime_bound':False},
  {'step':2,'source':'otr','operation':'existing_01D_choice_and_accepted17_post17_transaction',
   'condition':'actual accepted row1/result752; preserve R766 fresh0/inherited1','runtime_bound':False},
  {'step':3,'source':'otr','unit':d2,'original_entrypoints':[1174,1343],
   'operation':'source-header/history selects actual original entry; not two fragments to run sequentially','runtime_bound':False},
  {'step':4,'source':'otr','source_offset':2332,'external_skip_source_target':4121,
   'operation':'preserve actual source fallthrough and conditional skip; never synthetic RET','runtime_bound':False},
  {'step':5,'source':'ot','module':'s03c_01d.sob','candidate_offset':13776,'first_text_candidate':13904,
   'operation':'one owner-confirmed shared continuation/presentation handoff','runtime_bound':False}]
 return {'schema':'unified-product-link/1','version':'product-link-r01','base':base_pin,
  'increment':increment_pin,'continuation_contract':continuation_pin,
  'units':linked,'aliases':aliases,'retained_non_ready':non_ready,'unresolved_symbols':unresolved,
  'Ai_D2_insertion_order':sequence,'runtime_allowlist_policy':'per-actual-profile explicit code/bytecode pins; resolution alone never enables execution',
  'counts':{'compiled_unit_ids':len(linked),'physical_native_inputs':len(objects),'retained_non_ready':len(non_ready),
   'inventory_rows':len(rows)},'formal_product_linked':False,'whole_product_compiled':False,
  'unified_product_game_verified':False,'termination_condition_satisfied':False}
def resolve(doc,source,module,offset=None):
 ids=doc['aliases'].get(source+':'+module.casefold(),[])
 if not ids:raise ValueError('PRODUCT_MODULE_NOT_LINKED:'+source+':'+module)
 if len(ids)!=1:raise ValueError('PRODUCT_MODULE_AMBIGUOUS:'+source+':'+module)
 row=doc['units'][ids[0]]
 if row['kind']=='selected_source_fragment'and offset not in row['entrypoints']:
  raise ValueError('PRODUCT_FRAGMENT_SOURCE_ENTRY_REQUIRED:'+str(row['entrypoints']))
 return {'unit':row,'source_offset':offset,'offset_is_locator_not_cold_PC':True,
  'data_resolved':True,'runtime_execution_enabled':False}
def apply_runtime_overlay(doc,overlay_pin):
 overlay=read_pin(overlay_pin)
 for replacement in overlay['units']:
  uid=replacement['id'];row=doc['units'][uid]
  if row['data_input']['sha256']!=replacement['original_data']['sha256']:
   raise ValueError('PRODUCT_RUNTIME_ORIGINAL_IDENTITY:'+uid)
  native=read_pin(replacement['native_proof'])
  if native['identity']['source_sha256']!=replacement['bounded_data']['sha256']or native['status']!='compiled_data':
   raise ValueError('PRODUCT_RUNTIME_BOUNDED_PROOF:'+uid)
  if sha(native['bytecode']['path'])!=native['bytecode']['sha256']:raise ValueError('PRODUCT_RUNTIME_OBJECT_DRIFT:'+uid)
  witness=read_pin(replacement['equivalence_receipt'])
  cases=[c for c in witness['cases']if c['unit']==uid]
  if len(cases)!=2 or not all(c['initializer_returned']and c['control_valid']and c['process']['cleanup_ok']for c in cases):
   raise ValueError('PRODUCT_RUNTIME_EQUIVALENCE_CONTROL:'+uid)
  by_mode={c['mode']:c for c in cases}
  a=by_mode['source'];b=by_mode['native']
  if a['input']['sha256']!=row['data_input']['sha256']or b['input']['sha256']!=native['bytecode']['sha256']:
   raise ValueError('PRODUCT_RUNTIME_EQUIVALENCE_IDENTITY:'+uid)
  if a['value_dump']['sha256']!=b['value_dump']['sha256']:
   raise ValueError('PRODUCT_RUNTIME_FULL_OBJECT_VALUE_MISMATCH:'+uid)
  for case in (a,b):
   if sha(case['value_dump']['path'])!=case['value_dump']['sha256']:raise ValueError('PRODUCT_RUNTIME_VALUE_PROOF_DRIFT:'+uid)
  row['original_bytecode']=row['bytecode'];row['original_native_proof']=row['native_proof']
  row['bytecode']=native['bytecode'];row['native_proof']=replacement['native_proof']
  row['runtime_data_input']=replacement['bounded_data'];row['runtime_representation']='bounded_integer_array_initializer'
  row['runtime_equivalence_receipt']=replacement['equivalence_receipt']
 doc['runtime_overlay']=overlay_pin;doc['version']='product-link-r02-bounded-diagnostic'
 return doc
def write_catalog(out,doc):
 tools=U.parent/'工具';sys.path.insert(0,str(tools))
 from r_vm_tjs_literal import tjs_literal
 ot={x['module']:x for x in doc['units'].values()if x['source']=='ot'}
 data='// fixed native object identities; source runtime allowlist is separate\n'
 data+='global.ProductLinkOtByModule2807='+tjs_literal(ot)+';\n'
 data+='global.ProductLinkD2Data2807='+tjs_literal(doc['units']['otr:mixed:s03c_01d2:1174-2332'])+';\n'
 (out/'product_link_catalog_r01.tjs').write_text(data,'utf-8')
def main():
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
 b=sub.add_parser('build');b.add_argument('--base',type=Path,required=True);b.add_argument('--base-sha256',required=True)
 b.add_argument('--increment',type=Path,required=True);b.add_argument('--increment-sha256',required=True)
 b.add_argument('--continuation',type=Path,required=True);b.add_argument('--continuation-sha256',required=True)
 b.add_argument('--out',type=Path,required=True);b.add_argument('--mode',choices=('diagnostic','product'),default='diagnostic')
 r=sub.add_parser('resolve');r.add_argument('--link',type=Path,required=True);r.add_argument('--link-sha256',required=True)
 r.add_argument('--source',required=True,choices=('ot','ota','otr','otv','np'));r.add_argument('--module',required=True);r.add_argument('--source-offset',type=int)
 o=sub.add_parser('bind-runtime');o.add_argument('--link',type=Path,required=True);o.add_argument('--link-sha256',required=True)
 o.add_argument('--overlay',type=Path,required=True);o.add_argument('--overlay-sha256',required=True);o.add_argument('--out',type=Path,required=True)
 g=sub.add_parser('check-product');g.add_argument('--link',type=Path,required=True);g.add_argument('--link-sha256',required=True)
 a=p.parse_args()
 if a.command=='check-product':
  doc=read_pin({'path':str(a.link),'sha256':a.link_sha256})
  print(json.dumps({'state':'typed_rejected','code':'PRODUCT_RUNTIME_SYMBOLS_UNRESOLVED',
   'unresolved_symbols':doc['unresolved_symbols'],'formal_product_linked':False,
   'unified_product_game_verified':False},ensure_ascii=False));return 2
 if a.command=='resolve':
  result=resolve(read_pin({'path':str(a.link),'sha256':a.link_sha256}),a.source,a.module,a.source_offset)
  print(json.dumps(result,ensure_ascii=False));return 0
 if not a.out.is_absolute()or not a.out.resolve().is_relative_to(BORROWED):raise ValueError('fresh borrowed product output required')
 if a.command=='bind-runtime':
  doc=apply_runtime_overlay(read_pin({'path':str(a.link),'sha256':a.link_sha256}),{'path':str(a.overlay),'sha256':a.overlay_sha256})
  a.out.mkdir();save(a.out/'product-link.json',doc);write_catalog(a.out,doc)
  save(a.out/'manifest.json',{'schema':'unified-product-link-release/1','version':doc['version'],
   'files':[pin(q)for q in sorted(a.out.iterdir())],'linker':pin(Path(__file__)),
   'formal_link':'typed_rejected','code':'PRODUCT_RUNTIME_SYMBOLS_UNRESOLVED','source_bodies_executed':False})
  print(json.dumps({'manifest':pin(a.out/'manifest.json'),'runtime_representations_replaced':len(read_pin(doc['runtime_overlay'])['units']),
   'formal_link':'typed_rejected'},ensure_ascii=False));return 0
 doc=build({'path':str(a.base),'sha256':a.base_sha256},{'path':str(a.increment),'sha256':a.increment_sha256},
  {'path':str(a.continuation),'sha256':a.continuation_sha256})
 a.out.mkdir();save(a.out/'product-link.json',doc)
 save(a.out/'unresolved-symbols.json',{'schema':'product-unresolved-symbols/1','product_link':pin(a.out/'product-link.json'),
  'symbols':doc['unresolved_symbols'],'formal_link':'typed_rejected','code':'PRODUCT_RUNTIME_SYMBOLS_UNRESOLVED'})
 write_catalog(a.out,doc)
 save(a.out/'manifest.json',{'schema':'unified-product-link-release/1','version':'product-link-r01',
  'mode':a.mode,'files':[pin(q)for q in sorted(a.out.iterdir())],'linker':pin(Path(__file__)),
  'formal_link':'typed_rejected','code':'PRODUCT_RUNTIME_SYMBOLS_UNRESOLVED','source_bodies_executed':False})
 print(json.dumps({'manifest':pin(a.out/'manifest.json'),'counts':doc['counts'],
  'unresolved_symbols':len(doc['unresolved_symbols']),'formal_link':'typed_rejected','mode':a.mode},ensure_ascii=False))
 return 2 if a.mode=='product'else 0
if __name__=='__main__':
 try:raise SystemExit(main())
 except (ValueError,KeyError,StopIteration)as exc:
  print(json.dumps({'state':'typed_rejected','reason':str(exc)},ensure_ascii=False));raise SystemExit(2)
