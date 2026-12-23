"""Share only local Godot GL program binaries, never a profile or a save.
A cache entry belongs to one renderer, Windows build, driver and release. Each
worker gets private, writable files. The pool never reads a live profile.
"""
from take_evidence import PROFILE,regular
from paths import *
import subprocess as sp, threading, re

MIB=1<<20
MAX=80*MIB
LEAF=re.compile(r'^[A-Za-z][A-Za-z0-9]{1,54}ShaderGLES3/[0-9a-f]{64}/[0-9a-f]{40}\.cache$')

def machine():
    win=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    code=('[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false);'
          'Get-CimInstance -ClassName Win32_VideoController -Property Name,DriverVersion -ErrorAction Stop | '
          'Sort-Object Name,DriverVersion | Select-Object Name,DriverVersion | ConvertTo-Json -Compress')
    raw=sp.check_output([str(win),'-NoProfile','-NonInteractive','-Command',code],timeout=10,stderr=sp.DEVNULL,creationflags=sp.CREATE_NO_WINDOW)
    data=json.loads(raw)
    if isinstance(data,dict):data=[data]
    if not data or not all(d.get('DriverVersion') and d.get('Name') for d in data):raise ValueError('unidentified driver')
    return sha(json.dumps([sys.getwindowsversion().build,data],sort_keys=True).encode())
def walk(source):
    """Never recurse through links or import files outside the engine namespace."""
    if not source.is_dir() or source.resolve(True)!=source:return
    for root,dirs,items in os.walk(source,followlinks=False):
        top=Path(root)
        dirs[:]=[k for k in dirs if not ((top/k).lstat().st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT)]
        for leaf in sorted(items):
            path=top/leaf
            key=path.relative_to(source).as_posix()
            if LEAF.fullmatch(key) and path.resolve(True)==path and path.stat().st_nlink==1 and 64<=path.stat().st_size<=24*MIB:
                yield key,path
class Programs:
    def __init__(self,identity,disabled=False):
        self.guard=threading.Lock()
        self.pool={}
        self.volume=0
        self.bucket=None
        self.notices=[]
        if disabled:return
        try:
            key=sha(json.dumps(['opengl3',identity,machine()],sort_keys=True).encode())
            loc=LAB/'录制辅助/本机缓存'/key
            assert loc.resolve()==loc and loc.is_relative_to(LAB) and not loc.is_relative_to(GAME)
            self.bucket=loc
            self._restore()
        except Exception as ex:
            self.bucket=None
            self.pool.clear()
            self.volume=0
            self.notices.append('Cache off: '+type(ex).__name__)
    def _restore(self):
        for key,p in walk(self.bucket):
            if self.volume+p.stat().st_size>MAX or len(self.pool)>=256:break
            stamp=p.with_suffix('.sha256')
            if not stamp.is_file() or stamp.stat().st_size!=64:continue
            pin=regular(stamp,self.bucket).read_text('ascii')
            if pin!=digest(p):continue
            self.pool[key]=(p,pin)
            self.volume+=p.stat().st_size
    def prepare(self,out):
        # Snapshot a list, not a shared data handle. A driver can rewrite or
        # discard any of its files without modifying another recording.
        with self.guard:specs=dict(self.pool)
        count=total=0
        target=out/PROFILE/'shader_cache'
        assert not target.exists() and target.resolve()==target and target.is_relative_to(LAB/'并发录制')
        for key,(path,pin) in specs.items():
            try:
                data=regular(path,self.bucket).read_bytes()
                if sha(data)!=pin:continue
                safe_write(target/key,data)
                count+=1
                total+=len(data)
            except Exception as ex:self.notice(ex)
        return {'programs':count,'bytes':total}
    def notice(self,exc):
        with self.guard:
            if len(self.notices)<8:self.notices.append(type(exc).__name__)
    def learn(self,out,remove=True):
        source=out/PROFILE/'shader_cache'
        assert source.is_relative_to(LAB/'并发录制') and out.resolve(True)==out
        count=released=0
        if not self.bucket:return {'new':0,'released':0}
        try:
            for key,path in walk(source):
                data=regular(path,source).read_bytes()
                pin=sha(data)
                dest=self.bucket/key
                with self.guard:
                    if key not in self.pool and self.volume+len(data)<=MAX and len(self.pool)<256:
                        # An incomplete or damaged existing entry is ignored.
                        if dest.exists() or dest.with_suffix('.sha256').exists():continue
                        safe_write(dest,data)
                        safe_write(dest.with_suffix('.sha256'),pin.encode('ascii'))
                        self.pool[key]=(dest,pin)
                        self.volume+=len(data)
                        count+=1
                    if key not in self.pool or self.pool[key][1]!=pin:continue
                if remove and digest(regular(dest,self.bucket))==pin and digest(regular(path,source))==pin:
                    path.unlink()
                    released+=len(data)
        except Exception as ex:self.notice(ex)
        return {'new':count,'released':released}
    def report(self):
        return {'enabled':self.bucket is not None,'programs':len(self.pool),'bytes':self.volume,'notices':self.notices}
