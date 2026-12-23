#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''RSceneChange 0x4385C0 plus bank selector 0x438150 Unicorn guest. Numeric only.'''
from pathlib import Path
import argparse,hashlib,json,struct,sys,traceback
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
from unicorn import UC_HOOK_CODE,UC_HOOK_MEM_WRITE,UC_PROT_ALL
from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_ECX,UC_X86_REG_EDX,UC_X86_REG_EIP,UC_X86_REG_ESP,UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP
SCHEMA='r_scene_change_guest/1'
EXE=ROOT/'备份'/'我们没有翅膀R-安装介质'/'SET_UP'/'ORETUBAR.EXE'
SHA='b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'
CHANGE=0x4385C0; CHANGE_HI=0x438AD0
BANK=0x438150; BANK_HI=0x4385C0
PREP=0x435430; LINK=0x437F90; CANCEL=0x432FF0; COMMIT=0x4382C0; PARSE=0x494150
MEMCPY_SLOT=0x518188; STRLEN_SLOT=0x5182EC
SP0=0x2008000; SENT=0x200F000; STACK_LO=0x2000000; STACK_HI=0x2010000
SYN=0x30000000; SYSZ=0x100000
CTX=SYN+0x10000; OA=SYN+0x20000; OB=SYN+0x21000
CONFIG=SYN+0x30000; ROWS=SYN+0x31000; NAMES=SYN+0x32000; PBUF=SYN+0x40000; POUT=SYN+0x41000
COUNT=SYN+0x42000; BASE=SYN+0x42004
U32=0xFFFFFFFF; MOVE=0x9000; TOK_A=0xA94A94A9; TOK_B=0xB94B94B9
INITX=0x11111111; INITY=0x22222222
OFF_F20=0x20; OFF_TX=0x24; OFF_TY=0x28; OFF_B38=0x38; OFF_F3C=0x3C; OFF_B40=0x40; OFF_F44=0x44; OFF_F54=0x54; OFF_MOVE=0x90; OFF_TOK=0x94
X05=0x353058; X27=0x373258; MIS=0x53494D; AKI=0x494B41; NOM=0x5A5A5A5A
P_MIS='MIS_MARK_A'; P_AKI='AKI_MARK_B'; P_OLD='OLD_MARK_D'; P_NOM='NOM_MARK_C'
OBJ={'a':OA,'b':OB}; TAG={OA:'a',OB:'b'}
STUBS={PREP,LINK,CANCEL,COMMIT,PARSE}
KNOWN=STUBS|{BANK}
def _s32(v):
    v&=U32
    return v-0x100000000 if v&0x80000000 else v
def _u32(v): return v&U32
def _fill(uc,a,n,v=0xA5): uc.mem_write(a,bytes([v])*n)
def u32(uc,a): return struct.unpack('<I',bytes(uc.mem_read(a,4)))[0]
def u8(uc,a): return bytes(uc.mem_read(a,1))[0]
def _overlap(a,n,b,m): return a<b+m and b<a+n
def _covered(uc,a,n,label):
    for b,e,_ in uc.mem_regions():
        if b<=a and a+n<=e+1: return
    raise RuntimeError(label+' unmapped')
def _meta(k):
    k&=U32
    if k==1: return 'kind1',3,10000,0x4D64
    if k==2: return 'kind2',3,30000,0x585C
    return 'other',6,20000,0x549C
def _bank(flag): return 1 if (flag&0xFF) else 0
def _src32(s):
    b=s.encode('utf-8')
    return b[:32] if len(b)>=32 else b+bytes(32-len(b))
def _raw_key_b(b):
    if b.startswith(b'MIS'): return MIS
    if b.startswith(b'AKI'): return AKI
    return NOM
def _raw_key(s): return _raw_key_b(s.encode('utf-8'))
def _mapped(raw):
    if raw==MIS: return X05
    if raw==AKI: return X27
    return raw
def _over_rows(): return [X27]*39+[X05,X05,X27]
def C(cid,idv,kind,bank,path,field20=0,inline=P_OLD,b38=0,tx=INITX,ty=INITY,move=True,count=None,rows=None,commit=0x12345678,cfg_array_null=False):
    cfg=None
    if count is not None:
        cfg={'count':count&U32,'rows':[v&U32 for v in (rows or [])],'array':not cfg_array_null}
    return {'id':cid,'idv':idv&U32,'kind':kind&U32,'bankFlag':bank&U32,'path':path,'field20':field20&U32,'inline':inline,'b38':b38&0xFF,'tx':tx&U32,'ty':ty&U32,'move':bool(move),'cfg':cfg,'commit':commit&U32}
