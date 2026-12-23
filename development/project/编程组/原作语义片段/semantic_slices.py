"""Strict instruction CFG closure over the existing table-aware SOB decoder."""
from __future__ import annotations
import argparse
from collections import deque
import copy
import hashlib
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
from native_contracts import SHA,WORKSPACE,PROGRAM,REVERSE,guard
sys.path.insert(0,str(REVERSE))
from xvseg import Seg,FL_PATH,MN,TERM
ROOTS=(0x1C43C,0x14084,0x18B74,0x19F9C,0x2A150,0x2A4B4)
FL_SHA='cf164153e49b20668dd365c054ecc3af2e22b28f4c2ebe9ef0f06dc31a55338c'

def successors(seg,p):
    op,ops,end=seg.by_pos[p];intra,calls,bad=seg.targets_of(op,ops,p)
    if bad:raise ValueError('unresolved control target '+repr(bad))
    # Every table slot except the idx/sentinel must be relocated, including zeros.
    if op==7:
        missing=[o*4 for o in ops[1:-1] if o*4 not in seg.m4]
        if missing:raise ValueError('unrelocated table targets '+repr(missing))
    if op in TERM:return []
    out=list(intra)
    if op not in (6,7) and end<seg.ss:out.append(end)
    for t in out+calls:
        if t not in seg.by_pos:raise ValueError('target not instruction boundary '+hex(t))
    return sorted(set(out))

def reachable(seg,V):
    if V not in seg.by_pos or V%4:raise ValueError('V is not a decoded instruction boundary')
    seen=set();todo=[V]
    while todo:
        p=todo.pop()
        if p in seen:continue
        seen.add(p);todo.extend(successors(seg,p))
    return sorted(seen)

def operand(seg,index):
    site=index*4
    tables=[{'table':i,'key':site,'value':m[site]} for i,m in enumerate(seg.sob.maps) if site in m]
    return {'code_offset':site,'fileoffset':seg.sob.header_end+site,
            'raw_u32':seg.cells[index],'six_table_sources':tables,
            'kind':'relocated-reference' if tables else 'immediate'}

def insn(seg,p):
    op,ops,end=seg.by_pos[p]
    if not hasattr(seg,'b1_instruction_indices'):
        seg.b1_instruction_indices={row[0]:i for i,row in enumerate(seg.insns)}
    return {'offset':p,'fileoffset':seg.sob.header_end+p,'opcode':op,'mnemonic':MN[op],
        'decoded_instruction_index':seg.b1_instruction_indices[p],
        'bytes':seg.sob.d[seg.sob.header_end+p:seg.sob.header_end+end].hex(),
        'operands':[operand(seg,o) for o in ops],'successors':successors(seg,p)}

