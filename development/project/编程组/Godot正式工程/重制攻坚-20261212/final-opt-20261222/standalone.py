"""Start the actual EXE with no mount, command-line data path or test autoload."""
from host import *
from record import release
import ctypes as ct
from ctypes import wintypes as wt

def check(label):
    assert re.fullmatch('[a-z0-9_-]+',label)
    dst=QA/'windows'/label
    env=environment(dst)
    for key in list(env):
        if key.startswith(('WINGLESS_', 'J1_', 'WFO_', 'STORY_')) and key!='J1_OUT':env.pop(key)
    before=release()
    names={x.name for x in GAME.iterdir()}
    assert not {'private_probe.gd','private_mount.tscn','wingless_display_1440.pck'}&names
    cmd=[str(GAME/'Wingless.exe'),'--audio-driver','Dummy','--max-fps','60','--quit-after','1260',
         '--log-file',(dst/'engine.log').as_posix()]
    u=ct.windll.user32
    visit=ct.WINFUNCTYPE(wt.BOOL,wt.HWND,wt.LPARAM)
    u.EnumDesktopWindows.argtypes=[wt.HANDLE,visit,wt.LPARAM]
    u.GetWindowThreadProcessId.argtypes=[wt.HWND,ct.POINTER(wt.DWORD)]
    u.GetWindowTextW.argtypes=[wt.HWND,wt.LPWSTR,ct.c_int]
    u.IsWindowVisible.argtypes=[wt.HWND]
    u.GetClientRect.argtypes=[wt.HWND,ct.POINTER(wt.RECT)]
    stats={'package':before,'samples':0,'visible':0,'peak':0,'window':[]}
    @visit
    def inspect(w,pid):
        owner=wt.DWORD()
        u.GetWindowThreadProcessId(w,ct.byref(owner))
        if owner.value==pid and u.IsWindowVisible(w):
            xy=wt.RECT()
            title=ct.create_unicode_buffer(300)
            u.GetWindowTextW(w,title,300)
            if u.GetClientRect(w,ct.byref(xy)) and xy.right>300 and xy.bottom>200:
                item=[title.value,xy.right,xy.bottom]
                if item not in stats['window']:stats['window'].append(item)
                stats['visible']+=1
        return True
    def observe(s):
        stats['samples']+=1
        assert s['desktop_name'].startswith('d77_private_')
        u.EnumDesktopWindows(s['desktop_handle'],inspect,s['pid'])
        try:
            p=psutil.Process(s['pid'])
            stats['peak']=max(stats['peak'],p.memory_info().rss)
        except psutil.NoSuchProcess:pass
    with seat():
        ok=private(cmd,dst,env,timeout=72,observe=observe)
        assert before==release() and names=={x.name for x in GAME.iterdir()}
    log=(dst/'engine.log').read_text(encoding='utf8',errors='replace')
    stats['issues']=errors(dst)
    stats['ok']=ok and stats['visible']>=8 and not stats['issues'] and 'WinglessRaster is unavailable' not in log and 'WFO original raster' not in log
    save_json(dst/'result.json',stats)
    print(stats)
    assert stats['ok']
if __name__=='__main__':check(*sys.argv[1:])
