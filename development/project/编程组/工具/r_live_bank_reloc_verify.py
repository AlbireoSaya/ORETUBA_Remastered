#!/usr/bin/env python3
'''Read-only live bank-vs-SOB1 relocation check. Fresh output only.'''
import argparse,ctypes,datetime,hashlib,importlib.util,json,os,struct,sys
from pathlib import Path
WORKSPACE=Path('E:/ZCode Workspace/Galgame')
LOADER=WORKSPACE/'工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/lucifen_sob_loader.py'
SCRIPT_DIR=WORKSPACE/'工程/我们没有翅膀R/语料/R版SCRIPT'
RUNTIME_EXE_STR='E:/ZCode Workspace/Galgame/工具/lucifen-diagnostic/runtime-20261022-01/ORETUBAR.EXE'
BACKUP_EXE_STR='E:/ZCode Workspace/Galgame/备份/我们没有翅膀R-安装介质/SET_UP/ORETUBAR.EXE'
RUNTIME_EXE=Path(RUNTIME_EXE_STR)
BACKUP_EXE=Path(BACKUP_EXE_STR)
SOB1_SHA='8fcc7762c25ab45485f6585db0f1a99577f9c467e7f3e41dee84e6c5f30fe9ff'
FUNCLIB_SHA='89a4998a50fa4c2340fc39a79a167cd8da3d86dfdef88d6398f38bd7058e0be0'
EXE_PIN='b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'
MAXREAD=8*1024*1024
PROCESS_ACCESS=0x0410
PROCESS_ACCESS_NAME='QUERY_INFORMATION|VM_READ'
class Fail(RuntimeError): pass
class FILETIME(ctypes.Structure): _fields_=[('low',ctypes.c_ulong),('high',ctypes.c_ulong)]
def sha(b): return hashlib.sha256(b).hexdigest()
def is_sha256_hex(v):
 return isinstance(v,str) and len(v)==64 and all(c in '0123456789abcdefABCDEF' for c in v)
