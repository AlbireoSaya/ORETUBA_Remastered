"""Staged export with byte-for-byte comparison of all original assets and unchanged data."""
from preserve import *
def eligible(label):
    assert re.fullmatch(r'[a-z0-9_-]+',label)
    q=U/label
    result=read(q/'result.json')
    assert result['source_unchanged'] and result['after']==project_source(COMBO) and not result['errors']
    status=result['terminal']
    assert status['desktop_closed'] and status['cleanup_ok'] and status['returncode']==0
    assert read(q/'actual.json')['overlay']==read(U/'overlay.json') and 'trial' not in read(U/'overlay.json')
    return result['after']
def inspect_pack(label,test):
    tested=eligible(test)
    assert eligible(label)==tested and '--export-pack' in read(U/label/'actual.json')['cmd']
    assert physical(NEXT) and sha(BASE_PACK)==PACK_PIN and NEXT.stat().st_nlink==1
    guard.PROJECT=COMBO
    guard.verify_pack(NEXT,tested)
    packed=guard.inventory(NEXT)
    current=guard.inventory(BASE_PACK)
    assert not set(current)-set(packed)
    assert not any(path.endswith(('.blob','.py','.gd','.exe','.assets','.md','.csv')) or path.startswith('/') or '://' in path or '..' in path for path in packed)
    sound={}
    scripts={}
    for k,h in tested.items():
        if k.endswith('.gd'):scripts[k]=packed[k+'c']['sha256']
        if k.endswith('.json'):
            assert packed[k]['sha256']==h
            raw=(COMBO/k).read_bytes()
            assert all(tag not in raw for tag in (b'file://',b'../',b'Wingless-FullMotion-',b'X:/',b'X:\\'))
        if k.endswith(('.ogg','.wav','.png','.otf')):
            meta=(COMBO/(k+'.import')).read_text('utf8')
            path=re.search('path="res://([^"]+)"',meta)[1]
            assert packed[path]==current[path] and packed[path]['sha256']==sha(COMBO/path),k
            assert k+'.import'in packed
            if k.endswith(('.ogg','.wav')):
                if k.endswith('.ogg'):assert 'loop=false'in meta
                else:assert all(q in meta for q in ('edit/trim=false','edit/normalize=false','edit/loop_mode=0','compress/mode=0'))
                sound[k]=path
    assert len(sound)==34
    assert {k for k in packed if k.endswith('.json')}=={k for k in tested if k.endswith('.json')}
    new=set(packed)-set(current)
    changed={k for k in current if current[k]!=packed[k]}
    assert all('speech' in k or k=='motion/faces/joins.json' for k in new),new
    for k in current:
        if not (k.endswith(('.gdc','.gdshader','.gdshaderinc','.remap')) or k.startswith('.godot/') or k=='project.binary' or k in EXTRA):assert k not in changed,k
    other={k for k,v in read(U/'baseline.json')['inputs'].items() if tested[k]!=v}
    assert (ALLOWED&set(read(U/'baseline.json')['inputs']))<=other<=ALLOWED|EXTRA
    report={'tag':label,'test':test,'pack':sha(NEXT),'bytes':NEXT.stat().st_size,'prior':PACK_PIN,'previous_bytes':BASE_PACK.stat().st_size,
        'bytes_added':NEXT.stat().st_size-BASE_PACK.stat().st_size,'assets':ASSET_PIN,'exe':sha(WIN/'AsukaMotion.exe'),
        'source':tested,'original_entries':len(current),'entries':len(packed),'unchanged':len(current)-len(changed),
        'new':sorted(new),'changed':sorted(changed),'audio':sound,'scripts':scripts,'backup':verify()['sha256'],'supplements':supplement_pins()}
    dump(U/label/'inventory.json',packed)
    dump(U/label/'staged.json',report)
    print('Staged',report['pack'],report['bytes'],'delta',report['bytes_added'],'entries',report['entries'],'changed',report['changed'])
def build(label,test):
    assert label==PACKAGE_GROUP
    if PACKAGE_GROUP in ('build02','build03','build04'):
        from cohort import CLASS,FIRST,STAGE,delta
        assert test=='lock'+PACKAGE_GROUP[-2:] and sha(U/'build01/staged.json')==STAGE
        assert sha(U/'Windows/AsukaMotion.pck')==FIRST
        if PACKAGE_GROUP=='build04':
            from patch04 import sources
            sources(eligible(test))
        elif PACKAGE_GROUP=='build03':
            from eye_release import source_delta,approved_plan
            source_delta(eligible(test),approved_plan()['approved'])
        else:
            delta(read(U/'build01/staged.json')['source'],eligible(test),CLASS)
        assert NEXT.parent.resolve()==NEXT.parent
        NEXT.parent.mkdir(exist_ok=True)
        asset=NEXT.parent/'AsukaMotion.assets'
        assert asset.resolve()==asset
        if not asset.exists():os.link(U/'Windows/AsukaMotion.assets',asset)
        assert asset.samefile(U/'Windows/AsukaMotion.assets')
    assert not NEXT.exists() and not list(NEXT.parent.glob('*.exe')) and guard.app_idle()
    prior=verify()
    assert baseline()==prior['files']
    src=eligible(test)
    assert all(k+'.uid'in src for k in src if k.endswith(('.gd','.gdshader','.gdshaderinc')))
    assert not read(U/test/'probe.json')['errors']
    dispatch(label,'build')
    inspect_pack(label,test)
    if PACKAGE_GROUP in ('build02','build03','build04'):
        from cohort import connect
        proof=connect(read(U/label/'staged.json'))
        print('Differential verification',list(proof['third_update' if PACKAGE_GROUP=='build04' else 'second_update']['changed_compiled']) if PACKAGE_GROUP in ('build03','build04') else proof['compiled'])
if __name__=='__main__':
    assert len(sys.argv)==4 and sys.argv[1] in ['build','verify']
    (build if sys.argv[1]=='build' else inspect_pack)(sys.argv[2],sys.argv[3])

