"""Build-bound Lucifen native contracts. Does not execute the original engine."""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys
sys.dont_write_bytecode = True

SHA = 'b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b'
WORKSPACE = Path(r'E:\ZCode Workspace\Galgame')
PROGRAM = WORKSPACE / '工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组'
REVERSE = PROGRAM / '逆向引擎'
EXE = Path(r'D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE')
sys.path.insert(0, str(REVERSE))
from pe_min import PE
import capstone
from capstone.x86_const import X86_OP_IMM, X86_OP_MEM

HANDLERS = {5:0x4181B0, 23:0x419290, 207:0x426540, 208:0x426560,
            251:0x426F70,253:0x4270B0,668:0x431B20,669:0x431B40}
TABLES = {0x4181C4:(0x418274,14),0x426F92:(0x427014,4),0x4270CD:(0x427128,4)}

def guard(build_sha256):
    if not isinstance(build_sha256,str) or build_sha256.lower()!=SHA:
        raise ValueError('wrongbuild: only ot executable SHA256 is supported; ota/otv rejected')

def checked_pe(path=EXE):
    pe=PE(path)
    guard(hashlib.sha256(pe.data).hexdigest())
    if len(pe.data)!=1101824 or pe.machine!=0x14c or pe.image_base!=0x400000:
        raise ValueError('wrongbuild: incompatible PE identity')
    return pe

def location(pe, va, data=None):
    off=pe.rva_to_off(va-pe.image_base)
    if off is None: raise ValueError('unmapped VA '+hex(va))
    return {'va':va,'rva':va-pe.image_base,'fileoffset':off,
            **({'bytes':data.hex()} if data is not None else {})}

def cfg(pe, entry):
    """Decode one instruction per reached address, retaining every branch and return.

    Calls are edges, not inlined. Only three byte-proven bounded switch tables
    are expanded. Every other indirect transfer remains unresolved.
    """
    md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_32);md.detail=True
    queue=[entry]; rows={}; edges=[]; indirect=[]; calls=[]; table_evidence=[]
    while queue:
        va=queue.pop()
        if va in rows: continue
        off=pe.rva_to_off(va-pe.image_base)
        sec=pe.section_of_off(off) if off is not None else None
        if sec is None or not sec['chars'] & 0x20000000:
            raise ValueError('CFG target outside executable section: '+hex(va))
        ins=next(md.disasm(pe.data[off:off+15],va,count=1),None)
        if ins is None: raise ValueError('bad instruction at '+hex(va))
        if len(rows)>10000: raise ValueError('CFG runaway')
        row={**location(pe,va,ins.bytes),'mnemonic':ins.mnemonic,'operands':ins.op_str,
             'memory':[]}
        for op in ins.operands:
            if op.type==X86_OP_MEM:
                row['memory'].append({'base':ins.reg_name(op.mem.base),
                    'index':ins.reg_name(op.mem.index),'scale':op.mem.scale,
                    'displacement':op.mem.disp,'width_bits':op.size*8,
                    'read':bool(op.access & capstone.CS_AC_READ),
                    'write':bool(op.access & capstone.CS_AC_WRITE)})
        rows[va]=row
        nxt=va+ins.size
        is_jump=ins.group(capstone.CS_GRP_JUMP)
        target=ins.operands[0].imm if ins.operands and ins.operands[0].type==X86_OP_IMM else None
        successors=[]
        if ins.group(capstone.CS_GRP_RET) or ins.mnemonic in ('int3','ud2'):
            pass
        elif is_jump:
            if target is not None:
                successors.append((target,'branch'))
            elif va in TABLES:
                table,count=TABLES[va];toff=pe.rva_to_off(table-pe.image_base)
                raw=pe.data[toff:toff+count*4]
                targets=struct.unpack('<'+'I'*count,raw)
                table_evidence.append({**location(pe,table,raw),'count':count,'targets':list(targets),
                                       'dispatch_va':va,'evidence_level':'static-proven'})
                successors.extend((t,'selector:'+str(i)) for i,t in enumerate(targets))
            else:
                indirect.append({'site':va,'expression':ins.op_str,'kind':'jump','status':'unresolved'})
            if ins.mnemonic!='jmp': successors.append((nxt,'fallthrough'))
        else:
            if ins.group(capstone.CS_GRP_CALL):
                call={'site':va,'target':target,'expression':ins.op_str,
                      'status':'static-proven' if target is not None else 'unresolved'}
                calls.append(call)
                if target is None: indirect.append({**call,'kind':'call'})
            successors.append((nxt,'fallthrough'))
        for dst,kind in successors:
            edges.append({'source':va,'target':dst,'kind':kind});queue.append(dst)
    # A branch into the middle of an instruction is a hard failure.
    spans=sorted((v,v+len(bytes.fromhex(r['bytes']))) for v,r in rows.items())
    for (_,end),(start,_) in zip(spans,spans[1:]):
        if start<end: raise ValueError('overlapping x86 instruction boundaries')
    return {'entry':entry,'instructions':[rows[v] for v in sorted(rows)],
            'edges':sorted(edges,key=lambda x:(x['source'],x['target'],x['kind'])),
            'calls':calls,'unresolved_targets':indirect,'switch_tables':table_evidence,
            'normal_cfg_complete':not any(x.get('kind')=='jump' for x in indirect),
            'runtime_status':'runtime-unverified'}

