#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''D110 finite source-to-RVMStep continuous segment tool. Local numeric evidence only.'''
from __future__ import annotations
import argparse, hashlib, importlib.util, json, re, subprocess, sys
from pathlib import Path

ROOT = Path('E:/ZCode Workspace/Galgame')
W = ROOT / '子代理工作区' / 'ISSUE-20261011-02' / 'r-local-return-and-conditional-20261019'
G = ROOT / '工程' / '我们没有翅膀——格雷塔迦露德与柳木原' / '编程组'
SRC = ROOT / '工程' / '我们没有翅膀R' / '语料' / 'R版SCRIPT'
TRACE = W / 'diagnostic-d52-record-inline-scoped-original-20261023-01' / 'events'
D67 = W / 'd67-native-source-catalog-d52-20261023-01'
CAT = D67 / 'native_calls.jsonl'
PROV = D67 / 'provenance.json'
COVER = D67 / 'coverage.json'
SIDE = W / 'd56-source-sidecar-d52-20261023-02' / 'provenance.json'
D100 = W / 'd100-resource-native-spans-d52-20261023-01' / 'summary.json'
SOURCE = SRC / 'op.sob'
RUNNER = G / '工具' / 'r_native_index_query_target_verify.py'
R = G / '原作忠实层' / 'R'
QUERY = 'r_native_index_query.tjs'
DISPATCH = 'r_vm_native_dispatch_index_query_fixture.tjs'
VM_FILES = ('r_vm_step.tjs','r_vm_control.tjs','r_vm_memory.tjs','r_vm_extra_memory.tjs','r_vm_mem_34.tjs','r_vm_entry.tjs','r_u32.tjs')
SOURCE_SHA = '57c4e6de5875a082e3d5de754f9a4771c16068f6b8698e1bcf9f25611e5d603f'
OPBASE = 257200080
VMCTX = 58790948
TID = 23944
FIRST_PC = 257205336
FIRST_SP = 58811552
FUNCBASE = 58603920
NEXT_PC = 257205552
YIELD_SEQ = 1328
RESUME_RET = 1329
RESUME_ENTRY = 1330
FINAL_SEQ = 1348
CASE_POS = 'source_continuous_op_resource_segment'
CASE_NEG = 'source_missing_first_push_operand_byte_unknown_read'
CASES = [CASE_POS, CASE_NEG]
NATIVE_RVA = {1316:0x1e710,1324:0x11c40,1337:0x18650}
UNKNOWN_NATIVE_INDICES = {23,257,259,333,558,559,585,586}
IDX_KEYS = ('native_index','native_vec_index','native_vector_index','vector_index','vec_index','native_slot','slot')
H_KEYS = ('handler_va','target_va','handler')
RVA_KEYS = ('handler_rva','target_rva','rva')
SEQ_KEYS = ('seq','event_seq','call_seq','native_seq')
FRAME_KEYS = ('arg_frame_ptr','argframe','arg_frame','frame_ptr','frame')
DEST_KEYS = ('dest','dst','destination','d')
RET_KEYS = ('retval','return_value','ret','result')
RETSEQ_KEYS = ('return_seq','ret_seq','return_event_seq','ret_event_seq','paired_seq')
WORD_KEYS = ('frame_words','arg_frame_words','argframe_words','arg_words','stack_words','observed_words','memory_words','words','dwords')

def fail(msg):
    raise RuntimeError(msg)

def sha_file(path):
    h = hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda: f.read(1048576), b''):
            h.update(b)
    return h.hexdigest()

def direct_key(o,names):
    if not isinstance(o,dict):
        return None
    low = {}
    for k,v in o.items():
        low[str(k).lower()] = v
    for n in names:
        if n.lower() in low:
            return low[n.lower()]
    return None

def find_key(o,names):
    if isinstance(o,dict):
        v = direct_key(o,names)
        if v is not None and v != '':
            return v
        for x in o.values():
            r = find_key(x,names)
            if r is not None:
                return r
    elif isinstance(o,list):
        for x in o:
            r = find_key(x,names)
            if r is not None:
                return r
    return None

def num(v):
    if isinstance(v,bool):
        return int(v)
    if isinstance(v,int):
        return v
    if isinstance(v,float):
        return int(v)
    if isinstance(v,str):
        s = v.strip()
        if not s:
            return None
        try:
            return int(s,0)
        except Exception:
            pass
        try:
            return int(s,10)
        except Exception:
            pass
        if re.fullmatch('[0-9a-fA-F]+',s):
            return int(s,16)
    return None

def words_of(o):
    if isinstance(o,dict):
        for n in WORD_KEYS:
            v = direct_key(o,(n,))
            if isinstance(v,list) and len(v) >= 4:
                try:
                    return [num(x) for x in v]
                except Exception:
                    pass
        for x in o.values():
            r = words_of(x)
            if r is not None:
                return r
    elif isinstance(o,list):
        for x in o:
            r = words_of(x)
            if r is not None:
                return r
    return None