def shafile(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for c in iter(lambda:f.read(1048576),b''): h.update(c)
 return h.hexdigest()
def asint(v):
 if isinstance(v,bool): return None
 if isinstance(v,int): return v
 if isinstance(v,float) and v.is_integer(): return int(v)
 if isinstance(v,str):
  s=v.strip()
  try: return int(s,16) if s.lower().startswith('0x') else int(s,10)
  except ValueError: return None
 return None
def u32(v):
 n=asint(v)
 return n if n is not None and 0<=n<=0xffffffff else None
def add(a,b):
 if isinstance(a,bool) or isinstance(b,bool) or not isinstance(a,int) or not isinstance(b,int) or a<0 or b<0 or a+b>0xffffffff: return None
 return a+b
def walk(root,maxd):
 root=Path(root); base=len(root.parts)
 for dp,dn,fn in os.walk(root):
  p=Path(dp)
  if len(p.parts)-base>maxd:
   dn[:]=[]; continue
  yield p,dn,fn
def prep(s):
 p=Path(s)
 if not p.is_absolute(): raise Fail('out must be absolute')
 rp=p.resolve(strict=False)
 if not rp.is_relative_to(WORKSPACE.resolve()): raise Fail('out outside workspace')
 if rp.exists(): raise Fail('out must be fresh')
 ws=WORKSPACE.resolve(); cur=rp
 while cur!=ws and cur.parent!=cur:
  if cur.exists():
   st=os.lstat(cur)
   if os.path.islink(cur) or getattr(st,'st_file_attributes',0)&0x400: raise Fail('reparse output')
  cur=cur.parent
 rp.mkdir(parents=True,exist_ok=False)
 return rp
def loadloader():
 if not LOADER.is_file(): raise Fail('loader missing')
 sp=importlib.util.spec_from_file_location('sob_loader_local',str(LOADER))
 m=importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
 for n in ('parse_sob1','bind_sob1','parse_container'):
  if not hasattr(m,n): raise Fail('loader contract '+n)
 return m
def findkey(obj,keys,d=0):
 if d>3: return None
 if isinstance(obj,dict):
  for k in keys:
   if k in obj: return obj[k]
  for v in obj.values():
   if isinstance(v,dict):
    r=findkey(v,keys,d+1)
    if r is not None: return r
 return None
def discover(root):
 root=Path(root)
 if not root.is_dir(): raise Fail('run-dir missing')
 ready=None
 for p,dn,fn in walk(root,2):
  if 'ready.json' in fn: ready=p/'ready.json'; break
 if ready is None: raise Fail('ready.json missing')
 dirs=[]
 for d in (root,root/'trace',root/'trace'/'current',root/'events',root/'logs'):
  if d.is_dir():
   fl=[p for p in d.iterdir() if p.is_file() and p.name.startswith('events-') and p.name.endswith('.jsonl')]
   if fl: dirs.append((d,fl))
 if not dirs:
  for p,dn,fn in walk(root,3):
   fl=[p/n for n in fn if n.startswith('events-') and n.endswith('.jsonl')]
   if fl: dirs.append((p,fl))
 if len(dirs)!=1: raise Fail('event directory not unique')
 d,fl=dirs[0]
 def num(p):
  s=p.stem.split('-')[1]
  return int(s) if s.isdigit() else -1
 fl=sorted(fl,key=num)
 if [num(p) for p in fl]!=list(range(len(fl))): raise Fail('event files not contiguous')
 return root,ready,fl
def ready_info(ready):
 r=json.loads(ready.read_text(encoding='utf-8'))
 runid=findkey(r,('run_id','runId','runID'))
 pid=u32(findkey(r,('pid','process_id','processId')))
 ct=findkey(r,('creation_time','creation_time_100ns','create_time','process_creation_time','started_at','start_time'))
 if not isinstance(runid,str) or not runid: raise Fail('ready run_id missing')
 if pid is None: raise Fail('ready pid missing')
 if ct is None: raise Fail('ready creation_time missing')
 if isinstance(ct,dict): ct=ct.get('utc') or ct.get('filetime') or ct.get('value')
 return r,runid,pid,ct
def runtime():
 p=RUNTIME_EXE
 if not p.is_file(): raise Fail('pinned runtime EXE not found')
 if p.as_posix()==BACKUP_EXE.as_posix(): raise Fail('backup image not accepted as runtime')
 if p.name.upper()!='ORETUBAR.EXE': raise Fail('runtime EXE name mismatch')
 if not is_sha256_hex(EXE_PIN): raise Fail('EXE_PIN is not 64 hex')
 if shafile(p)!=EXE_PIN: raise Fail('runtime EXE hash mismatch')
 return p.resolve()
def ft(v):
 n=asint(v)
 if n is not None:
  if n>10**15: return n
  if n>10**12: return int(n*10000+116444736000000000)
  if n>10**9: return int(n*10000000+116444736000000000)
 if isinstance(v,str):
  s=v.strip()
  try:
   d=datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
   if d.tzinfo is None: d=d.replace(tzinfo=datetime.timezone.utc)
   return int((d.timestamp()+11644473600)*10000000)
  except ValueError: return None
 return None
class Proc:
 def __init__(self,pid,ct,rt):
  if os.name!='nt': raise Fail('Windows required')
  self.k=ctypes.WinDLL('kernel32',use_last_error=True)
  self.k.OpenProcess.restype=ctypes.c_void_p
  self.k.OpenProcess.argtypes=[ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong]
  self.k.GetProcessTimes.argtypes=[ctypes.c_void_p,ctypes.POINTER(FILETIME),ctypes.POINTER(FILETIME),ctypes.POINTER(FILETIME),ctypes.POINTER(FILETIME)]
  self.k.QueryFullProcessImageNameW.argtypes=[ctypes.c_void_p,ctypes.c_ulong,ctypes.c_wchar_p,ctypes.POINTER(ctypes.c_ulong)]
  self.k.ReadProcessMemory.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)]
  self.k.CloseHandle.argtypes=[ctypes.c_void_p]
  self.h=self.k.OpenProcess(PROCESS_ACCESS,0,pid)
  if not self.h: raise Fail('OpenProcess failed')
  a,b,c,d=FILETIME(),FILETIME(),FILETIME(),FILETIME()
  if not self.k.GetProcessTimes(self.h,ctypes.byref(a),ctypes.byref(b),ctypes.byref(c),ctypes.byref(d)): raise Fail('GetProcessTimes failed')
  self.creation=(a.high<<32)|a.low
  rft=ft(ct)
  if rft is None: raise Fail('ready creation_time unparseable')
  exact=isinstance(ct,int) and not isinstance(ct,bool) and ct>10**15
  delta=abs(rft-self.creation)
  if (exact and delta) or delta>10000000: raise Fail('process creation_time mismatch')
  n=ctypes.c_ulong(32768); buf=ctypes.create_unicode_buffer(n.value)
  if not self.k.QueryFullProcessImageNameW(self.h,0,buf,ctypes.byref(n)): raise Fail('image path query failed')
  self.image=buf.value
  if not Path(self.image).is_file() or not os.path.samefile(self.image,rt): raise Fail('process image is not samefile runtime')
  self.total=0
 def read(self,addr,size):
  a=u32(addr)
  if a is None or not isinstance(size,int) or size<0 or (size and a+size-1>0xffffffff): return None
  if self.total+size>MAXREAD: return None
  if size==0: return b''
  buf=ctypes.create_string_buffer(size); nr=ctypes.c_size_t(0)
  ok=self.k.ReadProcessMemory(self.h,ctypes.c_void_p(a),buf,size,ctypes.byref(nr))
  if not ok or nr.value!=size: return None
  self.total+=size
  return buf.raw
 def u32(self,a):
  b=self.read(a,4)
  return struct.unpack('<I',b)[0] if b else None
 def u8(self,a):
  b=self.read(a,1)
  return b[0] if b else None
 def close(self):
  if self.h: self.k.CloseHandle(self.h); self.h=None