def registration(pe):
    # Reuse signature enumerator, excluding child ctor from the parent scan.
    # Its former 801 result prepended these same three sites twice.
    from xreg import enum_registry, CTOR_HANDLERS
    raw=enum_registry(pe); parent=[x for x in raw if x[0]<0x422200]
    child=[x for x in raw if x[0]>=0x422200]
    if len(parent)!=795 or len(child)!=3 or [x[1] for x in child]!=CTOR_HANDLERS:
        raise ValueError('registration signature/order mismatch')
    ordered=child+parent
    if len(set(x[0] for x in ordered))!=798: raise ValueError('duplicate callsite')
    return [{**location(pe,cva,pe.data[pe.rva_to_off(cva-pe.image_base):pe.rva_to_off(cva-pe.image_base)+5]),
             'handler_index':i,'handler_va':h,'push_va':pva,
             'push_evidence':location(pe,pva,pe.data[pe.rva_to_off(pva-pe.image_base):pe.rva_to_off(pva-pe.image_base)+5]),
             'domain':'ot-static-constructor-order','runtime_vector':'runtime-unverified'}
            for i,(cva,h,pva) in enumerate(ordered)]

def field(offset,width,source,va,role):
    return {'payload_offset':offset,'width_bits':width,'source':source,'evidence_va':va,
            'role':role,'evidence_level':'static-proven','presentation_semantics':'runtime-unverified'}

