"""Bind the pinned private Windows guard to this task's E: workspace. No copies of media."""
import os,sys,types,json,importlib,hashlib
from pathlib import Path
Q=Path(__file__).resolve().parent
D=Q.parents[1]
ROOT=next(p for p in Q.parents if (p/'Galgame.md').is_file())
T=Path('E:/Wingless-Eyelids-20261222b')
W=T/'qa'
CACHE=W/'runtime'
R=D/'motion-20261220/regression'
P0='f61cef88f72b51373cf7bd7b14ffaad3a6be51e232466ce3bcecf31cb30ed06f'
SIDE='be9773230dd7cf4c7793a2a893de18d3e3d90daccc5f090e9bb1c73673c24e57'
SEAT='38af6836a85d95f4fe63be8756d1265444a0aed0d1c646bbce2a08360a2829ae'
if not (__debug__ and sys.dont_write_bytecode and sys.flags.isolated and os.name=='nt' and ROOT.drive.upper()=='X:'):
    raise SystemExit('Use python -B -I -X utf8 from X')
def exact(p,base=None):
    p=Path(p)
    if not (p.is_absolute() and '..' not in p.parts and (p.is_relative_to(ROOT) or p.is_relative_to(T)) and
            (base is None or p.is_relative_to(base)) and p.resolve(strict=True)==p):
        raise ValueError('Linked or outside project '+str(p))
    return p
def digest(p):
    with exact(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def checked(p,pin):
    if digest(p)!=pin:raise ValueError('File mismatch '+str(p))
    return p
checked(R/'regress.py','555c6c9151b8fc5ceceaa2471b12710032444e0d4a0b554b5fb43aaaafda7422')
sys.path.insert(0,str(R))
import regress as base
from regress import need,sha,read,emit,PACK,ASSET,I,APP,USER
need(Path(base.__file__)==R/'regress.py','regression module')
base.WORK=W
base.exact=exact
base.SHARED=CACHE
for p in (T,W,CACHE,CACHE/'host',W/'temp',T/'release'):
    need(exact(p).is_dir(),p)
for k in ('TEMP','TMP','TMPDIR'):os.environ[k]=str(W/'temp')
def shared(filename,source,pin):
    dest=CACHE/'host'/filename
    if not os.path.lexists(dest):
        base.copy(checked(source,pin),dest,pin)
    need(not dest.samefile(source),'cross-volume copy expected')
    return checked(dest,pin)
def provision(pack):
    # A single, immutable binary set on E. All working hosts hardlink to that set.
    entries=read(checked(I/'base/root.json',base.PINS[I/'base/root.json']))
    for name,stat in entries.items():
        if name.endswith(('.exe','.dll','.gd','.pck')) and name!=PACK:
            need(Path(name).name==name,'basename')
            shared(name,APP/name,stat['sha256'])
    side=shared(ASSET,checked(APP/ASSET,SIDE),SIDE)
    if pack==APP/PACK:
        pack=shared(PACK,pack,P0)
    else:
        exact(pack,T/'release')
    return pack,side
def private_seat():
    # Keep the reviewed PID, process, input desktop, timeout, memory and shared-slot checks unchanged.
    src=checked(base.SEAT,SEAT).read_text('utf8')
    need(src.count('== "X:"')==2 and src.count('Expected an unlinked X directory')==1,'seat path guards changed')
    src=src.replace('== "X:"','== "E:"').replace('Expected an unlinked X directory','Expected an unlinked E directory')
    src=src.replace('TEMP & TMP on X first','TEMP & TMP on E first')
    # Only this explicitly authorized QA host is eligible as an external cwd.
    launcher=checked(ROOT/'工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/工具/r_private_desktop_process.py',
                     '2083c726b4a94943d88bc41d4825225c4e7a65915b884a3e2d60baae37419426')
    entry="terminal = launch['run_private_observed'](cmd,host,env,timeout=timeout,observer=observe,poll_interval=.05)"
    need(src.count(entry)==1,'launcher drift')
    src=src.replace(entry,"""private_run=launch['run_private_observed']
        resolve=private_run.__globals__['_resolve_workspace_cwd']
        require(Path(resolve.__code__.co_filename)==LAUNCH_FILE and host.parent==output.parent and host.name=='host','unrecognized runtime host')
        resolve.__globals__['_D_TASK_ROOT']=AUTH_QA
        require(resolve(host,(host,))[1]==host,'unexpected external cwd')
        terminal=private_run(cmd,host,env,allowed_cwd_roots=(host,),timeout=timeout,observer=observe,poll_interval=.05)""")
    seat=types.ModuleType('wingless_e_seat')
    seat.__file__=str(base.SEAT)
    seat.LAUNCH_FILE=launcher
    seat.AUTH_QA=W
    exec(compile(src,str(base.SEAT),'exec'),seat.__dict__)
    need(seat.confined.__defaults__==(I,),'guard root changed')
    seat.confined.__defaults__=(W,)
    return seat
if __name__=='__main__':
    import shutil
    need(shutil.disk_usage(W).free>2_000_000_000,'E space')
    pack,side=provision(APP/PACK)
    seat=private_seat()
    assert seat.confined(W/'temp')==W/'temp'
    for outside in [ROOT,T,T/'release',APP]:
        try:seat.confined(outside)
        except RuntimeError:continue
        raise ValueError('Expected rejection '+str(outside))
    print('E binary cache',sum(p.stat().st_size for p in (CACHE/'host').iterdir()),'bytes',digest(pack),digest(side))
