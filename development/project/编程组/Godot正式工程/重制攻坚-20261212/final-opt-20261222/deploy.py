"""The only runnable target is GAME. Refuse writes on upstream, unowned or live files."""
from paths import *
from build import prepare, overwrite_scratch
from qualify import refreshed
from integrate import native,override
import psutil,time

STATE=QA/'owned.json'
def idle():
    check_root()
    assert GAME.exists() and GAME.resolve()==GAME
    for proc in psutil.process_iter(['name','exe']):
        if (proc.info['name'] or '').casefold()!='wingless.exe':continue
        path=proc.info['exe']
        assert path and Path(path).resolve()!=GAME/'Wingless.exe','Target running'
def managed(name,raw):
    assert Path(name).name==name
    tracked=json.loads(STATE.read_bytes()) if STATE.exists() else {}
    path=GAME/name
    pin=sha(raw)
    if path.exists():
        assert path.resolve()==path and path.stat().st_nlink==1 and path.is_file()
        old=digest(path)
        expected=tracked.get(name)
        if name=='override.cfg' and not expected:
            expected=json.loads((QA/'unchanged.json').read_bytes())[name]
        assert old in (pin,expected),('external change',path)
        if old!=pin:
            tmp=path.with_name(path.name+'.assembling')
            if not tmp.exists():
                with tmp.open('xb') as out:
                    out.write(raw)
                    out.flush()
                    os.fsync(out.fileno())
            # Never truncate an interrupted or unrecognized candidate.
            # A brief read lock can prevent a Windows rename even while idle.
            for attempt in range(6):
                assert tmp.resolve()==tmp and tmp.stat().st_nlink==1
                assert digest(tmp)==pin and digest(path)==old
                try:
                    os.replace(tmp,path)
                    break
                except PermissionError:
                    if attempt==5:raise
                    time.sleep(.3*(attempt+1))
                    idle()
    else:
        assert name not in tracked
        safe_write(path,raw)
    assert digest(path)==pin
    tracked[name]=pin
    overwrite_scratch(STATE,json.dumps(tracked,ensure_ascii=False,indent=1).encode())
def deploy(expected_pin=None):
    idle()
    catalogs={}
    pk,header,src,new,tables,paths=prepare(False,catalogs)
    import scrolls,opening_art
    assert len(tables.get('paint',{}))==3635+len(scrolls.ready())+len(opening_art.ready()),'Full Godot image proof needed before deployment'
    full=src|new
    removed={k:v for k,v in src.items() if k.startswith('portrait-reuse/') and k.endswith('.png')}
    assert len(removed)==97
    for n,payload in removed.items():
        key=Path(n).stem
        row=tables['art'][key]
        assert row[8]==2 and row[0]==len(payload) and key==sha(payload)
        assert digest((GAME/paths[key]).with_suffix('.wfi' if len(row)==10 else '.webp'))==row[5]
        del full[n]
    import extra_tables
    packed_graphs={k:sha(full.pop(k)) for k in extra_tables.embedded(src)}
    targets=pk.verify_refs(full)
    compiled=pk.encode(header,full)
    assert pk.parse(compiled)==full
    if expected_pin is not None:
        assert sha(compiled)==expected_pin, 'Rebuilt package differs from the tested release'
    proof={'base':PIN,'pack':sha(compiled),'size':len(compiled),'members':len(full),'references':targets,
           'tables':{k:len(v) for k,v in tables.items()},'removed_mapped':{k:sha(v) for k,v in removed.items()},
           'inputs':{k:sha(v) for k,v in new.items()},'witness':refreshed(src,new)[1]}
    proof['catalogs']=catalogs
    proof['np_graphs']=packed_graphs
    exe=GAME/'Wingless.exe'
    assert digest(exe)=='d34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562'
    idle()
    managed('WinglessRaster.dll',native().read_bytes())
    managed(PCK,compiled)
    managed('override.cfg',override())
    overwrite_scratch(QA/'assembly.json',json.dumps(proof,ensure_ascii=False,indent=1).encode())
    from take_evidence import publish_identity
    publish_identity(proof,json.loads(STATE.read_bytes()))
    print({k:v for k,v in proof.items() if k not in ('inputs','witness','removed_mapped','catalogs','np_graphs')})
if __name__=='__main__':deploy()