def flatten(o):
    if isinstance(o,list):
        for x in o:
            yield from flatten(x)
    elif isinstance(o,dict):
        ev = o.get('events')
        if isinstance(ev,list):
            for x in flatten(ev):
                yield x
        else:
            yield o

def load_events(files):
    out = []
    for p in files:
        text = p.read_text(encoding='utf-8-sig',errors='replace')
        try:
            out.extend(list(flatten(json.loads(text))))
            continue
        except Exception:
            pass
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                out.extend(list(flatten(json.loads(line))))
            except Exception:
                continue
    return out

def ev_kind(e):
    v = find_key(e,('kind','type','event','name','event_kind','record'))
    return str(v).lower() if v is not None else ''

def is_dispatch(e):
    k = ev_kind(e)
    return 'dispatch' in k and 'native' not in k

def ev_seq(e):
    return num(find_key(e,('seq','event_seq','sequence')))

def ev_pc(e):
    return num(find_key(e,('pc','instruction_pc','ip','target_pc')))

def ev_op(e):
    return num(find_key(e,('op','opcode')))

def put32(buf,off,v):
    x = int(v) & 0xffffffff
    for i in range(4):
        buf[off+i] = (x >> (8*i)) & 255

def load_jsonl(path):
    out = []
    for line in path.read_text(encoding='utf-8',errors='replace').splitlines():
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out

def find_run_ids(o):
    out = set()
    def rec(x):
        if isinstance(x,dict):
            for k,v in x.items():
                kk = str(k).lower().replace('_','').replace('-','')
                if kk in ('runid','runidentifier') and isinstance(v,str) and v.strip():
                    out.add(v.strip())
                rec(v)
        elif isinstance(x,list):
            for v in x:
                rec(v)
    rec(o)
    return out

def exact_int(obj,key,where):
    if not isinstance(obj,dict):
        fail(where+' must be object')
    if key not in obj:
        fail(where+' missing '+key)
    v = obj[key]
    if isinstance(v,bool) or not isinstance(v,int):
        fail(where+'.'+key+' must be int')
    return v

def exact_str(obj,key,where):
    if not isinstance(obj,dict):
        fail(where+' must be object')
    if key not in obj:
        fail(where+' missing '+key)
    v = obj[key]
    if not isinstance(v,str) or not v:
        fail(where+'.'+key+' must be nonempty string')
    return v

def exact_obj(obj,key,where):
    if not isinstance(obj,dict):
        fail(where+' must be object')
    if key not in obj:
        fail(where+' missing '+key)
    v = obj[key]
    if not isinstance(v,dict):
        fail(where+'.'+key+' must be object')
    return v

def exact_list(obj,key,where,minlen=1):
    if not isinstance(obj,dict):
        fail(where+' must be object')
    if key not in obj:
        fail(where+' missing '+key)
    v = obj[key]
    if not isinstance(v,list):
        fail(where+'.'+key+' must be list')
    if len(v) < minlen:
        fail(where+'.'+key+' short')
    return v

def exact_ints(obj,key,where,minlen=1):
    vals = exact_list(obj,key,where,minlen)
    out = []
    for i,x in enumerate(vals):
        if isinstance(x,bool) or not isinstance(x,int):
            fail(where+'.'+key+'['+str(i)+'] must be int')
        out.append(x)
    return out

def load_json_strict(path,where):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except Exception as exc:
        fail(where+' invalid JSON: '+type(exc).__name__)

