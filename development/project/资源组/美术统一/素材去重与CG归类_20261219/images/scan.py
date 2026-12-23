"""Single-process, single-reader scan. Cache restricted to the same run's private scratch."""
from scope import *
import msvcrt, time

class StandardInfo(ctypes.Structure):
    _fields_=[('allocation',ctypes.c_int64),('eof',ctypes.c_int64),('links',wt.DWORD),
              ('delete_pending',ctypes.c_byte),('directory',ctypes.c_byte)]
file_info=K32.GetFileInformationByHandleEx
file_info.argtypes=[wt.HANDLE,ctypes.c_int,ctypes.c_void_p,wt.DWORD]
file_info.restype=wt.BOOL
def allocated_bytes(f,st):
    info=StandardInfo()
    if not file_info(msvcrt.get_osfhandle(f.fileno()),1,ctypes.byref(info),ctypes.sizeof(info)):
        raise ctypes.WinError(ctypes.get_last_error())
    check(info.eof==st.st_size and info.links==st.st_nlink and not info.delete_pending,f.name)
    return info.allocation
def jpeg_meta(f):
    check(f.read(2)==b'\xff\xd8',f.name)
    data={'format':'jpeg'};side=hashlib.sha256();chunks=[]
    while True:
        check(f.read(1)==b'\xff',f.name)
        tag=f.read(1)
        while tag==b'\xff':tag=f.read(1)
        t=tag[0]
        if t in (0xda,0xd9):break
        n=struct.unpack('>H',f.read(2))[0];check(n>=2,f.name)
        contents=f.read(n-2);check(len(contents)==n-2,f.name)
        if 0xc0<=t<=0xcf and t not in (0xc4,0xc8,0xcc):
            depth,h,w,ch=struct.unpack('>BHHB',contents[:6])
            data.update(width=w,height=h,depth=depth,channels=ch)
        if 0xe0<=t<=0xef or t==0xfe:
            chunks.append(hex(t))
            side.update(tag+struct.pack('>H',n)+contents)
    check('width' in data,f.name)
    return dict(data,side_sha256=side.hexdigest(),side_chunks=chunks)

def fetch(p,st,cache):
    fid,n,mtime,links,attr=stamp(st)
    check(st.st_ino and stat.S_ISREG(st.st_mode) and not attr&stat.FILE_ATTRIBUTE_REPARSE_POINT,p)
    old=cache.get(fid)
    if old and (old['bytes'],old['mtime_ns'],old['nlink'],old['attributes'])!=(n,mtime,links,attr):
        old=None
    if old and 'allocation_bytes' in old:return old
    with (ROOT/p).open('rb') as f:
        allocation=allocated_bytes(f,st)
        if old:row=old.copy()
        else:
            row=jpeg_meta(f) if p.suffix.lower() in ('.jpg','.jpeg') else meta(p)
            f.seek(0)
            row.update(sha256=hashlib.file_digest(f,'sha256').hexdigest(),physical_id=fid,bytes=n,
                       mtime_ns=mtime,nlink=links,attributes=attr,compressed_size_api_bytes=disk_size(p))
        check(stamp((ROOT/p).lstat())==stamp(st),('file changed',p))
    row['allocation_bytes']=allocation
    cache[fid]=row
    return row
def scan(resume=False):
    T.mkdir(parents=True,exist_ok=True)
    cache={}
    journal=T/'physical-probes.jsonl'
    if resume:
        for src in (T/'key-probes.jsonl',journal):
            if src.is_file():
                for row in rows(src):cache[row['physical_id']]=row
    selection=plan()
    discovered=set();errors=[];began=time.monotonic()
    with journal.open('a' if resume else 'w',encoding='utf-8',newline='\n') as log:
        for k,(p,item) in enumerate(selection.items()):
            try:
                st=(ROOT/p).lstat()
                row=fetch(p,st,cache)
                if row['physical_id'] not in discovered:
                    discovered.add(row['physical_id']);print(compact(row),file=log)
                check(row['sha256']==item.get('expected',row['sha256']),'content differs from selected manifest')
                item['physical_id']=row['physical_id']
            except (ValueError,OSError,struct.error,IndexError) as exc:
                errors.append({'path':p.as_posix(),'roles':item['roles'],'error':str(exc)})
                if len(errors)<=4:print(errors[-1],flush=True)
            if k%1500==0:
                log.flush(); print(k,len(discovered),len(errors),round(time.monotonic()-began,1),flush=True)
    print('done',len(selection),len(discovered),len(errors),flush=True)
    with (T/'probe-status.json').open('w',encoding='utf-8') as f:
        json.dump({'paths':len(selection),'physical':len(discovered),'errors':errors},f,ensure_ascii=False)
    with (T/'path-probes.jsonl').open('w',encoding='utf-8',newline='\n') as f:
        for item in selection.values():print(compact(item),file=f)
if __name__=='__main__':
    scan('--resume-same-run' in sys.argv)
