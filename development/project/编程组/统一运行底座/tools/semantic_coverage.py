#!/usr/bin/env python3
"""S2901: frozen-source use sites, parameter modes and evidence associations.

This is an offline index consumer, not a VM, unpacker, scheduler or semantic
completion oracle. Implementations, original evidence and observed execution
are separate facts. No story text is emitted.
"""
from __future__ import annotations
import argparse,collections,gzip,hashlib,io,json,os,re,sys,time,types,zipfile
from pathlib import Path
sys.dont_write_bytecode=True
if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
from semantic_coverage_data import assigned_data,dictionary_assignments,LiteralError

ROOT=Path(__file__).resolve().parents[5]
G=ROOT/'工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组'
U=G/'统一运行底座'
H2=ROOT/'子代理工作区/ISSUE-20261011-02/unified-semantics-20261114/coverage'
D_CACHE=Path(r'D:\E盘暂存\codex借用\临时\unified-semantics-20261114\coverage')
BASELINE=U/'catalog/releases/U1-foundation-r01/manifest.json'
BASELINE_SHA='370d319da5b64273c9fdb6a6bdf1e59596f51fc25f9f24f2990878bc95f2de51'
ALL_SOURCES=('ot','ota','otv','otr','np')
class InputDrift(RuntimeError):pass

