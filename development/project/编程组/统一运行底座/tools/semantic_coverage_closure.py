"""Incremental, evidence-bounded compilation gate over fixed S2901 sites.

This does not infer semantics from opcode names, code presence or a sample pass.
It never treats the number of technical groups as a behavioral denominator.
"""
from pathlib import Path
import argparse,collections,gzip,hashlib,json

ROOT=Path(__file__).resolve().parents[5]
DROOT=Path(r'D:\E盘暂存\codex借用\临时\unified-semantics-20261114\coverage')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,v):
    with p.open('x',encoding='utf-8')as f:f.write(json.dumps(v,ensure_ascii=False,indent=2)+'\n')
def matches(r,selector):
    if selector.get('semantic_keys') and r.get('semantic_key')not in selector['semantic_keys']:return False
    if selector.get('opcodes') and r.get('opcode')not in selector['opcodes']:return False
    if selector.get('task_types') and r.get('task_type')not in selector['task_types']:return False
    if selector.get('exports') and r.get('export_name')not in selector['exports']:return False
    return True
def selected(r,source):
    if source in ('ot','ota','np'):return True
    status=r.get('product_scope',{}).get('status')
    return status in ('legacy_unique_candidate','M_unique_candidate','necessary_connection_candidate')
def iter_rows(path):
    with gzip.open(path,'rt',encoding='utf-8')as f:
        for line in f:yield json.loads(line)
def build(args):
    config=json.loads(args.input.read_text('utf-8'));out=args.out.resolve()
    if DROOT.resolve() not in out.parents:raise ValueError('fresh assigned D coverage subdirectory required')
    out.mkdir(parents=True,exist_ok=False)
    inputs=config['fixed_inputs']
    for pin in inputs:
        if sha(Path(pin['path']))!=pin['sha256']:raise ValueError('fixed closure input drift: '+pin['path'])
    families=config['families'];by_source=collections.defaultdict(list)
    for family in families:
        if not family.get('compilation_gates'):raise ValueError('a family with no explicit gate contract cannot be approved')
        family['usage']={'all_static_sites':0,'explicit_product_candidates':0,'other_or_unresolved_scope_sites':0,'scenes':set(),'sample_sites':[]}
        by_source[family['source']].append(family)
    links=gzip.open(out/'site-links.jsonl.gz','xt',encoding='utf-8',compresslevel=1)
    linked_keys=collections.defaultdict(set);unattached=[]
    try:
        for source in ['ot','ota','otr','otv','np']:
            for row in iter_rows(Path(config['baseline_data_root'])/(source+'-usage.jsonl.gz')):
                for family in by_source[source]:
                    if family.get('input_domain') in ('np_named_calls','np_product_bytecode'):continue
                    if not matches(row,family['selector']):continue
                    consume(family,row,source,links);linked_keys[source].add(row['semantic_key'])
            for group in json.loads((Path(config['baseline_data_root'])/(source+'-groups.json')).read_text('utf-8')):
                if group['semantic_key']not in linked_keys[source]:
                    unattached.append({'source':source,'semantic_key':group['semantic_key'],'static_site_count':group['usage_count'],'status':'no_scoped_closure_contract_associated; not equivalent to unsupported or known semantics'})
        for row in iter_rows(Path(config['np_named_call_overlay'])):
            row={**row,'scene':row['source_id'],'offset':row['code_offset']}
            for family in by_source['np']:
                if family.get('input_domain')=='np_named_calls' and matches(row,family['selector']):consume(family,row,'np',links)
        raw_groups=collections.Counter();linked_raw=set()
        for row in iter_rows(Path(config['np_product_instruction_overlay'])):
            row={**row,'site_id':'np:'+row['source_id']+':'+str(row['code_offset'])+':original_bcs','scene':row['source_id'],'offset':row['code_offset']}
            raw_groups[row['opcode']]+=1
            for family in by_source['np']:
                if family.get('input_domain')=='np_product_bytecode' and matches(row,family['selector']):
                    consume(family,row,'np',links);linked_raw.add(row['opcode'])
        for opcode,count in raw_groups.items():
            if opcode not in linked_raw:unattached.append({'source':'np','semantic_key':'np:original_product_bcs:opcode:'+str(opcode),'static_site_count':count,'status':'no_scoped_closure_contract_associated; named_export contracts are separate and may consume this opcode internally'})
    finally:links.close()
    for family in families:
        u=family['usage'];u['scene_count']=len(u.pop('scenes'))
        gaps=[{'gate':k,**v}for k,v in family['compilation_gates'].items()if v['status']!='satisfied_for_declared_domain']
        family['remaining_before_product_compilation']=gaps
        family['product_compilation_allowed']=not gaps
        family['assessment_domain']='full_selected_product_scope, not the separately reviewed bounded component domain'
        family['reviewed_bounded_scope_still_available']=bool(family['evidence'])
        family['decision']='declared_domain_only' if not gaps else 'blocked_for_full_selected_product_scope'
        family['priority_weight']=sum(v['severity'] for v in gaps)
    # Counts only rank reuse potential. They do not measure knowledge/coverage.
    families.sort(key=lambda f:(-f['priority_weight'],-f['usage']['explicit_product_candidates'],-f['usage']['all_static_sites'],f['id']))
    for i,family in enumerate(families,1):family['priority_order']=i
    save(out/'families.json',families);save(out/'unattached-navigation-groups.json',unattached)
    save(out/'engine-enumeration-boundaries.json',config['engine_boundaries'])
    manifest={'schema':'semantic-closure-assessment/1','version':config['version'],'baseline':config['baseline_version'],
        'input_config':{'path':str(args.input),'sha256':sha(args.input)},'input_pins':inputs,'family_assessments':len(families),
        'product_compilation_allowed_families':[f['id']for f in families if f['product_compilation_allowed']],
        'rule':'only explicitly satisfied gates for the declared parameter/state/scene domain permit compilation; missing usage, code presence, static values and sample passes never fill a gate',
        'rank_basis':'remaining gate severity then relevant static reuse; no behavioral denominator or completion percentage',
        'site_links':{'path':str(out/'site-links.jsonl.gz'),'sha256':sha(out/'site-links.jsonl.gz')},
        'unattached_groups_meaning':'navigation inventory only, not a behavioral completion denominator','no_game_or_asset_scan':True,
        'files':[{'path':str(p),'sha256':sha(p),'bytes':p.stat().st_size}for p in sorted(out.iterdir())if p.is_file()]}
    save(out/'manifest.json',manifest)
    lines=['# 五源语义闭合优先表','',config['scope_note'],'','静态站点只表示复用潜力；同一站点可依赖多个共享族，不可累加为完成率。完整产品编译许可需同时满足来源规则、参数/状态域、目标实际消费、生命周期、依赖和场景筛选；本表不把少量样本扩成全域。','', '|序|共享族|候选站点 / 全静态|还差什么才可编入选定产品|','|---|---|---|---|']
    for f in families:
        todo='；'.join(g['requirement']for g in f['remaining_before_product_compilation'])
        lines.append('|'+str(f['priority_order'])+'|'+f['id']+'|'+str(f['usage']['explicit_product_candidates'])+' / '+str(f['usage']['all_static_sites'])+'|'+todo+'|')
    lines += ['','所有未知/未关联项另见 unattached-navigation-groups.json；原引擎已枚举但产品未出现的项见 engine-enumeration-boundaries.json。当前值未求与规则未知严格分列。','', '反查：`semantic_coverage_closure.py query --data <本目录> --family <id> --limit 10`。site-links 每行保留原 SHA、code/file 或原 DSL 行及 scene；不包含原剧本文本。']
    (out/'README.md').write_text('\n'.join(lines)+'\n','utf-8')
    print(json.dumps({'families':len(families),'compile_allowed':manifest['product_compilation_allowed_families'],'manifest':str(out/'manifest.json'),'sha256':sha(out/'manifest.json')},ensure_ascii=False))
