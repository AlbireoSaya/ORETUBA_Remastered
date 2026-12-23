"""Transparent compression limited to new, regular, single-link integration JSON."""
import argparse,ctypes,hashlib,json,os,re,stat,subprocess,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent
OUT=Path('E:/Wingless-LidFollow-20261222/integration')
sizefn=ctypes.windll.kernel32.GetCompressedFileSizeW
sizefn.argtypes=[ctypes.c_wchar_p,ctypes.POINTER(ctypes.c_ulong)]
sizefn.restype=ctypes.c_ulong
def size(q):
 n=int(sizefn(str(q),None))
 assert 0<n<0xffffffff
 return n
def digest(q):
 return hashlib.sha256(q.read_bytes()).hexdigest()
def proof(log):
 cwd=Path.cwd().resolve()
 assert cwd.drive.upper()=='X:' and cwd in ROOT.parents
 assert ROOT.name=='integration' and ROOT.parent.name=='lid-follow-20261222'
 assert ROOT.resolve()==ROOT and OUT.resolve()==OUT
 assert re.fullmatch('r[0-9]{2}',log)
 target=OUT/('ntfs-'+log+'.json')
 assert not target.exists()
 assert not subprocess.check_output(['git','ls-files','--',str(ROOT)])
 candidates=[]
 single=set()
 for q in sorted(ROOT.rglob('*.json')):
  s=q.lstat()
  if s.st_size<65536:continue
  assert q.resolve()==q and q.is_relative_to(ROOT)
  assert re.fullmatch(r'baseline.json|r\d\d/(delta|manifest).json|paired/r\d\d/(guides|edits).json',q.relative_to(ROOT).as_posix())
  assert stat.S_ISREG(s.st_mode) and not s.st_file_attributes&(stat.FILE_ATTRIBUTE_REPARSE_POINT|stat.FILE_ATTRIBUTE_SPARSE_FILE|stat.FILE_ATTRIBUTE_ENCRYPTED)
  if s.st_nlink!=1 or s.st_file_attributes&stat.FILE_ATTRIBUTE_COMPRESSED:continue
  assert (s.st_dev,s.st_ino) not in single
  single.add((s.st_dev,s.st_ino))
  identity=digest(q)
  if q.name=='delta.json':
   meta=json.loads((q.parent/'manifest.json').read_bytes())
   assert meta['delta_sha256']==identity and meta['version']==q.parent.name
  if q.name=='baseline.json':
   meta=json.loads((q.parent/'r01/manifest.json').read_bytes())
   assert meta['sources']['integration/baseline.json']==identity
  candidates.append((q,identity,s.st_size,size(q),s.st_ino))
 out=[]
 for q,identity,logical,prior,serial in candidates:
  s=q.lstat()
  assert (s.st_ino,s.st_nlink,s.st_size)==(serial,1,logical) and digest(q)==identity
  cmd=Path(os.environ['SystemRoot'])/'System32/compact.exe'
  subprocess.run([str(cmd),'/c','/q',str(q)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
  after=digest(q)
  s=q.lstat()
  assert s.st_nlink==1 and s.st_size==logical and s.st_ino==serial
  assert identity==after and s.st_file_attributes&stat.FILE_ATTRIBUTE_COMPRESSED
  out.append(dict(path=q.relative_to(ROOT).as_posix(),logical=logical,old=prior,new=size(q),before_sha256=identity,after_sha256=after))
 assert out
 with target.open('x',encoding='utf-8')as f:json.dump(out,f,indent=1,ensure_ascii=False)
 print('verified',len(out),'files. Logical',sum(e['logical']for e in out),'bytes')
 print('allocated before',sum(e['old']for e in out),'after',sum(e['new']for e in out),'bytes saved',sum(e['old']-e['new']for e in out))
 print(target,digest(target))
if __name__=='__main__':proof(sys.argv[1])
