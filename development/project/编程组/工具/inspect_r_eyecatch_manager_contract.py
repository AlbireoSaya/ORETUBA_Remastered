#!/usr/bin/env python3
'''Read-only bounded EyeCatch manager contract collector.'''
from __future__ import annotations
import argparse, copy, hashlib, heapq, json, struct, sys
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path
import capstone
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from capstone.x86 import X86_OP_IMM, X86_OP_MEM, X86_OP_REG
CS_AC_READ=getattr(capstone,'CS_AC_READ',1)
CS_AC_WRITE=getattr(capstone,'CS_AC_WRITE',2)
EXPECTED_SHA256='b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'
MANAGER_GLOBAL=0x00530c98
SECONDARY_GLOBAL=0x00530c9c
MANAGER_VTABLE=0x00518850
WATCH_GLOBALS=(MANAGER_GLOBAL,SECONDARY_GLOBAL,MANAGER_VTABLE)
MAX_JSON=48*1024
MAX_DISASM=138*1024
MAX_MD=10*1024
MAX_TOTAL=200*1024
MAX_HITS=96
MAX_XREF_BEFORE=12
MAX_XREF_AFTER=10
MAX_FUNCTIONS=48
MAX_TOTAL_INSNS=35000
MAX_EXTRA=8
ROOT_SPECS=(
 (0x0041e3a0,0x20,'41e3a0'),
 (0x0041e3e0,0x20,'41e3e0'),
 (0x0041e910,0x20,'41e910'),
 (0x00420bb0,0x70,'420bb0'),
 (0x00424250,0x20,'424250'),
 (0x00424270,0x70,'424270'),
 (0x00424a80,0x30,'424a80'),
 (0x00424b80,0x20,'424b80'),
 (0x00424ba0,0x20,'424ba0'),
 (0x00424d20,0x170,'424d20'),
 (0x00424e90,0x180,'424e90'),
)
KNOWN_CALLEES=(0x004bbc90,0x004bc550,0x00468930,0x00468bb0,0x00468d70,0x00469260,0x00455540,0x004596b0,0x0041d860,0x0041d920)
IGNORED_EXTRA={0x0050577f,0x005059ae}
ROLE_HINTS={0: 'registration-failure release slot candidate, not proven for manager', 8: 'prior R module claim, not revalidated by this collector', 12: 'native 41e3e0 action slot, one stack argument, return ignored', 20: 'native 41e3a0 query slot, one stack argument, return u8'}
def format_va(v):
    if v is None:
        return None
    return '0x%08x' % (int(v)&0xffffffff)
def format_off(v):
    v=int(v)
    if v<0:
        return '-0x%x' % (-v)
    return '0x%x' % v
def parse_hex(v):
    if v is None:
        return None
    try:
        return int(v,16)&0xffffffff
    except Exception:
        return None
def line_for(insn):
    body=(insn.mnemonic+' '+insn.op_str).strip()
    return '%08x  %s' % (insn.address,body)
def is_cond(mnem):
    return (mnem.startswith('j') and mnem!='jmp') or mnem in ('loop','loope','loopne','jecxz','jrcxz')
def direct_target(insn):
    if insn.operands and insn.operands[0].type==X86_OP_IMM:
        return int(insn.operands[0].imm)&0xffffffff
    return None
def access_label(insn,op,idx):
    a=int(getattr(op,'access',0) or 0)
    r=bool(a&CS_AC_READ)
    w=bool(a&CS_AC_WRITE)
    if r and w:
        return 'RW'
    if w:
        return 'W'
    if r:
        return 'R'
    if insn.mnemonic=='lea':
        return 'A'
    if insn.mnemonic in ('cmp','test','push','call','jmp'):
        return 'R'
    if idx==0 and insn.mnemonic in ('inc','dec','not','neg','add','sub','and','or','xor','shl','shr','sar','rol','ror','adc','sbb'):
        return 'RW'
    if idx==0:
        return 'W'
    return 'R'
def join_access(vals):
    s=set(vals)
    if 'RW' in s or ('R' in s and 'W' in s):
        return 'RW'
    return ''.join(sorted(s)) or '?'
def writes_reg(insn,reg):
    if insn.id==0:
        return False
    for op in insn.operands:
        if op.type==X86_OP_REG and (getattr(op,'access',0)&CS_AC_WRITE):
            if insn.reg_name(op.reg)==reg:
                return True
    return False
@dataclass(frozen=True)
class Section:
    name: str
    va: int
    virtual_size: int
    raw_size: int
    raw_pointer: int
    characteristics: int
    @property
    def span(self):
        return max(self.virtual_size,self.raw_size)
    @property
    def executable(self):
        return bool(self.characteristics&0x20000000)
class PeImage:
    def __init__(self,path):
        self.path=Path(path)
        self.data=self.path.read_bytes()
        self.sha256=hashlib.sha256(self.data).hexdigest()
        if len(self.data)<0x40 or self.data[:2]!=b'MZ':
            raise ValueError('not an MZ image')
        pe_off=struct.unpack_from('<I',self.data,0x3c)[0]
        if pe_off+24>len(self.data) or self.data[pe_off:pe_off+4]!=b'PE'+bytes((0,0)):
            raise ValueError('not a PE image')
        coff=pe_off+4
        self.machine=struct.unpack_from('<H',self.data,coff)[0]
        nsec=struct.unpack_from('<H',self.data,coff+2)[0]
        opt_size=struct.unpack_from('<H',self.data,coff+16)[0]
        opt=coff+20
        if opt+0x60>len(self.data):
            raise ValueError('truncated optional header')
        if struct.unpack_from('<H',self.data,opt)[0]!=0x10b:
            raise ValueError('not PE32')
        self.entry_point=struct.unpack_from('<I',self.data,opt+16)[0]
        self.image_base=struct.unpack_from('<I',self.data,opt+28)[0]
        self.size_of_image=struct.unpack_from('<I',self.data,opt+56)[0]
        sec_off=opt+opt_size
        secs=[]
        for i in range(nsec):
            o=sec_off+i*40
            if o+40>len(self.data):
                raise ValueError('truncated section table')
            raw_name=self.data[o:o+8]
            name=raw_name.split(bytes((0,)),1)[0].decode('ascii','replace')
            vsize=struct.unpack_from('<I',self.data,o+8)[0]
            rva=struct.unpack_from('<I',self.data,o+12)[0]
            rsize=struct.unpack_from('<I',self.data,o+16)[0]
            rptr=struct.unpack_from('<I',self.data,o+20)[0]
            chars=struct.unpack_from('<I',self.data,o+36)[0]
            secs.append(Section(name,rva,vsize,rsize,rptr,chars))
        self.sections=tuple(secs)
        execs=[s for s in self.sections if s.executable and s.raw_size>0]
        if not execs:
            raise ValueError('no executable section')
        text=next((s for s in execs if s.name=='.text'),None)
        if text is None:
            text=max(execs,key=lambda s:s.raw_size)
        self.text=text
    def section_for_va(self,v):
        if v is None:
            return None
        rva=int(v)-self.image_base
        if rva<0:
            return None
        for s in self.sections:
            if s.va<=rva<s.va+s.span:
                return s
        return None
    def file_offset(self,v,size=1):
        if v is None:
            return None
        rva=int(v)-self.image_base
        for s in self.sections:
            if s.va<=rva and rva+size<=s.va+s.raw_size:
                off=s.raw_pointer+(rva-s.va)
                if off>=0 and off+size<=len(self.data):
                    return off
        return None
    def read_u32_va(self,v):
        off=self.file_offset(v,4)
        if off is None:
            return None
        return struct.unpack_from('<I',self.data,off)[0]
    def classify_va(self,v):
        if v is None:
            return 'unbacked'
        v=int(v)&0xffffffff
        if v==0:
            return 'zero'
        s=self.section_for_va(v)
        if s is not None:
            if s.executable:
                return 'executable'
            if s.raw_size:
                return 'image-data'
            return 'image-bss'
        if self.image_base<=v<self.image_base+self.size_of_image:
            return 'image-unmapped'
        if v<0x10000:
            return 'small'
        return 'external'
    def is_executable_va(self,v):
        s=self.section_for_va(v)
        return bool(s is not None and s.executable and self.file_offset(v,1) is not None)
    def is_data_pointer(self,v):
        s=self.section_for_va(v)
        return bool(s is not None and not s.executable and s.raw_size and self.file_offset(v,4) is not None)