def build_cases():
    c=[]
    c.append(C('invalid_neg_kind1',-1,1,0,None,5,P_OLD,0,INITX,INITY,True))
    c.append(C('invalid_max_kind2',3,2,1,None,5,P_OLD,0,INITX,INITY,True))
    c.append(C('invalid_id6_kind0',6,0,0x100,P_MIS,5,P_OLD,0,INITX,INITY,True))
    c.append(C('null_bank100_link',1,1,0x100,None,5,P_OLD,0,INITX,INITY,True))
    c.append(C('null_bank1_nolink',1,1,1,None,5,P_OLD,0,INITX,INITY,False))
    c.append(C('null_field20neg_bankff',0,1,0xFF,None,U32,P_OLD,0,INITX,INITY,True))
    c.append(C('null_kind2_link',2,2,0,None,0,P_OLD,0,INITX,INITY,True))
    c.append(C('null_other_link',5,0,1,None,0,P_OLD,0,INITX,INITY,True))
    c.append(C('null_kind2_field20neg',2,2,1,None,0x80000000,P_OLD,0,INITX,INITY,True))
    c.append(C('fast_same_notdirty',1,1,0,P_MIS,7,P_MIS,0,0xAAAA0001,0xBBBB0002,True))
    c.append(C('fast_same_dirty',2,1,0,P_MIS,7,P_MIS,1,0x10101010,0x20202020,True))
    c.append(C('path_different',1,1,0,P_MIS,7,P_OLD,0,INITX,INITY,True))
    c.append(C('path_empty',1,1,0,'',7,P_OLD,0,INITX,INITY,True))
    c.append(C('config_null',1,1,0,P_MIS,7,P_OLD,0,INITX,INITY,True))
    c.append(C('config_zero',1,1,0,P_MIS,7,P_OLD,0,INITX,INITY,True,0,[X05]))
    c.append(C('config_negative',2,2,0,P_AKI,7,P_OLD,0,INITX,INITY,True,-1,[X27]))
    c.append(C('config_over40_later',0,0,0,P_MIS,7,P_OLD,0,INITX,INITY,True,42,_over_rows()))
    c.append(C('config_first_MIS',1,1,0,P_MIS,7,P_OLD,0,INITX,INITY,True,3,[X05,X27,X05]))
    c.append(C('config_later_AKI',2,2,0,P_AKI,7,P_OLD,0,INITX,INITY,True,3,[X05,X27,X27]))
    c.append(C('config_nomatch',0,0,0,P_MIS,7,P_OLD,0,INITX,INITY,True,2,[X27,X27]))
    c.append(C('config_AKI_match',5,0,1,P_AKI,7,P_OLD,0,INITX,INITY,True,2,[X05,X27]))
    c.append(C('saved_pos_wrap',1,1,0,P_MIS,7,P_OLD,0,0xFFFFFFF0,0x10,True,1,[X05],0x89ABCDEF))
    c.append(C('commit_negative',1,1,0,P_MIS,7,P_OLD,0,INITX,INITY,True,None,None,0x80000001))
    c.append(C('commit_positive',2,2,0,P_MIS,7,P_OLD,0,INITX,INITY,True,None,None,0x12345678))
    c.append(C('commit_full_ffffffff',0,0,0,P_MIS,7,P_OLD,0,INITX,INITY,True,None,None,U32))
    c.append(C('full_bank1_selected_b',1,1,1,P_MIS,7,P_OLD,0,INITX,INITY,True,None,None,0x0BADF00D))
    c.append(C('full_bankff_other',5,0,0xFF,P_MIS,7,P_OLD,0,INITX,INITY,True,None,None,0x76543210))
    c.append(C('full_kind2',2,2,0,P_MIS,7,P_OLD,0,INITX,INITY,True,None,None,0x0A0B0C0D))
    c.append(C('full_other_kind100_empty',0,0x100,0,'',7,P_OLD,0,INITX,INITY,True,None,None,0x11112222))
    c.append(C('link_identity_bank1',0,1,1,None,5,P_OLD,0,INITX,INITY,True))
    c.append(C('dirty_no_config_reload',1,1,0,P_MIS,7,P_MIS,1,INITX,INITY,True,None,None,0x22223333))
    c.append(C('bank100_full',1,1,0x100,P_MIS,7,P_OLD,0,INITX,INITY,True,None,None,0x33334444))
    c.append(C('config_array_null',1,1,0,P_MIS,7,P_OLD,0,INITX,INITY,True,3,None,0x12345678,True))
    return c
def _obj_state(c,tag):
    sel=tag==('b' if _bank(c['bankFlag']) else 'a')
    token=TOK_A if tag=='a' else TOK_B
    if sel:
        return {'path':_src32(c['inline']),'f20':c['field20'],'tx':c['tx'],'ty':c['ty'],'b38':c['b38'],'b3c':0x3C3C3C3C,'b40':0x7E,'f44':0x44444444,'f54':0x54545454,'move':MOVE if c['move'] else 0,'token':token}
    return {'path':_src32('OPP_MARK'),'f20':0x55,'tx':0x33333333,'ty':0x44444444,'b38':0x5A,'b3c':0x61616161,'b40':0x70,'f44':0x62626262,'f54':0x63636363,'move':0x7000,'token':token}