def iter_jsonl(path,where):
    with open(path,'r',encoding='utf-8-sig',errors='strict') as h:
        for ln,line in enumerate(h,1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception as exc:
                fail(where+' line '+str(ln)+' invalid JSON: '+type(exc).__name__)
            if not isinstance(obj,dict):
                fail(where+' line '+str(ln)+' must be object')
            yield ln,obj

def resolve_recorded(path_text):
    p = Path(path_text)
    if not p.is_absolute():
        p = W / p
    return p.resolve()

def load_provenance(path,where,trace_in_inputs):
    data = load_json_strict(path,where)
    inputs = exact_obj(data,'inputs',where)
    rr = exact_obj(inputs,'run_result',where+'.inputs')
    rp = resolve_recorded(exact_str(rr,'path',where+'.inputs.run_result'))
    rs = exact_str(rr,'sha256',where+'.inputs.run_result').lower()
    if sha_file(rp) != rs:
        fail(where+'.inputs.run_result sha256 mismatch')
    if trace_in_inputs:
        tf = exact_list(inputs,'trace_files',where+'.inputs',4)
    else:
        tf = exact_list(data,'trace_files',where,4)
    if len(tf) != 4:
        fail(where+' trace_files length != 4')
    return {'run_path':rp,'run_sha':rs,'trace_files':tf}

def validate_prov_traces(entries,where,has_path,actual):
    if len(entries) != 4:
        fail(where+' trace file count != 4')
    by_name = {}
    for rel,info in actual.items():
        name = Path(rel).name
        if name in by_name:
            fail('D110 duplicate trace basename')
        by_name[name] = (rel,info[0],info[1])
    seen = set()
    for i,item in enumerate(entries):
        lab = where+'.trace_files['+str(i)+']'
        if not isinstance(item,dict):
            fail(lab+' must be object')
        name = exact_str(item,'basename' if has_path else 'name',lab)
        size = exact_int(item,'bytes',lab)
        sha = exact_str(item,'sha256',lab).lower()
        if name in seen:
            fail(lab+' duplicate name')
        seen.add(name)
        hit = by_name.get(name)
        if hit is None:
            fail(lab+' name not in D100 events')
        rel,asize,asha = hit
        if size != asize:
            fail(lab+' bytes mismatch')
        if sha != asha:
            fail(lab+' sha256 mismatch')
        if has_path:
            ptext = exact_str(item,'path',lab)
            if Path(ptext).name != name:
                fail(lab+' path basename mismatch')
    if seen != set(by_name):
        fail(where+' trace file names incomplete')

def validate_d100(trace_files):
    data = load_json_strict(D100,'D100 summary')
    inputs = exact_obj(data,'inputs','D100 summary')
    events = exact_obj(inputs,'events','D100 summary.inputs')
    files = exact_list(events,'files','D100 summary.inputs.events',4)
    if len(files) != 4:
        fail('D100 inputs.events.files length != 4')
    declared = {}
    for i,item in enumerate(files):
        lab = 'D100 summary.inputs.events.files['+str(i)+']'
        if not isinstance(item,dict):
            fail(lab+' must be object')
        rel = exact_str(item,'relative_path',lab).replace(chr(92),'/')
        size = exact_int(item,'bytes',lab)
        sha = exact_str(item,'sha256',lab).lower()
        if rel in declared:
            fail('D100 duplicate relative_path')
        declared[rel] = (size,sha)
    actual = {}
    for p in trace_files:
        rel = posix_rel(p,TRACE)
        if rel in actual:
            fail('D110 duplicate trace relative_path')
        actual[rel] = (Path(p).stat().st_size,sha_file(p))
    if set(actual) != set(declared):
        fail('D100 events files do not match trace files')
    for rel,info in actual.items():
        size,sha = info
        want = declared[rel]
        if size != want[0]:
            fail('D100 trace bytes mismatch: '+rel)
        if sha != want[1]:
            fail('D100 trace sha256 mismatch: '+rel)
    nc = exact_obj(inputs,'native_calls','D100 summary.inputs')
    nsha = exact_str(nc,'sha256','D100 summary.inputs.native_calls').lower()
    if sha_file(CAT) != nsha:
        fail('D100 native_calls sha256 mismatch')
    return actual

def read_events(paths,run_id):
    evidence_kinds = ('vm_dispatch','native_call','native_return','vm_resume_return','vm_resume_entry')
    keep = {}
    last = -1
    for path in paths:
        prev = -1
        for ln,e in iter_jsonl(path,'D110 rawtrace '+str(path)):
            lab = 'D110 rawtrace '+str(path)+':'+str(ln)
            if 'kind' not in e or 'seq' not in e or 'tid' not in e or 'run_id' not in e:
                fail(lab+' missing top-level kind/seq/tid/run_id')
            kind = exact_str(e,'kind',lab)
            seq = exact_int(e,'seq',lab)
            tid = exact_int(e,'tid',lab)
            rid = exact_str(e,'run_id',lab)
            if rid != run_id:
                fail(lab+' run_id mismatch')
            if seq <= prev:
                fail(lab+' seq not increasing')
            prev = seq
            if seq < 1309:
                continue
            if seq > 1348:
                break
            if seq <= last:
                fail(lab+' global seq not increasing')
            last = seq
            if seq in keep:
                fail(lab+' duplicate seq')
            if kind in evidence_kinds and tid != TID:
                fail(lab+' tid mismatch')
            keep[seq] = (kind,e)
    return keep

def load_catalog(path):
    mapping = {}
    calls = {}
    wanted = set(NATIVE_RVA)
    for ln,row in iter_jsonl(path,'D110 catalog'):
        lab = 'D110 catalog:'+str(ln)
        seq = exact_int(row,'seq',lab)
        handler = row.get('handler')
        source = row.get('source')
        resolved = (
            isinstance(handler,dict) and isinstance(source,dict)
            and 'index' in handler and 'handler_va' in handler and 'rva' in handler
            and 'native_slot' in source
        )
        if not resolved:
            if seq in wanted:
                fail(lab+' selected native call missing resolved handler/source')
            continue
        idx = exact_int(handler,'index',lab+'.handler')
        va = exact_int(handler,'handler_va',lab+'.handler')
        rva = exact_int(handler,'rva',lab+'.handler')
        slot = exact_int(source,'native_slot',lab+'.source')
        if idx < 0 or rva <= 0:
            if seq in wanted:
                fail(lab+' selected native call has invalid handler index/rva')
            continue
        if slot != idx:
            if seq in wanted:
                fail(lab+' source.native_slot != handler.index')
            continue
        if va != 0x400000 + rva:
            if seq in wanted:
                fail(lab+' handler_va/rva mismatch')
            continue
        old = mapping.get(idx)
        if old is not None and old != va:
            fail(lab+' conflicting native vector index')
        mapping[idx] = va
        if seq not in wanted:
            continue
        af = exact_obj(row,'arg_frame',lab)
        dwords = exact_ints(af,'dwords',lab+'.arg_frame',4)
        ret = exact_obj(row,'return',lab)
        rseq = exact_int(ret,'seq',lab+'.return')
        eax = exact_int(ret,'actual_eax',lab+'.return')
        dest = exact_obj(ret,'destination',lab+'.return')
        dst = exact_int(dest,'dst_cell',lab+'.return.destination')
        after = exact_int(dest,'destination_cell_after',lab+'.return.destination')
        if seq in calls:
            fail(lab+' duplicate native call seq')
        calls[seq] = {'seq':seq,'index':idx,'handler_va':va,'handler_rva':rva,'dwords':dwords,'retseq':rseq,'ret':eax,'dst':dst,'dst_after':after}
    for seq in wanted:
        if seq not in calls:
            fail('D110 catalog missing native call seq '+str(seq))
    return mapping,calls

def validate_out(out_text):
    raw = Path(out_text)
    if not raw.is_absolute():
        fail('D110 --out must be absolute')
    out = raw.resolve()
    if not out.is_relative_to(W.resolve()):
        fail('D110 --out outside w')
    if out.parent != W.resolve() or not out.name.startswith('d110-'):
        fail('D110 --out must be W/d110-*')
    if out.exists():
        fail('D110 --out must be fresh')
    return out

def pin_map(paths):
    out = {}
    for p in paths:
        key = str(Path(p).resolve())
        out[key] = sha_file(Path(p))
    return out

def posix_rel(p,base):
    return Path(p).resolve().relative_to(Path(base).resolve()).as_posix()

def write_text(path,text):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with open(path,'w',encoding='utf-8',newline=chr(10)) as h:
        h.write(text)

def write_json(path,obj):
    write_text(path,json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2)+chr(10))