class BudgetText:
    def __init__(self,limit):
        self.limit=limit
        self.parts=[]
        self.size=0
        self.truncated=False
    def add(self,text=''):
        wire=(text+chr(10)).encode('utf-8')
        if self.size+len(wire)>self.limit:
            self.truncated=True
            return False
        self.parts.append(text+chr(10))
        self.size+=len(wire)
        return True
    def text(self):
        return ''.join(self.parts)
class Explorer:
    def __init__(self,pe):
        self.pe=pe
        self.md=Cs(CS_ARCH_X86,CS_MODE_32)
        self.md.detail=True
        self.functions={}
        self.extra_entries=set()
        self.queue=[]
        self.seq=0
        self.best_depth={}
        self.skipped=[]
        self.total_insns=0
    def exact_containing(self,addr):
        for entry,size,short in ROOT_SPECS:
            if entry<=addr<entry+size:
                return (entry,entry+size,short)
        return None
    def enclosing(self,addr):
        spec=self.exact_containing(addr)
        if spec is not None:
            return spec[0],'exact-root'
        for rec in sorted(self.functions.values(),key=lambda r:r['entry'],reverse=True):
            if rec['min_va']<=addr<=rec['max_va']:
                return rec['entry'],rec['extent']['kind']
        return None,'none'
    def decode_one(self,va):
        sec=self.pe.section_for_va(va)
        if sec is None or not sec.executable:
            return None
        off=self.pe.file_offset(va,1)
        if off is None:
            return None
        maxn=min(16,sec.raw_pointer+sec.raw_size-off)
        if maxn<=0:
            return None
        code=self.pe.data[off:off+maxn]
        for insn in self.md.disasm(code,va,count=1):
            if insn.size<=maxn:
                return insn
            return None
        return None
    def decode_exact(self,entry,size):
        insns=[]
        gaps=[]
        off=0
        while off<size:
            insn=self.decode_one(entry+off)
            if insn is None or insn.address!=entry+off or insn.size>size-off:
                gaps.append(format_va(entry+off))
                break
            insns.append(insn)
            off+=insn.size
        return insns,gaps
    def padding_at(self,va):
        off=self.pe.file_offset(va,1)
        if off is None:
            return True
        buf=self.pe.data[off:off+3]
        return len(buf)>=2 and all(b in (0xcc,0x90) for b in buf)
    def valid_branch_target(self,entry,target):
        if not self.pe.is_executable_va(target):
            return False
        if target<entry-0x100 or target>entry+0x3000:
            return False
        spec=self.exact_containing(target)
        if spec is not None and spec[0]!=entry:
            return False
        return True
    def decode_cfg(self,entry,max_insns=1400):
        work=[entry]
        seen_starts=set()
        insns={}
        gaps=[]
        while work and len(insns)<max_insns:
            start=work.pop()
            if start in seen_starts:
                continue
            seen_starts.add(start)
            addr=start
            while len(insns)<max_insns:
                if addr in insns:
                    break
                insn=self.decode_one(addr)
                if insn is None:
                    gaps.append(format_va(addr))
                    break
                insns[addr]=insn
                mnem=insn.mnemonic
                nxt=addr+insn.size
                if mnem.startswith('ret'):
                    break
                if mnem=='jmp':
                    t=direct_target(insn)
                    if t is not None and self.valid_branch_target(entry,t):
                        work.append(t)
                    break
                if is_cond(mnem):
                    t=direct_target(insn)
                    if t is not None and self.valid_branch_target(entry,t):
                        work.append(t)
                    if self.padding_at(nxt):
                        break
                    addr=nxt
                    continue
                if mnem in ('int3','hlt','ud2'):
                    break
                if self.padding_at(nxt):
                    break
                addr=nxt
        return [insns[a] for a in sorted(insns)],gaps,{'hit_cap':len(insns)>=max_insns}
    def enqueue(self,entry,depth,label,reason):
        if depth>2 or entry in self.functions:
            return
        if self.exact_containing(entry) is not None:
            return
        owner,conf=self.enclosing(entry)
        if owner is not None and owner!=entry:
            return
        old=self.best_depth.get(entry)
        if old is not None and old<=depth:
            return
        self.best_depth[entry]=depth
        self.seq+=1
        heapq.heappush(self.queue,(depth,self.seq,entry,label,reason))
    def install(self,entry,insns,gaps,extent,depth,label,role,schedule=True):
        if not insns:
            return None
        an=self.summarize(insns)
        min_va=min([entry]+[i.address for i in insns])
        max_va=max([entry]+[i.address+i.size for i in insns])
        rec={'entry':entry,'entry_hex':format_va(entry),'label':label,'role':role,'depth':depth,'extent':extent,'min_va':min_va,'max_va':max_va,'instructions':insns,'decode_gaps':gaps,'analysis':an}
        self.functions[entry]=rec
        self.total_insns+=len(insns)
        if schedule and depth<2:
            for t in an['direct_call_targets']:
                if self.pe.is_executable_va(t):
                    self.enqueue(t,depth+1,'callee-of-'+format_va(entry),'direct-callee')
        return rec
    def analyze_root(self,spec):
        entry,size,short=spec
        insns,gaps=self.decode_exact(entry,size)
        ext={'kind':'exact','size':format_off(size),'start':format_va(entry),'end':format_va(entry+size)}
        return self.install(entry,insns,gaps,ext,0,'root-'+short,'native-root',True)
    def explore(self):
        while self.queue:
            if len(self.functions)>=MAX_FUNCTIONS:
                self.skipped.append('function budget reached')
                break
            if self.total_insns>=MAX_TOTAL_INSNS:
                self.skipped.append('instruction budget reached')
                break
            depth,_,entry,label,reason=heapq.heappop(self.queue)
            if entry in self.functions or depth>2:
                continue
            owner,conf=self.enclosing(entry)
            if owner is not None and owner!=entry:
                self.skipped.append('contained '+format_va(entry)+' in '+format_va(owner))
                continue
            insns,gaps,meta=self.decode_cfg(entry)
            if not insns:
                self.skipped.append('undecodable '+format_va(entry))
                continue
            ext={'kind':'reachable-cfg','min':format_va(min(i.address for i in insns)),'max':format_va(max(i.address+i.size for i in insns)),'proven_end':False}
            self.install(entry,insns,gaps,ext,depth,label,'direct-callee-level-'+str(depth),True)
    def analyze_extra(self,entry,label):
        if entry is None:
            return None
        if entry in self.functions:
            return self.functions[entry]
        spec=self.exact_containing(entry)
        if spec is not None:
            return self.functions.get(spec[0])
        owner,conf=self.enclosing(entry)
        if owner is not None and owner in self.functions:
            return self.functions[owner]
        if len(self.extra_entries)>=MAX_EXTRA:
            return None
        if self.total_insns>=MAX_TOTAL_INSNS+15000:
            return None
        insns,gaps,meta=self.decode_cfg(entry,1100)
        if not insns:
            return None
        ext={'kind':'reachable-cfg-extra','min':format_va(min(i.address for i in insns)),'max':format_va(max(i.address+i.size for i in insns)),'proven_end':False}
        rec=self.install(entry,insns,gaps,ext,99,label,'global-xref-extra',False)
        self.extra_entries.add(entry)
        return rec
    def decodes_to(self,start,end):
        sec=self.pe.section_for_va(start)
        off=self.pe.file_offset(start,1)
        if sec is None or off is None or end<start:
            return None
        maxend=min(sec.raw_pointer+sec.raw_size,off+(end-start)+16)
        code=self.pe.data[off:maxend]
        first=None
        expected=start
        count=0
        for insn in self.md.disasm(code,start):
            if insn.address!=expected:
                return None
            if first is None:
                first=insn
            if insn.address==end:
                return first
            if insn.address>end:
                return None
            expected=insn.address+insn.size
            count+=1
            if count>1600:
                return None
        return None
    def find_start(self,addr):
        owner,conf=self.enclosing(addr)
        if owner is not None:
            return owner,conf
        sec=self.pe.text
        off=self.pe.file_offset(addr,1)
        if off is None:
            return None,'unavailable'
        minoff=max(sec.raw_pointer,off-0x600)
        candidates=set()
        i=off-1
        while i>=minoff:
            if self.pe.data[i] in (0xcc,0x90):
                j=i
                while j>=minoff and self.pe.data[j] in (0xcc,0x90):
                    j-=1
                if j+1<off:
                    candidates.add(j+1)
                i=j
            else:
                i-=1
        for c in range(off-16,minoff-1,-16):
            candidates.add(c)
        best=None
        best_score=-1000000
        for c in candidates:
            if c<0 or c>=off:
                continue
            sva=self.pe.image_base+sec.va+(c-sec.raw_pointer)
            first=self.decodes_to(sva,addr)
            if first is None:
                continue
            mn=first.mnemonic
            if mn in ('int3','nop','ret','retn','jmp','call'):
                continue
            score=0
            if mn=='push':
                if 'ebp' in first.op_str:
                    score+=100
                elif '-1' in first.op_str or '0xffffffff' in first.op_str:
                    score+=70
                else:
                    score+=10
            elif mn=='sub':
                score+=10
            elif mn=='mov' and 'edi, edi' in first.op_str:
                score+=30
            if c>minoff and self.pe.data[c-1] in (0xcc,0x90):
                score+=20
            if sva%16==0:
                score+=20
            score-=(addr-sva)//8
            if score>best_score:
                best_score=score
                best=sva
        if best is None:
            return None,'unresolved'
        return best,'heuristic-padding-prologue'
    def mem_expr(self,insn,op,vals):
        seg=''
        if op.mem.segment:
            seg=insn.reg_name(op.mem.segment)+':'
        if op.mem.base==0 and op.mem.index==0:
            return seg+'['+format_va(op.mem.disp&0xffffffff)+']'
        base=''
        if op.mem.base:
            bn=insn.reg_name(op.mem.base)
            base=vals.get(bn,bn)
        if op.mem.index:
            ix=insn.reg_name(op.mem.index)
            term=vals.get(ix,ix)
            if op.mem.scale!=1:
                term=term+'*'+str(op.mem.scale)
            if base:
                base=base+' + '+term
            else:
                base=term
        d=op.mem.disp
        if d<0:
            base=base+' - 0x%x' % (-d)
        elif d>0:
            base=base+' + 0x%x' % d
        return seg+'['+base+']'
    def addr_expr(self,insn,op,vals):
        if op.mem.base==0 and op.mem.index==0:
            return format_va(op.mem.disp&0xffffffff)
        base=''
        if op.mem.base:
            bn=insn.reg_name(op.mem.base)
            base=vals.get(bn,bn)
        d=op.mem.disp
        if d<0:
            base=base+' - 0x%x' % (-d)
        elif d>0:
            base=base+' + 0x%x' % d
        return base
    def operand_expr(self,insn,op,vals):
        if op.type==X86_OP_REG:
            n=insn.reg_name(op.reg)
            return vals.get(n,n)
        if op.type==X86_OP_IMM:
            return format_va(op.imm&0xffffffff)
        if op.type==X86_OP_MEM:
            return self.mem_expr(insn,op,vals)
        return insn.op_str
    def apply_flow(self,insn,vals,tregs):
        ops=list(insn.operands)
        mn=insn.mnemonic
        if mn=='call':
            for r in ('eax','ecx','edx'):
                vals.pop(r,None)
                tregs.discard(r)
            return
        if mn=='mov' and len(ops)>=2:
            dst=ops[0]
            src=ops[1]
            if dst.type==X86_OP_REG:
                d=insn.reg_name(dst.reg)
                if src.type==X86_OP_REG:
                    s=insn.reg_name(src.reg)
                    if s in tregs:
                        tregs.add(d)
                    else:
                        tregs.discard(d)
                    if s in vals:
                        vals[d]=vals[s]
                    else:
                        vals.pop(d,None)
                elif src.type==X86_OP_IMM:
                    vals[d]=format_va(src.imm&0xffffffff)
                    tregs.discard(d)
                elif src.type==X86_OP_MEM:
                    vals[d]=self.mem_expr(insn,src,vals)
                    tregs.discard(d)
                else:
                    vals.pop(d,None)
                    tregs.discard(d)
            return
        if mn=='lea' and len(ops)>=2 and ops[0].type==X86_OP_REG and ops[1].type==X86_OP_MEM:
            d=insn.reg_name(ops[0].reg)
            vals[d]=self.addr_expr(insn,ops[1],vals)
            tregs.discard(d)
            return
        if mn in ('xor','sub') and len(ops)>=2 and ops[0].type==X86_OP_REG and ops[1].type==X86_OP_REG and ops[0].reg==ops[1].reg:
            d=insn.reg_name(ops[0].reg)
            vals[d]='0'
            tregs.discard(d)
            return
        written=set()
        for op in ops:
            if op.type==X86_OP_REG and (getattr(op,'access',0)&CS_AC_WRITE):
                written.add(insn.reg_name(op.reg))
        try:
            _,iw=insn.regs_access()
            for rid in iw:
                written.add(insn.reg_name(rid))
        except Exception:
            pass
        for r in written:
            if r in ('esp','eflags'):
                continue
            vals.pop(r,None)
            tregs.discard(r)
    def summarize(self,insns):
        vals={'ecx':'this'}
        tregs={'ecx'}
        pushes=[]
        direct=[]
        indirect=[]
        dt=set()
        gacc={}
        absacc={}
        fields={}
        tfields={}
        tzero={}
        vstores=[]
        wimm=[]
        branches=[]
        branch_count=0
        ret_count=0
        lines=[line_for(i) for i in insns]
        for idx,insn in enumerate(insns):
            ops=list(insn.operands)
            mn=insn.mnemonic
            if mn.startswith('ret'):
                ret_count+=1
            if mn=='call' and ops:
                cr={'at':format_va(insn.address),'at_value':insn.address,'kind':'direct' if ops[0].type==X86_OP_IMM else 'indirect','stack_pushes':[p['expr'] for p in pushes],'ecx_expr':vals.get('ecx'),'return_tail':lines[idx+1:idx+5]}
                if ops[0].type==X86_OP_IMM:
                    t=int(ops[0].imm)&0xffffffff
                    cr['target']=format_va(t)
                    cr['target_value']=t
                    dt.add(t)
                    if len(direct)<80:
                        direct.append(cr)
                elif ops[0].type==X86_OP_MEM:
                    op=ops[0]
                    base=None
                    if op.mem.base:
                        bn=insn.reg_name(op.mem.base)
                        base=vals.get(bn)
                    disp=op.mem.disp
                    cr['target_expr']=self.mem_expr(insn,op,vals)
                    cr['base_expr']=base
                    cr['offset']=format_off(disp)
                    cr['offset_int']=disp
                    cr['manager_slot']=bool(base is not None and ('0x00530c98' in base or '0x530c98' in base) and disp>=0)
                    if len(indirect)<80:
                        indirect.append(cr)
            for oi,op in enumerate(ops):
                if op.type!=X86_OP_MEM:
                    continue
                if mn in ('call','jmp') and oi==0:
                    continue
                if getattr(op.mem,'segment',0)!=0:
                    continue
                acc=access_label(insn,op,oi)
                if op.mem.base==0 and op.mem.index==0:
                    addr=op.mem.disp&0xffffffff
                    g=absacc.setdefault(addr,{'address':format_va(addr),'access':set(),'examples':[]})
                    g['access'].add(acc)
                    if len(g['examples'])<3:
                        g['examples'].append(format_va(insn.address))
                    if addr in WATCH_GLOBALS:
                        w=gacc.setdefault(addr,{'address':format_va(addr),'access':set(),'examples':[]})
                        w['access'].add(acc)
                        if len(w['examples'])<3:
                            w['examples'].append(format_va(insn.address))
                    continue
                if not op.mem.base:
                    continue
                bname=insn.reg_name(op.mem.base)
                if bname in ('esp','ebp') or mn=='lea':
                    continue
                disp=op.mem.disp
                if disp:
                    key=(bname,disp)
                    f=fields.setdefault(key,{'base':bname,'offset':disp,'access':set(),'examples':[]})
                    f['access'].add(acc)
                    if len(f['examples'])<3:
                        f['examples'].append(format_va(insn.address))
                    if bname in tregs:
                        tf=tfields.setdefault(disp,{'offset':disp,'access':set(),'examples':[]})
                        tf['access'].add(acc)
                        if len(tf['examples'])<3:
                            tf['examples'].append(format_va(insn.address))
                else:
                    if bname in tregs:
                        tz=tzero.setdefault(acc,{'access':acc,'examples':[]})
                        if len(tz['examples'])<3:
                            tz['examples'].append(format_va(insn.address))
            for op in ops:
                if op.type==X86_OP_IMM and (op.imm&0xffffffff) in WATCH_GLOBALS:
                    wimm.append({'at':format_va(insn.address),'value':format_va(op.imm&0xffffffff),'instruction':lines[idx]})
            if mn=='mov' and len(ops)>=2 and ops[0].type==X86_OP_MEM and ops[1].type==X86_OP_IMM:
                dst=ops[0]
                v=ops[1].imm&0xffffffff
                if dst.mem.base and dst.mem.disp==0 and insn.reg_name(dst.mem.base) not in ('esp','ebp') and self.pe.is_data_pointer(v) and v%4==0:
                    bn=insn.reg_name(dst.mem.base)
                    vstores.append({'at':format_va(insn.address),'value':format_va(v),'value_int':v,'base':bn,'base_expr':vals.get(bn)})
            if mn=='jmp' or is_cond(mn):
                branch_count+=1
                t=direct_target(insn)
                branches.append({'at':format_va(insn.address),'kind':'jump' if mn=='jmp' else 'conditional','target':format_va(t) if t is not None else None})
            if mn=='push' and ops:
                pushes.append({'at':format_va(insn.address),'expr':self.operand_expr(insn,ops[0],vals)})
                if len(pushes)>16:
                    pushes.pop(0)
            if mn=='pop':
                pushes.clear()
            if mn=='call':
                pushes.clear()
            elif mn=='jmp' or is_cond(mn) or mn.startswith('ret'):
                pushes.clear()
            elif mn in ('add','sub') and len(ops)>=2 and ops[0].type==X86_OP_REG and insn.reg_name(ops[0].reg)=='esp':
                pushes.clear()
            elif mn=='mov' and ops and ops[0].type==X86_OP_REG and insn.reg_name(ops[0].reg)=='esp':
                pushes.clear()
            self.apply_flow(insn,vals,tregs)
        out_abs=[]
        for a in sorted(absacc):
            g=absacc[a]
            out_abs.append({'address':g['address'],'access':join_access(g['access']),'examples':g['examples']})
        out_g=[]
        for a in sorted(gacc):
            g=gacc[a]
            out_g.append({'address':g['address'],'access':join_access(g['access']),'examples':g['examples']})
        out_fields=[]
        for (b,d) in sorted(fields,key=lambda k:(k[0],k[1])):
            f=fields[(b,d)]
            out_fields.append({'base':b,'offset':format_off(d),'access':join_access(f['access']),'examples':f['examples']})
        out_t=[]
        for d in sorted(tfields):
            f=tfields[d]
            out_t.append({'offset':format_off(d),'access':join_access(f['access']),'examples':f['examples']})
        out_tz=[]
        for acc in sorted(tzero):
            f=tzero[acc]
            out_tz.append({'access':acc,'examples':f['examples']})
        return {'instruction_count':len(insns),'branch_count':branch_count,'ret_count':ret_count,'direct_calls':direct,'direct_call_targets':sorted(dt),'indirect_calls':indirect,'global_accesses':out_g,'absolute_memory_accesses':out_abs,'this_fields':out_t,'this_zero_accesses':out_tz,'field_accesses_all':out_fields,'vtable_stores':vstores,'watch_immediates':wimm,'branches':branches[:100]}
