"""One in-place publication after the signed-off candidate has been selected by its digest."""
from compose import *
from retain import verify
from seat import guard
from staging import PACK,RAW
from candidate import manifest

def manifest_rows(p):
    lines=p.read_text('utf8').splitlines()
    rows={k:h for h,k in (row.split('  ',1) for row in lines)}
    assert len(rows)==len(lines)
    return rows

def payload(base,allowed):
    files=manifest_rows(base/'运行清单.sha256')
    assert len(files)==allowed['sample_keys'] and hashlib.sha256(manifest(files)).hexdigest()==allowed['manifest']
    names={k[8:]:h for k,h in files.items() if k.startswith('project/')}
    win={k[8:]:h for k,h in files.items() if k.startswith('Windows/')}
    assert names==guard.source() and len(names)+len(win)==len(files)
    assert win['AsukaMotion.pck']==allowed['package']==sha(PACK)
    assert win['AsukaMotion.assets']==allowed['raw']==sha(RAW)
    assert set(win)=={'AsukaMotion.exe','AsukaMotion.pck','AsukaMotion.assets','Studio-OFL.txt','Godot-LICENSE.txt','Godot-COPYRIGHT.txt'}
    return names,win

def install(tag,audit):
    assert re.fullmatch('[a-z0-9_-]+',tag) and re.fullmatch('[0-9a-f]{64}',audit)
    assert 'issue/ISSUE-20261011-02-original-fidelity'==subprocess.check_output(['git','branch','--show-current'],cwd=R,creationflags=subprocess.CREATE_NO_WINDOW).decode().strip()
    assert subprocess.check_output(['git','rev-parse','--short=8','HEAD'],cwd=R,creationflags=subprocess.CREATE_NO_WINDOW).decode().strip()=='58438784'
    assert guard.app_idle()
    base=E/('候选-'+tag)
    review=base/'验证清单.sha256'
    assert base.resolve()==base and sha(review)==audit
    assert not (T/'installation.json').exists() and not (E/'冻结清单.sha256').exists()
    for key,h in manifest_rows(review).items():
        p=S/key
        assert physical(p) and p.resolve().is_relative_to(S) and sha(p)==h,key
    original=verify()
    for key,h in original['original'].items():assert sha(S/key)==h
    old=verify_base()
    record=read(base/'交付.json')
    assert record['tag']==tag and record['version']==sha(BASE)
    names,win=payload(base,record)
    movie=T/record['film']/'preview.mp4'
    target=E/'全量试演.mp4'
    assert sha(movie)==record['movie'] and not target.exists() and target.resolve()==target
    assert not (SRC/'motion').exists() and not (WIN/RAW.name).exists()
    assert all(k in old or k.startswith('motion/') for k in names)
    baseline={p.relative_to(SRC).as_posix() for p in SRC.rglob('*') if p.is_file() and '.godot' not in p.parts}
    assert baseline==old.keys()
    changes={k for k in old if old[k]!=names[k]}
    assert changes=={'main.tscn','export_presets.cfg'}
    stage=T/('prepare-'+tag)
    assert not stage.exists() and stage.resolve()==stage
    for k,h in names.items():
        if k not in changes and k in old:continue
        assert (PROJ/k).resolve().is_relative_to(PROJ)
        dest=stage/k
        assert dest.resolve().is_relative_to(stage)
        put(dest,(PROJ/k).read_bytes())
        assert sha(dest)==h
    for q in (PACK,RAW,WIN/PACK.name,movie,*[SRC/k for k in changes]):
        assert physical(q) and q.stat().st_nlink==1
    assert guard.app_idle() and verify_base()==old
    # Publish the immutable assets first. The predecessor PCK ignores the extra file.
    # Only the atomic replacement below activates the new Windows build.
    moved=[]
    try:
        (stage/'motion').rename(SRC/'motion')
        moved.append('motion')
        for key in ('export_presets.cfg','main.tscn'):
            assert sha(SRC/key)==old[key]
            os.replace(stage/key,SRC/key)
            moved.append(key)
        RAW.rename(WIN/RAW.name)
        moved.append('assets')
        assert guard.app_idle() and sha(WIN/PACK.name)==original['original']['Windows/AsukaMotion.pck']
        os.replace(PACK,WIN/PACK.name)
    except BaseException:
        # The PCK was not activated. Put only our own new files back into staging.
        from retain import SNAPSHOT
        if 'assets' in moved:(WIN/RAW.name).rename(RAW)
        for key in changes:
            if key in moved:
                assert sha(SRC/key)==names[key]
                put(stage/key,(SNAPSHOT/('project/'+key+'.txt')).read_bytes())
                os.replace(stage/key,SRC/key)
        if 'motion' in moved:
            assert (SRC/'motion').resolve()==SRC/'motion' and (stage/'motion').resolve()==stage/'motion'
            (SRC/'motion').rename(stage/'motion')
        raise
    guard.PROJECT=SRC
    assert guard.source()==names
    assert {q.name:sha(q) for q in WIN.iterdir()}==win
    movie.rename(target)
    assert sha(target)==record['movie']
    put(E/'冻结清单.sha256',(base/'运行清单.sha256').read_bytes())
    deployed=dict(candidate=record,verification=audit,original=original,inputs=names,windows=win,
                  changed=sorted(changes),added=sorted(names.keys()-old.keys()),movie=record['movie'])
    dump(T/'installation.json',deployed)
    dump(E/'部署.json',deployed)
    print('Verified installed',record['manifest'],record['package'],record['movie'])
if __name__=='__main__':install(sys.argv[1],sys.argv[2])