def _write_obj(uc,ptr,st):
    uc.mem_write(ptr,st['path'])
    for off,val in ((OFF_F20,st['f20']),(OFF_TX,st['tx']),(OFF_TY,st['ty']),(OFF_F3C,st['b3c']),(OFF_F44,st['f44']),(OFF_F54,st['f54']),(OFF_MOVE,st['move']),(OFF_TOK,st['token'])):
        uc.mem_write(ptr+off,struct.pack('<I',val&U32))
    uc.mem_write(ptr+OFF_B38,bytes([st['b38']&0xFF]))
    uc.mem_write(ptr+OFF_B40,bytes([st['b40']&0xFF]))
def _read_obj(uc,ptr):
    return {'path':bytes(uc.mem_read(ptr,32)),'f20':u32(uc,ptr+OFF_F20),'tx':u32(uc,ptr+OFF_TX),'ty':u32(uc,ptr+OFF_TY),'b38':u8(uc,ptr+OFF_B38),'b3c':u32(uc,ptr+OFF_F3C),'b40':u8(uc,ptr+OFF_B40),'f44':u32(uc,ptr+OFF_F44),'f54':u32(uc,ptr+OFF_F54),'move':u32(uc,ptr+OFF_MOVE),'token':u32(uc,ptr+OFF_TOK)}
def _setup(uc,c):
    _fill(uc,SYN,SYSZ)
    for k in (1,2,0):
        _,cnt,_,off=_meta(k)
        for b in (0,1):
            for i in range(cnt): uc.mem_write(CTX+off+4*(b*cnt+i),bytes(4))
    bank=_bank(c['bankFlag']); tag='b' if bank else 'a'; otag='a' if bank else 'b'
    for t in ('a','b'): _write_obj(uc,OBJ[t],_obj_state(c,t))
    _,cnt,_,off=_meta(c['kind']); i=c['idv']
    if (i&0x80000000)==0 and i<cnt:
        uc.mem_write(CTX+off+4*(bank*cnt+i),struct.pack('<I',OBJ[tag]))
        uc.mem_write(CTX+off+4*((1-bank)*cnt+i),struct.pack('<I',OBJ[otag]))
    uc.mem_write(CTX+0x7560,bytes(4))
    if c['cfg'] is not None:
        cfg=c['cfg']
        uc.mem_write(CTX+0x7560,struct.pack('<I',CONFIG))
        uc.mem_write(CONFIG+0xFC,struct.pack('<I',cfg['count']&U32))
        if cfg.get('array',True):
            uc.mem_write(CONFIG+0x100,struct.pack('<I',ROWS))
            for i,v in enumerate(cfg['rows']):
                uc.mem_write(ROWS+8*i,struct.pack('<I',NAMES+i*0x20))
                uc.mem_write(ROWS+8*i+4,struct.pack('<I',0xA5A5A5A5))
                uc.mem_write(NAMES+i*0x20,struct.pack('<I',v&U32)+b'_R'+bytes([0]))
        else:
            uc.mem_write(CONFIG+0x100,struct.pack('<I',0))
    if c['path'] is not None:
        pb=c['path'].encode('utf-8'); uc.mem_write(PBUF,pb+bytes(max(0,64-len(pb))))
    else: uc.mem_write(PBUF,bytes(64))
    uc.mem_write(COUNT,struct.pack('<I',0xAAAAAAAA)); uc.mem_write(BASE,struct.pack('<I',0xBBBBBBBB))