def tjs(v):
    if isinstance(v,dict):
        return '%[' + ','.join(q(str(k))+' => '+tjs(x) for k,x in v.items()) + ']'
    if isinstance(v,(list,tuple)):
        return '[' + ','.join(tjs(x) for x in v) + ']'
    if isinstance(v,bool):
        return '1' if v else '0'
    if isinstance(v,int):
        return str(v)
    return q(str(v))

def q(s):
    s = s.replace(chr(92),chr(92)+chr(92))
    s = s.replace(chr(34),chr(92)+chr(34))
    s = s.replace(chr(10),chr(92)+'n')
    s = s.replace(chr(13),chr(92)+'r')
    return chr(34)+s+chr(34)

def prepare(args,out,fixture):
    for p in [TRACE,CAT,PROV,SIDE,COVER,D100,RUNNER,R,SRC,SOURCE,G/'原作语义'/'source_ir.py',fixture]:
        if not Path(p).exists():
            fail('D110 missing input: '+str(p))
    trace_files = sorted([p for p in TRACE.rglob('*') if p.is_file()],key=lambda p: str(p))
    if len(trace_files) != 4:
        fail('D110 trace file count != 4')
    actual = validate_d100(trace_files)
    traces = {rel:info[1] for rel,info in actual.items()}
    cov = load_json_strict(COVER,'D67 coverage')
    run = exact_obj(cov,'run','D67 coverage')
    run_id = exact_str(run,'run_id','D67 coverage.run')
    exact_int(run,'pid','D67 coverage.run')
    if run.get('pin_valid') is not True:
        fail('D67 coverage.run.pin_valid must be true')
    prov = load_provenance(PROV,'D67 provenance',False)
    side = load_provenance(SIDE,'D56 provenance',True)
    if prov['run_sha'] != side['run_sha']:
        fail('D110 provenance run_result sha mismatch')
    if prov['run_path'] != side['run_path']:
        fail('D110 provenance run_result path mismatch')
    validate_prov_traces(prov['trace_files'],'D67 provenance',False,actual)
    validate_prov_traces(side['trace_files'],'D56 provenance',True,actual)
    events = read_events(trace_files,run_id)
    expected = []
    for seq in range(1310,1348):
        if seq not in events:
            fail('D110 missing event seq '+str(seq))
        kind,e = events[seq]
        if kind != 'vm_dispatch':
            continue
        lab = 'D110 vm_dispatch seq '+str(seq)
        f = exact_obj(e,'fields',lab)
        pc = exact_int(f,'pc',lab+'.fields')
        op = exact_int(f,'opcode',lab+'.fields')
        vmctx = exact_int(f,'vmctx',lab+'.fields')
        if vmctx != VMCTX:
            fail(lab+' vmctx mismatch')
        expected.append({'seq':seq,'dispatch_seq':seq,'pc':pc,'op':op})
    if len(expected) != 22:
        fail('D110 dispatch count != 22')
    if expected[0]['seq'] != 1310 or expected[0]['pc'] != FIRST_PC:
        fail('D110 first dispatch mismatch')
    if expected[-1]['seq'] != 1347 or expected[-1]['op'] != 12:
        fail('D110 last dispatch mismatch')
    for i in range(len(expected)-1):
        if expected[i]['pc'] >= expected[i+1]['pc']:
            fail('D110 dispatch pc not increasing')
    exp_by_seq = {r['seq']:r for r in expected}
    dispatch_by_pc = {}
    for r in expected:
        if r['op'] != 5:
            continue
        if r['pc'] in dispatch_by_pc:
            fail('D110 duplicate op5 dispatch pc')
        dispatch_by_pc[r['pc']] = r
    if YIELD_SEQ not in exp_by_seq or exp_by_seq[YIELD_SEQ]['op'] != 0:
        fail('D110 yield event missing')
    rr_kind,rr_ev = events.get(RESUME_RET,(None,None))
    if rr_kind != 'vm_resume_return':
        fail('D110 resume return event missing')
    rf = exact_obj(rr_ev,'fields','D110 resume return')
    rret = exact_int(rf,'retval','D110 resume return.fields')
    ract = exact_int(rf,'actual_eax','D110 resume return.fields')
    rcode = exact_int(rf,'code','D110 resume return.fields')
    rpc = exact_int(rf,'pc','D110 resume return.fields')
    rentry_code = exact_int(rf,'entry_code','D110 resume return.fields')
    rprov = exact_str(rf,'code_provenance','D110 resume return.fields')
    if rret != 1:
        fail('D110 resume return retval != 1')
    if ract != 1:
        fail('D110 resume return actual_eax != 1')
    if rret != ract:
        fail('D110 resume return retval/actual_eax mismatch')
    if not (rcode == rpc == rentry_code):
        fail('D110 resume return entry address evidence mismatch')
    if rprov != 'ctxPC':
        fail('D110 resume return code_provenance mismatch')
    re_kind,re_ev = events.get(RESUME_ENTRY,(None,None))
    if re_kind != 'vm_resume_entry':
        fail('D110 resume entry event missing')
    ref = exact_obj(re_ev,'fields','D110 resume entry')
    entry_pc = exact_int(ref,'pc','D110 resume entry.fields')
    entry_code = exact_int(ref,'code','D110 resume entry.fields')
    entry_entry_code = exact_int(ref,'entry_code','D110 resume entry.fields')
    if not (entry_pc == entry_code == entry_entry_code):
        fail('D110 resume entry pc/code/entry_code mismatch')
    if ref.get('resume_has_no_arg') is not True:
        fail('D110 resume entry resume_has_no_arg must be true')
    yi = next((i for i,r in enumerate(expected) if r['seq'] == YIELD_SEQ),-1)
    if yi < 0 or yi+1 >= len(expected) or expected[yi+1]['pc'] != entry_pc:
        fail('D110 resume entry must equal next expected dispatch pc')
    fe_kind,fe_ev = events.get(FINAL_SEQ,(None,None))
    if fe_kind != 'vm_dispatch':
        fail('D110 final event missing')
    ff = exact_obj(fe_ev,'fields','D110 final')
    final_pc = exact_int(ff,'pc','D110 final.fields')
    if NEXT_PC != OPBASE + 5472:
        fail('D110 NEXT_PC constant mismatch')
    if final_pc != NEXT_PC:
        fail('D110 final next pc mismatch')
    source = SOURCE
    if not source.is_file():
        fail('D110 source op.sob missing')
    if sha_file(source) != SOURCE_SHA:
        fail('D110 source sha mismatch')
    si = importlib.util.spec_from_file_location('d110_source_ir',str(G/'原作语义'/'source_ir.py'))
    if si is None or si.loader is None:
        fail('D110 cannot load source_ir')
    smod = importlib.util.module_from_spec(si)
    si.loader.exec_module(smod)
    data = source.read_bytes()
    module = smod.parse_container(data,source.name)
    smod.decode(module)
    if module['hash'] != SOURCE_SHA:
        fail('D110 source hash mismatch')
    for row in expected:
        item = module['starts'].get(row['pc']-OPBASE)
        if item is None or item['op'] != row['op']:
            fail('D110 trace pc/op does not match source')
    first = module['starts'].get(FIRST_PC-OPBASE)
    if first is None or first['op'] != 40 or first['raw_operands'][0] != 0:
        fail('D110 first op40(a=0) checkpoint missing')
    if module['starts'].get(NEXT_PC-OPBASE) is None:
        fail('D110 NEXT_PC missing from source')
    mapping,calls = load_catalog(CAT)
    raw = bytearray(data[module['header']:module['header']+module['se']])
    unknown = set()
    unknown_table1 = set()
    for ti,table in enumerate(module['maps']):
        for key,value in table.items():
            if key < 0 or key+4 > len(raw):
                fail('D110 relocation bounds')
            if ti == 1:
                h = mapping.get(value)
                if h is None:
                    if value not in UNKNOWN_NATIVE_INDICES:
                        fail('D110 unresolved table1 native index not declared unknown: '+str(value))
                    unknown_table1.add(value)
                    for i in range(4):
                        unknown.add(OPBASE+key+i)
                else:
                    put32(raw,key,h)
            elif ti == 3:
                put32(raw,key,FUNCBASE+value)
            elif ti == 4:
                put32(raw,key,OPBASE+value)
            elif ti in (0,2,5):
                for i in range(4):
                    unknown.add(OPBASE+key+i)
    if unknown_table1 != UNKNOWN_NATIVE_INDICES:
        fail('D110 unknown table1 native index set mismatch')
    if 19041+4 > module['se']:
        fail('D110 prior op32 range')
    for i in range(4):
        unknown.add(OPBASE+19041+i)
    natives = []
    seen_dispatch = set()
    seen_call = set()
    seen_return = set()
    for seq,rva in sorted(NATIVE_RVA.items()):
        lab = 'D110 native seq '+str(seq)
        kind,e = events.get(seq,(None,None))
        if kind != 'native_call':
            fail(lab+' missing')
        f = exact_obj(e,'fields',lab)
        opcode_pc = exact_int(f,'pc',lab+'.fields')
        call_vmctx = find_key(f,('vmctx','vm_ctx'))
        if call_vmctx is not None and num(call_vmctx) != VMCTX:
            fail(lab+' native vmctx mismatch')
        dpos = dispatch_by_pc.get(opcode_pc)
        if dpos is None:
            fail(lab+' native.fields.pc has no matching op5 dispatch')
        dseq = dpos['seq']
        ow = exact_ints(f,'operand_words',lab+'.fields',3)
        if len(ow) != 3:
            fail(lab+' operand_words length != 3')
        h,fp,dst = ow
        afp = exact_int(f,'arg_frame_ptr',lab+'.fields')
        if afp != fp:
            fail(lab+' arg_frame_ptr mismatch')
        words = exact_ints(f,'arg_frame_ptr_dwords',lab+'.fields',4)
        dst_cell = exact_int(f,'dst_cell',lab+'.fields')
        if dst_cell != dst:
            fail(lab+' dst_cell mismatch')
        if h != 0x400000 + rva:
            fail(lab+' native handler RVA mismatch')
        if fp != FIRST_SP:
            fail(lab+' native frame pointer mismatch')
        cat = calls[seq]
        if cat['handler_va'] != h or cat['handler_rva'] != rva:
            fail(lab+' catalog handler mismatch')
        if cat['dst'] != dst:
            fail(lab+' catalog dst_cell mismatch')
        if cat['dwords'][:4] != words[:4]:
            fail(lab+' catalog arg_frame.dwords mismatch')
        retseq = cat['retseq']
        if not (dseq < seq < retseq):
            fail(lab+' dispatch/call/return seq order')
        rkind,rev = events.get(retseq,(None,None))
        if rkind != 'native_return':
            fail(lab+' paired native_return missing')
        rlab = lab+' return seq '+str(retseq)
        rfld = exact_obj(rev,'fields',rlab)
        actual = exact_int(rfld,'actual_eax',rlab+'.fields')
        after = exact_int(rfld,'dst_after',rlab+'.fields')
        rdest = exact_int(rfld,'dst_cell',rlab+'.fields')
        ret_callback_pc = exact_int(rfld,'vm_pc_ctx_plus8_before_final_advance',rlab+'.fields')
        callback_pc = opcode_pc + 12
        if ret_callback_pc != callback_pc:
            fail(lab+' callback pc mismatch')
        if callback_pc < OPBASE or callback_pc + 4 > OPBASE + module['se']:
            fail(lab+' callback pc outside source')
        if actual != cat['ret']:
            fail(lab+' paired return value mismatch')
        if after != cat['dst_after'] or after != actual:
            fail(lab+' destination_cell_after mismatch')
        if rdest != dst:
            fail(lab+' return dst_cell mismatch')
        native_pre_pc = opcode_pc + 4
        pre_pc = find_key(f,('vm_pc_ctx_plus8_before_handler_store',))
        if pre_pc is not None:
            pre_pc = num(pre_pc)
            if pre_pc is None or pre_pc != native_pre_pc:
                fail(lab+' native_pre ctx+8 mismatch')
        if dseq in seen_dispatch:
            fail(lab+' duplicate dispatch seq')
        if seq in seen_call:
            fail(lab+' duplicate native call seq')
        if retseq in seen_return:
            fail(lab+' duplicate native return seq')
        seen_dispatch.add(dseq)
        seen_call.add(seq)
        seen_return.add(retseq)
        natives.append({'seq':seq,'dispatch_seq':dseq,'opcode_pc':opcode_pc,'callback_pc':callback_pc,'native_pre_pc':native_pre_pc,'h':h,'f':fp,'d':dst,'ret':actual,'retseq':retseq,'words':words[:4]})
    if len(natives) != 3:
        fail('D110 native count != 3')
    if len(seen_dispatch | seen_call | seen_return) != 9:
        fail('D110 native seq groups not unique')
    if exp_by_seq[1311]['op'] != 8:
        fail('D110 first push op8 missing')
    neg_addr = exp_by_seq[1311]['pc'] + 4
    if neg_addr < OPBASE or neg_addr+4 > OPBASE+module['se']:
        fail('D110 negative byte outside source')
    if any((neg_addr+i) in unknown for i in range(4)):
        fail('D110 negative byte already unknown')
    code = list(raw)
    meta = {
        'opbase':OPBASE,'ctx':VMCTX,'first_pc':FIRST_PC,'sp':FIRST_SP,
        'yield_seq':YIELD_SEQ,'resume_return_seq':RESUME_RET,
        'resume_return_retval':rret,'resume_return_actual_eax':ract,
        'resume_return_entry_code':rcode,'resume_return_entry_pc':rpc,
        'resume_entry_seq':RESUME_ENTRY,'resume_entry_pc':entry_pc,
        'resume_entry_code':entry_code,'resume_entry_entry_code':entry_entry_code,
        'final_seq':FINAL_SEQ,'final_next_pc':final_pc,
        'step_count':len(expected),'native_count':len(natives),
        'case_positive':CASE_POS,'case_negative':CASE_NEG,
        'negative_unknown_addr':neg_addr,'negative_native_expected':0
    }
    payload = {'code_base':OPBASE,'code_bytes':code,'unknown_bytes':sorted(unknown),'meta':meta,'expected':expected,'natives':natives}
    paths = [source,fixture,RUNNER,CAT,PROV,SIDE,COVER,D100,G/'原作语义'/'source_ir.py'] + trace_files + [R/QUERY,R/DISPATCH] + [R/name for name in VM_FILES]
    for p in paths:
        if not Path(p).is_file():
            fail('D110 pin input missing')
    pins = pin_map(paths)
    canonical = {name: sha_file(R/name) for name in VM_FILES+(QUERY,DISPATCH)}
    return {'source':source,'module':module,'payload':payload,'tracefiles':traces,'pins':pins,'canonical':canonical}

