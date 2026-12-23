"""Run the delivered shortcut, observe this panel and close it on its own desktop."""
from host import *
import ctypes as ct
import subprocess

def launch(out):
    u=ct.windll.user32
    u.FindWindowW.argtypes=(ct.c_wchar_p,ct.c_wchar_p)
    u.FindWindowW.restype=ct.c_void_p
    title='我们没有翅膀 重制版   ·   并发录制'
    cmd=LAB/'并发录制.cmd'
    assert not u.FindWindowW(None,title)
    before=time.time()
    p=subprocess.run([os.environ['COMSPEC'],'/d','/c',cmd.name],cwd=LAB,stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW,timeout=12)
    assert p.returncode==0,p.returncode
    for _ in range(200):
        handle=u.FindWindowW(None,title)
        if handle and u.IsWindowVisible(ct.c_void_p(handle)):break
        time.sleep(.08)
    else:raise AssertionError('Missing panel')
    pid=ct.c_uint32()
    hwnd=ct.c_void_p(handle)
    u.GetWindowThreadProcessId(hwnd,ct.byref(pid))
    panel=psutil.Process(pid.value)
    assert panel.create_time()>=before-1 and Path(panel.exe())==Path(sys.executable).with_name('pythonw.exe')
    assert str(HERE/'panel.py') in panel.cmdline()
    time.sleep(1.6)
    assert u.IsWindowVisible(hwnd)
    assert u.PostMessageW(hwnd,0x10,0,0)
    status=panel.wait(timeout=12)
    assert status in (None,0) and not u.FindWindowW(None,title)
    save_json(out/'launch.json',{'title':title,'shortcut':digest(cmd),'status':status,'visible':True,'closed':True})

def test(name):
    assert re.fullmatch('[a-z0-9_-]{1,40}',name)
    out=QA/'panel'/name
    env=environment(out)
    ok=private([sys.executable,'-B','-X','utf8',str(HERE/'kit_test.py'),'_run',str(out)],out,env,timeout=60)
    assert ok and (out/'launch.json').is_file()
    print(json.loads((out/'launch.json').read_bytes()))
if __name__=='__main__':
    if sys.argv[1]=='_run':launch(Path(sys.argv[2]))
    else:test(sys.argv[1])
