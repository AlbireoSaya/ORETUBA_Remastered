"""Windows read-only fingerprints for the frozen Wingless image index. Python 3.12+."""
from pathlib import Path
from collections import Counter, defaultdict
from contextlib import closing
import ctypes, ctypes.wintypes as wt
import hashlib, json, os, stat, struct, sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
R = Path('工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组')
L = R/'游戏资源库'
S = L/'六源运行库'
A = L/'美术'
X = R/'美术统一_超分'
F = Path('成品/我们没有翅膀 重制版')
D = F/'formal_data'
G = D/'gallery-catalog/index.json'
T = ROOT/'临时/Wingless-Assets-20261219/images'
KEYPIN = '77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'
K32 = ctypes.WinDLL('kernel32', use_last_error=True)
size_on_disk = K32.GetCompressedFileSizeW
size_on_disk.restype = wt.DWORD
size_on_disk.argtypes = (wt.LPCWSTR, ctypes.POINTER(wt.DWORD))
def disk_size(p):
    hi = wt.DWORD()
    ctypes.set_last_error(0)
    low = size_on_disk('\\\\?\\' + str(ROOT/p), ctypes.byref(hi))
    if low == 0xffffffff and ctypes.get_last_error():
        raise ctypes.WinError(ctypes.get_last_error())
    return low + (hi.value << 32)

def check(truth, detail):
    if not truth:
        raise ValueError(detail)

def load(p):
    return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def rows(p):
    with (ROOT/p).open(encoding='utf-8-sig') as h:
        for row in h:
            yield json.loads(row)
def compact(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(',',':'), sort_keys=True)
def sha(p):
    with (ROOT/p).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def write_rows(p, data):
    stage = p.with_suffix(p.suffix+'.tmp')
    with stage.open('w',encoding='utf-8',newline='\n') as h:
        for row in data:
            print(compact(row),file=h)
    if p.exists():
        check(sha(stage)==sha(p),('frozen output already exists',p))
        stage.unlink()
    else:
        stage.rename(p)

def meta(p):
    """Read PNG layout and hash ancillary metadata only. Never decode or render."""
    if p.suffix.lower()!='.png':
        return {'format':p.suffix.lower().lstrip('.')}
    with (ROOT/p).open('rb') as f:
        check(f.read(8) == b'\x89PNG\r\n\x1a\n',p)
        hdr = f.read(8);check(hdr==b'\0\0\0\rIHDR',p)
        w,h,depth,mode,comp,filt,interlace = struct.unpack('>IIBBBBB',f.read(13))
        f.seek(4,1)
        desc={'format':'png','width':w,'height':h,'depth':depth,'png_type':mode,'interlace':interlace}
        side = hashlib.sha256()
        chunks = []
        while True:
            n,tag = struct.unpack('>I4s',f.read(8))
            if tag == b'IDAT':
                f.seek(n+4,1)
            elif tag == b'IEND':
                check(n==0,p); f.seek(4,1); break
            else:
                chunks.append(tag.decode('ascii'))
                side.update(struct.pack('>I',n)+tag)
                while n:
                    data=f.read(min(n,65536));check(data,p);side.update(data);n-=len(data)
                f.seek(4,1)
        check(f.read(1)==b'',('PNG trailing bytes',p))
    desc['side_chunks']=chunks
    desc['side_sha256']=side.hexdigest()
    return desc

def stamp(st):
    return (f'{st.st_dev:016x}:{st.st_ino:032x}',st.st_size,st.st_mtime_ns,st.st_nlink,st.st_file_attributes)

class Reader:
    def __init__(self):
        self.cache={}
    def probe(self,p):
        check(not p.is_absolute() and '..' not in p.parts,p)
        st=(ROOT/p).lstat()
        check(st.st_ino and stat.S_ISREG(st.st_mode) and not st.st_file_attributes&stat.FILE_ATTRIBUTE_REPARSE_POINT,p)
        fid,length,mtime,links,attr=stamp(st)
        if fid not in self.cache:
            d=meta(p)
            d.update(sha256=sha(p),physical_id=fid,bytes=length,mtime_ns=mtime,
                     nlink=links,attributes=attr,compressed_size_api_bytes=disk_size(p))
            check(stamp((ROOT/p).lstat())==stamp(st),('changed',p))
            self.cache[fid]=d
        row=self.cache[fid]
        check((row['bytes'],row['mtime_ns'],row['nlink'],row['attributes'])==(length,mtime,links,attr),('link changed',p))
        return row

def key_sources():
    check(sha(G)==KEYPIN,G)
    for item in load(G)['pictures']:
        im=item['image']
        yield 'g:'+item['id'],D/im['file'],im['sha256'],im['size']
    for p in sorted((ROOT/X/'CG背景').glob('*.png')):
        yield 'h:'+p.stem.lower(),p.relative_to(ROOT),None,None
    for role in ('事件CG','背景'):
        for p in sorted((ROOT/A/'现行'/role).rglob('*.png')):
            rel=p.relative_to(ROOT)
            yield 'a:'+rel.as_posix(),rel,None,None
def build_keys(reader,out):
    result=[]
    for key,p,expected,size in key_sources():
        info=reader.probe(p)
        check(not expected or expected==info['sha256'],('gallery byte mismatch',key))
        check(not size or size==[info['width'],info['height']],('gallery dimensions mismatch',key))
        result.append(dict(key=key,path=p.as_posix(),**{k:info[k] for k in ('sha256','bytes','width','height')}))
    check(Counter(r['key'][0] for r in result)=={'g':1159,'h':1361,'a':1022},'key coverage')
    check(len(set(r['key'] for r in result))==3542,'key collisions')
    write_rows(out/'keys.jsonl',result)
    print('coverage',len(result),'hashes',len(set(r['sha256'] for r in result)),sha(out/'keys.jsonl'),flush=True)
    return result

if __name__=='__main__':
    T.mkdir(exist_ok=True,parents=True)
    reader=Reader()
    build_keys(reader,HERE)
    write_rows(T/'key-probes.jsonl',reader.cache.values())