def consume(family,row,source,links):
    u=family['usage'];u['all_static_sites']+=1;is_product=selected(row,source)
    u['explicit_product_candidates' if is_product else 'other_or_unresolved_scope_sites']+=1;u['scenes'].add(row.get('scene',row.get('source_id')))
    site={k:row[k]for k in ['site_id','source_sha256','scene','source_id','offset','code_offset','file_offset','source_line','semantic_key','task_type','export_name']if k in row}
    if len(u['sample_sites'])<5:u['sample_sites'].append(site)
    links.write(json.dumps({'family_id':family['id'],'product_candidate_filter_match':is_product,**site},ensure_ascii=False,separators=(',',':'))+'\n')
def query(args):
    shown=0;hits=0
    for row in iter_rows(args.data/'site-links.jsonl.gz'):
        if row['family_id']!=args.family:continue
        if args.product_only and not row['product_candidate_filter_match']:continue
        hits+=1
        if shown<args.limit:print(json.dumps(row,ensure_ascii=False));shown+=1
    print(json.dumps({'matched':hits,'shown':shown,'static_usage_only':True}))

def export_inputs(args):
    """Adapt fixed existing source-data units to existing compile/run inputs.

    No new IR, source rewriting, asset copying or game execution. A successful
    data compilation never satisfies the separate product contracts.
    """
    config=json.loads(args.input.read_text('utf-8-sig'));out=args.out.resolve()
    if DROOT.resolve()not in out.parents:raise ValueError('fresh assigned D coverage output required')
    if config.get('schema')!='unified-product-compilation-inputs/1':raise ValueError('unsupported compilation input schema')
    out.mkdir(parents=True,exist_ok=False)
    proof_pin=config['tjs_preflight_receipt'];proof_path=Path(proof_pin['path'])
    proof=None
    if sha(proof_path)==proof_pin['sha256']:
        proof=json.loads(proof_path.read_text('utf-8'))
    compiled={row['sha256']:row for row in (proof or {}).get('inputs',[])if row.get('passed')}
    required=('source_rule','product_selection','parameter_domain','initial_state','target_consumption','lifecycle','dependencies','entry_exit')
    selection={'schema':'unified-job-selection/1','sources':[],'profiles':{},'requests':{},
        'product_input_version':config['version'],'scope':'bounded existing source consumers only; not a whole product executable'}
    rows=[];inputs=[]
    for unit in config['units']:
        row={'id':unit['id'],'source':unit['source'],'artifact':unit['artifact'],
             'original_source':unit.get('original_source'),'unknown_control_contracts':unit['unknown_control_contracts'],
             'product_contracts':unit['product_contracts'],'conversion_command':unit['conversion_command'],
             'consumer_command':unit['consumer_command'],'status':'refused','typed_errors':[]}
        artifact=unit['artifact'];path=Path(artifact['path'])
        if not path.is_file()or sha(path)!=artifact['sha256']:
            row['typed_errors'].append({'code':'INPUT_PIN_MISMATCH','path':str(path),'expected':artifact['sha256']})
        if proof is None or not proof.get('process_valid')or artifact['sha256']not in compiled:
            row['typed_errors'].append({'code':'TJS_EXACT_BYTES_NOT_COMPILED','required_receipt':proof_pin})
        for support in unit.get('identity_evidence',[]):
            p=Path(support['path'])
            if not p.is_file()or sha(p)!=support['sha256']:
                row['typed_errors'].append({'code':'SOURCE_IDENTITY_EVIDENCE_DRIFT','path':str(p)})
        gates=unit['product_contracts']
        unresolved=[key for key in required if gates.get(key,{}).get('status')!='satisfied_for_declared_domain']
        # Explicit unknown controls cannot disappear through a partial gate list.
        if unit['unknown_control_contracts']and'unresolved_controls'not in unresolved:
            unresolved.append('unresolved_controls')
        row['remaining_before_product']=unresolved
        row['product_compilation_allowed']=not unresolved
        if args.level=='product'and unresolved:
            row['typed_errors'].append({'code':'PRODUCT_CONTRACTS_UNCLOSED','requirements':unresolved,
                'sites':unit['unknown_control_contracts']})
        profile=unit['consumer_profile'];p=Path(profile['path'])
        if not p.is_file()or sha(p)!=profile['sha256']:
            row['typed_errors'].append({'code':'CONSUMER_PROFILE_PIN_MISMATCH','path':str(p)})
        if not row['typed_errors']:
            row['status']='data_compiled_only'if args.level=='data'else'product_unit_admitted'
            row['native_bytecode']=compiled[artifact['sha256']].get('bytecode')
            source=unit['source']
            if source in selection['sources']:raise ValueError('one explicit bounded profile per source in this input adapter')
            selection['sources'].append(source);selection['profiles'][source]=str(p)
            selection['requests'][source]=unit['consumer_request']
            inputs.append({'path':str(path),'sha256':artifact['sha256']})
        rows.append(row)
    save(out/'selection.json',selection)
    save(out/'tjs-inputs.json',{'inputs':inputs,'version':config['version'],'scope':'existing data bytes; no source bodies executed'})
    save(out/'units.json',rows)
    accepted=[r['id']for r in rows if not r['typed_errors']]
    refused=[{'id':r['id'],'errors':r['typed_errors']}for r in rows if r['typed_errors']]
    full_sources=set(config.get('whole_product_sources',[]))=={'ot','ota','otv','otr','np'}
    full_product=bool(args.level=='product'and full_sources and config.get('whole_product_unit_set_complete')is True and not refused)
    result={'schema':'unified-product-compilation-input-result/1','version':config['version'],'level':args.level,
        'input':{'path':str(args.input.resolve()),'sha256':sha(args.input)},'tjs_preflight_receipt':proof_pin,
        'accepted_units':accepted,'refused_units':refused,'whole_product_input_contract_ready':full_product,
        'whole_five_source_product_compiled':False,
        'unified_game_verified_for_this_product_version':False,'termination_condition_satisfied':False,
        'existing_selection':str(out/'selection.json'),'existing_tjs_inputs':str(out/'tjs-inputs.json'),
        'source_bodies_executed':False,'assets_or_game_copied':0,
        'limits':['native data bytecode generation is separate from runtime behavior and product admission',
            'conversion commands are fixed reproducible parameters, not executed by this adapter',
            'bounded source consumer profiles do not constitute a standalone product or automatic cross-source edges']}
    save(out/'result.json',result)
    print(json.dumps({'accepted':accepted,'refused':[x['id']for x in refused],
        'whole_product_compiled':False,'result':str(out/'result.json')},ensure_ascii=False))
    return 0 if not refused else 2

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    b=s.add_parser('build');b.add_argument('--input',type=Path,required=True);b.add_argument('--out',type=Path,required=True)
    q=s.add_parser('query');q.add_argument('--data',type=Path,required=True);q.add_argument('--family',required=True);q.add_argument('--limit',type=int,default=10);q.add_argument('--product-only',action='store_true')
    e=s.add_parser('export-inputs');e.add_argument('--input',type=Path,required=True);e.add_argument('--out',type=Path,required=True);e.add_argument('--level',choices=('data','product'),default='data')
    a=p.parse_args()
    if a.command=='export-inputs':return export_inputs(a)
    build(a)if a.command=='build'else query(a)
    return 0
if __name__=='__main__':raise SystemExit(main())