def _model(c):
    _,cnt,base,off=_meta(c['kind']); bank=_bank(c['bankFlag']); tag='b' if bank else 'a'; otag='a' if bank else 'b'
    sel=_obj_state(c,tag); opp=_obj_state(c,otag); events=[]; ret=0
    idv=c['idv']
    if (idv&0x80000000) or idv>=cnt: ret=1
    elif c['path'] is None:
        if _s32(c['field20'])<0: ret=U32
        else:
            events.append(['prepare'])
            if c['move']: events.append(['link',tag,otag])
            sel=dict(sel); sel['path']=bytes([0])+sel['path'][1:]; sel.update(f20=U32,tx=0,ty=0,b38=0,b3c=0,b40=0xFF,f44=0,f54=0)
    else:
        p=c['path']; inline=c['inline']; cmp=0 if inline==p else 1
        if len(inline)>0: events.append(['compare',cmp])
        if len(inline)>0 and cmp==0 and c['b38']==0: ret=0
        else:
            events.append(['prepare']); events.append(['cancel',tag])
            oldx=sel['tx']; oldy=sel['ty']
            pathb=_src32(p)
            sel=dict(sel); sel.update(path=pathb,f20=40,tx=oldx,ty=oldy,b38=0,b3c=0,b40=0xFF,f44=0,f54=0)
            events.append(['memcpy','inline',32]); events.append(['strlen',len(pathb.split(b'\0',1)[0])])
            if c['cfg'] is not None and c['cfg'].get('array',True):
                raw=_raw_key_b(pathb); mapped=_mapped(raw)
                events.append(['parse',raw]); events.append(['memcpy','key',4])
                sc=_s32(c['cfg']['count'])
                if sc>0:
                    lim=min(sc,40); match=None
                    for i in range(lim):
                        events.append(['memcpy','row',4,i])
                        if c['cfg']['rows'][i]&U32==mapped:
                            match=i; break
                    sel['f20']=40 if match is None else match
            events.append(['commit',c['kind'],c['idv'],bank]); ret=c['commit']
    return {'events':events,'ret':ret,'sel_tag':tag,'opp_tag':otag,'bank':bank,'expect_sel':sel,'expect_opp':opp,
            'expect_selector':{'kind':c['kind']&U32,'count':cnt,'base':base,'off':off}}
def _read_c(uc,a,maxn):
    out=bytearray()
    for i in range(maxn):
        b=u8(uc,a+i)
        if b==0: break
        out.append(b)
    return bytes(out)
def _regval(uc,r):
    if r==0: return uc.reg_read(UC_X86_REG_EAX)&U32
    if r==1: return uc.reg_read(UC_X86_REG_ECX)&U32
    if r==2: return uc.reg_read(UC_X86_REG_EDX)&U32
    if r==3: return uc.reg_read(UC_X86_REG_EBX)&U32
    if r==4: return uc.reg_read(UC_X86_REG_ESP)&U32
    if r==5: return uc.reg_read(UC_X86_REG_EBP)&U32
    if r==6: return uc.reg_read(UC_X86_REG_ESI)&U32
    return uc.reg_read(UC_X86_REG_EDI)&U32
def _dec(uc,addr):
    try: b=bytes(uc.mem_read(addr,8))
    except Exception: return None
    if b[0]==0xE8:
        rel=struct.unpack('<i',b[1:5])[0]
        return 'direct',(addr+5+rel)&U32,5,None
    if b[0]!=0xFF: return None
    m=b[1]
    if ((m>>3)&7)!=2: return None
    mod=(m>>6)&3; rm=m&7
    if mod==3: return 'reg',_regval(uc,rm),2,None
    if rm==5:
        if mod==0:
            slot=struct.unpack('<I',b[2:6])[0]; return 'mem',u32(uc,slot),6,slot
        if mod==1:
            slot=(uc.reg_read(UC_X86_REG_EBP)+struct.unpack('<b',b[2:3])[0])&U32; return 'mem',u32(uc,slot),3,slot
        if mod==2:
            slot=(uc.reg_read(UC_X86_REG_EBP)+struct.unpack('<i',b[2:6])[0])&U32; return 'mem',u32(uc,slot),6,slot
    return None
def _call_compare(uc,addr,n,cur):
    esp=uc.reg_read(UC_X86_REG_ESP); sel=OBJ[cur['model']['sel_tag']]; path=cur['path_addr']; arg0=u32(uc,esp); arg1=u32(uc,esp+4)
    if arg0!=sel or arg1!=path:
        raise RuntimeError('compare args observed=(arg0=%#x,arg1=%#x) expected=(arg0=%#x,arg1=%#x)'%(arg0,arg1,sel,path))
    res=0 if _read_c(uc,arg0,64)==_read_c(uc,arg1,64) else 1
    cur['events'].append(['compare',res]); cur['compare_done']=True
    uc.reg_write(UC_X86_REG_EAX,res); uc.reg_write(UC_X86_REG_EIP,(addr+n)&U32); uc.reg_write(UC_X86_REG_ESP,(esp+8)&U32)
