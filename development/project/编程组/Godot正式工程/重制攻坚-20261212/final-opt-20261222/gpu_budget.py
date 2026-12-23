"""Optional local DXGI/PDH telemetry. Never changes display or driver settings.
Unidentified adapters and unavailable performance counters disable only this
hint. The RAM, disk, private desktop and output guards are independent.
"""
import ctypes as c
import os,sys,uuid,time,re
from ctypes import byref, POINTER, c_void_p as Handle, c_uint32 as U32, c_size_t as Size
MIB=1<<20

class Descriptor(c.Structure):
    _fields_=[('description',c.c_wchar*128),('vendor',U32),('device',U32),('subsystem',U32),('revision',U32),
              ('dedicated',Size),('system',Size),('shared',Size),('low',U32),('high',U32),('flags',U32)]
class Value(c.Structure):
    _fields_=[('status',U32),('bytes',c.c_int64)]
class Item(c.Structure):
    _fields_=[('key',c.c_wchar_p),('value',Value)]

def library(name):
    return c.WinDLL(str(os.path.join(os.environ['SystemRoot'],'System32',name+'.dll')))
def call(instance,slot,*args):
    # IDXGIFactory1::EnumAdapters1 and IDXGIAdapter1::GetDesc1, dxgi.h.
    addresses=c.cast(instance,POINTER(POINTER(Handle)))
    return c.WINFUNCTYPE(c.c_long,Handle,*[type(arg)for arg in args])(addresses[0][slot])(instance,*args)

def adapters():
    if sys.platform!='win32' or c.sizeof(Handle)!=8 or c.sizeof(Descriptor)!=312:return {}
    dx=library('dxgi')
    create=dx.CreateDXGIFactory1
    create.argtypes=[Handle,POINTER(Handle)]
    create.restype=c.c_long
    uid=(c.c_ubyte*16).from_buffer_copy(uuid.UUID('770aae78-f26f-4dba-a829-253c83d1b387').bytes_le)
    factory=Handle()
    if create(uid,byref(factory)) or not factory:return {}
    result={}
    try:
        for i in range(32):
            adapter=Handle()
            if call(factory,12,U32(i),c.pointer(adapter)) or not adapter:break
            try:
                item=Descriptor()
                if call(adapter,10,c.pointer(item)) or (item.flags&2) or item.dedicated<512*MIB:continue
                result[f'luid_0x{item.high:08x}_0x{item.low:08x}']=int(item.dedicated)
            finally:call(adapter,2)
    finally:call(factory,2)
    return result

class Counter:
    def __init__(self):
        self.pdh=library('pdh')
        self.query=Handle()
        self.counter=Handle()
        pdh=self.pdh
        pdh.PdhOpenQueryW.argtypes=[c.c_wchar_p,Size,POINTER(Handle)]
        pdh.PdhAddEnglishCounterW.argtypes=[Handle,c.c_wchar_p,Size,POINTER(Handle)]
        pdh.PdhCollectQueryData.argtypes=[Handle]
        pdh.PdhGetFormattedCounterArrayW.argtypes=[Handle,U32,POINTER(U32),POINTER(U32),Handle]
        pdh.PdhCloseQuery.argtypes=[Handle]
        if pdh.PdhOpenQueryW(None,0,byref(self.query)):raise OSError('PDH query')
        if pdh.PdhAddEnglishCounterW(self.query,r'\GPU Adapter Memory(*)\Dedicated Usage',0,byref(self.counter)):
            self.close()
            raise OSError('GPU Adapter Memory is not registered')
    def close(self):
        if self.query:
            self.pdh.PdhCloseQuery(self.query)
            self.query=Handle()
    def sample(self):
        if not self.query or self.pdh.PdhCollectQueryData(self.query):return {}
        n,size=U32(),U32()
        read=self.pdh.PdhGetFormattedCounterArrayW
        read(self.counter,0x400,byref(size),byref(n),None)
        if not 0<size.value<=2*1024*1024:return {}
        buf=c.create_string_buffer(size.value)
        if read(self.counter,0x400,byref(size),byref(n),buf) or n.value*c.sizeof(Item)>len(buf):return {}
        array=c.cast(buf,POINTER(Item))
        usage={}
        for i in range(n.value):
            item=array[i]
            m=re.fullmatch(r'(luid_0x[0-9a-f]{8}_0x[0-9a-f]{8})_phys_[0-9]+',(item.key or '').lower())
            if m and item.value.status in (0,1) and item.value.bytes>=0:
                usage[m[1]]=usage.get(m[1],0)+int(item.value.bytes)
        return usage

class Headroom:
    """Use conservative hints for *new* lanes, never evict a running capture."""
    # Starting a new game also allocates off-screen layers and movie buffers.
    PER=352*MIB
    RESERVE=256*MIB
    def __init__(self,lanes):
        self.counter=None
        self.key=''
        self.total=0
        self.used=None
        self.initial=None
        self.peak=0
        self.samples=0
        self.deferrals=0
        self.cap=lanes
        self.note='Unavailable'
        self.last=0
        try:
            options=adapters()
            if options:
                self.counter=Counter()
                # Some remote-display adapters mirror the primary VRAM size
                # without backing it. Only use a matching PDH physical LUID.
                current=self.counter.sample()
                options={k:v for k,v in options.items() if k in current}
            if len(options)!=1:
                self.note='Shared or ambiguous graphics adapter'
                self.close()
                return
            self.key,self.total=next(iter(options.items()))
            self.refresh()
            if self.used is not None:
                self.initial=self.used
                self.cap=min(lanes,max(1,(self.total-self.initial-self.RESERVE)//self.PER))
        except (OSError,AttributeError,ValueError,KeyError)as e:
            self.note=type(e).__name__
            self.close()
    def refresh(self):
        if self.counter is None or time.monotonic()-self.last<.85:return
        self.last=time.monotonic()
        try:
            self.used=self.counter.sample().get(self.key)
        except (OSError,ValueError,AttributeError):
            self.used=None
        if self.used is not None:
            self.note=''
            self.samples+=1
            self.peak=max(self.peak,self.used)
    def allow(self,running):
        self.refresh()
        if running and (running>=self.cap or (self.used is not None and self.total-self.used<self.PER+self.RESERVE)):
            self.deferrals+=1
            return False
        return True
    def report(self):
        return dict(samples=self.samples,total=self.total,initial=self.initial,peak=self.peak,
                    initial_cap=self.cap,delayed_checks=self.deferrals,note=self.note)
    def close(self):
        if self.counter:self.counter.close()
        self.counter=None
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
if __name__=='__main__':
    print(adapters())
    with Headroom(8)as stats:print(stats.report())