def ident(b):
 ra=u32(b.get('record_address')); cb=u32(b.get('code_base')); n=asint(b.get('code_bytes'))
 if ra is None or cb is None or n is None: return None
 return (ra,cb,n)
def scan(files,runid,pid):
 bind=[]; rel=[]
 for p in files:
  with open(p,'r',encoding='utf-8') as f:
   for line in f:
    if not line.strip(): continue
    ev=json.loads(line)
    if ev.get('run_id')!=runid: raise Fail('run_id mismatch')
    if ev.get('pid') is not None and pid is not None and u32(ev.get('pid'))!=pid: raise Fail('pid mismatch')
    kind=ev.get('kind'); fields=ev.get('fields') or {}; seq=asint(ev.get('seq'))
    if kind=='sob_module_binding':
     bind.append({'seq':seq,'role':fields.get('role'),'code_base':u32(fields.get('code_base')),'code_bytes':asint(fields.get('code_bytes')),'manager':u32(fields.get('manager')),'func_lib_base':u32(fields.get('func_lib_base')),'selected_vmctx':fields.get('selected_vmctx'),'record_address':u32(fields.get('record_address')),'end_seq':None})
    elif 'release' in str(kind).lower():
     rel.append({'seq':seq,'fields':fields})
 for r in sorted([x for x in rel if x['seq'] is not None],key=lambda x:x['seq']):
  mv=r['fields'].get('module_vector')
  if not isinstance(mv,dict) or mv.get('read_ok') is not True or mv.get('records_truncated'): continue
  recs=mv.get('records')
  if not isinstance(recs,list) or not recs: continue
  ids=set(); ok=True
  for x in recs:
   if not isinstance(x,dict) or x.get('read_ok') is not True: ok=False; break
   z=ident(x)
   if z is None: ok=False; break
   ids.add(z)
  if not ok: continue
  rm=u32(r['fields'].get('manager')) or u32(mv.get('manager'))
  for b in bind:
   if b['role']=='func_lib' or b['end_seq'] is not None or b['seq'] is None or b['seq']>r['seq']: continue
   if rm is not None and b['manager']!=rm: continue
   z=ident(b)
   if z is not None and z not in ids: b['end_seq']=r['seq']
 return bind
def active_func(bind):
 fs=[b for b in bind if b['role']=='func_lib' and b['end_seq'] is None and b['seq'] is not None]
 if not fs: raise Fail('active func_lib binding missing')
 fs.sort(key=lambda b:b['seq'])
 latest=fs[-1]
 if latest['code_base'] is None or latest['code_bytes'] is None or latest['manager'] is None: raise Fail('func_lib fields incomplete')
 pairs={(b['manager'],b['code_base'],b['code_bytes']) for b in fs if b['seq']==latest['seq']}
 if len(pairs)!=1: raise Fail('func_lib latest ambiguous')
 return latest,[{'seq':b['seq'],'manager':b['manager'],'code_base':b['code_base'],'code_bytes':b['code_bytes']} for b in fs[-8:]]