def _call_memcpy(uc,addr,n,cur,slot):
    if slot is not None and u32(uc,slot)!=cur['iat']['memcpy']: raise RuntimeError('memcpy IAT target changed')
    esp=uc.reg_read(UC_X86_REG_ESP); dst=u32(uc,esp); src=u32(uc,esp+4); cnt=u32(uc,esp+8); sel=OBJ[cur['model']['sel_tag']]
    extra=[]
    if cnt==32:
        if dst!=sel or src!=cur['path_addr']: raise RuntimeError('inline memcpy args')
        role='inline'
    elif cnt==4:
        if not (STACK_LO<=dst and dst+4<=STACK_HI): raise RuntimeError('memcpy4 dst not stack')
        if src==cur.get('parse_out'):
            if cur.get('key_copied'): raise RuntimeError('duplicate key memcpy')
            cur['key_copied']=True
            role='key'
        else:
            idx=cur.get('row_srcs',{}).get(src)
            if idx is None: raise RuntimeError('row memcpy src')
            if idx!=cur.get('row_cursor'): raise RuntimeError('row memcpy order')
            cur['row_cursor']=idx+1
            role='row'; extra=[idx]
    else: raise RuntimeError('memcpy count')
    _covered(uc,src,cnt,'memcpy src'); _covered(uc,dst,cnt,'memcpy dst')
    uc.mem_write(dst,bytes(uc.mem_read(src,cnt)))
    cur['events'].append(['memcpy',role,cnt]+extra); cur['iat_ok']=True
    uc.reg_write(UC_X86_REG_EAX,dst); uc.reg_write(UC_X86_REG_EIP,(addr+n)&U32); uc.reg_write(UC_X86_REG_ESP,(esp+12)&U32)
def _call_strlen(uc,addr,n,cur,slot):
    if slot is not None and u32(uc,slot)!=cur['iat']['strlen']: raise RuntimeError('strlen IAT target changed')
    esp=uc.reg_read(UC_X86_REG_ESP); src=u32(uc,esp); sel=OBJ[cur['model']['sel_tag']]
    if src!=sel: raise RuntimeError('strlen arg')
    ln=len(_read_c(uc,src,256)); cur['events'].append(['strlen',ln]); cur['iat_ok']=True
    uc.reg_write(UC_X86_REG_EAX,ln); uc.reg_write(UC_X86_REG_EIP,(addr+n)&U32); uc.reg_write(UC_X86_REG_ESP,(esp+4)&U32)
def _stub(uc,addr,cur):
    esp=uc.reg_read(UC_X86_REG_ESP); ret=u32(uc,esp); ecx=uc.reg_read(UC_X86_REG_ECX)
    if addr==PREP:
        if not (CHANGE<=ret<CHANGE_HI) or ecx!=CTX: raise RuntimeError('prepare guard')
        cur['events'].append(['prepare']); eax=0; pop=4
    elif addr==LINK:
        if not (CHANGE<=ret<CHANGE_HI) or ecx!=CTX: raise RuntimeError('link guard')
        a=u32(uc,esp+4); b=u32(uc,esp+8); ta=TAG.get(a); tb=TAG.get(b)
        if ta is None or tb is None: raise RuntimeError('link args')
        cur['events'].append(['link',ta,tb]); eax=0; pop=12
    elif addr==CANCEL:
        if not (CHANGE<=ret<CHANGE_HI) or ecx!=CTX: raise RuntimeError('cancel guard')
        arg=u32(uc,esp+4); sel=OBJ[cur['model']['sel_tag']]
        if arg!=sel+OFF_TOK: raise RuntimeError('cancel address')
        cur['events'].append(['cancel',cur['model']['sel_tag']]); eax=0; pop=8
    elif addr==COMMIT:
        if not (CHANGE<=ret<CHANGE_HI) or ecx!=CTX: raise RuntimeError('commit guard')
        kind=u32(uc,esp+4); idv=u32(uc,esp+8); bank=u32(uc,esp+12); one=u32(uc,esp+16)
        if kind!=(cur['case']['kind']&U32) or idv!=(cur['case']['idv']&U32): raise RuntimeError('commit kind/id')
        if (bank&0xFF)!=cur['model']['bank'] or one!=1: raise RuntimeError('commit bank/one')
        cur['commit_raw']=bank; cur['events'].append(['commit',kind,idv,bank&0xFF]); eax=cur['model']['ret']; pop=20
    elif addr==PARSE:
        if not (CHANGE<=ret<CHANGE_HI): raise RuntimeError('parse guard')
        src=u32(uc,esp+4); out=u32(uc,esp+8); z=u32(uc,esp+12)
        if z!=0: raise RuntimeError('parse arg3')
        raw=_raw_key_b(_read_c(uc,src,64))
        if raw==MIS: uc.mem_write(out,b'MIS'+bytes([0]))
        elif raw==AKI: uc.mem_write(out,b'AKI'+bytes([0]))
        else: uc.mem_write(out,b'NOM'+bytes([0]))
        cur['parse_out']=out; cur['events'].append(['parse',raw]); eax=0; pop=4
    else: raise RuntimeError('bad stub')
    uc.reg_write(UC_X86_REG_EAX,eax&U32); uc.reg_write(UC_X86_REG_EIP,ret); uc.reg_write(UC_X86_REG_ESP,(esp+pop)&U32)