def inspect_vtable(pe,va,max_slots=64):
    pred=pe.read_u32_va(va-4)
    slots=[]
    term=None
    for i in range(max_slots):
        v=pe.read_u32_va(va+i*4)
        if v is None:
            term={'offset_int':i*4,'offset':format_off(i*4),'value':None,'kind':'unbacked'}
            break
        kind=pe.classify_va(v)
        if kind!='executable':
            term={'offset_int':i*4,'offset':format_off(i*4),'value':format_va(v),'kind':kind}
            break
        slots.append({'offset_int':i*4,'offset':format_off(i*4),'slot':format_va(va+i*4),'target_int':v,'target':format_va(v),'target_kind':kind})
    if len(slots)>=max_slots:
        conf='bounded-cap'
    elif term is not None:
        conf='contiguous-executable-run-terminated-by-noncode'
    elif slots:
        conf='contiguous-executable-run-at-raw-end'
    else:
        conf='no-executable-prefix'
    return {'vtable':format_va(va),'predecessor':{'value':format_va(pred),'kind':pe.classify_va(pred)} if pred is not None else None,'slots':slots,'slot_count':len(slots),'terminator':term,'extent_confidence':conf}
def is_write_hit(h):
    return h.get('kind') in ('mem','mem+immediate') and 'W' in h.get('access','')
