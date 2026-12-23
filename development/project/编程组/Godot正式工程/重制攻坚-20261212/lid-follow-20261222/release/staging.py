"""Read actual NTFS allocations and write only newly created, digest-checked staging files."""
import os,ctypes as C,msvcrt,stat,shutil,hashlib
from ctypes import wintypes as W
from pathlib import Path
if not __debug__ or os.name!='nt':raise SystemExit('Windows only')
K=C.WinDLL('kernel32',use_last_error=True)
UINT=W.DWORD
PTR=C.POINTER
def bind(name,result,*args):
    f=getattr(K,name);f.argtypes=list(args);f.restype=result
    return f
info=bind('GetVolumeInformationW',W.BOOL,W.LPCWSTR,W.LPWSTR,UINT,PTR(UINT),PTR(UINT),PTR(UINT),W.LPWSTR,UINT)
disk=bind('GetDiskFreeSpaceW',W.BOOL,W.LPCWSTR,PTR(UINT),PTR(UINT),PTR(UINT),PTR(UINT))
size=bind('GetCompressedFileSizeW',UINT,W.LPCWSTR,PTR(UINT))
standard=bind('GetFileInformationByHandleEx',W.BOOL,W.HANDLE,UINT,C.c_void_p,UINT)
def standard_size(f):
    data=C.create_string_buffer(24)
    win(standard(msvcrt.get_osfhandle(f.fileno()),1,C.byref(data),24))
    return int.from_bytes(data.raw[:8],'little')
ctl=bind('DeviceIoControl',W.BOOL,W.HANDLE,UINT,C.c_void_p,UINT,C.c_void_p,UINT,PTR(UINT),C.c_void_p)
def win(ok):
    if not ok:raise C.WinError(C.get_last_error())
def need(ok,name):
    if not ok:raise RuntimeError(str(name))
def volume(path):
    root=Path(path).resolve(strict=True).anchor
    a,b,c,d,flags,serial=[UINT()for _ in range(6)]
    fs=C.create_unicode_buffer(48)
    win(info(root,None,0,C.byref(serial),None,C.byref(flags),fs,len(fs)))
    win(disk(root,C.byref(a),C.byref(b),C.byref(c),C.byref(d)))
    need(fs.value=='NTFS' and flags.value&16 and a.value*b.value==4096,'requires NTFS compression and 4096 byte clusters')
    return dict(root=root,serial=serial.value,cluster=a.value*b.value,fs=fs.value,free=shutil.disk_usage(root).free)
def allocated(path):
    high=UINT()
    C.set_last_error(0)
    low=size(str(path),C.byref(high))
    if low==0xffffffff and C.get_last_error():raise C.WinError(C.get_last_error())
    return low+(high.value<<32)
def format_of(f):
    value=C.c_ushort();n=UINT()
    win(ctl(msvcrt.get_osfhandle(f.fileno()),0x9003C,None,0,C.byref(value),2,C.byref(n),None))
    need(n.value==2,'compression status')
    return value.value
def report(path,expected,compressed,links=1):
    st=path.stat()
    need(path.is_file() and path.resolve(strict=True)==path and st.st_nlink==links,'regular file')
    need(not st.st_file_attributes&(stat.FILE_ATTRIBUTE_REPARSE_POINT|stat.FILE_ATTRIBUTE_SPARSE_FILE|stat.FILE_ATTRIBUTE_OFFLINE|stat.FILE_ATTRIBUTE_ENCRYPTED),'unexpected staging attributes')
    need(bool(st.st_file_attributes&stat.FILE_ATTRIBUTE_COMPRESSED)==compressed,'compression attribute')
    with path.open('rb')as f:
        mode=format_of(f)
        reserve=standard_size(f)
        sha=hashlib.file_digest(f,'sha256').hexdigest()
    need((mode==2 if compressed else mode==0) and sha==expected['sha256'] and st.st_size==expected['bytes'],'staging identity')
    native=allocated(path)
    actual=native if compressed else reserve
    if not compressed:need(native==st.st_size,"logical size")
    need(actual>0 and actual%4096==0 and (actual<st.st_size if compressed else actual==((st.st_size+4095)//4096)*4096),'allocation')
    return dict(path=path.as_posix(),bytes=st.st_size,sha256=sha,allocated=actual,links=st.st_nlink,volume=st.st_dev,file=st.st_ino,mode=mode,standard=reserve,attributes=st.st_file_attributes)
def write_new(src,dst,expected,compress,margin=2**26):
    need(src.resolve(strict=True)==src and src.is_file() and dst.is_absolute() and dst.parent.resolve(strict=True)==dst.parent and not os.path.lexists(dst),'new file required')
    vol=volume(dst.parent)
    left=vol['free'];min_free=left;peak=0
    need(left>margin+2**22,'insufficient starting capacity')
    sha=hashlib.sha256()
    with src.open('rb')as f,dst.open('xb+',buffering=0)as g:
        need(os.fstat(g.fileno()).st_size==0 and os.fstat(g.fileno()).st_nlink==1 and format_of(g)==0,'expected empty plain file')
        if compress:
            value=C.c_ushort(1);n=UINT()
            win(ctl(msvcrt.get_osfhandle(g.fileno()),0x9C040,C.byref(value),2,None,0,C.byref(n),None))
            need(format_of(g)==2,'native LZNT1')
        while block:=f.read(2**20):
            left=shutil.disk_usage(dst.parent).free
            need(left>margin+len(block),'capacity changed while writing')
            sha.update(block)
            need(g.write(block)==len(block),'short write')
            g.flush();os.fsync(g.fileno())
            min_free=min(min_free,shutil.disk_usage(dst.parent).free)
            peak=max(peak,allocated(dst))
            need(min_free>margin,'rollback reserve')
        need(sha.hexdigest()==expected['sha256'] and g.tell()==expected['bytes'],'input drift')
    out=report(dst,expected,compress)
    out.update(min_free=min_free,start_free=vol['free'],end_free=shutil.disk_usage(dst.parent).free,peak_file=max(peak,out['allocated']))
    return out