def provenance(seg,V,positions):
    """Finite reaching definitions plus SP-relative stack payload construction.

    Values contain producer IDs and a finite constant/pointer domain. Producers
    retain input IDs rather than recursively substituting expressions. Joins
    preserve alternatives. Calls carry explicit unresolved external state effects.
    """
    nodes={};snapshots={};states={V:({'sp':{0},'memory':{},'stack':{},'retval':{'input:retval'}},
                                  {'sp':set(),'memory':{},'stack':{},'retval':set()})}
    pending=deque([V]);rounds=0;unknown=[]
    def initial(site):
        for mi,m in enumerate(seg.sob.maps):
            if site in m:
                val=m[site]
                return {f'ref:{mi}:{val}'}
        if site%4==0 and 0<=site//4<len(seg.cells):
            return {f'imm:{seg.cells[site//4]}'}
        return {f'input:local-memory:{site}'}
    def read(s,site):return set(s['memory'].get(site,initial(site)))
    def stackread(s,offset):
        vals=set()
        for sp in s['sp']:
            vals.update(s['stack'].get(sp-offset,{f'input:stack:{sp-offset}'}))
        return vals or {'unresolved:stack-address'}
    def merged(old,new):
        changed=False
        for k in ('sp','retval'):
            union=old[k]|new[k]
            if len(union)>128:union={'unresolved:sp'} if k=='sp' else {'unresolved:retval'}
            if union!=old[k]:old[k]=union;changed=True
        for kind in ('memory','stack'):
            keys=set(old[kind])|set(new[kind])
            for key in keys:
                default=initial(key) if kind=='memory' else {f'input:stack:{key}'}
                union=old[kind].get(key,default)|new[kind].get(key,default)
                if union!=old[kind].get(key):old[kind][key]=union;changed=True
        return changed
    while pending:
        p=pending.popleft();rounds+=1
        if rounds>20000:raise ValueError('provenance fixedpoint exceeded')
        s=copy.deepcopy(states[p][0]);op,ops,end=seg.by_pos[p];sites=[i*4 for i in ops]
        vals=[read(s,o) for o in sites];sid=f'vm:{V:06X}:{p:06X}'
        def produce(role,inputs):
            key=sid+':'+role
            node=nodes.setdefault(key,{'id':key,'instruction_offset':p,'operation':MN[op],
                                      'inputs':set(),'status':'static-proven'})
            node['inputs'].update(inputs)
            return {key}
        def ptr_targets(v):return [int(x.split(':')[-1]) for x in v if x.startswith('ref:4:')]
        def write(v,value):
            targets=ptr_targets(v)
            if not targets:unknown.append({'offset':p,'effect':'destination outside tracked local code','sources':sorted(v)})
            for dst in targets:s['memory'][dst]=set(value)
        def ivalue(v):
            return {int(x[4:]) for x in v if x.startswith('imm:')}
        def deref(v):
            targets=ptr_targets(v)
            return set().union(*(read(s,t) for t in targets)) if targets else {'unresolved:external-dereference'}|v
        if not all(isinstance(x,int) for x in s['sp']):
            raise ValueError('unresolved SP merge at '+hex(p))
        if op in (0x0B,0x0C):
            amounts=ivalue(vals[0]);sign=1 if op==0x0B else -1
            if len(amounts)!=1:raise ValueError('nonconstant SP delta at '+hex(p))
            s['sp']={sp+sign*next(iter(amounts)) for sp in s['sp']}
        elif op in (0x08,0x09):
            src=vals[0] if op==8 else deref(vals[0])
            value=produce('push',src)|src
            for sp in s['sp']:s['stack'][sp]=value
            s['sp']={sp+4 for sp in s['sp']}
        elif op==0x0A:
            s['sp']={sp-4 for sp in s['sp']}
            src=set().union(*(s['stack'].get(sp,{f'input:stack:{sp}'}) for sp in s['sp']))
            write(vals[0],produce('pop',src)|src)
        elif op==0x28:
            amounts=ivalue(vals[0]);ptrs={f'stack-address:{sp-k}' for sp in s['sp'] for k in amounts}
            write(vals[1],produce('address',vals[0])|ptrs)
        elif op in (0x23,0x26):
            amounts=ivalue(vals[0]);src=set().union(*(stackread(s,k) for k in amounts)) if amounts else {'unresolved:stack-offset'}
            if op==0x26:src={'unresolved:indirect-stack-value'}|src
            write(vals[1],produce('load',src)|src)
        elif op in (0x22,0x24):
            src=vals[0] if op==0x22 else deref(vals[0])
            amounts=ivalue(vals[1]);value=produce('stack-store',src)|src
            for sp in s['sp']:
                for k in amounts:s['stack'][sp-k]=value
        elif op==0x25:
            aa,bb=ivalue(vals[0]),ivalue(vals[1]);src=set().union(*(stackread(s,k) for k in aa)) if aa else {'unresolved:stack-offset'}
            for sp in s['sp']:
                for k in bb:s['stack'][sp-k]=produce('stack-copy',src)|src
        elif op==0x1F:write(vals[1],produce('copy',vals[0])|vals[0])
        elif op==0x21:write(deref(vals[1]),produce('indirect-store',vals[0])|vals[0])
        elif op in (0x20,0x27):
            src=deref(vals[0])
            if op==0x27:src=deref(src)
            write(vals[1],produce('load',src)|src)
        elif op in (0x1A,0x1B):
            dest=deref(vals[0]);write(dest,produce('increment-dereference',deref(dest)))
        elif op in (0x1C,0x1D):
            amounts=ivalue(vals[0])
            for sp in s['sp']:
                for k in amounts:s['stack'][sp-k]=produce('increment-stack',stackread(s,k))
        elif op==0x03:write(vals[0],produce('retval-store',s['retval'])|s['retval'])
        elif op in (0x05,0x04):
            snap={'sp':sorted(s['sp']),'arguments':[],'status':'static-proven',
                  'unresolved_state_effects':'callee/native writes outside local memory are not summarized'}
            if op==5:
                bases={int(x.split(':')[-1]) for x in vals[1] if x.startswith('stack-address:')}
                snap['payload_pointer_sources']=sorted(vals[1]);snap['payload_bases']=sorted(bases)
                for base in sorted(bases):
                    # Only initialized pushed fields before current SP; no guessed argc.
                    for address in sorted(k for k in s['stack'] if base<=k<max(s['sp'])):
                        snap['arguments'].append({'payload_offset':address-base,'stack_address':address,
                                                'sources':sorted(s['stack'][address])})
            else:
                snap['stack_state']=[{'stack_address':address,'sources':sorted(s['stack'][address])}
                                     for address in sorted(s['stack'])]
                cleanup=seg.by_pos.get(end)
                amount=seg.cells[cleanup[1][0]] if cleanup and cleanup[0]==0x0C else None
                snap['caller_cleanup_bytes']=amount
                snap['argument_extent_status']='static-proven' if amount is not None else 'unresolved'
                if amount is not None:
                    for sp in sorted(s['sp']):
                        for address in range(sp-amount,sp,4):
                            snap['arguments'].append({'stack_address':address,'caller_argument_byte_offset':address-(sp-amount),
                                'sources':sorted(s['stack'].get(address,{f'input:stack:{address}'}))})
            snapshots[p]=snap;s['retval']=produce('return',set().union(*vals))
            if op==5:write(vals[2],s['retval'])
        elif op==0x02:s['retval']=produce('return-value',vals[0])
        elif 0x0D<=op<=0x19 or 0x29<=op<=0x2E:
            write(vals[-1],produce('expression',set().union(*vals[:-1])))
        elif op not in (0,1,6,7,0x1E):
            unknown.append({'offset':p,'effect':'unsupported provenance transfer '+MN[op]})
        for t in successors(seg,p):
            if t not in states:
                states[t]=(copy.deepcopy(s),{});pending.append(t)
            elif merged(states[t][0],s):pending.append(t)
    for node in nodes.values():node['inputs']=sorted(node['inputs'])
    # snapshots are recomputed whenever reaching definitions change; no window scan.
    return {'nodes':list(nodes.values()),'call_payloads':{str(p):v for p,v in snapshots.items()},
            'unresolved_effects':list({json.dumps(x,sort_keys=True):x for x in unknown}.values()),
            'iterations':rounds,'scope':'intra-procedure def-use with explicit external/callee effect gaps',
            'runtime_status':'runtime-unverified'}