def make_contracts(pe):
    registry=registration(pe); result={}
    for h,va in HANDLERS.items():
        if registry[h]['handler_va']!=va: raise ValueError('static handler index mismatch')
        result[str(h)]={'handler_index':h,'entry':location(pe,va),'registration':registry[h],
            'evidence_level':'static-proven','runtime_status':'runtime-unverified',
            'payload_source':'cdecl [entry_esp+4] points at VM-built payload',
            'cfg':cfg(pe,va),'parameter_fields':[],'state_reads':[],'state_writes':[],
            'return_contract':{'status':'unresolved'},'selectors':None}
    h=result['5']; targets=h['cfg']['switch_tables'][0]['targets']
    offsets=[0xD74,0xE2D,0xD77,0xD75,0xE2F,0xE31,0xE33,0xEE4,0xEE5,0xEE6,0xEE7,0xEE8,0xEF0,0xE36]
    h['parameter_fields']=[field(0,32,'payload u32',0x4181B9,'unsigned selector')]
    h['selectors']={str(i):{'selector':i,'branch_va':t,'return_field':{'base':'app=*[0x503248]',
        'offset':offsets[i],'width_bits':16 if i in (3,6) else 8,'extension':'zero-to-32'},
        'condition': 'app.byte[0xD07]!=0; otherwise 0' if i==11 else 'always',
        'evidence_level':'static-proven','presentation_semantics':'runtime-unverified'} for i,t in enumerate(targets)}
    h['state_reads']=[{'base':'app','offset':o,'width_bits':16 if i in (3,6) else 8,
                       'selector':i,'evidence_va':targets[i]+(12 if i==11 else 2)} for i,o in enumerate(offsets)]
    h['state_reads'].append({'base':'app','offset':0xD07,'width_bits':8,'selector':11,'evidence_va':0x418246})
    h['return_contract']={'register':'eax','width_bits':32,'default':0,'default_va':0x418271,
                          'default_condition':'unsigned selector > 13 (includes negative u32)',
                          'meaning':'raw zero-extended app field; no presentation name inferred'}
    h=result['23'];h['parameter_fields']=[field(0,8,'low byte of payload[0]',0x41929A,'value & 1')]
    h['state_writes']=[{'base':'app=*[0x503248]','offset':0x194E,'width_bits':8,
                       'value':'payload.byte[0] & 1','evidence_va':0x4192A1}]
    h['return_contract']={'register':'eax','value':0,'evidence_va':0x41929C}
    for n in (207,208):
        h=result[str(n)];h['parameter_fields']=[field(0,32,'payload[0]',0x42654A if n==207 else 0x426564,
             'object argument' if n==207 else 'pointer to mutable u32 slot')]
        h['state_reads']=[{'base':'global','address':0x503214,'width_bits':32}]
        if n==208:h['state_writes']=[{'base':'*payload[0]','offset':0,'width_bits':32,'value':0,'evidence_va':0x426568}]
        h['object_method']={'receiver':'*[0x503214]','vtable_offset':0x14 if n==207 else 8,
                            'argument':'payload[0]' if n==207 else '*payload[0] before clear',
                            'target':'unresolved'}
        h['return_contract']={'register':'eax','expression':'method result & 0xff','width_bits':32}
    for n in (251,253):
        h=result[str(n)];h['parameter_fields']=[field(0,32,'payload[0]',0x426F76 if n==251 else 0x4270B5, 'object pointer')]
        h['type_dispatch']={'query':'object.vtable[4]() & 0xff','accepted_types':[7,8,9,10],
            'switch_table':h['cfg']['switch_tables'][0], 'subobject_offsets':{'7':0x30,'8':0x54,'9':0x30,'10':0x30},
            'null_or_wrong_type_return':-1 if n==251 else 0,'query_target':'unresolved'}
        if n==251:
            h['parameter_fields'] += [field(4,32,'payload[4]',0x426FC6,'argument to manager.vtable[0x24]'),
                field(8,8,'payload.byte[8]',0x426FF9,'argument to subobject.vtable[0x58]'),
                field(12,32,'payload[12]!=0 (only cl normalized)',0x426FF0,'boolean low byte; high bits not cleared'),
                field(16,32,'address payload+16',0x426FC2,'trailing argument block, layout unresolved')]
            h['state_reads']=[{'base':'app=*[0x503248]','offset':0xE37,'width_bits':8,'evidence_va':0x426FD6},
                              {'base':'global','address':0x503224,'width_bits':32}]
            h['return_contract']={'wrong_type':-1,'manager_return_zero':-2,'otherwise':'subobject.vtable[0x58] return unresolved'}
            h['method_chain']=['object.vtable[4]','*[0x503224].vtable[0x24]','subobject.vtable[0x58]']
        else:
            h['method_chain']=['object.vtable[4]','subobject.vtable[0x4C]']
            h['return_contract']={'wrong_type_or_null':0,'otherwise':'subobject.vtable[0x4C] result & 0xff'}
            h['exception_risk']={'site':0x427118,'condition':'selected subobject path observes null object',
                                 'action':'dereference address 0; not converted to noop'}
    for n,target in ((668,0x453760),(669,0x4538E0)):
        h=result[str(n)];h['parameter_fields']=[field(0,32,'payload[0]',0x431B27 if n==668 else 0x431B44,'signed audio entry index')]
        if n==668:h['parameter_fields'].append(field(4,32,'payload[4]!=0 (cl normalized only)',0x431B24,'mode low byte; upper bits preserved'))
        h['object_method']={'receiver':'audio_index_object=*[0x503630]','direct_target':target}
        h['callee_cfg']=cfg(pe,target)
        h['audio_index_layout']={'count_offset':0x1EC,'entry_pointer_vector_offset':0x1F0,
            'entry_stride':4,'entry_object_offset':0,'entry_pending_byte':0x140,'entry_kind_byte':0x142,
            'entry_handle':0x144,'manager_offset':0x208,'lock_offset':0x210 if n==668 else None}
        h['state_reads']=[{'base':'audio_index_object','offset':x,'width_bits':32} for x in (0x1EC,0x1F0,0x208)]
        h['state_writes']=[{'base':'entry','offset':0x144,'width_bits':32,'value':0,'condition':'old handle and manager both nonzero'},
                          {'base':'entry','offset':0x140,'width_bits':8,'value':'mode+1 when fallback' if n==668 else 0}]
        h['return_contract']={'invalid_index':1,'invalid_condition':'signed index < 0 or >= count',
            **({'disabled':-1,'deferred':0,'success':'virtual method result+1'} if n==668 else {'valid_index':0})}
        h['unresolved_semantics']=['audio category naming and voice coverage not proven','virtual method bodies unresolved']
        if n==668:
            h['type_modes']={'kind_1':'object.byte[0x201]','kind_2':'object.byte[0x202]',
                             'kind_4':'object.byte[0x203]','other':'input payload[0] low byte reused as gate'}
            def evidence(va,n):
                off=pe.rva_to_off(va-pe.image_base)
                return location(pe,va,pe.data[off:off+n])
            h['exception_handling']={'seh_thunk':evidence(0x4EA068,10),
                'func_info_bytes':evidence(0x4F4CA0,32),
                'unwind_entry_bytes':evidence(0x4F4CC0,8),
                'cleanup_cfg':cfg(pe,0x4EA060),
                'metadata_interpretation':'inferred MSVC EH header magic 19930520, one unwind state; raw pointers retained',
                'cleanup_target':0x4EA060,'cleanup_tail_target':0x4390C0,
                'normal_cfg':'all four return paths traversed',
                'exceptional_dispatch':'unresolved central EH dispatcher and virtual release target',
                'exceptional_cfg_complete':False}
    return result

