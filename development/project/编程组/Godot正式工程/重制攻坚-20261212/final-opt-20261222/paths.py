"""Pinned release, one external destination, small reproducible overlays."""
from pathlib import Path
import hashlib, json, os, sys, stat, shutil
HERE = Path(__file__).resolve().parent
ATTACK = HERE.parent
ROOT = next(x for x in HERE.parents if (x/'Galgame.md').is_file())
SRC = ROOT/'成品/我们没有翅膀 重制版'
LAB = Path('E:/Wingless-FinalOpt-20261222')
GAME = LAB/'我们没有翅膀 重制版'
QA = LAB/'核验'
TEMP = ROOT/'临时/Wingless-FinalOpt-20261222'
PCK = 'Wingless.pck'
PIN = '146d1e4b582df0f7c179c11d9b1e51a419574ea29c1657e45c665f3767477be8'
IMAGE_ROOTS = ('formal_data/image-library/objects/','formal_data/gallery-catalog/objects/')
if not __debug__:
    raise SystemExit("Run without -O")
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def digest(p):
    with p.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()
def check_root():
    assert LAB.is_dir() and LAB.resolve()==LAB and SRC.resolve()==SRC
    for r in (GAME,QA):
        assert r.resolve()==r and r.parent==LAB
    assert digest(SRC/PCK)==PIN, "Live source changed"
    QA.mkdir(exist_ok=True)
def pck():
    sys.path.insert(0,str(ATTACK/'ui-r40/release'))
    import pck40
    raw=(SRC/PCK).read_bytes()
    assert sha(raw)==PIN
    return pck40,raw[:112],pck40.parse(raw)
def source_list():
    result={}
    for root,dirs,files in os.walk(SRC):
        for item in dirs+files:
            x=Path(root)/item
            meta=x.lstat()
            if meta.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise ValueError(x)
            if stat.S_ISREG(meta.st_mode):
                result[x.relative_to(SRC).as_posix()]=meta.st_size
    return dict(sorted(result.items()))
def safe_write(out,data):
    assert out.is_relative_to(LAB) and '..' not in out.parts and LAB.resolve()==LAB
    parent=next(x for x in out.parents if x.exists())
    assert parent.resolve(strict=True)==parent
    out.parent.mkdir(parents=True,exist_ok=True)
    assert out.parent.resolve(strict=True)==out.parent and out.resolve()==out, out
    if out.is_file():
        assert out.read_bytes()==data, out
        return
    tmp=out.with_name(out.name+'.assembling')
    with tmp.open('xb') as f:
        f.write(data)
    tmp.rename(out)
def save_json(path,content):
    safe_write(path,json.dumps(content,ensure_ascii=False,indent=1).encode('utf-8'))
def lower_priority():
    import psutil
    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