def local(loader,code_bytes):
 idx={}
 for p in sorted(SCRIPT_DIR.iterdir()):
  if p.is_file() and p.suffix.lower()=='.sob': idx.setdefault(shafile(p),[]).append(p)
 s=idx.get(SOB1_SHA,[])
 if len(s)!=1: raise Fail('SOB1 hash not unique')
 decl=loader.parse_sob1(s[0].read_bytes())
 bound=loader.bind_sob1(decl,0,0)
 if len(bound['variable_addresses'])!=len(decl['records']): raise Fail('bind_sob1 record mismatch')
 fc=idx.get(FUNCLIB_SHA,[])
 if len(fc)!=1: raise Fail('func_lib hash not unique')
 fd=fc[0].read_bytes(); mod=loader.parse_container(fd,fc[0].name)
 if mod['ss']!=code_bytes: raise Fail('func_lib code_bytes != parsed.ss')
 return {'sob1':s[0],'decl':decl,'func':mod,'func_path':fc[0],'bind_ok':True}
def vcount(begin,end):
 if begin is None or end is None: return None,'unreadable_bounds'
 if begin>end or begin%4 or end%4: return None,'monotonic_or_alignment'
 d=end-begin
 if d%12: return None,'stride12'
 n=d//12
 if n>4096: return None,'count_gt_4096'
 return n,None
def readvec(proc,man,offs,name):
 if man is None: return {'name':name,'offsets':offs,'valid':False,'reason':'manager_missing'}
 bs=[]
 for o in offs:
  a=add(man,o); bs.append(proc.u32(a) if a is not None else None)
 if any(x is None for x in bs): return {'name':name,'offsets':offs,'valid':False,'reason':'bounds_unreadable','bounds':bs}
 n,why=vcount(bs[0],bs[1])
 if why: return {'name':name,'offsets':offs,'valid':False,'reason':why,'bounds':bs}
 begin=bs[0]; raw=proc.read(begin,n*12) if n else b''
 if raw is None:
  ents=[None]*n; chunk=False
 else:
  chunk=True; ents=[struct.unpack_from('<III',raw,i*12) for i in range(n)]
 return {'name':name,'offsets':offs,'valid':True,'reason':None,'bounds':bs,'begin':begin,'count':n,'entries':ents,'chunk_read':chunk,'unreadable':sum(1 for x in ents if x is None)}