def build_document(exe=EXE):
    pe=checked_pe(exe)
    return {'schema':'ot-native-contracts/1','build_sha256':SHA,'exe_size':len(pe.data),
        'domain':'ot-static-constructor-order','registration_count':798,'unique_handler_count':789,
        'runtime_vector':'runtime-unverified','contracts':make_contracts(pe)}

def validate_document(document,exe=EXE):
    guard(document.get('build_sha256'))
    expected=build_document(exe)
    if document!=expected:
        raise ValueError('contract evidence mismatch: missing branch, modified byte, field or target')
    return True

def get_contract(build_sha256,handler_index,selector=None):
    guard(build_sha256)
    if not isinstance(handler_index,int) or isinstance(handler_index,bool):
        raise ValueError('handler_index must be integer in static-build domain')
    doc=json.loads((Path(__file__).parent/'contracts_ot.json').read_text(encoding='utf-8'))
    guard(doc['build_sha256'])
    if str(handler_index) not in doc['contracts']:raise KeyError('handler not contracted')
    h=copy.deepcopy(doc['contracts'][str(handler_index)])
    if handler_index==5 and selector is not None:
        if isinstance(selector,bool) or not isinstance(selector,int) or not 0<=selector<=0xffffffff:
            raise ValueError('selector must be unsigned u32')
        h['selected_contract']=h['selectors'].get(str(selector),{'selector':selector,'return_value':0,
            'default_va':0x418271,'evidence_level':'static-proven'})
    elif selector is not None:raise ValueError('handler has no selector parameter')
    return h

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--exe',type=Path,default=EXE)
    ap.add_argument('--emit',type=Path);ap.add_argument('--verify',type=Path)
    a=ap.parse_args()
    if a.verify:
        validate_document(json.loads(a.verify.read_text(encoding='utf-8')),a.exe)
        print('PASS native contracts: regenerated complete normal CFG, bytes and metadata')
    elif a.emit:
        out=a.emit.resolve();out.relative_to(WORKSPACE.resolve())
        out.write_text(json.dumps(build_document(a.exe),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('EMITTED',out)
    else:print(json.dumps(build_document(a.exe),ensure_ascii=False))

if __name__=='__main__':main()