def procedure(seg,V):
    positions=reachable(seg,V); rows=[insn(seg,p) for p in positions]
    calls=[];natives=[];unresolved=[]
    prov=provenance(seg,V,positions)
    for p in positions:
        op,ops,end=seg.by_pos[p]
        if op==4:
            target=seg.m4.get(ops[0]*4)
            calls.append({'site':p,'callee':target,'evidence':operand(seg,ops[0]),
                          'parameter_sources':prov['call_payloads'][str(p)]})
        if op==5:
            handler=seg.m1.get(ops[0]*4)
            if handler is None:raise ValueError('native outside maps[1]')
            payload=prov['call_payloads'][str(p)]
            selector={'status':'unresolved','sources':[]}
            if handler==5:
                sources=[x['sources'] for x in payload['arguments'] if x['payload_offset']==0]
                constants=sorted({int(s[4:]) for v in sources for s in v if s.startswith('imm:')})
                node_lookup={n['id']:n for n in prov['nodes']}
                def concrete_source(token,visiting=None):
                    if token.startswith('imm:'):return True
                    if not token.startswith('vm:'):return False
                    visiting=set(visiting or ())
                    if token in visiting:return False
                    visiting.add(token);node=node_lookup.get(token)
                    if not node or node['operation'] not in ('PUSH','LD_STK','MOV','MOV_D','ST_STK','MOV_STK_STK','POPSTORE'):
                        return False
                    return bool(node['inputs']) and all(concrete_source(s,visiting) for s in node['inputs'])
                fully_concrete=bool(sources) and all(concrete_source(s) for v in sources for s in v)
                selector={'status':'static-proven' if len(constants)==1 and fully_concrete else 'unresolved',
                          'candidate_values':constants,'sources':sources}
            natives.append({'site':p,'handler_index':handler,'handler_evidence':operand(seg,ops[0]),
                'selector':selector,'parameter_sources':payload,'dest':operand(seg,ops[2]),
                'native_effect_contract':'available' if handler in (5,23,207,208,251,253,668,669) else 'unresolved',
                'event_id_link':{'key':{'build_sha256':SHA,'source':'ot','script':'func_lib.sob','instruction_offset':p},
                                 'B0_event_id':'not assigned here'}})
    old=seg.proc(V);oldpos={seg.insns[k][0] for k in old['insns']}
    excluded=sorted(oldpos-set(positions))
    return {'V':V,'instructions':rows,'calls':calls,'natives':natives,
        'provenance':prov,'evidence_level':'static-proven','runtime_status':'runtime-unverified',
        'legacy_block_closure_comparison':{'old_instruction_count':len(oldpos),'strict_count':len(positions),
            'excluded_not_in_this_procedure':[insn(seg,p) for p in excluded],
            'note':'source remains intact; excluded nodes are not removed from global source denominator'},
        'unresolved_targets':unresolved}