def origin_before(hit,reg):
    for prev in reversed(hit.get('_before_insns',[])):
        if prev.mnemonic=='call' and reg=='eax':
            t=direct_target(prev)
            if t is not None:
                return {'kind':'call-return','register':reg,'at':format_va(prev.address),'call_target':format_va(t),'instruction':line_for(prev)}
        if writes_reg(prev,reg):
            if prev.mnemonic=='mov' and len(prev.operands)>=2:
                src=prev.operands[1]
                if src.type==X86_OP_IMM:
                    return {'kind':'immediate','register':reg,'value':format_va(src.imm&0xffffffff),'at':format_va(prev.address),'instruction':line_for(prev)}
                if src.type==X86_OP_MEM:
                    return {'kind':'memory-load','register':reg,'source':prev.op_str,'at':format_va(prev.address),'instruction':line_for(prev)}
                if src.type==X86_OP_REG:
                    return {'kind':'register-copy','register':reg,'source':prev.reg_name(src.reg),'at':format_va(prev.address),'instruction':line_for(prev)}
            return {'kind':'definition','register':reg,'at':format_va(prev.address),'instruction':line_for(prev)}
        if prev.mnemonic.startswith('ret') or prev.mnemonic=='jmp':
            break
    return None
def describe_source(hit):
    insn=hit.get('_insn')
    if insn is None:
        return None
    ops=list(insn.operands)
    if len(ops)>=2 and ops[0].type==X86_OP_MEM and insn.mnemonic in ('mov','and','or','add','sub'):
        src=ops[1]
        if src.type==X86_OP_REG:
            reg=insn.reg_name(src.reg)
            return {'kind':'register','register':reg,'origin':origin_before(hit,reg)}
        if src.type==X86_OP_IMM:
            return {'kind':'immediate','value':format_va(src.imm&0xffffffff)}
        if src.type==X86_OP_MEM:
            return {'kind':'memory','source':insn.op_str}
    return {'kind':'instruction','source':insn.op_str}