def _on_code(uc,addr,size,cur):
    if not cur['armed']: raise RuntimeError('guest while disarmed')
    if addr in STUBS: _stub(uc,addr,cur); return
    if addr==BANK:
        esp=uc.reg_read(UC_X86_REG_ESP); ret=u32(uc,esp)
        if not (CHANGE<=ret<CHANGE_HI) or uc.reg_read(UC_X86_REG_ECX)!=CTX: raise RuntimeError('bank selector entry guard')
        cur['selector']={'ret':ret,'kind':u32(uc,esp+4),'cntp':u32(uc,esp+8),'basep':u32(uc,esp+12)}
        return
    s=cur.get('selector')
    if s and addr==s['ret']:
        arr=uc.reg_read(UC_X86_REG_EAX)&U32; _,ec,eb,off=_meta(s['kind'])
        if s['cntp']==0: raise RuntimeError('bank selector count out null')
        count=u32(uc,s['cntp'])
        base=None if s['basep']==0 else u32(uc,s['basep'])
        if arr!=(CTX+off) or count!=ec or (base is not None and base!=eb) or (s['kind']&U32)!=(cur['case']['kind']&U32):
            raise RuntimeError('bank selector return')
        cur['selector_obs']={'kind':s['kind']&U32,'arr':arr,'count':count,'base':base,
                             'countp':s['cntp'],'basep':s['basep'],
                             'expected_count':ec,'expected_base':eb,'expected_off':off}
        cur['selector_ok']=True; cur['selector']=None
    dec=_dec(uc,addr)
    if dec:
        typ,val,n,slot=dec
        if typ=='direct':
            if val in KNOWN or (CHANGE<=val<CHANGE_HI) or (BANK<=val<BANK_HI): pass
            elif cur['compare_allowed'] and not cur['compare_done']: _call_compare(uc,addr,n,cur); return
            else: raise RuntimeError('unexpected direct call %#x'%val)
        else:
            if slot==MEMCPY_SLOT or val==cur['iat']['memcpy']: _call_memcpy(uc,addr,n,cur,slot); return
            if slot==STRLEN_SLOT or val==cur['iat']['strlen']: _call_strlen(uc,addr,n,cur,slot); return
            if cur['compare_allowed'] and not cur['compare_done']: _call_compare(uc,addr,n,cur); return
            raise RuntimeError('unexpected indirect call %#x slot %s'%(val,slot))
    if (CHANGE<=addr<CHANGE_HI) or (BANK<=addr<BANK_HI) or addr==SENT: return
    raise RuntimeError('unexpected code %#x'%addr)
def _on_write(uc,access,addr,size,value,cur):
    if not cur['armed']: return
    if STACK_LO<=addr and addr+size<=STACK_HI: return
    sel=OBJ[cur['model']['sel_tag']]
    if sel<=addr and addr+size<=sel+0xA0: return
    if COUNT<=addr and addr+size<=COUNT+4: return
    if BASE<=addr and addr+size<=BASE+4: return
    raise RuntimeError('unexpected write %#x/%d'%(addr,size))
def _invoke(uc,c,cur):
    _fill(uc,STACK_LO,STACK_HI-STACK_LO,0xA5)
    args=[c['idv'],cur['path_addr'],c['bankFlag'],c['kind']]
    uc.mem_write(SP0,struct.pack('<I',SENT))
    for i,v in enumerate(args): uc.mem_write(SP0+4+4*i,struct.pack('<I',v&U32))
    can=bytes([0x5A])*64; canp=SP0+4+4*len(args); uc.mem_write(canp,can)
    for reg in (UC_X86_REG_EAX,UC_X86_REG_EBX,UC_X86_REG_EDX,UC_X86_REG_ESI,UC_X86_REG_EDI,UC_X86_REG_EBP): uc.reg_write(reg,0)
    uc.reg_write(UC_X86_REG_ECX,CTX); uc.reg_write(UC_X86_REG_ESP,SP0)
    cur['armed']=True
    try: uc.emu_start(CHANGE,SENT,timeout=2000000,count=500000)
    finally: cur['armed']=False
    if uc.reg_read(UC_X86_REG_EIP)!=SENT: raise RuntimeError('did not return')
    if uc.reg_read(UC_X86_REG_ESP)!=SP0+20: raise RuntimeError('ESP mismatch')
    if u32(uc,SP0)!=SENT or bytes(uc.mem_read(canp,64))!=can: raise RuntimeError('stack guard')
    return uc.reg_read(UC_X86_REG_EAX)&U32