def sha(raw):return hashlib.sha256(raw).hexdigest()
def read_json(path):return json.loads(Path(path).read_text('utf-8-sig'))
def write_json(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n','utf-8')
def normalized(path):return str(path).replace('\\','/').casefold()

def numeric_disassembly_tokens(argument):
    """Literal number spellings only; never extract digits from quoted data."""
    if '"' in argument or "'" in argument:return []
    return re.findall(r'(?<![A-Za-z0-9_])[+-]?(?:0[xX][0-9a-fA-F]+|[0-9]+)(?![A-Za-z0-9_])',argument)

def numeric_disassembly_fact(token):
    value=int(token,16 if token.lstrip('+-').lower().startswith('0x') else 10)
    return {'kind':'disassembly_number','value':value,'literal_spelling':token,'u32_hex':f'0x{value&0xffffffff:08X}','i32_view':((value+(1<<31))%(1<<32))-(1<<31),'value_resolution':'instruction_operand_not_call_argument','interpretation':'signed display spelling plus U32/I32 views; consumer signedness remains opcode-specific'}


class Frozen:
    def __init__(self,path=BASELINE,expected=BASELINE_SHA,input_lock=None):
        self.path=Path(path);raw=self.path.read_bytes()
        if sha(raw)!=expected:raise ValueError('baseline manifest drift')
        self.manifest=json.loads(raw);self.archive=Path(self.manifest['small_source']['path'])
        if sha(self.archive.read_bytes())!=self.manifest['small_source']['sha256']:raise ValueError('baseline archive drift')
        self.zip=zipfile.ZipFile(self.archive)
        self.rows={normalized(x['path']):x for x in self.manifest['small_source']['files']}
        self.reads={};self.external_inputs={}
        self.lock={normalized(x['path']):x for x in (read_json(input_lock).get('external_inputs',[]) if input_lock else [])}

    def observe(self,path,raw=None,digest=None,scope='existing decoded/source input'):
        key=normalized(Path(path).resolve());digest=digest or sha(raw)
        if self.lock and (key not in self.lock or self.lock[key]['sha256']!=digest):raise InputDrift('locked external input drift: '+str(path))
        self.external_inputs[key]={'path':str(Path(path).resolve()),'sha256':digest,'scope':scope}

    def read(self,path,expected=None):
        key=normalized(path);row=self.rows.get(key)
        if row:
            raw=self.zip.read(row['archive_member'])
            if sha(raw)!=row['sha256']:raise ValueError('frozen member drift '+str(path))
            origin={'path':row['path'],'sha256':row['sha256'],'kind':'frozen_zip','member':row['archive_member']}
        elif expected:
            raw=Path(path).read_bytes()
            if sha(raw)!=expected:raise ValueError('declared baseline external source drift '+str(path))
            self.observe(path,raw,scope='external exact frozen baseline source')
            origin={'path':str(path),'sha256':expected,'kind':'external_exact_baseline_hash'}
        else:raise ValueError('source is not in frozen U1 inputs: '+str(path))
        self.reads[key]=origin;return raw

    def text(self,path,expected=None):return self.read(path,expected).decode('utf-8-sig')
    def json(self,path):return json.loads(self.text(path))
    def suffix(self,suffix):
        matches=[x for x in self.rows.values() if x['path'].replace('\\','/').endswith(suffix)]
        if len(matches)!=1:raise ValueError('ambiguous frozen suffix '+suffix)
        return Path(matches[0]['path'])


def item_fact(item):
    """Wire selector is NOT automatically a native business selector."""
    kind=item.get('kind','unknown');out={'kind':kind,'wire_selector':item.get('selector'),'tag':item.get('tag'),'flags':item.get('flags')}
    if kind=='empty':
        out.update(value_resolution='encoded_empty',encoded_value=item.get('value'),scope='absent/zero wire item; handler-specific default is separate, not an unresolved expression')
    elif kind in ('integer','int','number','immediate'):
        out['value']=item.get('value');out['value_resolution']='literal'
    elif kind=='string':
        raw=str(item.get('text','')).encode('utf-8','surrogatepass')
        out.update(string_length=len(str(item.get('text',''))),string_sha256=sha(raw),value_resolution='literal_string_redacted')
    elif kind=='expression':
        raw=str(item.get('data_hex',item.get('raw_hex','')))
        out.update(expression_bytes=item.get('data_size'),expression_sha256=sha(raw.encode('ascii','backslashreplace')),value_resolution='runtime_state_required')
    else:out['value_resolution']='unparsed_or_runtime_reference'
    return out


def family(source,opcode,legacy=None):
    # Labels below have explicit source contracts; the remaining entries keep
    # their source/version-specific opcode identity rather than invented names.
    if source=='otr' and opcode==73:return 'presentation.object_bank_lifecycle'
    if source=='otr' and opcode in (100,101):return 'presentation.frame_transition'
    if legacy:
        domain=str(legacy.get('provider_domain','')).lower()
        for token,label in [('text','text.dialogue_flow'),('audio','media.audio_lifecycle'),('bgm','media.audio_lifecycle'),('resource','resource.object_lifecycle'),('control','control.source_flow')]:
            if token in domain:return label
    return 'unclassified.source_opcode'


def frozen_implementation_index(base,source):
    active=[]
    if source=='otr':
        text=base.text(U/'adapters/otr/modules.generated.tjs')
        for m in re.finditer(r'%\[name:"([^"]+)",path:"([^"]+)",sha256:"([a-f0-9]+)"\]',text):
            name,path,digest=m.groups();active.append((name,Path(path),digest))
        active.append(('adapter-r07.tjs',U/'adapters/otr/adapter-r07.tjs',None))
    index=[]
    for name,path,expected in active:
        try:text=base.text(path,expected)
        except (OSError,ValueError) as exc:
            index.append({'name':name,'path':str(path),'status':'baseline_source_unavailable','reason':str(exc)});continue
        functions=[{'name':m.group(1),'line':text.count('\n',0,m.start())+1} for m in re.finditer(r'(?m)^\s*function\s+([A-Za-z_$][\w$]*)\s*\(',text)]
        literal_opcodes=sorted(set(int(x,0) for x in re.findall(r'\bopcode\s*(?:==|===)\s*(0x[0-9a-fA-F]+|[0-9]+)',text)))
        index.append({'name':name,'path':str(path),'sha256':sha(text.encode('utf-8')),'status':'declared_active_source','functions':functions,'literal_opcode_branches':literal_opcodes,'scope':'code presence/branch reference, not proof of correct semantics or execution'})
    return index


class UsageWriter:
    def __init__(self,out,source):
        self.path=out/(source+'-usage.jsonl.gz');self.raw_stream=self.path.open('wb')
        self.stream=io.TextIOWrapper(gzip.GzipFile(filename='',mode='wb',fileobj=self.raw_stream,compresslevel=1,mtime=0),encoding='utf-8',newline='\n')
        self.groups={};self.records=0;self.dynamic=0

    def add(self,row):
        self.stream.write(json.dumps(row,ensure_ascii=False,separators=(',',':'))+'\n');self.records+=1
        dynamic_items=row.get('dynamic_value_items',0)
        self.dynamic+=int((dynamic_items or 0)>0)
        key=row['semantic_key'];g=self.groups.setdefault(key,{'semantic_key':key,'source':row['source'],'domain':row['domain'],'opcode':row.get('opcode'),'family':row['family'],'usage_count':0,'scenes':set(),'product_candidate_scenes':set(),'dynamic_value_sites':0,'parameter_patterns':collections.Counter(),'literal_arg0_values':collections.Counter(),'sample_sites':[]})
        g['usage_count']+=1;g['scenes'].add(row['scene'])
        if row['product_scope']['status'] in ('legacy_unique_candidate','M_unique_candidate','necessary_connection_candidate'):g['product_candidate_scenes'].add(row['scene'])
        if dynamic_items is None:g['_unknown_value_sites']=g.get('_unknown_value_sites',0)+1
        else:g['dynamic_value_sites']+=int(dynamic_items>0)
        g['parameter_patterns'][row.get('parameter_pattern') or '(none)']+=1
        params=row.get('parameters') or []
        if params and params[0].get('value_resolution')=='literal':g['literal_arg0_values'][str(params[0].get('value'))]+=1
        if len(g['sample_sites'])<12:g['sample_sites'].append({'scene':row['scene'],'offset':row['offset'],'site_id':row['site_id'],'product_scope':row['product_scope']['status']})

    def finish(self):
        self.stream.close()
        self.raw_stream.close()
        result=[]
        for key,g in sorted(self.groups.items()):
            unknown=g.pop('_unknown_value_sites',0)
            if unknown:
                g['dynamic_value_sites_known']=g['dynamic_value_sites'];g['dynamic_value_sites']=None
                g['unresolved_call_argument_sites']=unknown;g['dynamic_value_count_status']='not_enumerated; unknown argument values are not known dynamic values'
            g['scene_count']=len(g['scenes']);g['scenes']=sorted(g['scenes']);g['product_candidate_scenes']=sorted(g['product_candidate_scenes'])
            g['parameter_patterns']=dict(g['parameter_patterns'].most_common());g['literal_arg0_values']=dict(g['literal_arg0_values'].most_common())
            result.append(g)
        return result


def build_otr(base,out):
    catalog=assigned_data(base.text(U/'adapters/otr/migration/r_scene_bundle_catalog.tjs'),'RSceneBundleRegistryCatalog')
    resources=base.json(U/'adapters/otr/migration-manifest-r06.json')['resources']
    root=Path(resources['bundles'])
    legacy_path=ROOT/'子代理工作区/ISSUE-20261011-02/v2-r-semantic-coverage-20261029/r-scene-semantic-coverage.json'
    legacy_raw=legacy_path.read_bytes();base.observe(legacy_path,legacy_raw,scope='historical classifications, not current support truth')
    legacy={x['opcode']:x for x in json.loads(legacy_raw)['opcodes']}
    candidate_scenes={Path(x['path']).stem[len('scene_otr_'):].lower() for x in base.rows.values() if '/build/game/story/scene_otr_' in x['path'].replace('\\','/')}
    implementation=frozen_implementation_index(base,'otr');write_json(out/'otr-implementation-index.json',implementation)
    writer=UsageWriter(out,'otr');source_rows=[];errors=[];totals=collections.Counter();opcodes=collections.Counter()
    for entry in catalog:
        scene=entry['source_id'];folder=root/scene;path=folder/'records.json'
        try:
            raw=path.read_bytes();data=json.loads(raw.decode('utf-8-sig'))
            if data['source_sha256']!=entry['source_sha256']:raise ValueError('export source SHA differs from frozen catalog')
            if not data.get('structural_complete'):raise ValueError('existing export is not structurally complete')
            rows=data['records']
            if len(rows)!=data['record_count']:raise ValueError('record count mismatch')
            base.observe(path,raw,scope='existing record export with frozen original SHA identity')
            product={'status':'legacy_unique_candidate' if scene.lower() in candidate_scenes else 'product_connection_or_unused_unresolved','evidence':'frozen legacy scene_otr_* filename membership only; not original-script diff or route reachability'}
            for row in rows:
                op=row['opcode'];params=[item_fact(x) for x in row.get('items',[])];dynamic=sum(p['value_resolution'] in ('runtime_state_required','unparsed_or_runtime_reference') for p in params)
                cond=row.get('condition') or {};condition={'kind':cond.get('kind'),'tag':cond.get('tag'),'dynamic':cond.get('kind') not in ('always','literal','constant')}
                offset=row['start'];key='otr:tob_record:opcode:'+str(op)
                fact={'site_id':f'otr:{scene}:{offset}:record','source':'otr','engine_version':'Lucifen OTR/R frozen U1','scene':scene,'source_sha256':entry['source_sha256'],'offset':offset,'end':row.get('end'),'opcode':op,'domain':'tob_record','semantic_key':key,'family':family('otr',op,legacy.get(op)),'parameters':params,'parameter_pattern':'|'.join(str(p['kind'])+':'+str(p.get('wire_selector')) for p in params),'dynamic_value_items':dynamic,'condition':condition,'product_scope':product,'decoded_export':str(path),'original_raw_sha256':row.get('raw_sha256'),'static_decode':row.get('parse_status'),'native_selector_resolution':'no automatic mapping from wire selector or arg0 to business selector'}
                writer.add(fact);opcodes[op]+=1;totals['record_sites']+=1;totals['dynamic_value_items']+=dynamic;totals['dynamic_conditions']+=int(condition['dynamic'])
            partition_raw=(folder/'partition.json').read_bytes();base.observe(folder/'partition.json',partition_raw,scope='existing source partition')
            partition=json.loads(partition_raw)
            if partition['source_sha256']!=entry['source_sha256']:raise ValueError('partition source identity differs')
            for segment in partition['segments']:
                if segment['kind'] in ('record','header'):continue
                kind=segment['kind'];offset=segment['start'];label='text.literal_flow' if kind=='literal' else 'state.embedded_expression' if 'standalone' in kind else 'control.source_container'
                writer.add({'site_id':f'otr:{scene}:{offset}:{kind}','source':'otr','engine_version':'Lucifen OTR/R frozen U1','scene':scene,'source_sha256':entry['source_sha256'],'offset':offset,'end':segment['end'],'domain':kind,'semantic_key':'otr:'+kind,'family':label,'parameters':[],'parameter_pattern':kind,'dynamic_value_items':int('standalone' in kind),'product_scope':product,'raw_sha256':segment.get('sha256'),'scope':'existing partition position only; expression/control values not reinterpreted'})
                totals[kind+'_sites']+=1
            source_rows.append({'scene':scene,'source_sha256':entry['source_sha256'],'export_path':str(path),'export_sha256':sha(raw),'identity_binding':'frozen source SHA matches existing read-only export; export bytes separately pinned here','records':len(rows),'product_scope':product['status']})
        except (OSError,ValueError,KeyError) as exc:errors.append({'scene':scene,'path':str(path),'error':type(exc).__name__+': '+str(exc)})
    groups=writer.finish()
    for group in groups:
        old=legacy.get(group.get('opcode'))
        if old:
            action=old.get('provider_action')
            matches=[{'path':x['path'],'function':f['name'],'line':f['line'],'sha256':x['sha256']} for x in implementation if x.get('functions') for f in x['functions'] if action and action.lower() in f['name'].lower()]
            branches=[{'path':x['path'],'sha256':x['sha256']} for x in implementation if group['opcode'] in x.get('literal_opcode_branches',[])]
            group['implementation']={'frozen_function_matches':matches,'literal_opcode_branch_references':branches,'legacy_provider_domain':old.get('provider_domain'),'legacy_provider_action':action,'legacy_classification':old.get('classification'),'legacy_report_scope':'historical 2026-10-29 classification, not current correctness','status':'code_reference_present_not_semantically_proven' if matches or branches else 'exact_mapping_not_established'}
        else:group['implementation']={'status':'not_automatically_classified'}
        group['dynamic_source_proof']={'status':'not_promoted_from_component_or_restore_counts','scope':'restore/UI count is not execution evidence for every earlier opcode'}
        if group.get('opcode')==73:group['original_evidence']={'kind':'original_PE_helper_subset','contract':str(ROOT/'子代理工作区/ISSUE-20261011-02/dispatch-20261113-two-layer/executor2723-r-source-oracle/candidate/bank-contract-r02.json'),'scope':'bank helper numeric ownership/ordering subset, NOT proof of opcode73 raw-argument mapping or rendered route'}
    write_json(out/'otr-groups.json',groups);write_json(out/'otr-sources.json',source_rows)
    result={'source':'otr','engine_version':'OTR/R','catalog_entries':len(catalog),'processed_sources':len(source_rows),'totals':dict(totals),'observed_opcodes':{str(k):v for k,v in sorted(opcodes.items())},'semantic_groups':len(groups),'usage_file':str(writer.path),'legacy_product_candidate_scenes':sorted(candidate_scenes),'product_scope_note':'legacy 55 scene names are hints, not a proven unique/necessary-route denominator','unresolved_sources':errors,'semantic_completion_percentage':None,'engine_total_semantics_denominator':'unknown; catalog/source usage is a distinct denominator'}
    write_json(out/'otr-summary.json',result);return result


def build_ot(base,out):
    root=ROOT/'子代理工作区/ISSUE-20261010-06/module-b0/ir-final-02'
    metadata=read_json(root/'metadata.json');manifest=read_json(root/'manifest.json');registry=read_json(root/'registration.json')
    # This producer's exact EXE identity prevents accidental reuse for OTA/R.
    if metadata['exe_sha256']!=registry['exe_sha256']:raise ValueError('OT IR EXE identity mismatch')
    modules={x['module']:x for x in manifest['files']};writer=UsageWriter(out,'ot')
    counts=collections.Counter();handlers=collections.Counter();unresolved=collections.Counter();source_counts=collections.Counter()
    source_pins=[{'path':str(root/n),'sha256':sha((root/n).read_bytes())} for n in ('metadata.json','manifest.json','registration.json')]
    for pin in source_pins:base.observe(pin['path'],digest=pin['sha256'],scope='existing OT version-specific IR metadata')
    # Stream once. Preserve IR reference for all VM opcodes; materialize only
    # call interfaces, not another copy of the million-instruction IR.
    digest=hashlib.sha256()
    with (root/'instructions.jsonl').open('rb') as stream:
        for raw in stream:
            digest.update(raw);x=json.loads(raw);op=x['op'];module=x['module'];counts[op]+=1;source_counts[module]+=1
            if module not in modules or x['module_sha256']!=modules[module]['sha256']:raise ValueError('OT module identity mismatch '+module)
            if x['exe_sha256']!=metadata['exe_sha256']:raise ValueError('mixed OT EXE in IR')
            call=x.get('call') or {};kind=call.get('kind')
            if op not in (4,5):continue
            params=[]
            for operand in x.get('operands',[]):
                # Relocations are address/handler identity, not recovered PUSH
                # arguments. No strings or guessed selectors are emitted.
                rel=[{k:r.get(k) for k in ('space','table','value')} for r in operand.get('relocations',[])]
                params.append({'kind':'vm_operand','expected_class':operand.get('expected_class'),'raw_word':operand.get('raw'),'relocations':rel,'value_resolution':'instruction_operand_not_call_argument'})
            native=call.get('native_index') if op==5 else None
            if op==5:
                if native is None:unresolved['native_index_unresolved']+=1
                else:handlers[native]+=1
                key='ot:native_vector:'+str(native);domain='native_vector';fam='control.system_script_call' if native in (0,1,2) else 'native.handler_unclassified'
            else:key='ot:vm_opcode:4';domain='vm_opcode';fam='control.function_call_return'
            writer.add({'site_id':f'ot:{module}:{x["codeoffset"]}:call','source':'ot','engine_version':'OT SOB0 EXE '+metadata['exe_sha256'],'scene':module,'source_sha256':x['module_sha256'],'offset':x['codeoffset'],'end':x['end_codeoffset'],'opcode':op,'domain':domain,'semantic_key':key,'family':fam,'parameters':params,'parameter_pattern':'|'.join(str(p['expected_class']) for p in params),'dynamic_value_items':None,'call_argument_count':None,'call_argument_runtime_value_count':None,'unresolved_call_arguments':True,'product_scope':{'status':'OT_full_product_source_corpus','evidence':'OT full product scope; static source presence not dynamic route reachability'},'call':call,'call_argument_resolution':'unresolved; no backward PUSH/stack dataflow reconstruction; parameter array is instruction operands only','selector_resolution':'unresolved unless a separate source contract identifies a parameter','control_targets':x.get('control_targets',[]),'reachability':x.get('reachability_bucket'),'decoded_export':str(root/'instructions.jsonl')})
    source_pins.append({'path':str(root/'instructions.jsonl'),'sha256':digest.hexdigest()})
    base.observe(root/'instructions.jsonl',digest=digest.hexdigest(),scope='existing OT full structural IR, streamed without redecoding')
    groups=writer.finish()
    vector=[]
    for row in registry['vector']:
        idx=row['vec_index'];vector.append({**row,'static_site_count':handlers[idx],'product_usage':'statically_observed' if handlers[idx] else 'registered_but_no_static_call_in_413_modules','meaning_status':'handler_semantics_not_inferred_from_registration','runtime_vector_proof':False})
    for g in groups:
        g['implementation']={'status':'frozen_source_presence_separate_from_handler_mapping','entry':str(U/'adapters/ot/manifest-r01.json')}
        g['dynamic_source_proof']={'status':'not_inferred_from_static_call_or_registration'}
    write_json(out/'ot-groups.json',groups);write_json(out/'ot-native-vector.json',vector)
    write_json(out/'ot-vm-enumeration.json',[{**s,'static_sites':counts[s['op']],'usage_status':'statically_observed' if counts[s['op']] else 'enumerated_but_no_static_use','semantic_status':'width/IR specification is not proof of all VM state rules'} for s in metadata['opcode_specs']])
    result={'source':'ot','engine_version':'OT SOB0 only','processed_sources':len(source_counts),'declared_ir_sources':len(modules),'instruction_sites':sum(counts.values()),'vm_opcode_specs':len(metadata['opcode_specs']),'observed_opcodes':dict(sorted(counts.items())),'enumerated_unobserved_opcodes':[x['op'] for x in metadata['opcode_specs'] if counts[x['op']]==0],'registration_calls':len(vector),'unique_registered_handlers':registry['unique_handlers'],'statically_called_vector_entries':len(handlers),'registered_entries_no_static_call':sum(v['static_site_count']==0 for v in vector),'call_interface_sites':writer.records,'semantic_groups':len(groups),'usage_file':str(writer.path),'source_pins':source_pins,'source_counts':dict(sorted(source_counts.items())),'unresolved_call_categories':dict(unresolved),'all_native_call_arguments':'not reconstructed by existing IR; requires stack/dataflow/source-context contracts','engine_total_semantics_denominator':'unknown: static registration is enumerated, virtual/indirect native dispatch and selector/state space not complete','semantic_completion_percentage':None}
    result['declared_modules_without_instruction_rows']=sorted(set(modules)-set(source_counts))
    result['unresolved_call_argument_sites']=writer.records;result['call_argument_dynamic_value_items']=None
    write_json(out/'ot-summary.json',result);return result


def build_ota(base,out):
    profile=base.json(U/'adapters/ota/profile-r01.json')
    catalog=assigned_data(base.text(U/'adapters/ota/runtime/r_scene_bundle_catalog.tjs'),'RSceneBundleRegistryCatalog')
    roots=profile['resourceRoots'];bulk=Path(roots['ota_bulk_bundles']);writer=UsageWriter(out,'ota')
    counts=collections.Counter();formats=collections.Counter();sources=[];errors=[];opaque=[]
    system_path=U/'adapters/ota/runtime/ota_system_probe/ota_system_sob_bundles.tjs'
    system_images=dictionary_assignments(base.text(system_path),'RSceneSystemSobData')
    for entry in catalog:
        formats[(entry.get('format'),entry.get('status'))]+=1
        if entry['status']!='exported':opaque.append({k:entry.get(k) for k in ('source','source_id','source_sha256','status','format','reason')});continue
        scene=entry['source_id']
        try:
            if entry['format'].startswith('TOB'):
                path=bulk/(scene+'.tjs');raw=path.read_bytes();bundles=assigned_data(raw.decode('utf-8-sig'),'RSceneBundleData')
                base.observe(path,raw,scope='existing OTA TOB bundle with frozen original SHA identity')
            else:
                name=entry['source'].lower();image=system_images.get(name,system_images.get(scene.lower()))
                if image is None:raise ValueError('system image absent from frozen binding')
                image_raw=bytes.fromhex(image)
                if sha(image_raw)!=entry['source_sha256']:raise ValueError('system byte image identity differs')
                errors.append({'scene':scene,'format':entry['format'],'source_sha256':entry['source_sha256'],'byte_image_verified':True,'error':'SOB VM/native call decoder association not yet built; never merge with TOB record opcode'})
                continue
            bundle=next((x for x in bundles if x.get('id')==entry['id'] or (x.get('source') or {}).get('sha256')==entry['source_sha256']),None)
            if bundle is None:raise ValueError('matching exported source identity not found')
            src=bundle.get('source') or {}
            if src.get('sha256')!=entry['source_sha256']:raise ValueError('source SHA mismatch')
            records=bundle.get('records',[])
            if not records:raise ValueError('no record array; decoder domain requires explicit consumer')
            for row in records:
                op=row.get('opcode');offset=row.get('start',row.get('offset'));params=[item_fact(x) for x in row.get('items',[])]
                domain='tob_record' if entry['format'].startswith('TOB') else 'sob_vm_opcode'
                writer.add({'site_id':f'ota:{scene}:{offset}:{domain}','source':'ota','engine_version':'OTA '+entry['format'],'scene':scene,'source_sha256':entry['source_sha256'],'offset':offset,'end':row.get('end'),'opcode':op,'domain':domain,'semantic_key':'ota:'+domain+':opcode:'+str(op),'family':'unclassified.source_opcode','parameters':params,'parameter_pattern':'|'.join(str(p['kind'])+':'+str(p.get('wire_selector')) for p in params),'dynamic_value_items':sum(p['value_resolution'] in ('runtime_state_required','unparsed_or_runtime_reference') for p in params),'product_scope':{'status':'OTA_full_source_catalog','evidence':'technical corpus, dynamic reachability unresolved'},'decoded_export':str(path),'original_raw_sha256':row.get('raw_sha256'),'selector_resolution':'wire selector is not native business selector'})
                counts[domain+':'+str(op)]+=1
            sources.append({'scene':scene,'format':entry['format'],'source_sha256':entry['source_sha256'],'export':str(path),'export_sha256':sha(raw),'records':len(records)})
        except (OSError,ValueError,KeyError,LiteralError) as exc:errors.append({'scene':scene,'format':entry.get('format'),'error':type(exc).__name__+': '+str(exc)})
    groups=writer.finish()
    for g in groups:g['implementation']={'status':'not_automatically_mapped_to_native_handler'}
    write_json(out/'ota-groups.json',groups);write_json(out/'ota-sources.json',sources);write_json(out/'ota-nonrecord-catalog.json',opaque)
    result={'source':'ota','catalog_entries':len(catalog),'format_status_counts':[{'format':k[0],'status':k[1],'count':v} for k,v in formats.items()],'processed_sources':len(sources),'record_sites':writer.records,'semantic_groups':len(groups),'domain_opcode_counts':dict(counts),'usage_file':str(writer.path),'unresolved_sources':errors,'excluded_nonrecord_or_blocked_entries':len(opaque),'excluded_scope':'15 system SOB0/1/2, 6 opaque entries, 1 blocked TOB: retained separately with original identity; not silently counted as 172 decoded sources','engine_total_semantics_denominator':'unknown: TOB records and SOB VM/native selector interfaces are distinct domains; system decoder may be pending','semantic_completion_percentage':None}
    write_json(out/'ota-summary.json',result);return result


def load_frozen_dsl_parser(base):
    tools=base.json(U/'adapters/otv/migration-r01.json')['canonical_tools']
    by_name={Path(x['path']).name:x for x in tools};loaded={}
    for name in ('otv_lossless_lines','otv_lossless_blocks'):
        pin=by_name[name+'.py'];raw=base.read(pin['path'],pin['sha256'])
        module=types.ModuleType(name);module.__file__=pin['path']
        # Exact frozen, standard-library-only parser implementation. This does
        # not import any current in-flight adapter or source semantic code.
        sys.modules[name]=module;exec(compile(raw,pin['path'],'exec'),module.__dict__);loaded[name]=module
    return loaded['otv_lossless_blocks'].build_blocks


def dsl_value_fact(raw):
    raw=str(raw).strip();number=re.fullmatch(r'-?(?:0[xX][0-9a-fA-F]+|[0-9]+)(?:\s*//.*)?',raw)
    if number:
        token=raw.split('//',1)[0].strip();return {'kind':'integer','value':int(token,16 if 'x' in token.lower() else 10),'value_resolution':'literal'}
    ints=re.fullmatch(r'-?[0-9]+(?:\s*,\s*-?[0-9]+)+(?:\s*//.*)?',raw)
    if ints:return {'kind':'integer_list','values':[int(x) for x in re.findall(r'-?[0-9]+',raw.split('//',1)[0])],'value_resolution':'literal_list'}
    return {'kind':'string_or_reference','length':len(raw),'sha256':sha(raw.encode('utf-8','surrogatepass')),'value_resolution':'string_redacted_not_automatically_a_dynamic_variable'}


def build_otv(base,out):
    source_index=base.json(U/'adapters/otv/data/raw-source-index-r01.json');parse=load_frozen_dsl_parser(base)
    runtime_index=base.json(U/'adapters/otv/data/runtime_scene_index.json');writer=UsageWriter(out,'otv')
    rows=[];errors=[];types_used=collections.Counter();diagnostics=collections.Counter();scope_counts=collections.Counter()
    # Existing route map was established from the same frozen raw-index SHA.
    # It is a product-scope candidate relation, not proof of reaching all nodes.
    scope_path=H2.parent/'otv/se-usage-r01.json';scope=read_json(scope_path)
    base.observe(scope_path,scope_path.read_bytes(),scope='supplemental product relation pinned to frozen raw-index SHA, not semantic proof')
    expected=sha(base.read(U/'adapters/otv/data/raw-source-index-r01.json'))
    if scope['source_pins']['sha256']!=expected:raise ValueError('OTV scope map uses a different raw corpus')
    unique=set(scope['M_unique_scenes']);connection=set(scope['necessary_connection_scenes'])
    for entry in source_index['scenes']:
        scene=entry['scene'];path=Path(entry['source'])
        try:
            raw=path.read_bytes()
            if sha(raw)!=entry['sha256']:raise ValueError('raw DSL differs from frozen source index')
            base.observe(path,raw,scope='read-only raw DSL, frozen source-index identity')
            parsed=parse(raw);records={x['line']:x for x in parsed['records']}
            for d in parsed['diagnostics']:diagnostics[d['code']]+=1
            product='M_unique_candidate' if scene in unique else 'necessary_connection_candidate' if scene in connection else 'outside_selected_product_or_connection_unresolved'
            count=0
            for node in parsed['nodes']:
                properties=[records[n] for n in node['properties']];fields={x['key']:x.get('value_raw','') for x in properties}
                if 'Tasktype' not in fields:continue
                task_type=fields.get('Tasktype','').split('//',1)[0].strip().strip('"')
                if not task_type:task_type='(type_unresolved)'
                params=[{'name':x['key'],**dsl_value_fact(x.get('value_raw',''))} for x in properties if x['key']!='Tasktype']
                types_used[task_type]+=1;scope_counts[product]+=1;count+=1
                family_name='media.se_lifecycle' if task_type in ('SePlay','SeStop') else 'control.branch_wait' if any(t in task_type for t in ('Jump','Switch','Wait','End')) else 'task.'+task_type
                writer.add({'site_id':f'otv:{scene}:{node["header_line"] or node["open_line"]}:{node["name"] or "anonymous"}','source':'otv','engine_version':'OTV PSV Task DSL (not Lucifen)','scene':scene,'source_sha256':entry['sha256'],'offset':node['start'],'end':node['end'],'source_line':node['header_line'] or node['open_line'],'task_name':node['name'],'header_status':'named' if node['header_line'] else 'anonymous_parser_diagnostic','task_type':task_type,'domain':'task_type','semantic_key':'otv:task:'+task_type,'family':family_name,'parameters':params,'parameter_pattern':'|'.join(p['name']+':'+p['kind'] for p in params),'dynamic_value_items':0,'unresolved_value_items':sum(p['kind']=='string_or_reference' for p in params),'product_scope':{'status':product,'evidence':str(scope_path),'reachability':'not established by filename or route-map membership'},'original_evidence_phases':{'initialization':'not automatically inferred','per_frame':'not automatically inferred','finish':'not automatically inferred','cancel':'not automatically inferred'}})
            rows.append({'scene':scene,'source_sha256':entry['sha256'],'path':str(path),'task_nodes':count,'diagnostic_count':len(parsed['diagnostics']),'product_scope':product})
        except (OSError,ValueError,KeyError) as exc:errors.append({'scene':scene,'error':str(exc)})
    groups=writer.finish()
    for g in groups:
        g['implementation']={'status':'converter/runtime type admission is not proof of original Task state semantics','frozen_runtime_index':str(U/'adapters/otv/data/runtime_scene_index.json')}
        g['original_phases']={'initialize':'unassociated','tick':'unassociated','finish':'unassociated','cancel':'unassociated'}
    write_json(out/'otv-groups.json',groups);write_json(out/'otv-sources.json',rows)
    result={'source':'otv','processed_sources':len(rows),'declared_raw_sources':source_index.get('count',len(source_index['scenes'])),'task_sites':writer.records,'task_types_observed':dict(types_used),'semantic_groups':len(groups),'product_scope_counts':dict(scope_counts),'parser_diagnostics':dict(diagnostics),'unresolved_sources':errors,'frozen_runtime_declared_counts':runtime_index['counts'],'frozen_runtime_count_scope':'historical generated admission/library counts; not 120324 Task semantics proved','scope_map_input':{'path':str(scope_path),'sha256':sha(scope_path.read_bytes())},'usage_file':str(writer.path),'engine_total_semantics_denominator':'unknown: all used Task types can be counted; unused native Task enum/parameter-state domains not fully enumerated','semantic_completion_percentage':None}
    write_json(out/'otv-summary.json',result);return result


def build_np(base,out):
    bundle_text=base.text(U/'adapters/np/runtime/source_bundle.tjs')
    bundles=dictionary_assignments(bundle_text,'NPBgiSourceBundleTable_ISSUE20261011')
    width_ranges=dictionary_assignments(bundle_text,'NPBgiSourceOpcodeWidthRanges_ISSUE20261011')
    write_json(out/'np-bcs-width-enumeration.json',{'ranges':{k:{'start':v['start'],'end':v['end'],'width_words':v['width'],'width_bytes':v['width']*4} for k,v in width_ranges.items()},'width_unit':'32-bit word; byte PC advances width_words*4','program_counter_unit':'byte_offset','status':'declared source-adapter wire widths only; not semantic handler enumeration or support proof'})
    sources=[]
    for name,b in bundles.items():
        raw=bytes.fromhex(b['source_bytes_hex'])
        if sha(raw)!=b['source_sha'] or len(raw)!=b['source_size']:raise ValueError('NP frozen source byte image differs '+name)
        sources.append({k:v for k,v in b.items() if k!='source_bytes_hex'})
    writer=UsageWriter(out,'np');decoder_inputs=[];unresolved=[];domains=collections.Counter()
    for name in ('framework','scrsys._bp','scrgrp3._bp','scrgrp1._bp','scrctrl._bp','scrdrv._bp','mtnmngr._bp','mtnmngrsfo._bp'):
        path=H2.parent/'np/analysis-r01'/(name+'.decoded.json')
        try:
            raw=path.read_bytes();d=json.loads(raw);original=Path(d['path'])
            if not d.get('sha256'):raise ValueError('decoded index does not declare original identity')
            original_raw=original.read_bytes()
            if sha(original_raw)!=d['sha256']:raise ValueError('decoded original source identity drift')
            base.observe(path,raw,scope='existing decoded original source index')
            base.observe(original,digest=d['sha256'],scope='original source backing decoded index')
            domain='bcs_framework' if name=='framework' else 'bp_system_script';domains[domain]+=len(d['instructions'])
            decoder_inputs.append({'path':str(path),'sha256':sha(raw),'original_path':str(original),'original_sha256':d['sha256'],'instructions':len(d['instructions']),'exports':d.get('exports',[]),'scope':'existing decoder output, supplemental original-source relation; no live target implementation consumed'})
            for instruction in d['instructions']:
                text=instruction['text'];m=re.match(r'([A-Za-z0-9_]+)\((.*)\)$',text)
                mnemonic=m.group(1) if m else '(unparsed_disassembly)';arg=m.group(2) if m else ''
                ints=numeric_disassembly_tokens(arg);params=[numeric_disassembly_fact(n) for n in ints]
                if mnemonic=='push_dword' and len(params)==1:
                    operand_offset=instruction['file_offset']+(4 if domain=='bcs_framework' else 1)
                    payload=original_raw[operand_offset:operand_offset+4]
                    if len(payload)!=4 or int.from_bytes(payload,'little')!=(params[0]['value']&0xffffffff):raise ValueError('source dword differs from disassembly spelling')
                    params[0].update(raw_operand_file_offset=operand_offset,raw_operand_hex=payload.hex(),raw_u32=int.from_bytes(payload,'little'),raw_i32=int.from_bytes(payload,'little',signed=True))
                family_name='control.call_return' if any(x in mnemonic.lower() for x in ('call','ret','jump','jc')) else 'state.source_instruction'
                writer.add({'site_id':f'np:{name}:{instruction["code_offset"]}:{domain}','source':'np','engine_version':'NP BGI '+domain,'scene':name,'source_sha256':d['sha256'],'offset':instruction['code_offset'],'file_offset':instruction['file_offset'],'domain':domain,'semantic_key':'np:'+domain+':'+mnemonic,'family':family_name,'mnemonic':mnemonic,'parameters':params,'parameter_pattern':mnemonic+':'+str(len(params)),'dynamic_value_items':0,'unparsed_argument_shape':not(bool(ints) or not arg),'disassembly_sha256':sha(text.encode('utf-8')),'product_scope':{'status':'shared_framework_product_reachability_unresolved','evidence':'not all system functions are observed in Asuka product entry'},'branch_warning':'BP JC0 nonzero/JC1 zero; BCS JC0 currently proven zero; never merge domains'})
        except (OSError,ValueError,KeyError) as exc:unresolved.append({'index':str(path),'error':str(exc)})
    groups=writer.finish()
    for g in groups:g['implementation']={'status':'source disassembly grammar is not target semantic support proof'}
    write_json(out/'np-groups.json',groups);write_json(out/'np-frozen-bcs-corpus.json',sources);write_json(out/'np-decoder-inputs.json',decoder_inputs)
    result={'source':'np','processed_sources':len(sources),'frozen_bcs_byte_images':len(sources),'declared_bcs_instructions':sum(x['instruction_count'] for x in sources),'bcs_width_unknown_count':sum(x['unknown_width_count'] for x in sources),'bcs_instruction_use_map_status':'not generated: preserve existing bundle count without pretending decoded call/selector map','existing_decoded_modules_consumed':len(decoder_inputs),'decoded_instruction_counts_by_domain':dict(domains),'semantic_groups':len(groups),'unresolved_sources':unresolved,'usage_file':str(writer.path),'engine_total_semantics_denominator':'unknown: BCS width coverage does not enumerate BGI native/task/selector semantics; frozen script images not proof of whole engine or Asuka route closure','semantic_completion_percentage':None}
    write_json(out/'np-summary.json',result);return result


def frozen_interfaces(base,out,results):
    """Lexical implementation references. Never promote a branch to support."""
    prefixes={s:normalized(U/('adapters/'+s))+'/' for s in ALL_SOURCES}
    index=[]
    task_types={g['semantic_key'].split(':',2)[-1] for g in read_json(out/'otv-groups.json')} if (out/'otv-groups.json').exists() else set()
    for key,row in sorted(base.rows.items()):
        source=next((s for s,p in prefixes.items() if key.startswith(p)),None)
        # R shared canonical modules are present as actual frozen inputs.
        if source is None and '/原作忠实层/r/' in key and key.endswith('.tjs'):source='otr'
        if not source or not key.endswith('.tjs'):continue
        raw=base.read(row['path'])
        encoding='utf-16' if raw.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-8-sig'
        text=raw.decode(encoding)
        functions=[{'name':m.group(1),'line':text.count('\n',0,m.start())+1} for m in re.finditer(r'(?m)^\s*function\s+([A-Za-z_$][\w$]*)\s*\(',text)]
        if not functions:continue
        branches=[]
        for m in re.finditer(r'\b(selector|sel|opcode|handler|nativeAddress|native_address)\s*(?:==|===)\s*(0x[0-9a-fA-F]+|[0-9]+)',text):
            branches.append({'variable':m.group(1),'literal':int(m.group(2),0),'line':text.count('\n',0,m.start())+1})
        addresses=sorted(set(int(v,16) for v in re.findall(r'\b0x([0-9a-fA-F]{6,8})\b',text) if 0x400000<=int(v,16)<0x800000))
        types_ref=sorted(t for t in task_types if re.search(r'[\'\"]'+re.escape(t)+r'[\'\"]',text)) if source=='otv' else []
        index.append({'source':source,'path':row['path'],'sha256':row['sha256'],'functions':functions,'literal_dispatch_branches':branches,'native_range_address_literals':addresses,'task_name_literals':types_ref,'status':'frozen_code_reference_only','limitations':'address/string/branch occurrence does not prove registration, reachability, parameter interpretation or original semantics'})
    write_json(out/'frozen-implementation-interfaces.json',index)
    vector={x['vec_index']:x for x in read_json(out/'ot-native-vector.json')} if (out/'ot-native-vector.json').exists() else {}
    for result in results:
        source=result['source'];path=out/(source+'-groups.json')
        if not path.exists():continue
        groups=read_json(path)
        for group in groups:
            refs=[];key=group['semantic_key'];native=None
            if source=='ot' and key.startswith('ot:native_vector:'):
                try:native=vector.get(int(key.rsplit(':',1)[-1]),{}).get('handler_va')
                except ValueError:pass
            for module in index:
                if module['source']!=source:continue
                reason=[]
                if native and native in module['native_range_address_literals']:reason.append('native_handler_address_literal')
                if source=='otv' and key.split(':',2)[-1] in module['task_name_literals']:reason.append('Task_type_string_literal')
                if source in ('otr','ota') and any(b['variable']=='opcode' and b['literal']==group.get('opcode') for b in module['literal_dispatch_branches']):reason.append('same_version_opcode_branch')
                if reason:refs.append({'path':module['path'],'sha256':module['sha256'],'relation':reason})
            group['frozen_implementation_relations']={'references':refs,'status':'lexical_mapping_not_semantic_conformance'}
        write_json(path,groups)
    return {'files':len(index),'functions':sum(len(x['functions']) for x in index),'status':'presence separate from correctness'}


def evidence_relations(base,out):
    def artifact(rel,scope):
        p=H2.parent/rel
        if not p.exists():return {'path':str(p),'status':'not_present_at_build','scope':scope}
        raw=p.read_bytes();base.observe(p,raw,scope='supplemental original/target evidence, independently scoped')
        return {'path':str(p),'sha256':sha(raw),'status':'located_not_automatically_independently_validated','scope':scope}
    families=[
      {'source':'ot','family':'control.source_request','usage_keys':['ot:native_vector:0','ot:native_vector:1','ot:native_vector:2'],'U1_implementation':'existing boundary harness; new controller is a separate U2 revision','phases':{'initialize':'original source request state transitions guest','tick':'not full scheduler proof','finish_return':'nested RET/replace/rollback guest subset','cancel':'not whole source cancellation lifecycle'},'evidence':[artifact('ot/original-request-family-r01.json','original VM/dispatcher 9-state guest, not native media')],'dynamic_values':'request PUSH arguments/selector string relationships still require dataflow contracts'},
      {'source':'ot','family':'state.configuration_getter','native_handler_va':0x418A00,'usage_keys':['ot:native_vector:9'],'U1_implementation':'new corrected U2 table must not be backdated into U1','phases':{'initialize':'95 original constructor fields','tick':'getter behavior by group/low8 selector','finish_return':'call/writeback subset','cancel':'settings persistence/load lifecycle not established'},'evidence':[artifact('ot/original-config-getter-r04.json','2352 original guest checks, group0 mapping correction'),artifact('ot/config-getter-contract-r01.json','source ABI/field table; target conformance separate')]},
      {'source':'ota','family':'state.clock_object','U1_implementation':'present_but_original_semantic_basis_challenged: old string/refcount interpretation conflicts with original clock vtable/API','new_target_review':'S2904-v1-r01 needs rework B1: recoverable allocation failure must return2; normal state/limited consumer passed separately','native_entry_range':['0x41A210','0x41A2E0'],'phases':{'initialize':'original constructor/resize/alloc/bounds matrix; new target allocation-failure contract rejected','tick':'running/set/nested pause/resume/wrap original guest','finish_return':'source func_lib call/RET bounded consumer, not production scheduler timing','cancel':'free/allocation behavior subset, not whole task cancellation'},'evidence':[artifact('ota/clock-family-source-usage-r02.json','44 sites/9 SOB: resize1/reset21/elapsed22; other APIs not fabricated as product-used'),artifact('ota/original-clock-family-r01.json','original PE guest state matrix'),artifact('ota/original-clock-consumer-r02.json','original func_lib bounded waiting/RET'),artifact('ota/delivery-manifest-S2904-v1-r01.json','new target family fixed candidate, not baseline'),artifact('review-ota/S2904-v1-r01-review-r01.md','independent review: normal states/47 checks limited pass, allocation return2 requires rework'),artifact('ota/wait-function-state-family-r01.json','14 original wait states; strict signed > and mandatory first yield'),artifact('ota/priority-state-family-r01.json','17 original priority states; not target implementation proof')]},
      {'source':'otr','family':'presentation.object_bank_lifecycle','usage_keys':['otr:tob_record:opcode:73'],'U1_implementation':'code presence and source oracle subset; new U2 canonical geometry consumer separate','phases':{'initialize':'ELG anchors/kind/bank/mode original PE subset','tick':'new target queue/secondary pass subset','finish_return':'directed clear/owned layers target fixture','cancel':'new family investigation, not whole route'},'evidence':[artifact('otr/probes/object-geometry-r02/receipt.json','37 original PE cases; anchors not PNG dimensions, no original pixel claim')]},
      {'source':'otv','family':'media.se_lifecycle','usage_keys':['otv:task:SePlay','otv:task:SeStop'],'U1_implementation':'lane0/constant wait/stopAll assumptions require original phase-specific review','phases':{'initialize':'factory/dispatch ELF guest subset','tick':'separate original frame handler/predicate 450-case guest; opaque CRI effects stubbed','finish_return':'frame-mode two-slot idle/Div completion contract distinct from initializer','cancel':'source guest TaskAdvance/stop seams explicit; full original audio fidelity not proved'},'evidence':[artifact('otv/native-se-dispatch-r01.json','initializer only: does NOT prove full Wait semantics'),artifact('otv/native-se-fade-duration-r01.json','Div arithmetic subset, media APIs stub'),artifact('otv/native-se-frame-r01.json','450 cases/9 modes original frame handler and status predicate, opaque CRI effects stubbed'),artifact('otv/initialization-only-errata-r01.json','withdraws erroneous generalization from initializer-only Wait observation'),artifact('otv/runtime-freeze-r02c.json','new target revision; real consumer still has distinct restore/resource gates')],'erratum':'Wait not read by initializer cannot be generalized to per-frame Task waiting'},
      {'source':'np','family':'control.source_task_call_return','U1_implementation':'controlled source model blocked at actual task call/return; no renderer equivalence','phases':{'initialize':'framework/sys129 reads byte0x66, conditional 24E call','tick':'portable BP manager task experiment, not whole BCS product','finish_return':'result ring14EF0 and source lifecycle separately observed','cancel':'original PE filter unregister subset only'},'evidence':[artifact('np/probe-semantic-r09/stdout.json','portable BP same session task/filter natural return, not BCS/common host or AV')],'dependency_correction':'sys129 is source byte0x66 dependent, not field353; BP JC0 nonzero vs current BCS JC0 zero'}
    ]
    value={'schema':'s2901-evidence-relations/1','baseline':BASELINE_SHA,'policy':'new original/target evidence is an overlay, not a mutation of U1 implementation or proof of whole semantics; artifacts located/hash-bound, owner/selftest independent-review states remain separate','families':families,'global_unknowns':['complete version-specific native/virtual dispatch and selector enums','system-library callable API contracts beyond enumerated static sites','product unique/necessary connections validated by source semantics rather than filename alone','original object/parameter state equivalence outside discriminating experiments','completion/cancel/cleanup interactions not implied by initialization success'],'dynamic_value_policy':'A runtime-dependent value is not itself an unknown language/dispatch rule; no requirement to enumerate all values or memory states.'}
    write_json(out/'evidence-relations.json',value);return value


def query(path,source=None,opcode=None,family_filter=None,product_only=False,limit=100,native_index=None):
    path=Path(path);seen=0
    with gzip.open(path,'rt',encoding='utf-8') as f:
        for line in f:
            row=json.loads(line)
            if source and row['source']!=source:continue
            if opcode is not None and row.get('opcode')!=opcode:continue
            if native_index is not None and (row.get('call') or {}).get('native_index')!=native_index:continue
            if family_filter and row['family']!=family_filter:continue
            if product_only and row['product_scope']['status']!='legacy_unique_candidate':continue
            print(json.dumps(row,ensure_ascii=False));seen+=1
            if limit and seen>=limit:break
    return seen


def main():
    ap=argparse.ArgumentParser(description=__doc__);sub=ap.add_subparsers(dest='command',required=True)
    build=sub.add_parser('build');build.add_argument('--sources',nargs='+',choices=ALL_SOURCES,default=list(ALL_SOURCES));build.add_argument('--out',type=Path,required=True);build.add_argument('--input-lock',type=Path)
    q=sub.add_parser('query');q.add_argument('--usage',type=Path,required=True);q.add_argument('--opcode',type=int);q.add_argument('--native-index',type=int);q.add_argument('--family');q.add_argument('--product-candidates-only',action='store_true');q.add_argument('--limit',type=int,default=100)
    args=ap.parse_args()
    if args.command=='query':query(args.usage,opcode=args.opcode,family_filter=args.family,product_only=args.product_candidates_only,limit=args.limit,native_index=args.native_index);return 0
    out=args.out.resolve()
    if not any(out==p or p in out.parents for p in ((U/'catalog/semantics').resolve(),H2.resolve(),D_CACHE.resolve())):raise ValueError('output must stay within assigned semantic catalog/coverage roots')
    out.mkdir(parents=True,exist_ok=False)
    base=Frozen(input_lock=args.input_lock);results=[]
    for source in args.sources:
        if source=='otr':results.append(build_otr(base,out))
        elif source=='ot':results.append(build_ot(base,out))
        elif source=='ota':results.append(build_ota(base,out))
        elif source=='otv':results.append(build_otv(base,out))
        elif source=='np':results.append(build_np(base,out))
        else:results.append({'source':source,'status':'consumer_not_yet_built','unknown_denominator':True})
    interfaces=frozen_interfaces(base,out,results);evidence_relations(base,out)
    if base.lock and set(base.lock)!=set(base.external_inputs):raise InputDrift('rebuild did not consume exactly the locked external input set')
    value={'schema':'s2901-semantic-use-map/1','version':'S2901-v1-r04','baseline':{'manifest':str(BASELINE),'sha256':BASELINE_SHA,'archive_sha256':base.manifest['small_source']['sha256']},'sources':results,'unprocessed_sources':[s for s in ALL_SOURCES if s not in args.sources],'implementation_inputs':list(base.reads.values()),'external_inputs':list(base.external_inputs.values()),'frozen_interface_index':interfaces,'status':'versioned_use_map_with_explicit_denominator_unknowns_not_semantic_completion','no_story_text_emitted':True,'no_original_execution_or_unpack':True,'overall_percentage':None,'tool_inputs':[{'path':str(p),'sha256':sha(p.read_bytes())} for p in (Path(__file__),Path(__file__).with_name('semantic_coverage_data.py'),Path(__file__).with_name('semantic_coverage_test.py'))]}
    write_json(out/'manifest.json',value)
    print(json.dumps({'out':str(out),'sources':[{'source':x['source'],'processed':x.get('processed_sources'),'groups':x.get('semantic_groups'),'unresolved':len(x.get('unresolved_sources',[]))} for x in results]},ensure_ascii=False));return 0


if __name__=='__main__':raise SystemExit(main())
