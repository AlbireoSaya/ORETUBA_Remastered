from pathlib import Path
import sys,json,hashlib,struct,collections
root=Path.cwd();g=root/'工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组';candidate=root/'子代理工作区/ISSUE-20261011-02/r-native-allocator-01'
sys.path[:0]=[str(root/'工具/unicorn-2.1.4-py314'),str(root/'工程/我们没有翅膀R/工具'),str(g/'工具'),str(g/'逆向引擎')]
from lucifen_host_memory import HostMemory
from lucifen_host_version import host_version_ex_a,host_upper_ascii_z
from lucifen_guest_memory_bridge import GuestMemoryBlocks
from lucifen_readonly_io_bridge import ReadOnlyFiles
from lucifen_readonly_io_guest import bridge_ReadFile,bridge_SetFilePointer,bridge_CloseHandle
from lucifen_vm_micro import map_pe
from lucifen_thiscall_probe import invoke_thiscall_args
from lucifen_cdecl_probe import invoke_cdecl
from pe_min import PE
from unicorn import UC_HOOK_CODE
from unicorn.x86_const import UC_X86_REG_EAX,UC_X86_REG_ESP
import lpk_media as M

from lucifen_host_string_bridge import bridge_lstrcpyA,read_z
from lucifen_host_path_bridge import bridge_lstrlenA
if len(sys.argv)!=2:
 print('usage: r_lpk_archive_probe.py <new-stage-dir>',file=sys.stderr);sys.exit(2)
stage=Path(sys.argv[1])
if not stage.is_absolute():
 print('usage: r_lpk_archive_probe.py <new-stage-dir>',file=sys.stderr);sys.exit(2)
literal=stage
stage=stage.resolve(strict=False)
ws=root.resolve(strict=False)
allowed=[ws/'临时',ws/'子代理工作区']
def _under(p,b):
 try:p.relative_to(b);return True
 except ValueError:return False
def _guard(p):
 if not any(_under(p,b) for b in allowed):
  print('stage must be under 临时/ or 子代理工作区/',file=sys.stderr);sys.exit(2)
 q=p
 while True:
  try:attrs=q.lstat().st_file_attributes
  except OSError:pass
  else:
   if attrs&0x400:
    print('stage path contains reparse point: %s'%q,file=sys.stderr);sys.exit(2)
  if q==q.parent:break
  q=q.parent
_guard(literal);_guard(stage)
if stage.exists():
 print('stage already exists: %s'%stage,file=sys.stderr);sys.exit(2)
if not stage.parent.is_dir():
 print('stage parent must exist: %s'%stage.parent,file=sys.stderr);sys.exit(2)
