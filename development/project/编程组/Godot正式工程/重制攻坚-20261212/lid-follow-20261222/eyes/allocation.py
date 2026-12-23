"""NTFS lossless compression of this work package's own new JSON only."""
from pathlib import Path
from hashlib import sha256
import ctypes,subprocess,os,re,json,stat,sys

def compress(first,last):
    g=Path(__file__).resolve().parent
    root=Path.cwd().resolve()
    assert root.drive.upper()=='X:' and root in g.parents and g.name=='eyes' and g.parent.name=='lid-follow-20261222'
    assert 1<=first<=last<=99
    fn=ctypes.windll.kernel32.GetCompressedFileSizeW;fn.argtypes=[ctypes.c_wchar_p,ctypes.POINTER(ctypes.c_ulong)];fn.restype=ctypes.c_ulong
    size=lambda p:int(fn(str(p),None))
    summary=[]
    folder=[g/f'r{i:02d}' for i in range(first,last+1)]
    tracked=subprocess.check_output(['git','ls-files','--',*[str(d) for d in folder]])
    assert not tracked
    for d in folder:
        assert d.is_dir() and d.resolve()==d and not d.lstat().st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT
        info=json.loads((d/'checks.json').read_bytes())
        assert info['revision']==d.name
        for name in ['guides','registration','edits']:
            q=d/(name+'.json')
            if not q.is_file():continue
            st=q.lstat()
            if st.st_size<65536:continue
            assert q.resolve()==q and stat.S_ISREG(st.st_mode) and st.st_nlink==1
            assert not st.st_file_attributes&(stat.FILE_ATTRIBUTE_REPARSE_POINT|stat.FILE_ATTRIBUTE_SPARSE_FILE|stat.FILE_ATTRIBUTE_ENCRYPTED)
            digest=sha256(q.read_bytes()).hexdigest()
            assert digest==info[name]
            old=size(q);assert 0<old<0xffffffff
            if not st.st_file_attributes&stat.FILE_ATTRIBUTE_COMPRESSED:
                exe=Path(os.environ['SystemRoot'])/'System32/compact.exe'
                subprocess.run([str(exe),'/c','/q',str(q)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
            new=size(q);assert 0<new<0xffffffff
            check=q.lstat()
            assert check.st_nlink==1 and check.st_file_attributes&stat.FILE_ATTRIBUTE_COMPRESSED
            after=sha256(q.read_bytes()).hexdigest()
            assert after==digest and st.st_size==check.st_size
            summary.append(dict(path=q.relative_to(g).as_posix(),length=st.st_size,old=old,new=new,sha256=digest,sha256_after=after))
    target=Path('E:/Wingless-LidFollow-20261222/eyes')/f'ntfs-{first:02d}-{last:02d}.json'
    with target.open('x',encoding='utf8') as f:json.dump(summary,f,ensure_ascii=False,indent=1)
    print(len(summary),'files, all nlink=1, all sha256 match')
    print('before',sum(r['old'] for r in summary),'after',sum(r['new'] for r in summary),'saved',sum(r['old']-r['new'] for r in summary))
if __name__=='__main__':compress(*map(int,sys.argv[1:]))
