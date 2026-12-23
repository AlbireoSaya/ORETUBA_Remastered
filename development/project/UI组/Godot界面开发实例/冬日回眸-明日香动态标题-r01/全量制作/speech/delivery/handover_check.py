"""Fault injection in toy files confined to a fresh, caller-owned temporary directory on X."""
from handover import *
import subprocess
import tempfile

def fixture(folder,resume=False):
    package=folder/'staged.bin'
    pack=folder/'installed.bin'
    old=b'old picture'
    new=b'new picture'
    entries=[(folder/k,prev,nxt) for k,prev,nxt in [
        ('script',b'old',b'new'),('uid',None,b'new id'),('index',b'base',b'next'),
        ('installation',None,b'receipt'),('freeze',None,b'manifest')]]
    if not resume:
        folder.mkdir()
        publish_new(old,pack)
        publish_new(new,package)
        for dst,prev,_ in entries:
            if prev is not None:publish_new(prev,dst)
    def go(fail=lambda _:None):
        return apply_update(folder/'journal',['fixture'],entries,pack,package,digest(old),digest(new),
                            lambda:None,lambda:None,lambda:None,fail)
    def verify(active):
        assert pack.read_bytes()==(new if active else old)
        assert not package.exists() if active else package.read_bytes()==new
        for target,prev,nxt in entries:
            assert (target.read_bytes() if target.exists() else None)==(nxt if active else prev)
    return go,verify

def main():
    base=Path(os.environ['TEMP'])
    assert base.resolve()==base and base.drive.upper()=='X:' and base.name=='exec-local'
    with tempfile.TemporaryDirectory(dir=base,prefix='toy-publish-') as name:
        root=Path(name)
        for n,point in enumerate([0,1,2,3,4,'validated','package']):
            go,verify=fixture(root/f'catch{n}')
            def stop(p):
                if p==point:raise KeyboardInterrupt
            try:go(stop)
            except KeyboardInterrupt:pass
            else:raise AssertionError('missing fault')
            verify(point=='package')
            go()
            verify(True)
            assert go()=='already-active'
            folder=root/f'exit{n}'
            proc=subprocess.run([sys.executable,'-B','-X','utf8',__file__,str(folder),str(point)],
                creationflags=subprocess.CREATE_NO_WINDOW)
            assert proc.returncode==77,proc.returncode
            go,verify=fixture(folder,True)
            go()
            verify(True)
        from unittest.mock import patch
        import handover
        folder=root/'full'
        go,verify=fixture(folder)
        def full(data,path):
            if path.name=='new-4':raise OSError(28,'disk full')
            publish_new(data,path)
        with patch.object(handover,'publish_new',full):
            try:go()
            except OSError as exc:assert exc.errno==28
            else:raise AssertionError('missing disk failure')
        verify(False)
        go()
        verify(True)
        folder=root/'foreign'
        go,verify=fixture(folder)
        publish_new(b'foreign',folder/'freeze')
        try:go()
        except AssertionError:pass
        else:raise AssertionError('existing file')
        assert (folder/'freeze').read_bytes()==b'foreign' and (folder/'script').read_bytes()==b'old'
        assert (folder/'installed.bin').read_bytes()==b'old picture'
        test=subprocess.run([sys.executable,'-O','-B','-X','utf8',str(Path(__file__).with_name('publish.py'))],
            creationflags=subprocess.CREATE_NO_WINDOW,capture_output=True)
        assert test.returncode and b'Run publication without -O' in test.stderr
        print('7 interrupts, 7 forced stops, retries, disk full, foreign freeze, optimized interpreter: OK')

if __name__=='__main__':
    if len(sys.argv)==1:main()
    else:
        folder=Path(sys.argv[1])
        base=Path(os.environ['TEMP'])
        assert base.resolve()==base and base.drive.upper()=='X:' and base.name=='exec-local'
        assert folder.resolve()==folder and folder.parent.parent==base and folder.parent.name.startswith('toy-publish-')
        go,_=fixture(folder)
        go(lambda p:os._exit(77) if str(p)==sys.argv[2] else None)