def annotate_hits(explorer,hits):
    for h in hits:
        if h.get('_function_start') is None:
            start,conf=explorer.enclosing(h['at_value'])
            if start is None:
                start,conf=explorer.find_start(h['at_value'])
            h['_function_start']=start
            h['function_hint']=format_va(start)
            h['function_confidence']=conf
        if is_write_hit(h) and 'source' not in h:
            h['source']=describe_source(h)
def scan_globals(pe):
    md=Cs(CS_ARCH_X86,CS_MODE_32)
    md.detail=True
    md.skipdata=True
    sec=pe.text
    code=pe.data[sec.raw_pointer:sec.raw_pointer+sec.raw_size]
    base=pe.image_base+sec.va
    prev=deque(maxlen=MAX_XREF_BEFORE)
    previns=deque(maxlen=MAX_XREF_BEFORE)
    pending=[]
    groups={g:{'hits':[],'omitted':0,'counts':{'total':0,'memory':0,'immediate':0,'read':0,'write':0}} for g in WATCH_GLOBALS}
    scanned=0
    for insn in md.disasm(code,base):
        scanned+=1
        line=line_for(insn)
        for h in pending:
            if len(h['after'])<MAX_XREF_AFTER:
                h['after'].append(line)
                h['_after_insns'].append(insn)
        pending=[h for h in pending if len(h['after'])<MAX_XREF_AFTER]
        per={}
        for oi,op in enumerate(() if insn.id==0 else insn.operands):
            if op.type==X86_OP_MEM and getattr(op.mem,'segment',0)==0 and op.mem.base==0 and op.mem.index==0:
                a=op.mem.disp&0xffffffff
                if a in WATCH_GLOBALS:
                    p=per.setdefault(a,{'mem':True,'imm':False,'access':set(),'kind':'mem'})
                    p['access'].add(access_label(insn,op,oi))
            if op.type==X86_OP_IMM:
                a=op.imm&0xffffffff
                if a in WATCH_GLOBALS:
                    p=per.setdefault(a,{'mem':False,'imm':True,'access':set(),'kind':'immediate'})
                    p['access'].add('I')
        for g,p in per.items():
            c=groups[g]['counts']
            c['total']+=1
            if p['mem']:
                c['memory']+=1
            if p['imm']:
                c['immediate']+=1
            acc=join_access(p['access'])
            if 'W' in acc:
                c['write']+=1
            if 'R' in acc or 'I' in acc:
                c['read']+=1
            kind='mem' if p['mem'] and not p['imm'] else ('immediate' if p['imm'] and not p['mem'] else 'mem+immediate')
            if len(groups[g]['hits'])<MAX_HITS:
                groups[g]['hits'].append({'at':format_va(insn.address),'at_value':insn.address,'kind':kind,'access':acc,'instruction':line,'before':list(prev),'after':[],'_insn':insn,'_before_insns':list(previns),'_after_insns':[]})
                pending.append(groups[g]['hits'][-1])
            else:
                groups[g]['omitted']+=1
        prev.append(line)
        previns.append(insn)
    for g in WATCH_GLOBALS:
        groups[g]['scanned_instructions']=scanned
    return groups
def collect_candidates(pe,explorer,global_va,hits,known=None):
    cands={}
    cache={}
    def add(v,score,evidence):
        if v is None:
            return
        v=int(v)&0xffffffff
        if v%4 or not pe.is_data_pointer(v):
            return
        if v not in cache:
            cache[v]=inspect_vtable(pe,v,32)
        probe=cache[v]
        if len(probe['slots'])<2:
            return
        rec=cands.setdefault(v,{'vtable_int':v,'score':-1,'evidence':[],'probe':probe})
        rec['score']=max(rec['score'],score)
        if len(rec['evidence'])<8 and evidence not in rec['evidence']:
            rec['evidence'].append(evidence)
    def add_rec(rec,score,why,level=0):
        if rec is None:
            return
        for s in rec['analysis']['vtable_stores']:
            add(s.get('value_int'),score,why+'@'+s['at'])
        if level<1:
            for t in rec['analysis']['direct_call_targets'][:4]:
                if t in IGNORED_EXTRA:
                    continue
                sub=explorer.analyze_extra(t,why+'-callee')
                if sub is not None:
                    add_rec(sub,score-15,why+'-callee',level+1)
    writes=[h for h in hits if is_write_hit(h)]
    for h in writes:
        src=h.get('source') or {}
        if src.get('kind')=='immediate':
            add(parse_hex(src.get('value')),90,'immediate-global-store')
        org=src.get('origin') or {}
        if org.get('kind')=='call-return':
            t=parse_hex(org.get('call_target'))
            if t is not None and t not in IGNORED_EXTRA:
                rec=explorer.analyze_extra(t,'global-write-factory')
                add_rec(rec,110,'global-write-factory')
        start=h.get('_function_start')
        if start is not None:
            rec=explorer.analyze_extra(start,'global-write-enclosing')
            if rec is not None:
                add_rec(rec,60,'enclosing-function')
                before=[c for c in rec['analysis']['direct_calls'] if c.get('at_value',0)<h['at_value']]
                for c in before[-4:]:
                    t=c.get('target_value')
                    if t is not None and t not in IGNORED_EXTRA:
                        r2=explorer.analyze_extra(t,'pre-write-call')
                        if r2 is not None:
                            add_rec(r2,70,'pre-write-call',1)
    init=pe.read_u32_va(global_va)
    if init is not None and pe.section_for_va(init) is not None:
        vt=pe.read_u32_va(init)
        if vt is not None:
            add(vt,95,'initial-object-first-word')
    if known is not None:
        add(known,1000,'known-manager-vtable-metadata')
    ordered=sorted(cands.values(),key=lambda c:(-c['score'],c['vtable_int']))[:8]
    out=[]
    for c in ordered:
        p=c['probe']
        out.append({'vtable':format_va(c['vtable_int']),'score':c['score'],'evidence':c['evidence'],'slot_count':p['slot_count'],'extent_confidence':p['extent_confidence'],'predecessor':p['predecessor'],'terminator':p['terminator'],'slots':[{'offset':s['offset'],'target':s['target']} for s in p['slots'][:12]]})
    for c in out:
        if len(out)==1 or c is out[0]:
            c['confidence']='strong' if len(out)==1 or out[0]['score']>=out[1]['score']+25 else 'ambiguous'
    return {'write_count':len(writes),'write_evidence':[{'at':h['at'],'instruction':h['instruction'],'source':h.get('source')} for h in writes[:10]],'candidate_vtables':out,'known_vtable_seen':any(c['vtable']==format_va(known) for c in out) if known is not None else None}
def analyze_global(pe,explorer,global_va,hits,known=None):
    annotate_hits(explorer,hits)
    init=pe.read_u32_va(global_va)
    init_class=pe.classify_va(init) if init is not None else 'unbacked'
    obj_vt=None
    if init is not None and pe.section_for_va(init) is not None:
        obj_vt=pe.read_u32_va(init)
    res=collect_candidates(pe,explorer,global_va,hits,known)
    res['global']=format_va(global_va)
    res['initial_u32']=format_va(init)
    res['initial_class']=init_class
    res['initial_object_vtable']=format_va(obj_vt)
    return res