def _run_case(uc,c,cur):
    m=_model(c)
    rows=[] if c['cfg'] is None or not c['cfg'].get('array',True) else c['cfg']['rows']
    row_srcs={NAMES+i*0x20:i for i in range(len(rows))}
    cur.update(armed=False,case=c,model=m,events=[],selector=None,selector_obs=None,selector_ok=False,
               compare_allowed=(c['path'] is not None and len(c['inline'])>0),compare_done=False,
               parse_out=None,commit_raw=None,iat_ok=True,path_addr=PBUF if c['path'] is not None else 0,
               row_srcs=row_srcs,row_cursor=0,key_copied=False)
    _setup(uc,c)
    ret=_invoke(uc,c,cur)
    act=_read_obj(uc,OBJ[m['sel_tag']]); opp=_read_obj(uc,OBJ[m['opp_tag']])
    exp_rows=sum(1 for e in m['events'] if e[0]=='memcpy' and e[1]=='row')
    checks={'return_exact':ret==m['ret'],'events_exact':cur['events']==m['events'],
            'selected_exact':act==m['expect_sel'],'opposite_exact':opp==m['expect_opp'],
            'selector_ok':cur['selector_ok'],'iat_targets_ok':cur['iat_ok'],
            'row_trace_ok':cur.get('row_cursor')==exp_rows}
    checks['ok']=all(checks.values())
    return {'case_id':c['id'],'inputs':{'id':hex(c['idv']),'kind':hex(c['kind']),'bankFlag':hex(c['bankFlag']),'path':c['path'],'inline':c['inline']},
            'expected':{'return':m['ret'],'events':m['events'],'selector':m['expect_selector']},
            'actual':{'return':ret,'events':cur['events'],'commit_raw':None if cur['commit_raw'] is None else hex(cur['commit_raw']),'selector':cur.get('selector_obs')},
            'checks':checks,'ok':checks['ok']}
def _python_contract_tests():
    cs=build_cases(); by={c['id']:c for c in cs}
    m10=_model(by['fast_same_notdirty']); m17=_model(by['config_over40_later']); m6=_model(by['null_field20neg_bankff']); m26=_model(by['full_bank1_selected_b'])
    m0=_model(by['config_zero']); mn=_model(by['config_negative']); ma=_model(by['config_array_null']); mr=_model(by['config_first_MIS'])
    def ev(m,name): return any(e[0]==name for e in m['events'])
    def rowcnt(m): return sum(1 for e in m['events'] if e[0]=='memcpy' and e[1]=='row')
    checks={'case_count_33':len(cs)==33,'ids_unique':len(by)==len(cs),
            'bank_lowbyte':_bank(0x100)==0 and _bank(1)==1 and _bank(0xFF)==1,
            'fast_no_prepare':m10['ret']==0 and not any(e[0]=='prepare' for e in m10['events']),
            'over40_clamp':m17['expect_sel']['f20']==39,'over40_rows40':rowcnt(m17)==40,
            'null_negative_no_prepare':m6['ret']==U32 and not any(e[0]=='prepare' for e in m6['events']),
            'bank1_tag':m26['sel_tag']=='b' and any(e[0]=='commit' and e[3]==1 for e in m26['events']),
            'selector_event_absent':not ev(m10,'selector'),
            'config_zero_parse_key':ev(m0,'parse') and any(e[:3]==['memcpy','key',4] for e in m0['events']) and rowcnt(m0)==0,
            'config_negative_parse_key':ev(mn,'parse') and any(e[:3]==['memcpy','key',4] for e in mn['events']) and rowcnt(mn)==0,
            'config_array_null_no_parse':not ev(ma,'parse') and rowcnt(ma)==0,
            'row_trace_first_match':['memcpy','row',4,0] in mr['events'] and ['memcpy','row',4,1] not in mr['events']}
    checks['ok']=all(checks.values()); return checks