def strip_ts(line):
    if len(line) >= 9 and line[0:2].isdigit() and line[2] == ':' and line[3:5].isdigit() and line[5] == ':' and line[6:8].isdigit() and line[8] == ' ':
        return line[9:]
    return line

def console_int(text,nonce,tag):
    for raw in text.splitlines():
        line = strip_ts(raw.strip())
        parts = line.split()
        if len(parts) >= 3 and parts[0] == tag and parts[1] == nonce:
            try:
                return int(parts[2],10)
            except Exception:
                return None
    return None

def check_target(target,failures):
    vp = target/'evidence'/'rni.verdict.json'
    if not vp.is_file():
        failures.append('D110 runner verdict missing')
        return None
    verdict = json.loads(vp.read_text(encoding='utf-8'))
    if not verdict.get('passed'):
        failures.append('D110 runner verdict not passed')
    arches = verdict.get('arches') or {}
    receipt = {'verdict':posix_rel(vp,target),'arches':{},'numeric':{}}
    for arch in ('32','64'):
        a = arches.get(arch) or {}
        ok = bool(a.get('ok'))
        receipt['arches'][arch] = ok
        if not ok:
            failures.append('D110 arch '+arch+' not ok')
        nonce = a.get('nonce')
        if not nonce:
            failures.append('D110 arch '+arch+' nonce missing')
            continue
        cp = target/'jobs'/'rni'/('engine'+arch)/'evidence'/'console.utf8.txt'
        if not cp.is_file():
            failures.append('D110 arch '+arch+' console missing')
            continue
        text = cp.read_text(encoding='utf-8',errors='replace')
        for case in CASES:
            if ('C0_CASE '+nonce+' '+case+' PASS') not in text:
                failures.append('D110 arch '+arch+' case not pass')
        want = (('D110_STEP',22),('D110_NATIVE',3),('D110_YIELD',1),('D110_RESUME',1),('D110_STOP',NEXT_PC))
        for tag,val in want:
            got = console_int(text,nonce,tag)
            if got != val:
                failures.append('D110 arch '+arch+' '+tag+' mismatch')
            if arch == '32':
                receipt['numeric'][tag] = got
    receipt['numeric']['steps'] = 22
    receipt['numeric']['native_calls'] = 3
    receipt['numeric']['yield'] = 1
    receipt['numeric']['resume'] = 1
    return receipt