def public_call(c):
    out={
        'at':c.get('at'),
        'kind':c.get('kind'),
        'stack_pushes':c.get('stack_pushes',[]),
        'ecx_expr':c.get('ecx_expr'),
        'return_tail':c.get('return_tail',[]),
    }
    for k in ('target','target_expr','base_expr','offset','manager_slot'):
        if k in c:
            out[k]=c[k]
    return out
def public_hit(h):
    return {'at':h.get('at'),'kind':h.get('kind'),'access':h.get('access'),'instruction':h.get('instruction'),'function_hint':h.get('function_hint'),'function_confidence':h.get('function_confidence'),'source':h.get('source'),'before':h.get('before',[]),'after':h.get('after',[])}
def public_xrefs(groups):
    out={}
    for g in WATCH_GLOBALS:
        grp=groups[g]
        out[format_va(g)]={'total_hits':grp['counts']['total'],'kept_hits':len(grp['hits']),'omitted_hits':grp['omitted'],'reads':grp['counts']['read'],'writes':grp['counts']['write'],'immediates':grp['counts']['immediate'],'hits':[public_hit(h) for h in grp['hits']]}
    return out
def public_function(rec):
    an=rec['analysis']
    return {'entry':rec['entry_hex'],'label':rec['label'],'role':rec['role'],'depth':rec['depth'] if rec['depth']<90 else None,'extent':rec['extent'],'instruction_count':an['instruction_count'],'branch_count':an['branch_count'],'ret_count':an['ret_count'],'direct_calls':[public_call(c) for c in an['direct_calls']],'direct_call_targets':[format_va(t) for t in an['direct_call_targets']],'indirect_calls':[public_call(c) for c in an['indirect_calls']],'global_accesses':an['global_accesses'],'absolute_memory_accesses':an['absolute_memory_accesses'],'this_fields':an['this_fields'],'this_zero_accesses':an['this_zero_accesses'],'field_accesses_all':an['field_accesses_all'],'vtable_stores':[{'at':s['at'],'value':s['value'],'base':s['base'],'base_expr':s['base_expr']} for s in an['vtable_stores']],'watch_immediates':an['watch_immediates'],'branches':an['branches'],'decode_gaps':rec['decode_gaps']}
def method_state(explorer,target):
    rec=explorer.functions.get(target)
    owner,conf=explorer.enclosing(target) if target is not None else (None,'none')
    if rec is None:
        return {'target':format_va(target),'analyzed':False,'owner':format_va(owner),'owner_kind':conf,'this_fields':[],'this_zero_accesses':[],'direct_call_targets':[]}
    return {'target':format_va(target),'analyzed':True,'owner':format_va(owner),'owner_kind':conf,'this_fields':rec['analysis']['this_fields'],'this_zero_accesses':rec['analysis']['this_zero_accesses'],'direct_call_targets':[format_va(t) for t in rec['analysis']['direct_call_targets']]}
def build_manager(pe,explorer,slot_info,manager_info):
    uses=defaultdict(list)
    for rec in sorted(explorer.functions.values(),key=lambda r:r['entry']):
        for c in rec['analysis']['indirect_calls']:
            base=c.get('base_expr') or ''
            if '0x00530c98' in base or '0x530c98' in base:
                off=c.get('offset_int')
                if isinstance(off,int) and off>=0:
                    tail=' '.join(c.get('return_tail',[]))
                    shape='u8' if 'and eax, 0xff' in tail else ('ignored/zeroed' if 'xor eax, eax' in tail else 'unclassified')
                    uses[off].append({'function':rec['entry_hex'],'at':c.get('at'),'target_expr':c.get('target_expr'),'base_expr':base,'stack_pushes':c.get('stack_pushes',[]),'ecx_expr':c.get('ecx_expr'),'return_tail':c.get('return_tail',[]),'return_shape':shape})
    followed=[]
    for off in (12,20):
        slot=next((s for s in slot_info['slots'] if s['offset_int']==off),None)
        if slot is None:
            followed.append({'slot':format_off(off),'target':None,'analyzed':False,'this_fields':[],'this_zero_accesses':[],'direct_call_targets':[]})
        else:
            m=method_state(explorer,slot['target_int'])
            m['slot']=format_off(off)
            followed.append(m)
    slots=[]
    for s in slot_info['slots']:
        off=s['offset_int']
        role=ROLE_HINTS.get(off,'unobserved-by-this-collector')
        slots.append({'offset':s['offset'],'slot':s['slot'],'target':s['target'],'target_kind':s['target_kind'],'role_hint':role,'observed_uses':uses.get(off,[])})
    table={'vtable':slot_info['vtable'],'predecessor':slot_info['predecessor'],'slot_count':slot_info['slot_count'],'terminator':slot_info['terminator'],'extent_confidence':slot_info['extent_confidence']}
    return {'global':format_va(MANAGER_GLOBAL),'vtable':format_va(MANAGER_VTABLE),'global_initial_u32':manager_info['initial_u32'],'global_initial_class':manager_info['initial_class'],'construction':{'write_count':manager_info['write_count'],'write_evidence':manager_info['write_evidence'],'known_vtable_seen':manager_info['known_vtable_seen'],'candidate_vtables':manager_info['candidate_vtables']},'slot_table':table,'slots':slots,'followed_methods':followed,'manager_state_fields':followed}
def build_relations(explorer):
    recs=list(explorer.functions.values())
    def direct_sites(target):
        out=[]
        for rec in recs:
            for c in rec['analysis']['direct_calls']:
                if c.get('target_value')==target:
                    out.append({'function':rec['entry_hex'],'call':public_call(c)})
        return out
    def indirect_offset_sites(target,offset):
        out=[]
        for rec in recs:
            if rec['entry']!=target:
                continue
            for c in rec['analysis']['indirect_calls']:
                if c.get('offset_int')==offset:
                    out.append({'function':rec['entry_hex'],'call':public_call(c)})
        return out
    txns=[]
    for rec in recs:
        directs=rec['analysis']['direct_calls']
        indirects=rec['analysis']['indirect_calls']
        for c in directs:
            if c.get('target_value')!=0x00469260:
                continue
            at=c.get('at_value',0)
            pre=[public_call(x) for x in directs if x.get('target_value') in (0x00468930,0x00468bb0,0x00468d70) and x.get('at_value',0)<at]
            rel=[]
            for x in indirects:
                if x.get('at_value',0)>at and '0x00000001' in x.get('stack_pushes',[]):
                    rel.append(public_call(x))
            alloc=[]
            insns=rec['instructions']
            for i,insn in enumerate(insns):
                if insn.mnemonic=='push' and insn.operands and insn.operands[0].type==X86_OP_IMM and (insn.operands[0].imm&0xffffffff)==0x68:
                    for nxt in insns[i+1:i+4]:
                        if nxt.mnemonic=='call' and direct_target(nxt)==0x0050577f:
                            alloc.append({'at':format_va(insn.address),'size':'0x68','allocator':format_va(0x0050577f)})
            txns.append({'function':rec['entry_hex'],'allocations':alloc,'pre_register_calls':pre,'register_call':public_call(c),'post_register_tail':c.get('return_tail',[]),'release_calls':rel,'release_condition':'release calls are after 469260 with stack push 1; branch direction is visible in post_register_tail'})
    secondary=[]
    for target in (0x004bbc90,0x004bc550):
        for site in direct_sites(target):
            ecx=site['call'].get('ecx_expr') or ''
            site['target']=format_va(target)
            site['ecx_is_secondary_global']=('0x00530c9c' in ecx or '0x530c9c' in ecx)
            secondary.append(site)
    return {'registration_transactions':txns,'secondary_manager_calls':secondary,'lookup_calls':[x for t in (0x0041d860,0x0041d920) for x in direct_sites(t)],'object_helper_calls':[x for t in (0x00455540,0x004596b0) for x in direct_sites(t)],'object_wrapper_slots':indirect_offset_sites(0x00424b80,0x30)+indirect_offset_sites(0x00424ba0,0x34),'release_candidates':[x for t in (0x00424d20,0x00424e90) for x in indirect_offset_sites(t,0)]}
