"""Stage one data pack, never an executable. Verify all dynamic dependencies against the tested files."""
from compose import *
from seat import guard
from archive import verify
PACK=T/'Windows/AsukaMotion.pck'
RAW=T/'Windows/AsukaMotion.assets'

def baseline(label):
    assert re.fullmatch('[a-z0-9][-a-z0-9_]{0,48}',label)
    run=T/label
    result=read(run/'result.json')
    terminal=result['terminal']
    assert terminal['returncode']==0 and terminal['desktop_closed'] and terminal['cleanup_ok']
    assert result['source_unchanged'] and not result['errors'] and not read(run/'probe.json')['errors']
    assert result['after']==guard.source() and read(run/'combined.json')==read(T/'composition.json')
    assert 'archive' in read(run/'actual.json')['case'].split(',')
    return result['after']

def before(label):
    tested=baseline(label)
    verify_base()
    assert guard.app_idle() and not PACK.exists()
    assert physical(RAW) and RAW.stat().st_nlink==1 and sha(RAW)==read(T/'active-assets.json')['sha256']
    assert not list(RAW.parent.glob('*.exe')) and read(T/'active-assets.json')['identity']==read(T/'composition.json')['archive']
    assert all(k+'.uid' in tested for k in tested if k.endswith(('.gd','.gdshader','.gdshaderinc')))
    assert all(k+'.import' in tested for k in tested if k.endswith(('.png','.ogg','.wav','.otf')))
    assert shutil.disk_usage(T).free>2**30

def check(label,reference):
    tested=baseline(reference)
    result=read(T/label/'result.json')
    assert result['source_unchanged'] and not result['errors'] and result['after']==tested
    assert physical(PACK) and PACK.stat().st_nlink==1 and guard.app_idle()
    guard.verify_pack(PACK,tested)
    inv=guard.inventory(PACK)
    assert not any(x.endswith(('.blob','.py','.gd','.exe','.assets','.md','.csv')) or 'dev-inputs' in x or '://' in x for x in inv)
    assert sorted(x for x in inv if x.endswith('.json'))==sorted(x for x in tested if x.endswith('.json'))
    sounds={}
    data={}
    for k,h in tested.items():
        if k.endswith('.json'):
            assert inv[k]['sha256']==h
            b=(PROJ/k).read_bytes()
            for bad in (b'X:\\',b'X:/',b'file://',b'../',b'Wingless-FullMotion-'):assert bad not in b,(k,bad)
            data[k]=h
        if k.endswith(('.ogg','.wav')):
            meta=(PROJ/(k+'.import')).read_text('utf8')
            path=re.search(r'path="res://([^"]+)"',meta)[1]
            if k.endswith('.ogg'):assert 'loop=false' in meta
            else:assert all(q in meta for q in ('edit/trim=false','edit/normalize=false','edit/loop_mode=0','compress/mode=0'))
            assert inv[path]['sha256']==sha(PROJ/path) and k+'.import' in inv,k
            sounds[k]=path
    voices=read(PROJ/'motion/voices/index.json')
    assert len(voices)==len(sounds)==34
    for entry in voices.values():
        assert entry['audio'].removeprefix('res://') in sounds and entry['curve'].removeprefix('res://') in data
    assert verify(RAW,read(PROJ/'motion/asset_map.json'))==read(T/'active-assets.json')['png_files']
    old=WIN/'AsukaMotion.pck'
    original=guard.inventory(old)
    report=dict(label=label,reference=reference,composition=sha(T/'composition.json'),baseline=sha(BASE),
        archive=read(T/'active-assets.json'),exe=sha(WIN/'AsukaMotion.exe'),pack=sha(PACK),size=PACK.stat().st_size,
        old=sha(old),old_size=old.stat().st_size,delta=PACK.stat().st_size-old.stat().st_size,
        sounds=sounds,json=data,source=tested,entries=len(inv),original_count=len(original),
        original_unchanged=sum(1 for k,v in original.items() if inv.get(k)==v))
    dump(T/label/'inventory.json',inv)
    dump(T/label/'candidate.json',report)
    print('staged',report['pack'],report['size'],'entries',len(inv),'json',len(data),'voices',len(sounds))
if __name__=='__main__':check(sys.argv[1],sys.argv[2])