def sha_bytes(d): return hashlib.sha256(d).hexdigest()
def sha_file(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()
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
    data={'schema':SCHEMA+'/failure','stage':str(stage),'error':'%s: %s'%(type(exc).__name__,exc),'case':state.get('case'),'eip':None if eip is None else hex(eip),'passed':False}
    if stage is not None and stage.exists(): (stage/'native-summary.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
    return data
def run(stage,state):
    if not EXE.is_file(): raise RuntimeError('missing readonly original')
    before=sha_file(EXE)
    if before!=SHA: raise RuntimeError('source pin mismatch')
    state['source_sha256']=before
    pe=PE(str(EXE)); pedata=sha_bytes(pe.data)
    if pedata!=SHA: raise RuntimeError('PE data sha mismatch')
    for va in (CHANGE,BANK,PREP,LINK,CANCEL,COMMIT,PARSE):
        if not (pe.image_base<=va<pe.image_base+pe.size_image): raise RuntimeError('VA outside image')
    uc=map_pe(pe); state['uc']=uc
    _covered(uc,STACK_LO,STACK_HI-STACK_LO,'stack')
    if _overlap(SYN,SYSZ,pe.image_base,pe.size_image) or _overlap(SYN,SYSZ,STACK_LO,STACK_HI-STACK_LO) or _overlap(SYN,SYSZ,0x1000000,0x100000): raise RuntimeError('synthetic overlap')
    for b,e,_ in uc.mem_regions():
        if _overlap(SYN,SYSZ,b,e-b+1): raise RuntimeError('synthetic already mapped')
    uc.mem_map(SYN,SYSZ,UC_PROT_ALL); _fill(uc,SYN,SYSZ); _fill(uc,STACK_LO,STACK_HI-STACK_LO)
    memcpy_target=u32(uc,MEMCPY_SLOT); strlen_target=u32(uc,STRLEN_SLOT)
    if memcpy_target==0 or strlen_target==0: raise RuntimeError('IAT target zero')
    baseline=sha_bytes(bytes(uc.mem_read(pe.image_base,pe.size_image)))
    cur={'armed':False,'iat':{'memcpy':memcpy_target,'strlen':strlen_target}}
    wh=uc.hook_add(UC_HOOK_MEM_WRITE,_on_write,user_data=cur); ch=uc.hook_add(UC_HOOK_CODE,_on_code,user_data=cur)
    cases=build_cases(); rows=[]
    try:
        for c in cases:
            state['case']=c
            rows.append(_run_case(uc,c,cur))
    finally:
        uc.hook_del(wh); uc.hook_del(ch)
    after=sha_file(EXE); peafter=sha_bytes(bytes(uc.mem_read(pe.image_base,pe.size_image)))
    if after!=before or after!=SHA: raise RuntimeError('source changed')
    if peafter!=baseline: raise RuntimeError('mapped PE changed')
    py=_python_contract_tests(); exp=[c['id'] for c in cases]; obs=[r['case_id'] for r in rows]
    cases_ok=len(rows)==len(cases) and obs==exp and all(r['ok'] for r in rows)
    summary={'schema':SCHEMA,'source_exe_sha256_expected':SHA,'source_exe_sha256_before':before,'source_exe_sha256_after':after,'source_exe_unchanged':after==before==SHA,'mapped_pe_baseline_sha256':baseline,'mapped_pe_after_sha256':peafter,'mapped_pe_unchanged':peafter==baseline,'entries':{'change4385C0':hex(CHANGE),'bankselector438150':hex(BANK),'prepare435430':hex(PREP),'link437F90':hex(LINK),'cancel432FF0':hex(CANCEL),'commit4382C0':hex(COMMIT),'parse494150':hex(PARSE),'memcpy_slot':hex(MEMCPY_SLOT),'strlen_slot':hex(STRLEN_SLOT),'ctx':hex(CTX)},'iat_targets_cached':{'memcpy':hex(memcpy_target),'strlen':hex(strlen_target)},'case_count':len(rows),'expected_case_ids':exp,'observed_case_ids':obs,'cases_ok':cases_ok,'python_contract_tests':py,'cases':rows,'summary_labels':{'actual_change_4385C0':True,'actual_bankselector_438150':True,'change_stubbed':False,'bankselector_stubbed':False,'prepare_link_cancel_compare_memcpy_strlen_parse_commit_hooked':True,'cached_iat_targets_verified':True,'no_pe_patch':peafter==baseline,'no_iat_patch':True,'os_execution':False,'original_pe_launched':False,'original_dll_loaded':False,'input_injected':False,'unicorn_guest_only':True,'full_scene_claimed':False},'unverified':['opaque prepare435430/link437F90/cancel432FF0/compare/memcpy518188/strlen5182EC/parse494150/commit4382C0 do not execute real bodies','numeric finite-case contract only; no render, audio, UI, input, frame or full-scene fidelity claim','only the pinned read-only PE image was executed as a Unicorn guest; no OS launch or DLL load','inline memcpy is bounded to 32 bytes; paths >=32 bytes are an explicit unverified long-path/strlen boundary','config.rows null vs config null and signed row-count gate are fixture-contract only'],'passed':bool(cases_ok and py['ok'] and after==SHA and peafter==baseline)}
    (stage/'native-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    return summary
def main(argv=None):
    ap=argparse.ArgumentParser(); ap.add_argument('--out',required=True); args=ap.parse_args(sys.argv[1:] if argv is None else argv)
    stage=None; state={'uc':None,'case':None,'source_sha256':None}
    try:
        stage=guard_stage(args.out); stage.mkdir(exist_ok=False); summary=run(stage,state)
    except BaseException as exc:
        if stage is None or not stage.exists():
            print('{"passed": false, "error": "%s: %s"}'%(type(exc).__name__,exc),flush=True); return 2
        _failure(stage,exc,state); print('{"passed": false, "error": "%s: %s"}'%(type(exc).__name__,exc),flush=True); return 1
    print('{"passed": %s, "case_count": %d}'%('true' if summary['passed'] else 'false',summary['case_count']),flush=True)
    return 0 if summary['passed'] else 1
if __name__=='__main__': sys.exit(main())