def slice_procedure(build_sha256,V,flib=FL_PATH):
    guard(build_sha256)
    if not isinstance(V,int) or isinstance(V,bool):raise ValueError('V must be integer offset')
    if hashlib.sha256(Path(flib).read_bytes()).hexdigest()!=FL_SHA:
        raise ValueError('wrongbuild: func_lib hash differs from locked ot source')
    seg=Seg(str(flib))
    if seg.illegal or seg.walk_end!=seg.ss:raise ValueError('invalid SOB code or decode end')
    queue=[V];procs={}
    while queue:
        root=queue.pop()
        if root in procs:continue
        row=procedure(seg,root);procs[root]=row
        queue.extend(x['callee'] for x in row['calls'])
    return {'schema':'ot-semantic-slice/1','build_sha256':SHA,'root':V,
        'source':{'path':str(Path(flib).resolve()),'sha256':hashlib.sha256(seg.sob.d).hexdigest(),
                  'magic':seg.sob.magic,'header_end':seg.sob.header_end,'ss':seg.ss,'se':seg.se,
                  'global_decoded_instruction_count':len(seg.insns),
                  'decoder':'xvseg.Seg.by_pos + targets_of (table-aware 47 opcodes)'},
        'procedures':[procs[x] for x in sorted(procs)],'closure_complete':True,
        'status':'static-proven','runtime_status':'runtime-unverified',
        'parameter_semantics_complete':False,
        'semantic_gaps':['callee external writes not summarized','virtual/native bodies outside first batch unresolved',
                         'input stack values remain symbolic until a scene callsite or runtime observation supplies them']}

def validate_slice(document,flib=FL_PATH):
    guard(document.get('build_sha256'))
    if slice_procedure(SHA,document['root'],flib)!=document:
        raise ValueError('slice mismatch: missing callee, branch, byte or parameter provenance')
    return True

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--v',type=lambda x:int(x,0));ap.add_argument('--all',action='store_true')
    ap.add_argument('--flib',type=Path,default=Path(FL_PATH));ap.add_argument('--emit-dir',type=Path)
    ap.add_argument('--verify',type=Path);a=ap.parse_args()
    if a.verify:
        validate_slice(json.loads(a.verify.read_text(encoding='utf-8')),a.flib);print('PASS slice closure and provenance');return
    roots=ROOTS if a.all else (a.v,)
    for v in roots:
        if v is None:ap.error('--v or --all required')
        doc=slice_procedure(SHA,v,a.flib)
        if a.emit_dir:
            target=a.emit_dir.resolve();target.relative_to(WORKSPACE.resolve());target.mkdir(parents=True,exist_ok=True)
            (target/f'slice_{v:06X}.json').write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            print(f'V={v:06X} closure procedures={len(doc["procedures"])} instructions={sum(len(x["instructions"]) for x in doc["procedures"])}')
        else:print(json.dumps(doc,ensure_ascii=False))

if __name__=='__main__':main()
