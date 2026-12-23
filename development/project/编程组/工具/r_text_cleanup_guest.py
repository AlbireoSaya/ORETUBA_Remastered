#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''RTextCleanup 0x431970 Unicorn guest. Numeric only.'''
from pathlib import Path
import argparse, hashlib, json, struct, sys

def _root():
    here=Path(__file__).resolve().parent
    for p in (here,*here.parents):
        if (p/'AGENTS.md').is_file() and (p/'Galgame.md').is_file(): return p
    raise RuntimeError('root not found')
ROOT=_root()
PROJECT='我们没有翅膀——格雷塔迦露德与柳木原'
GROUP=ROOT/'工程'/PROJECT/'编程组'
sys.path[:0]=[str(ROOT/'工具'/'unicorn-2.1.4-py314'),str(ROOT/'工程'/'我们没有翅膀R'/'工具'),str(GROUP/'工具'),str(GROUP/'逆向引擎')]
from pe_min import PE
from lucifen_vm_micro import map_pe
from unicorn import UC_HOOK_CODE,UC_HOOK_MEM_READ,UC_HOOK_MEM_WRITE,UC_PROT_ALL
from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_EIP,UC_X86_REG_ESP,UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP
SCHEMA='r_text_cleanup_guest/1'
EXE=ROOT/'备份'/'我们没有翅膀R-安装介质'/'SET_UP'/'ORETUBAR.EXE'
SHA='b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'
CLEANUP=0x431970
CLEANUP_END=0x43199A
CLEANUP_HI=0x43199B
SP0=0x2008000
SENT=0x200F000
STACK_LO=0x2000000
STACK_HI=0x2010000
SYN=0x30000000
SYSZ=0x100000
CTX=SYN+0x10000
WIN_LO=CTX+0x5F00
WIN_HI=CTX+0x6000
A=CTX+0x5FFA
B=CTX+0x5FFB
U32=0xFFFFFFFF
STACK_GUARD=bytes([0x5A])*8
WINDOW_BASE=bytes([0xA5])*(WIN_HI-WIN_LO)
def _u32(v): return v&U32
def _fill(uc,a,n,v=0xA5): uc.mem_write(a,bytes([v])*n)
def _u32_read(uc,a): return struct.unpack('<I',bytes(uc.mem_read(a,4)))[0]
def _overlap(a,n,b,m): return a<b+m and b<a+n
def _covered(uc,a,n,label):
    for b,e,_ in uc.mem_regions():
        if b<=a and a+n<=e+1: return
    raise RuntimeError(label+' unmapped')