def execute(args):
    out = validate_out(args.out)
    out.mkdir(parents=True,exist_ok=False)
    try:
        fixture = Path(args.fixture).resolve() if args.fixture else Path(__file__).resolve().with_name('r_sched_d110_fixture.tjs')
        if not fixture.is_file():
            fail('D110 fixture missing')
        if not fixture.is_relative_to(ROOT.resolve()):
            fail('D110 fixture outside root')
        prepared = prepare(args,out,fixture)
        payload_file = out/'d110_payload.tjs'
        write_text(payload_file,'global.D110Payload = '+tjs(prepared['payload'])+';'+chr(10))
        cases_file = out/'d110_cases.json'
        write_text(cases_file,json.dumps(CASES,ensure_ascii=False)+chr(10))
        failures = []
        receipt = None
        if not args.prepare_only:
            target = out/'target'
            if target.exists():
                fail('D110 target exists')
            cmd = [sys.executable,'-Xutf8','-B',str(RUNNER),'--out',str(target),'--modules-dir',str(R),'--fixture',str(fixture),'--case-ids-json',str(cases_file)]
            for p in [payload_file] + [R/name for name in VM_FILES]:
                cmd.extend(['--extra-module',str(p)])
            res = subprocess.run(cmd,cwd=str(ROOT),stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8',errors='replace')
            if res.returncode != 0:
                failures.append('D110 runner exit '+str(res.returncode))
            receipt = check_target(target,failures)
        pins_after = pin_map(prepared['pins'].keys())
        pins_unchanged = pins_after == prepared['pins']
        source_immutable = sha_file(prepared['source']) == SOURCE_SHA
        if not pins_unchanged:
            failures.append('D110 input pins changed')
        if not source_immutable:
            failures.append('D110 source changed')
        conservative = bool((not args.prepare_only) and receipt is not None and not failures)
        summary = {
            'schema':'d110-source-continuous-resource-segment/1',
            'scope':'finite source-to-RVMStep continuous execution proof; recorded environment return replay',
            'passed':conservative,'conservative_pass':conservative,'prepared_only':bool(args.prepare_only),'launch_skipped':bool(args.prepare_only),
            'source_sha':SOURCE_SHA,'tracefiles_sha':prepared['tracefiles'],'full_capture':'UNKNOWN',
            'steps':22,'native_calls':3,'yield':1,'resume':1,
            'counts':{'steps':22,'native_calls':3,'yield':1,'resume':1},
            'recorded_environment_only':True,'backend_bound':False,'render_audio':False,
            'inputcheckpoint':{'derived_sp':FIRST_SP,'first_pc':FIRST_PC,'ctx':VMCTX,'assumption':'first op40 a=0 plus observed native frame pointer; no stack preseed'},
            'finite_boundary':{'first_seq':1310,'yield_seq':YIELD_SEQ,'resume_return_seq':RESUME_RET,'resume_entry_seq':RESUME_ENTRY,'last_seq':1347,'next_seq':FINAL_SEQ,'next_pc':NEXT_PC},
            'native_rvas':{'1316':0x1e710,'1324':0x11c40,'1337':0x18650},
            'negative':{'case_id':CASE_NEG,'unknown_addr':prepared['payload']['meta']['negative_unknown_addr'],'native_calls':0},
            'canonical_sha':prepared['canonical'],'source_immutable':source_immutable,'pins_unchanged':pins_unchanged,
            'target_runner_receipt':receipt,'failures':failures
        }
        write_json(out/'summary.json',summary)
        print(json.dumps({'passed':conservative,'prepared_only':bool(args.prepare_only),'summary':str(out/'summary.json')},ensure_ascii=False))
        return 0 if (conservative or args.prepare_only) else 1
    except Exception as exc:
        try:
            write_json(out/'failure.json',{'schema':'d110-source-continuous-resource-segment/1','passed':False,'error':type(exc).__name__+': '+str(exc)})
        except Exception:
            pass
        raise

def parse_args(argv=None):
    ap = argparse.ArgumentParser(description='D110 source continuous segment')
    ap.add_argument('--out',required=True)
    ap.add_argument('--fixture',default=None)
    ap.add_argument('--prepare-only',action='store_true')
    return ap.parse_args(argv)

def main(argv=None):
    args = parse_args(argv)
    try:
        return execute(args)
    except Exception as exc:
        print(json.dumps({'passed':False,'error':type(exc).__name__+': '+str(exc)},ensure_ascii=False))
        return 2

if __name__ == '__main__':
    sys.exit(main())