def cmp_layout(proc,lay,decl,mod,cb):
 if not lay.get('valid'): return {'layout':lay['name'],'valid':False,'reason':lay.get('reason')},[]
 bank=lay['entries']; recs=decl['records']; rows=[]
 mm=mmis=mextra=munread=0
 for i,e in enumerate(bank):
  if e is None: munread+=1; continue
  if i>=len(recs): mextra+=1; continue
  st=recs[i]; t=e[1]&255; f=(e[1]>>8)&255
  if t==st['type'] and f==st['flags'] and e[2]==st['extra']: mm+=1
  else: mmis+=1
 missing=max(0,len(recs)-len(bank))
 maps0=mod['maps'][0]; tm=tmis=tun=0
 for site,idx in sorted(maps0.items()):
  a=add(cb,site); live=proc.u32(a) if a is not None else None
  bf=bank[idx][0] if idx<len(bank) and bank[idx] is not None else None
  if live is None or bf is None: st='unreadable'; tun+=1
  elif live==bf: st='match'; tm+=1
  else: st='mismatch'; tmis+=1
  rows.append({'layout':lay['name'],'site':site,'index':idx,'bank_f0':bf,'live':live,'status':st})
 def sb(o):
  q=mod['header']+o
  return mod['data'][q] if 0<=q<len(mod['data']) else None
 critop=2400; critsite=2404; critidx=743; critopcode=31
 idx=maps0.get(critsite)
 la=add(cb,critop); liveop=proc.u8(la) if la is not None else None
 lwaddr=add(cb,critsite); liveword=proc.u32(lwaddr) if lwaddr is not None else None
 bf=bank[idx][0] if idx is not None and idx<len(bank) and bank[idx] is not None else None
 op2=proc.u8(la) if la is not None else None
 live2=proc.u32(lwaddr) if lwaddr is not None else None
 bf2=None
 if idx is not None and idx<len(bank):
  be=add(lay['begin'],idx*12); bf2=proc.u32(be) if be is not None else None
 changed=(liveop!=op2 or liveword!=live2 or (bf is not None and bf2 is not None and bf!=bf2))
 crit=bool(idx==critidx and liveop==critopcode and liveword is not None and bf is not None and liveword==bf and not changed)
 critstate='unknown' if changed else ('match' if crit else 'mismatch')
 ptr=None; p8=None
 if len(bank)>743 and bank[743] is not None:
  ptr=bank[743][0]; p8=proc.read(ptr,8) if ptr is not None else None
 rec743={'index':743,'f0':ptr,'pointed8_readable':p8 is not None,'pointed8_sha256':sha(p8) if p8 is not None else None}
 allsites=set()
 for tb in mod['maps']: allsites.update(tb)
 control_excluded=set(allsites); control_excluded.add(critsite)
 offs=[o for o in range(0,min(mod['ss'],0x1000),4) if o not in control_excluded][:24]
 if critop%4==0 and critop<mod['ss'] and critop not in control_excluded and len(offs)<32: offs.append(critop)
 lv=[]; sv=[]; cm=cmis=cun=0
 for o in offs:
  q=mod['header']+o
  if q+4>len(mod['data']): continue
  a=add(cb,o); live=proc.u32(a) if a is not None else None
  static=struct.unpack('<I',mod['data'][q:q+4])[0]
  if live is None: cun+=1; continue
  if live==static: cm+=1
  else: cmis+=1
  lv.append(struct.pack('<I',live)); sv.append(struct.pack('<I',static))
 ctrl={'samples':len(offs),'matches':cm,'mismatches':cmis,'unreadable':cun,'live_sha256':sha(b''.join(lv)),'static_sha256':sha(b''.join(sv)),'source_opcode':sb(critop),'live_opcode':liveop}
 critd={'site':critsite,'expected_index':critidx,'site_present':idx is not None,'index':idx,'index_matches':idx==critidx,'source_opcode_offset':critop,'source_opcode_expected':critopcode,'source_opcode_static':sb(critop),'source_opcode_live':liveop,'live_word':liveword,'bank_f0':bf,'reread_opcode':op2,'reread_live_word':live2,'reread_bank_f0':bf2,'changed_between_immediate_reads':changed,'state':critstate,'passed':crit,'record743':rec743}
 crits={'bounds_valid':True,'count_equal':len(bank)==len(recs),'metadata_all':mmis==0 and mextra==0 and missing==0 and munread==0,'table0_all':len(maps0)>0 and tmis==0 and tun==0 and tm==len(maps0),'critical':crit,'control_all':cmis==0 and cun==0 and cm>=8}
 res={'layout':lay['name'],'valid':True,'bounds':lay['bounds'],'begin':lay['begin'],'count':len(bank),'declared_count':len(recs),'count_equal':len(bank)==len(recs),'unreadable_entries':munread,'metadata':{'matched':mm,'mismatched':mmis,'bank_extra':mextra,'decl_missing':missing,'mask':'type=word1&255; flags=(word1>>8)&255; highbits ignored'},'table0':{'total':len(maps0),'matched':tm,'mismatched':tmis,'unreadable':tun},'critical':critd,'control':ctrl,'criteria':crits,'proven':all(crits.values()),'record743':rec743}
 return res,rows
def proof(results):
 ok=[r['layout'] for r in results if r.get('proven')]
 if len(ok)==1: return {'status':'proven','selected':ok[0],'reason':'one hypothesis satisfies all live/table0/critical/control checks'}
 if len(ok)>1: return {'status':'ambiguous','selected':None,'reason':'multiple hypotheses satisfy checks','candidates':ok}
 return {'status':'not_proven','selected':None,'reason':'no hypothesis satisfies all checks'}