def build_state(explorer):
    manager=[]
    helpers=[]
    for target in (0x00468930,0x00468bb0,0x00468d70,0x00469260):
        rec=explorer.functions.get(target)
        if rec is not None:
            helpers.append({'entry':rec['entry_hex'],'this_fields':rec['analysis']['this_fields'],'this_zero_accesses':rec['analysis']['this_zero_accesses']})
    native=[]
    for rec in sorted(explorer.functions.values(),key=lambda r:r['entry']):
        if rec['role']!='native-root':
            continue
        for f in rec['analysis']['field_accesses_all']:
            if 'W' in f['access']:
                native.append({'function':rec['entry_hex'],'base':f['base'],'offset':f['offset'],'access':f['access'],'examples':f['examples']})
    return {'manager_methods':manager,'registration_helpers':helpers,'native_root_writes':native[:80]}
def build_data(pe,explorer,slot_info,groups,manager_info,secondary_info):
    manager=build_manager(pe,explorer,slot_info,manager_info)
    secondary={'global':secondary_info['global'],'global_initial_u32':secondary_info['initial_u32'],'global_initial_class':secondary_info['initial_class'],'initial_object_vtable':secondary_info['initial_object_vtable'],'write_count':secondary_info['write_count'],'write_evidence':secondary_info['write_evidence'],'candidate_vtables':secondary_info['candidate_vtables']}
    functions=[public_function(rec) for rec in sorted(explorer.functions.values(),key=lambda r:(0 if r['role']=='native-root' else (1 if r['role'].startswith('manager') else (2 if r['entry'] in KNOWN_CALLEES else (4 if r['role']=='global-xref-extra' else 3))),r['entry']))]
    relations=build_relations(explorer)
    state=build_state(explorer)
    data={'schema':'eyecatch-manager-contract/v1','input':{'sha256':pe.sha256,'machine':'0x%04x'%pe.machine,'image_base':format_va(pe.image_base),'entry_point':format_va(pe.entry_point),'sections':[{'name':s.name,'va':format_va(pe.image_base+s.va),'virtual_size':format_off(s.virtual_size),'raw_size':format_off(s.raw_size),'executable':s.executable} for s in pe.sections],'text':{'start':format_va(pe.image_base+pe.text.va),'raw_size':format_off(pe.text.raw_size)}},'scope':{'roots':[format_va(x[0]) for x in ROOT_SPECS],'known_direct_callees':[format_va(x) for x in KNOWN_CALLEES],'max_callee_depth':2,'global_scan':'one linear .text pass; only matching contexts emitted','original_bytes_emitted':False},'manager':manager,'secondary':secondary,'xrefs':public_xrefs(groups),'functions':functions,'call_relations':relations,'state_fields':state,'budget':{'functions_analyzed':len(explorer.functions),'instructions_decoded':explorer.total_insns,'extra_functions':len(explorer.extra_entries),'skipped':explorer.skipped[:40]}}
    return data
def make_unknowns(data):
    u=[]
    st=data['manager']['slot_table']
    if st.get('extent_confidence')!='contiguous-executable-run-terminated-by-noncode':
        u.append('manager vtable extent is not terminated by a non-code word; slot count is bounded or unresolved')
    for m in data['manager']['followed_methods']:
        if not m.get('analyzed'):
            u.append('manager virtual method '+str(m.get('slot'))+' target is not fully analyzed')
    sec=data['secondary']
    if sec.get('write_count',0)==0:
        u.append('no static write xref to 0x00530c9c was found; constructor and vtable are unresolved')
    elif not sec.get('candidate_vtables'):
        u.append('530c9c write xref exists but no vtable-like object store was recovered')
    else:
        top=sec['candidate_vtables'][0]
        if top.get('confidence')!='strong':
            u.append('530c9c vtable candidates are ambiguous; inspect the scored candidate list')
    if not data['call_relations']['registration_transactions']:
        u.append('registration transaction order was not recovered from root callsites')
    u.append('slot names and gameplay meanings are not proven; labels only describe observed argument and return shape')
    u.append('runtime state values and transitions are outside this read-only static collector')
    return u
def build_disasm(pe,explorer,slot_info):
    b=BudgetText(MAX_DISASM)
    b.add('# derived disassembly; no PE bytes are emitted')
    b.add('# source_sha256='+pe.sha256)
    b.add('# image_base='+format_va(pe.image_base))
    roots={x[0] for x in ROOT_SPECS}
    mgr={s['target_int'] for s in slot_info['slots'] if s['offset_int'] in (12,20)}
    def priority(rec):
        if rec['entry'] in roots:
            return 0
        if rec['entry'] in mgr:
            return 1
        if rec['entry'] in KNOWN_CALLEES:
            return 2
        if rec['role']=='global-xref-extra':
            return 4
        return 3
    for rec in sorted(explorer.functions.values(),key=lambda r:(priority(r),r['entry'])):
        if not b.add('FUNC '+rec['entry_hex']+' label='+rec['label']+' role='+rec['role']+' extent='+rec['extent']['kind']+' insns='+str(rec['analysis']['instruction_count'])+' branches='+str(rec['analysis']['branch_count'])+' rets='+str(rec['analysis']['ret_count'])):
            break
        comments={}
        for c in rec['analysis']['direct_calls']+rec['analysis']['indirect_calls']:
            at=parse_hex(c.get('at'))
            if at is None:
                continue
            if c.get('kind')=='direct':
                comments[at]=' -> '+str(c.get('target'))
            elif c.get('manager_slot'):
                comments[at]=' manager-vtable'+str(c.get('offset'))
            else:
                comments[at]=' indirect '+str(c.get('target_expr'))
        ok=True
        for insn in rec['instructions']:
            line='%08x  %s' % (insn.address,(insn.mnemonic+' '+insn.op_str).strip())
            if insn.address in comments:
                line=line+comments[insn.address]
            if not b.add(line):
                ok=False
                break
        if rec['decode_gaps']:
            b.add('; decode_gaps='+','.join(rec['decode_gaps']))
        if not b.add(''):
            ok=False
        if not ok:
            break
    return b.text(),b.truncated
def dump_json(data):
    work=copy.deepcopy(data)
    text=json.dumps(work,ensure_ascii=True,sort_keys=True,separators=(',',':'))
    if len(text.encode('utf-8'))<=MAX_JSON:
        return text,False
    work['json_truncated']=True
    for grp in work.get('xrefs',{}).values():
        for h in grp.get('hits',[]):
            h.pop('before',None)
            h.pop('after',None)
        grp['hits']=grp.get('hits',[])[:20]
    for f in work.get('functions',[]):
        f.pop('field_accesses_all',None)
        f.pop('absolute_memory_accesses',None)
        f.pop('branches',None)
        f['direct_calls']=f.get('direct_calls',[])[:12]
        f['indirect_calls']=f.get('indirect_calls',[])[:12]
    for c in work.get('secondary',{}).get('candidate_vtables',[]):
        c['slots']=c.get('slots',[])[:8]
    text=json.dumps(work,ensure_ascii=True,sort_keys=True,separators=(',',':'))
    if len(text.encode('utf-8'))<=MAX_JSON:
        return text,True
    work['functions']=[f for f in work.get('functions',[]) if f.get('role')!='global-xref-extra']
    work['state_fields']['native_root_writes']=work.get('state_fields',{}).get('native_root_writes',[])[:20]
    text=json.dumps(work,ensure_ascii=True,sort_keys=True,separators=(',',':'))
    return text,True