def sha_bytes(d): return hashlib.sha256(d).hexdigest()
def sha_file(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()
def _expected_access(flag,counter):
    out=[('r',A,1)]
    if flag==0: return out
    out.append(('r',B,1))
    out.append(('w',A,1))
    n=(counter+1)&0xff
    out.append(('w',B,1))
    if n==0: out.append(('w',B,1))
    return out
def _expected_final(flag,counter):
    if flag==0: return 0,counter
    n=(counter+1)&0xff
    if n==0: n=1
    return 0,n
def _window_expected(flag,counter):
    w=bytearray(WINDOW_BASE)
    w[A-WIN_LO]=0
    ef,ec=_expected_final(flag,counter)
    w[B-WIN_LO]=ec
    return bytes(w)
def _on_read(uc,access,address,size,value,cur):
    if cur.get('armed') and A-2<=address<B+2: cur['accesses'].append(('r',address,size))
def _on_write(uc,access,address,size,value,cur):
    if cur.get('armed') and A-2<=address<B+2: cur['accesses'].append(('w',address,size))
def _on_code(uc,addr,size,cur):
    if cur.get('armed') and addr!=SENT and not (CLEANUP<=addr<CLEANUP_HI): raise RuntimeError('pc outside cleanup body %#x'%addr)
def _run_one(uc,flag,counter,cur):
    uc.mem_write(A,bytes([flag&0xff]))
    uc.mem_write(B,bytes([counter&0xff]))
    cur['accesses']=[]
    for reg in (UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_EDX,UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP): uc.reg_write(reg,0)
    uc.reg_write(UC_X86_REG_EAX,0xDEADBEEF)
    uc.reg_write(UC_X86_REG_ECX,CTX)
    uc.reg_write(UC_X86_REG_ESP,SP0)
    cur['armed']=True
    try: uc.emu_start(CLEANUP,SENT,timeout=0,count=1000)
    finally: cur['armed']=False
    eip=uc.reg_read(UC_X86_REG_EIP)&U32
    esp=uc.reg_read(UC_X86_REG_ESP)&U32
    eax=uc.reg_read(UC_X86_REG_EAX)&U32
    if eip!=SENT: raise RuntimeError('did not return')
    if esp!=SP0+4: raise RuntimeError('ESP mismatch')
    win=bytes(uc.mem_read(WIN_LO,WIN_HI-WIN_LO))
    canary_ok=(win==_window_expected(flag,counter) and bytes(uc.mem_read(CTX,4))==bytes([0xA5])*4 and bytes(uc.mem_read(CTX+0x6000,4))==bytes([0xA5])*4)
    stack_ok=(bytes(uc.mem_read(SP0+4,8))==STACK_GUARD and _u32_read(uc,SP0)==SENT)
    access_ok=(cur['accesses']==_expected_access(flag,counter))
    ef,ec=_expected_final(flag,counter)
    final_ok=(win[A-WIN_LO]==ef and win[B-WIN_LO]==ec)
    writes_b=sum(1 for e in cur['accesses'] if e[0]=='w' and e[1]==B)
    return {'ret':eax,'access_ok':access_ok,'canary_ok':canary_ok,'stack_ok':stack_ok,'final_ok':final_ok,'eax_ok':eax==0,'writes_b':writes_b}
def _run_flag(uc,flag,cur,state):
    ret_ok=True
    access_ok=True
    canary_ok=True
    stack_ok=True
    final_ok=True
    eax_ok=True
    writes_b=None
    for counter in range(256):
        state['pair']={'flag':flag,'counter':counter}
        r=_run_one(uc,flag,counter,cur)
        ret_ok = ret_ok and (r['ret']==0)
        access_ok = access_ok and r['access_ok']
        canary_ok = canary_ok and r['canary_ok']
        stack_ok = stack_ok and r['stack_ok']
        final_ok = final_ok and r['final_ok']
        eax_ok = eax_ok and r['eax_ok']
        if counter==255: writes_b=r['writes_b']
    exp_writes_b=0 if flag==0 else 2
    checks={'return_all_zero':ret_ok,'access_order_all_exact':access_ok,'window_canary_all_unchanged':canary_ok,'stack_guard_all_unchanged':stack_ok,'final_state_all_exact':final_ok,'eax_all_zero':eax_ok,'counter255_write_count_exact':writes_b==exp_writes_b}
    checks['ok']=all(checks.values())
    return {'case_id':'cleanup_byte_flag_%02x'%flag,'flag':flag,'counter_values_checked':256,'pairs_checked':256,'expected':{'flag_zero_path':flag==0,'counter_reads':0 if flag==0 else 256,'writes_to_5ffa':0 if flag==0 else 256,'writes_to_5ffb':0 if flag==0 else 257,'counter255_5ffb_writes':exp_writes_b},'actual':{'counter255_5ffb_writes':writes_b},'checks':checks,'ok':checks['ok']}
def guard_stage(lit):
    p=Path(lit)
    if not p.is_absolute(): raise SystemExit('--out must be absolute')
    st=p.resolve(strict=False); root=ROOT.resolve(strict=False)
    try: st.relative_to(root)
    except ValueError: raise SystemExit('--out must be under workspace root')
    if st.exists(): raise SystemExit('stage exists')
    if not st.parent.is_dir(): raise SystemExit('stage parent missing')
    probe=p
    while True:
        try: attrs=getattr(probe.lstat(),'st_file_attributes',0)
        except OSError: pass
        else:
            if attrs&0x400: raise SystemExit('reparse point')
        if probe==probe.parent: break
        probe=probe.parent
    return st
def _failure(stage,exc,state):
    uc=state.get('uc'); eip=None
    if uc is not None:
        try: eip=uc.reg_read(UC_X86_REG_EIP)
        except Exception: pass
    data={'schema':SCHEMA+'/failure','stage':str(stage),'error':'%s: %s'%(type(exc).__name__,exc),'case':state.get('case'),'pair':state.get('pair'),'eip':None if eip is None else hex(eip),'passed':False}
    if stage is not None and stage.exists(): (stage/'native-summary.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    return data
def run(stage,state):
    if not EXE.is_file(): raise RuntimeError('missing readonly original')
    before=sha_file(EXE)
    if before!=SHA: raise RuntimeError('source pin mismatch')
    state['source_sha256']=before
    pe=PE(str(EXE)); pedata=sha_bytes(pe.data)
    if pedata!=SHA: raise RuntimeError('PE data sha mismatch')
    if not (pe.image_base<=CLEANUP<pe.image_base+pe.size_image): raise RuntimeError('cleanup VA outside image')
    uc=map_pe(pe); state['uc']=uc
    try: _covered(uc,STACK_LO,STACK_HI-STACK_LO,'stack')
    except RuntimeError:
        for b,e,_ in uc.mem_regions():
            if _overlap(STACK_LO,STACK_HI-STACK_LO,b,e-b+1): raise RuntimeError('stack overlap')
        uc.mem_map(STACK_LO,STACK_HI-STACK_LO,UC_PROT_ALL)
    if _overlap(SYN,SYSZ,pe.image_base,pe.size_image) or _overlap(SYN,SYSZ,STACK_LO,STACK_HI-STACK_LO): raise RuntimeError('synthetic overlap')
    for b,e,_ in uc.mem_regions():
        if _overlap(SYN,SYSZ,b,e-b+1): raise RuntimeError('synthetic already mapped')
    uc.mem_map(SYN,SYSZ,UC_PROT_ALL); _fill(uc,SYN,SYSZ); _fill(uc,STACK_LO,STACK_HI-STACK_LO)
    baseline=sha_bytes(bytes(uc.mem_read(pe.image_base,pe.size_image)))
    body_end_ret_ok=(bytes(uc.mem_read(CLEANUP_END,1))[0]==0xC3)
    if not body_end_ret_ok: raise RuntimeError('cleanup body end RET pin mismatch')
    uc.mem_write(SP0,struct.pack('<I',SENT)); uc.mem_write(SP0+4,STACK_GUARD)
    cur={'armed':False,'accesses':[]}
    rh=uc.hook_add(UC_HOOK_MEM_READ,_on_read,user_data=cur)
    wh=uc.hook_add(UC_HOOK_MEM_WRITE,_on_write,user_data=cur)
    ch=uc.hook_add(UC_HOOK_CODE,_on_code,user_data=cur)
    cases=[]
    try:
        for flag in range(256):
            state['case']={'case_id':'cleanup_byte_flag_%02x'%flag,'flag':flag}
            cases.append(_run_flag(uc,flag,cur,state))
            if flag%64==63:
                done=(flag+1)*256
                print(json.dumps({'progress':{'completed_pairs':done,'total_pairs':65536,'flags_done':flag+1}},ensure_ascii=False),flush=True)
    finally:
        uc.hook_del(ch); uc.hook_del(wh); uc.hook_del(rh)
    after=sha_file(EXE); peafter=sha_bytes(bytes(uc.mem_read(pe.image_base,pe.size_image)))
    if after!=before or after!=SHA: raise RuntimeError('source changed')
    if peafter!=baseline: raise RuntimeError('mapped PE changed')
    exp=['cleanup_byte_flag_%02x'%i for i in range(256)]
    obs=[r['case_id'] for r in cases]
    cases_ok=len(cases)==256 and obs==exp and all(r['ok'] for r in cases)
    summary={'schema':SCHEMA,'source_exe_sha256_expected':SHA,'source_exe_sha256_before':before,'source_exe_sha256_after':after,'source_exe_unchanged':after==before==SHA,'mapped_pe_baseline_sha256':baseline,'mapped_pe_after_sha256':peafter,'mapped_pe_unchanged':peafter==baseline,'cleanup':{'entry':hex(CLEANUP),'body_end':hex(CLEANUP_END),'body_end_ret_ok':body_end_ret_ok,'ctx':hex(CTX),'ret_pop_bytes':4,'state_bytes':[hex(A),hex(B)]},'input_domain':{'flag_bytes':256,'counter_bytes':256,'input_pairs':65536},'aggregate_case_count':256,'counters_per_flag_case':256,'expected_case_ids':exp,'observed_case_ids':obs,'cases_ok':cases_ok,'cases':cases,'summary_labels':{'actual_cleanup_431970':True,'cleanup_stubbed':False,'os_execution':False,'original_pe_launched':False,'original_dll_loaded':False,'input_injected':False,'unicorn_guest_only':True,'full_game_coverage_claimed':False,'counter_meaning_unnamed':True,'query_advance_opaque':True,'canonical_adapter_unchanged':True},'unverified':['counter byte meaning is unnamed; no UI/render/audio effect asserted','only 0x431970 body is native; query/advance remain opaque fixture hosts','65536 BYTE input pairs are covered in aggregate, not a claim about all game states','access order is observed through Unicorn hooks on the actual body; no OS execution'],'passed':bool(cases_ok and after==SHA and peafter==baseline and body_end_ret_ok)}
    (stage/'native-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    return summary
def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--out',required=True); args=ap.parse_args(sys.argv[1:] if argv is None else argv)
    stage=None; state={'uc':None,'case':None,'pair':None,'source_sha256':None}
    try:
        stage=guard_stage(args.out); stage.mkdir(exist_ok=False); summary=run(stage,state)
    except BaseException as exc:
        if stage is None or not stage.exists():
            print(json.dumps({'passed':False,'error':'%s: %s'%(type(exc).__name__,exc)},ensure_ascii=False),flush=True); return 2
        _failure(stage,exc,state); print(json.dumps({'passed':False,'error':'%s: %s'%(type(exc).__name__,exc)},ensure_ascii=False),flush=True); return 1
    print(json.dumps({'passed':bool(summary['passed']),'case_count':summary['aggregate_case_count'],'input_pairs':summary['input_domain']['input_pairs']},ensure_ascii=False),flush=True)
    return 0 if summary['passed'] else 1
if __name__=='__main__': sys.exit(main())