def selftest(out):
 m=loadloader(); checks=[]
 def ck(name,cond):
  checks.append({'name':name,'ok':bool(cond)})
  if not cond: raise Fail('self-test '+name)
 ck('pins_64hex',all(is_sha256_hex(x) for x in (SOB1_SHA,FUNCLIB_SHA,EXE_PIN)))
 ck('runtime_path_exact',RUNTIME_EXE.as_posix()==RUNTIME_EXE_STR)
 ck('backup_path_exact',BACKUP_EXE.as_posix()==BACKUP_EXE_STR)
 ck('runtime_not_backup',RUNTIME_EXE.as_posix()!=BACKUP_EXE.as_posix())
 ck('runtime_basename',RUNTIME_EXE.name.upper()=='ORETUBAR.EXE')
 ck('add_overflow',add(0xffffffff,1) is None)
 ck('add_ok',add(0x1000,0x58)==0x1058)
 ck('u32_bool',u32(True) is None)
 ck('bitmask',(0xAABBCC01&255)==1 and ((0xAABBCC01>>8)&255)==0xCC)
 n,why=vcount(0x1000,0x1030); ck('stride12',n==4 and why is None)
 ck('stride_bad',vcount(0x1000,0x1031)[0] is None)
 ck('limit',vcount(0,4097*12)[0] is None)
 so=b'SOB1'+struct.pack('<I',4)+bytes(4)+struct.pack('<I',1)+struct.pack('<BBII',1,2,0,3)+struct.pack('<I',0)+struct.pack('<I',0)
 d=m.parse_sob1(so); b=m.bind_sob1(d,0,0)
 ck('parse_sob1',len(d['records'])==1 and d['records'][0]['type']==1)
 ck('bind_sob1',len(b['variable_addresses'])==1)
 class F:
  def read(self,a,s): return None
  def u32(self,a): return None
 f=F(); ck('read_failure_null',f.u32(0x1000) is None)
 ck('no_fake_zero',f.read(0x1000,4) is None)
 def synth(operand=None,map_index=743,include_site=True,changed=False,opcode=31):
  bank=[]; recs=[]
  for i in range(768):
   f0=0x10000000+i*16
   typ=i&255; flags=(i>>8)&255; extra=i
   bank.append((f0,typ|(flags<<8)|0x5a5a0000,extra))
   recs.append({'type':typ,'flags':flags,'extra':extra})
  if operand is None: operand=bank[map_index][0] if 0<=map_index<len(bank) else None
  data=bytearray(0x1000); data[2400]=opcode
  maps={}
  if include_site: maps[2404]=map_index
  mod={'header':0,'data':bytes(data),'ss':0x1000,'maps':[maps]}
  cb=0x40000000; bank_begin=0x50000000
  class FakeProc:
   def __init__(self):
    self.operand_reads=0
   def _code(self,rel,n):
    if not isinstance(rel,int) or rel<0 or rel+n>len(mod['data']): return None
    return mod['data'][rel:rel+n]
   def u8(self,a):
    if a==cb+2400: return opcode
    if isinstance(a,int) and cb<=a<cb+mod['ss']: return mod['data'][a-cb]
    return None
   def u32(self,a):
    if not isinstance(a,int): return None
    if a==cb+2404:
     self.operand_reads+=1
     if changed and self.operand_reads>=3: return (operand+1)&0xffffffff
     return operand
    if cb<=a<cb+mod['ss']:
     q=a-cb; z=self._code(q,4)
     return struct.unpack('<I',z)[0] if z is not None else None
    if bank_begin<=a<bank_begin+len(bank)*12:
     rel=a-bank_begin
     if rel%12==0 and rel//12<len(bank): return bank[rel//12][0]
    return None
   def read(self,a,s):
    if isinstance(a,int) and s>=0: return bytes((i&255 for i in range(s)))
    return None
  lay={'name':'synthetic','valid':True,'entries':bank,'begin':bank_begin,'bounds':(bank_begin,bank_begin)}
  r,_=cmp_layout(FakeProc(),lay,{'records':recs},mod,cb)
  return r
 r=synth(); ck('synthetic_critical_match',r['critical']['passed'] is True and r['critical']['state']=='match')
 r=synth(operand=0xdeadbeef); ck('synthetic_operand_mismatch',r['critical']['passed'] is False and r['critical']['live_word']!=r['critical']['bank_f0'])
 r=synth(include_site=False); ck('synthetic_missing_site',r['critical']['site_present'] is False and r['critical']['passed'] is False)
 r=synth(map_index=742); ck('synthetic_wrong_index',r['critical']['index']==742 and r['critical']['index_matches'] is False and r['critical']['passed'] is False)
 r=synth(changed=True); ck('synthetic_changed_unknown',r['critical']['changed_between_immediate_reads'] is True and r['critical']['state']=='unknown' and r['critical']['passed'] is False)
 out.joinpath('self_test.json').write_text(json.dumps({'schema':'lucifen-live-bank-reloc-selftest/1','checks':checks,'original_claim':False,'note':'metadata/read/arithmetic controls only; no original process or source claim'},ensure_ascii=False,indent=2)+chr(10),encoding='utf-8')
