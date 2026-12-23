"""One portable UTF-8 ZIP64 of the approved game tree, verified without extraction."""
from paths import *
from deploy import idle
from remake_release import AFTER, TITLE
from take_evidence import load, regular
import zipfile, time
from collections import Counter

AUDIT=QA/'audit'/'remakefinal'
OUTPUT=LAB/(GAME.name+'.zip')
PART=LAB/(OUTPUT.name+'.part')
RECEIPT=AUDIT/'zip.json'
STORED={'.wfi','.mp4','.png','.jpg','.webp','.zst','.wfc','.gz','.assets'}
PREFIX=GAME.name+'/'

def manifest():
    idle()
    report=load(regular(AUDIT/'report.json',QA))
    path=regular(AUDIT/'files.json',QA)
    assert report['manifest']==digest(path) and report['pack']==AFTER
    wanted=load(path)
    assert wanted[PCK][1]==AFTER and len(wanted)==report['release_files']==7473
    assert sum(v[0] for v in wanted.values())==report['release_bytes']
    assert all(name in wanted for name in ('Wingless.exe',PCK,'Navel.mp4','override.cfg',TITLE))
    assert len(set(key.casefold() for key in wanted))==len(wanted)
    for k in wanted:
        assert Path(k).as_posix()==k and not Path(k).is_absolute() and not ('..' in Path(k).parts or ':' in k)
        assert not k.startswith(('VoicePatch/','private_','formal-saves','核验/'))
        assert not k.endswith(('.assembling','.tmp','.log'))
    return wanted,report

def same_files(wanted):
    def fail(error):raise error
    seen=set()
    for folder,dirs,files in os.walk(GAME,onerror=fail):
        for fname in dirs+files:
            path=Path(folder)/fname
            mode=path.lstat()
            assert not (mode.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT),path
            if stat.S_ISDIR(mode.st_mode):continue
            assert stat.S_ISREG(mode.st_mode) and mode.st_nlink==1,path
            key=path.relative_to(GAME).as_posix()
            assert key in wanted and mode.st_size==wanted[key][0],key
            seen.add(key)
    assert seen==set(wanted)

def pack(wanted):
    assert OUTPUT.parent==PART.parent==LAB.resolve(strict=True) and not OUTPUT.exists() and not PART.exists()
    assert shutil.disk_usage(LAB).free>sum(v[0] for v in wanted.values())+512*1024**2
    same_files(wanted)
    total=0
    tick=time.monotonic()
    with PART.open('xb') as raw:
        with zipfile.ZipFile(raw,'w',allowZip64=True) as z:
            for i,key in enumerate(sorted(wanted,key=lambda k:('/' in k,k.casefold())),1):
                count,pin=wanted[key]
                path=GAME/key
                entry=zipfile.ZipInfo.from_file(path,PREFIX+key)
                assert entry.file_size==count
                if path.suffix.lower() not in STORED:
                    entry.compress_type=zipfile.ZIP_DEFLATED
                    entry.compress_level=4 if path.suffix=='.wdb' else 7
                h=hashlib.sha256()
                with path.open('rb') as fin,z.open(entry,'w') as fout:
                    while block:=fin.read(1024*1024):
                        h.update(block)
                        fout.write(block)
                assert entry.file_size==count and h.hexdigest()==pin,key
                total+=count
                if time.monotonic()-tick>14:
                    print('ZIP',i,total,'=>',raw.tell(),flush=True)
                    tick=time.monotonic()
        raw.flush()
        os.fsync(raw.fileno())
    print('All input files matched.',len(wanted),PART.stat().st_size,flush=True)

def inspect(path,wanted,report):
    assert path in (PART,OUTPUT) and path.resolve(strict=True)==path and path.stat().st_nlink==1
    # Read every stream to EOF, exercising Deflate and validating CRC32 as
    # well as the SHA-256 from the independent deployed-file audit.
    kinds=Counter()
    expected={PREFIX+key for key in wanted}
    with zipfile.ZipFile(path,'r',allowZip64=True) as z:
        assert z.start_dir>0xffffffff and len(z.infolist())==len(expected) and set(z.namelist())==expected
        for i,item in enumerate(z.infolist(),1):
            assert item.filename.startswith(PREFIX) and not item.is_dir()
            assert (item.flag_bits & 0x801)==0x800 and item.compress_type in (0,8)
            key=item.filename[len(PREFIX):]
            length,pin=wanted[key]
            assert item.file_size==length
            with z.open(item) as stream:
                assert hashlib.file_digest(stream,'sha256').hexdigest()==pin,key
            kinds[str(item.compress_type)]+=1
            if i%2500==0:print('Verified',i,flush=True)
    return dict(filename=OUTPUT.name,archive_sha256=digest(path),archive_bytes=path.stat().st_size,
                content_bytes=report['release_bytes'],pack=AFTER,manifest=report['manifest'],
                files=len(wanted),matched_sha256=len(wanted),crc_checked=len(wanted),methods=dict(kinds),
                zip64=True,utf8=True,root=PREFIX)

def publish(action):
    lower_priority()
    wanted,report=manifest()
    if action=='check':
        result=inspect(OUTPUT,wanted,report)
        assert result==load(regular(RECEIPT,QA))
    else:
        assert not OUTPUT.exists() and not RECEIPT.exists()
        if action=='create':pack(wanted)
        elif action!='resume':raise ValueError(action)
        result=inspect(PART,wanted,report)
        # The final filename appears only after validation, without another
        # copy, second directory or unverified, partly written release.
        assert os.name=='nt' and not OUTPUT.exists()
        PART.rename(OUTPUT)
        save_json(RECEIPT,result)
    print(json.dumps(result,ensure_ascii=False),flush=True)
if __name__=='__main__':publish(*sys.argv[1:])