stage.mkdir(exist_ok=False)
ok_global=True
pe=PE(root/'备份/我们没有翅膀R-安装介质/SET_UP/ORETUBAR.EXE')
assert hashlib.sha256(pe.data).hexdigest()=='b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33'
factory_rows=[];script_rows=[];total_counts=collections.Counter()
for stem in ('BGM','CHR','DATA','PIC','SCRIPT','SE','SYS','VOICE'):
 path=root/'备份/我们没有翅膀R-安装介质/SET_UP'/ (stem+'.LPK');lp=M.load(str(path))
 hx=struct.unpack_from('<I',lp['mm'],4)[0]^lp['k2'];flags=hx>>24;ts=hx&0xffffff
 if flags&1:ts=(ts<<11)-8
 index=bytearray(lp['mm'][8:8+ts]);M.X.decrypt_table(index,lp['k2'],M.X.ROTATE_PATTERN)
 plen=index[4];mode=int(index[5+plen]!=0);trie_start=10+plen;trie_bytes=struct.unpack_from('<I',index,6+plen)[0];entry_start=trie_start+trie_bytes;esize=13 if flags&8 else 9
 entries=list(M.X.traverse_index(index,trie_start,4 if mode else 2,entry_start,esize));assert len(entries)==len(lp['ents'])
 u=map_pe(pe);u.mem_map(0,4096);u.mem_map(0x1fe0000,0x20000);u.mem_write(0,b'\xff'*4)
 u.mem_write(0x100c000,(stem+'.LPK').encode('ascii')+b'\0');u.mem_write(0x100c800,b'\xd5'*4)
 aux=M.aux_for(str(path)) or (0,0);u.mem_write(0x5357f0,struct.pack('<I',aux[0]));u.mem_write(0x5357f8,struct.pack('<I',aux[1]));u.mem_write(0x5357f4,b'\0')
 proxy={0x200e200:('HeapCreate',0x518104,12),0x200e210:('HeapDestroy',0x518108,4),0x200e220:('HeapAlloc',0x51814c,12),0x200e230:('HeapFree',0x518168,12),0x200e240:('GlobalAlloc',0x5181cc,8),0x200e250:('GlobalFree',0x518194,4),0x200e260:('GetVersionExA',0x518278,4),0x200e270:('ReadFile',0x518248,20),0x200e280:('SetFilePointer',0x518244,16)}
 proxy.update({0x200e290:('lstrcpyA',0x5181dc,8),0x200e2a0:('lstrlenA',0x5181c4,4),0x200e2b0:('CharUpperA',0x5182ec,4),0x200e2c0:('CloseHandle',0x5181bc,4)})
 for addr,(name,iat,argc)in proxy.items():u.mem_write(iat,struct.pack('<I',addr));u.mem_write(addr,b'\xc2'+struct.pack('<H',argc))
 counts=collections.Counter();events=[];rows=[];heap_handles={};versions=[]
 with HostMemory()as memory,ReadOnlyFiles([path])as files:
  mirror=GuestMemoryBlocks(u,memory);token,err=files.open(path);assert err==0
  def hook(uc,a,n,ud):
   name,iat,argc=proxy[a];esp=uc.reg_read(UC_X86_REG_ESP);ra=struct.unpack('<I',uc.mem_read(esp,4))[0];args=struct.unpack('<%dI'%(argc//4),uc.mem_read(esp+4,argc));event={'api':name,'args':list(args),'native_return_address':ra};rd=lambda q,k:bytes(uc.mem_read(q,k));wr=lambda q,b:uc.mem_write(q,b)
   if name=='HeapCreate':
    assert ra==0x50a131;actual=memory.heap_create(*args);assert actual!=0;value=0x68000000+len(heap_handles);heap_handles[value]=actual
   elif name=='HeapDestroy':
    actual=heap_handles[args[0]];value=int(memory.heap_destroy(actual));assert value==1;del heap_handles[args[0]]
   elif name=='HeapAlloc':
    assert ra==0x507630;actual=memory.heap_alloc(heap_handles[args[0]],args[1],args[2]);assert actual!=0;value=mirror.bind(actual);event['rounded_allocation_size']=memory.size(actual)
   elif name=='HeapFree':
    assert ra==0x506668;mirror.sync(args[2]);actual=mirror.host_pointer(args[2]);value=int(memory.heap_free(heap_handles[args[0]],args[1],actual));assert value==1;mirror.unmap(args[2])
   elif name=='GlobalAlloc':
    assert ra==0x491e44;actual=memory.global_alloc(*args);assert actual!=0;value=mirror.bind(actual);event['allocation_size']=memory.size(actual)
   elif name=='GlobalFree':
    assert ra==0x491e62;mirror.sync(args[0]);actual=mirror.host_pointer(args[0]);assert memory.global_free(actual)==0;value=0;mirror.unmap(args[0])
   elif name=='GetVersionExA':
    assert ra==0x509ff7;ok,data,err=host_version_ex_a(rd(args[0],148));assert ok and err==0;wr(args[0],data);value=int(ok);versions.append(list(struct.unpack('<5I',data[:20])));event['observed_version']=versions[-1]
   elif name=='ReadFile':
    assert ra in(0x49151f,0x491580,0x4908ec,0x490a6b)
    value,err=bridge_ReadFile(files,rd,wr,*args)
    assert value==1 and err==0
    event['actual_bytes_read']=struct.unpack('<I',uc.mem_read(args[3],4))[0]
    assert event['actual_bytes_read']==args[2]
    if ra!=0x4908ec:
     blk=[k for k,v in mirror._by_guest.items() if k<=args[1] and args[1]+args[2]<=k+v[3]]
     if len(blk)!=1:raise RuntimeError('ReadFile buffer not in a unique mirror block: %#x+%d'%(args[1],args[2]))
     mirror.sync(blk[0])
   elif name=='SetFilePointer':
    assert ra==0x49133f;value,err=bridge_SetFilePointer(files,rd,wr,*args);assert err==0 and value==args[1]
   elif name=='lstrcpyA':
    assert ra in(0x49424f,0x4943da);value=bridge_lstrcpyA(rd,wr,args[0],args[1],256)
   elif name=='lstrlenA':
    assert ra in(0x490965,0x490ed5);value=bridge_lstrlenA(rd,args[0],256)
   elif name=='CharUpperA':
    assert ra==0x490958;payload=read_z(rd,args[0],256);actual=host_upper_ascii_z(payload);wr(args[0],actual+b'\0');value=args[0]
   elif name=='CloseHandle':
    assert ra==0x490c68;value,err=bridge_CloseHandle(files,args[0]);assert value==1 and err==0
   counts[name]+=1;event['guest_result']=value;events.append(event);uc.reg_write(UC_X86_REG_EAX,value)

  handle=u.hook_add(UC_HOOK_CODE,hook,begin=0x200e200,end=0x200e2cf)
  seh=bytes(u.mem_read(0,4));assert invoke_cdecl(u,0x50a11a,[1],timeout=0)==1;assert bytes(u.mem_read(0,4))==seh
  assert struct.unpack('<I',u.mem_read(0x568408,4))[0]==1
  before=len(events);reader=invoke_thiscall_args(u,0x490850,0,[0x100c000,token,0x100c800],timeout=0,count=ts*12+1000000)
  assert reader and struct.unpack('<I',u.mem_read(0x100c800,4))[0]==0 and bytes(u.mem_read(0,4))==seh
  assert mirror.live_count==3;raw=mirror.sync(reader);assert struct.unpack_from('<I',raw,0)[0]==0x51a92c and struct.unpack_from('<I',raw,8)[0]==token
  assert raw[12:17]==bytes((flags>>i)&1 for i in range(5));assert struct.unpack_from('<I',raw,20)[0]==lp['k1'] and struct.unpack_from('<I',raw,24)[0]==len(entries)
  ip,trieptr=struct.unpack_from('<II',raw,28);assert mirror.sync(ip)[:ts]==index
  assert raw[36:38]==bytes([mode,plen]);assert trieptr==ip+trie_start
  prefixptr,entriesptr,nameptr=struct.unpack_from('<III',raw,40);assert prefixptr==ip+5 and entriesptr==ip+entry_start and mirror.sync(nameptr)[:len(stem)+5]==(stem+'.LPK').encode()+b'\0'
  assert raw[52:60]==b'\0'*8
  creation=events[before:];assert [x['api']for x in creation]==['ReadFile','lstrcpyA','lstrcpyA','CharUpperA','lstrlenA','HeapAlloc','HeapAlloc','ReadFile','lstrlenA','HeapAlloc']
  assert next(x for x in creation if x['native_return_address']==0x490a6b)['actual_bytes_read']==ts
  source_image=bytes(u.mem_read(pe.image_base,pe.size_image));factory_allocs=len(memory._blocks)
  result=0x100d000;cand=[]
  for off,name in entries:
   idx=(off-entry_start)//esize;e=lp['ents'][name.lower()];dec=e['so']or e['sc'];sto=e['sc']
   if 0<dec<=1048576 and 0<sto<=1048576:cand.append((sto,dec,idx,name,e))
  if cand:
   cand.sort(key=lambda x:(x[0],x[1]));sto,dec,idx,name,e=cand[0]
   start=len(events);u.mem_write(result,b'\xd5'*8)
   rc=invoke_thiscall_args(u,0x491430,reader,[idx,0x491e20,result,0,0],timeout=0,count=dec*80+100000);assert rc==0
   ptr,size=struct.unpack('<II',u.mem_read(result,8));assert size==dec and mirror.live_count==factory_allocs+1
   decoded=mirror.sync(ptr)
   try:expected=M.read(lp,name)
   except Exception:expected=None
   if expected is None:expected=b''
   eq=(len(expected)==size and decoded==expected)
   if not eq:ok_global=False
   assert bytes(u.mem_read(pe.image_base,pe.size_image))==source_image and mirror.sync(ip)[:ts]==index and bytes(u.mem_read(0,4))==seh
   invoke_cdecl(u,0x491e50,[result],timeout=0);assert mirror.live_count==factory_allocs and bytes(u.mem_read(result,4))==b'\0'*4
   script_rows.append({'archive':stem+'.LPK','name':name,'index':idx,'stored_size':sto,'native_out_size':size,'decoded_size':size,'original_reader_return':rc,'decoded_sha256':hashlib.sha256(decoded).hexdigest(),'expected_sha256':hashlib.sha256(expected).hexdigest(),'expected_size':len(expected),'equal':bool(eq),'API_calls':events[start:]})
  else:
   script_rows.append({'archive':stem+'.LPK','name':None,'index':None,'stored_size':None,'native_out_size':None,'decoded_size':None,'original_reader_return':None,'decoded_sha256':None,'expected_sha256':None,'expected_size':None,'equal':False,'API_calls':[],'note':'no_entry_in_size_range'})
   ok_global=False
  raw_prefix=bytes(u.mem_read(prefixptr,raw[0x25]))
  start=len(events);assert invoke_thiscall_args(u,0x490ba0,reader,[1],timeout=0)==reader
  assert not memory._blocks and mirror.live_count==0 and bytes(u.mem_read(0,4))==seh
  assert [x['api']for x in events[start:]]==['HeapFree','HeapFree','CloseHandle','HeapFree']
  assert bytes(u.mem_read(pe.image_base,pe.size_image))==source_image
  raw_u32=lambda o:struct.unpack_from('<I',raw,o)[0]
  raw_u8=lambda o:raw[o]
  factory_rows.append({'archive':stem+'.LPK','entries':len(entries),'index_bytes':ts,'index_plain_sha256':hashlib.sha256(index).hexdigest(),'original_factory':0x490850,'original_factory_status':0,'native_index_exact':True,'native_fields_exact':True,'supplied_preopened_readonly_handle':True,'supplied_aux_key_registry':True,'cache_mode':0,'factory_API_calls':creation,'original_destructor':0x490ba0,'destructor_API_calls':events[start:],'all_blocks_and_file_released':True,'host_version':versions[0],'raw_obj_vtable':hex(raw_u32(0)),'raw_u32_14':hex(raw_u32(0x14)),'raw_u32_18':hex(raw_u32(0x18)),'raw_u32_1c':hex(raw_u32(0x1c)),'raw_u32_20':hex(raw_u32(0x20)),'raw_u32_28':hex(raw_u32(0x28)),'raw_u32_2c':hex(raw_u32(0x2c)),'raw_u32_38':hex(raw_u32(0x38)),'raw_byte_0c_10':raw[0x0c:0x11].hex(),'raw_byte_24':hex(raw_u8(0x24)),'raw_byte_25':hex(raw_u8(0x25)),'raw_prefix_sha256':hashlib.sha256(raw_prefix).hexdigest(),'raw_prefix_len':len(raw_prefix),'raw_prefix_hex':raw_prefix.hex()})
  total_counts.update(counts)
  u.hook_del(handle)
  lp['mm'].close();lp['f'].close();print(stem,len(entries),'original factory and destructor PASS',flush=True)
summary={'passed':ok_global,'original_factory_archives':len(factory_rows),'indexed_entries':sum(x['entries']for x in factory_rows),'native_index_bytes':sum(x['index_bytes']for x in factory_rows),'sampled_archives':len(script_rows),'samples_per_archive':1,'native_decoded_sample_bytes':sum((x.get('decoded_size') or 0)for x in script_rows),'actual_guest_API_counts':dict(total_counts),'all_blocks_and_files_released':True,'scope':'original CRT init mode1, original490850 factory/index decrypt on 8 archives, one metadata-minimal <=1048576 stored/decoded sample per archive via original491430, original490BA0 destructor; real host APIs; controlled preopened readonly handles and aux key registry inputs, cache0; host64 mirror not original x86 shared address; sample verification only, not full payload extraction, does not mean targetTJS verified; excludes factory CreateFileA branch,cache1,original key registration,SOB loader/controller/render'}
assert len(factory_rows)==8 and len(script_rows)==8
(stage/'factory-results.json').write_text(json.dumps(factory_rows,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
(stage/'factory-SCRIPT-results.json').write_text(json.dumps(script_rows,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
(stage/'factory-summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False),flush=True)
if not summary['passed']:sys.exit(1)