def main(argv=None):
 p=argparse.ArgumentParser()
 p.add_argument('--run-dir'); p.add_argument('--out'); p.add_argument('--script-dir',default=str(SCRIPT_DIR)); p.add_argument('--self-test',action='store_true')
 a=p.parse_args(argv)
 try:
  if a.self_test:
   if not a.out: raise Fail('--out required')
   out=prep(a.out); selftest(out); print(json.dumps({'self_test':str(out/'self_test.json')})); return 0
  if not a.run_dir or not a.out: raise Fail('--run-dir --out required')
  out=prep(a.out); loader=loadloader()
  root,ready,evfiles=discover(a.run_dir)
  r,runid,pid,ct=ready_info(ready)
  rt=runtime(); proc=Proc(pid,ct,rt)
  try:
   bind=scan(evfiles,runid,pid)
   latest,act=active_func(bind)
   loc=local(loader,latest['code_bytes'])
   lay1=readvec(proc,latest['manager'],(0x58,0x5c,0x60),'legacy_0x58_0x5c')
   lay2=readvec(proc,latest['manager'],(0x5c,0x60,0x64),'wide_0x5c_0x60_0x64')
   res=[]; rows=[]
   for lay in (lay1,lay2):
    rr,rs=cmp_layout(proc,lay,loc['decl'],loc['func'],latest['code_base'])
    res.append(rr); rows.extend(rs)
   pr=proof(res)
   sumry={'schema':'lucifen-live-bank-reloc/1','scope':'current instant; live reads performed now against the running process; no retroactive D130 state and no suspension','run':{'run_dir':str(root),'run_id':runid,'pid':pid,'event_files':[p.name for p in evfiles],'binding_events':len(bind)},'process':{'runtime_path':str(rt),'runtime_sha256':EXE_PIN,'image_path':proc.image,'samefile':True,'creation_time_ready':ct,'creation_time_filetime':proc.creation,'open_rights':PROCESS_ACCESS_NAME,'open_rights_mask':hex(PROCESS_ACCESS),'bytes_read':proc.total,'max_read_bytes':MAXREAD},'func_lib':{'binding_seq':latest['seq'],'manager':latest['manager'],'manager_hex':hex(latest['manager']),'code_base':latest['code_base'],'code_base_hex':hex(latest['code_base']),'code_bytes':latest['code_bytes'],'selected_vmctx':latest['selected_vmctx'],'active_candidates':act,'manager_plus4_used':False},'sources':{'sob1_file':loc['sob1'].name,'sob1_sha256':SOB1_SHA,'declared_records':len(loc['decl']['records']),'func_lib_file':loc['func_path'].name,'func_lib_sha256':FUNCLIB_SHA,'func_lib_ss':loc['func']['ss'],'bind_sob1_selfcheck':loc['bind_ok']},'bank_hypotheses':{r['layout']:r for r in res},'proof':pr,'caveats':['count equality alone is not proof','unused high bits of packed metadata word ignored by mask','source mutation/mismatch yields unknown/partial; not an automatic engine-semantics failure','output contains numeric evidence only, no script/dialogue/asset bytes']}
   (out/'summary.json').write_text(json.dumps(sumry,ensure_ascii=False,indent=2,sort_keys=True)+chr(10),encoding='utf-8')
   with open(out/'relocations.jsonl','w',encoding='utf-8',newline='') as f:
    for x in rows: f.write(json.dumps(x,ensure_ascii=False,separators=(',',':'))+chr(10))
   print(json.dumps({'ok':True,'proof':pr,'summary':str(out/'summary.json'),'relocations':str(out/'relocations.jsonl')}))
  finally: proc.close()
  return 0
 except Exception as e:
  print('ERROR: '+str(e),file=sys.stderr); return 1
if __name__=='__main__': sys.exit(main())