def build_markdown(pe,data,sizes):
    b=BudgetText(MAX_MD)
    b.add('# EyeCatch manager static contract')
    b.add('')
    b.add('- source_sha256: '+pe.sha256)
    b.add('- PE: machine=0x%04x image_base=%s entry=%s' % (pe.machine,format_va(pe.image_base),format_va(pe.entry_point)))
    b.add('- mode: read-only static parse; PE not executed; no PE bytes, strings or scripts emitted')
    b.add('- disasm_bytes='+str(sizes.get('disasm',0))+' json_bytes='+str(sizes.get('json',0)))
    b.add('')
    b.add('## Manager vtable')
    st=data['manager']['slot_table']
    b.add('- global `0x00530c98` -> vtable `0x00518850`')
    b.add('- slot extent: `'+str(st.get('extent_confidence'))+'` count='+str(st.get('slot_count')))
    b.add('')
    b.add('| off | slot | target | observed use |')
    b.add('|---|---|---|---|')
    for s in data['manager']['slots']:
        use=str(len(s.get('observed_uses',[])))+' call(s)'
        b.add('| '+s['offset']+' | '+str(s['slot'])+' | '+str(s['target'])+' | '+use+' |')
    b.add('')
    b.add('## Slot use facts')
    printed=0
    for s in data['manager']['slots']:
        for u in s.get('observed_uses',[]):
            if printed>=10:
                break
            b.add('- +'+s['offset']+' from `'+u['function']+'` at `'+str(u['at'])+'`; stack='+str(u.get('stack_pushes'))+'; ecx='+str(u.get('ecx_expr'))+'; return_shape='+u.get('return_shape','?'))
            printed+=1
        if printed>=10:
            break
    if printed==0:
        b.add('- no manager-slot indirect call reached through `[0x00530c98]` was recovered')
    b.add('')
    b.add('## Followed manager methods')
    for m in data['manager']['followed_methods']:
        fields=','.join([f['offset']+':'+f['access'] for f in m.get('this_fields',[])[:8]]) or 'none'
        b.add('- slot '+str(m.get('slot'))+' target '+str(m.get('target'))+' analyzed='+str(m.get('analyzed'))+' this_fields='+fields)
    b.add('')
    b.add('## Secondary global 0x00530c9c')
    sec=data['secondary']
    b.add('- initial='+str(sec.get('global_initial_u32'))+' class='+str(sec.get('global_initial_class'))+' writes='+str(sec.get('write_count')))
    for e in sec.get('write_evidence',[])[:5]:
        b.add('- write '+str(e.get('at'))+' `'+str(e.get('instruction'))+'` source='+str(e.get('source')))
    for c in sec.get('candidate_vtables',[])[:4]:
        b.add('- candidate '+str(c.get('vtable'))+' score='+str(c.get('score'))+' slots='+str(c.get('slot_count'))+' confidence='+str(c.get('confidence')))
    if not sec.get('candidate_vtables'):
        b.add('- no validated vtable candidate')
    b.add('')
    b.add('## Registration and release order')
    for t in data['call_relations']['registration_transactions'][:6]:
        b.add('- '+t['function']+' alloc='+str(t.get('allocations'))+' pre='+str([x.get('target') for x in t.get('pre_register_calls',[])].__len__())+' register='+str(t['register_call'].get('at'))+' releases='+str(len(t.get('release_calls',[]))))
    if not data['call_relations']['registration_transactions']:
        b.add('- not recovered')
    b.add('')
    b.add('## Direct relations')
    b.add('- secondary 4BBC90/4BC550 call sites: '+str(len(data['call_relations']['secondary_manager_calls'])))
    b.add('- lookup 41D860/41D920 call sites: '+str(len(data['call_relations']['lookup_calls'])))
    b.add('- object 455540/4596B0 call sites: '+str(len(data['call_relations']['object_helper_calls'])))
    b.add('- wrapper slots 424B80/+30 and 424BA0/+34: '+str(len(data['call_relations']['object_wrapper_slots'])))
    b.add('')
    b.add('## State fields')
    for h in data['state_fields']['registration_helpers']:
        fields=','.join([f['offset']+':'+f['access'] for f in h.get('this_fields',[])[:8]]) or 'none'
        b.add('- helper '+h['entry']+' this_fields='+fields)
    for w in data['state_fields']['native_root_writes'][:8]:
        b.add('- native '+w['function']+' ['+w['base']+w['offset']+'] '+w['access'])
    b.add('')
    b.add('## Remaining unknown')
    for u in data.get('unknowns',[]):
        b.add('- '+u)
    b.add('')
    b.add('## Verification hooks')
    b.add('- source hash is checked before any output; output total is bounded below 200 KiB')
    b.add('- JSON input.sha256, manager.slots, secondary.candidate_vtables and functions[].fields are the primary checks')
    return b.text(),b.truncated
def main(argv=None):
    ap=argparse.ArgumentParser(description='Read-only bounded EyeCatch manager contract collector')
    ap.add_argument('--exe',required=True,help='original backup EXE path; opened read-only')
    ap.add_argument('--out',required=True,help='output directory for derived reports')
    args=ap.parse_args(argv)
    pe=PeImage(args.exe)
    if pe.sha256!=EXPECTED_SHA256:
        raise SystemExit('source sha256 mismatch: '+pe.sha256)
    slot_info=inspect_vtable(pe,MANAGER_VTABLE,64)
    explorer=Explorer(pe)
    for spec in ROOT_SPECS:
        explorer.analyze_root(spec)
    for target in KNOWN_CALLEES:
        explorer.enqueue(target,1,'known-callee-'+format_va(target),'seed')
    for s in slot_info['slots']:
        if s['offset_int'] in (12,20):
            explorer.enqueue(s['target_int'],0,'manager-slot-'+s['offset'],'manager-method')
    explorer.explore()
    groups=scan_globals(pe)
    manager_info=analyze_global(pe,explorer,MANAGER_GLOBAL,groups[MANAGER_GLOBAL]['hits'],MANAGER_VTABLE)
    secondary_info=analyze_global(pe,explorer,SECONDARY_GLOBAL,groups[SECONDARY_GLOBAL]['hits'],None)
    annotate_hits(explorer,groups[MANAGER_VTABLE]['hits'])
    data=build_data(pe,explorer,slot_info,groups,manager_info,secondary_info)
    data['unknowns']=make_unknowns(data)
    disasm,disasm_trunc=build_disasm(pe,explorer,slot_info)
    json_text,json_trunc=dump_json(data)
    md_text,md_trunc=build_markdown(pe,data,{'disasm':len(disasm.encode('utf-8')),'json':len(json_text.encode('utf-8'))})
    total=len(disasm.encode('utf-8'))+len(json_text.encode('utf-8'))+len(md_text.encode('utf-8'))
    if total>MAX_TOTAL:
        raise SystemExit('output budget exceeded before write')
    outdir=Path(args.out)
    outdir.mkdir(parents=True,exist_ok=True)
    files=(('eyecatch-manager-contract.json',json_text),('eyecatch-manager-contract-disasm.txt',disasm),('eyecatch-manager-contract.md',md_text))
    for name,text in files:
        with open(outdir/name,'w',encoding='utf-8',newline='') as f:
            f.write(text)
    print('sha256='+pe.sha256)
    print('json_bytes=%d disasm_bytes=%d md_bytes=%d total_bytes=%d' % (len(json_text.encode('utf-8')),len(disasm.encode('utf-8')),len(md_text.encode('utf-8')),total))
    print('json_truncated=%s disasm_truncated=%s md_truncated=%s' % (json_trunc,disasm_trunc,md_trunc))
    return 0
if __name__=='__main__':
    sys.exit(main())
