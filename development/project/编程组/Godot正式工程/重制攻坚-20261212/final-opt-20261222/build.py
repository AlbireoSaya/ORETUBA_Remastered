"""Build a source-only QA overlay, then a single self-contained final PCK."""
from paths import *
from overlay import runtime_files
from compression import zstd
import re

def raw_exceptions(src):
    # Two old, independently pinned OT camera validators require actual PNG bytes.
    pinned=set()
    for leaf in ('ot_named_camera_preview','ot_zz04_picture'):
        pinned.update(re.findall('[a-f0-9]{64}',src['formal/'+leaf+'.gd'].decode()))
    return pinned

def indices(src,partial=False):
    def read(k):return json.loads((QA/(k+'.json')).read_bytes())
    docs=read('bank')
    voice=read('voices')
    original=raw_exceptions(src)
    kept=set(read('keep-pixels')) if (QA/'keep-pixels.json').exists() else set()
    voices={Path(k).stem:[r['encoded'],r['sha'],r['frames'],r['rate']] for k,r in voice.items() if 'sha'in r and k not in kept}
    art=dict(json.loads(t)for t in (QA/'art.ndjson').read_bytes().splitlines() if t.endswith(b']]')) if partial else read('art')
    if not partial:
        art.update(read('donors'))
    out={}
    files={}
    import bandpack
    bands={} if partial else bandpack.approved()
    ready={Path(j).stem for j in art}
    for k,row in sorted(art.items()):
        key=Path(k).stem
        assert key not in out
        if key in original or k in kept:continue
        if row[6] and row[6] not in ready:
            if partial:continue
            raise ValueError('dangling image')
        area=2 if k.startswith('formal_data/portrait-reuse/') else int(k.startswith(IMAGE_ROOTS[1]))
        out[key]=row+[area]
        if k in bands:
            length,wire,w,h,count=bands[k]
            assert bandpack.candidate(k,row)==(w,h) and 2<=count<=8
            out[key][4:6]=[length,wire]
            out[key].append([w,h,count])
        files[key]=k
    assert bands.keys()<=set(files.values())
    if not partial:
        import scrolls, opening_art
        for k,row in sorted([*scrolls.ready().items(),*opening_art.ready().items()]):
            key=Path(k).stem
            assert key not in original and key not in out and k not in kept
            out[key]=row
            files[key]=k
    for key,row in out.items():
        if row[6]:
            assert row[6] in out and not out[row[6]][6] and out[row[6]][8]==row[8],(key,row[6])
    import mix_pcm
    projected=mix_pcm.approved()
    waves={}
    for k,row in read('waves').items():
        ident=Path(k).stem
        assert ident not in voices and k=='formal_data/media/'+ident[:2]+'/'+ident+'.wav'
        with (SRC/k).open('rb') as f:
            header=f.read(44)
        waves[ident]=row+[header.hex()]
        if k in projected:
            physical=projected[k]
            assert row[5]==32 and len(physical)==5 and 44+2*row[3]*row[6]==physical[2]
            waves[ident][1:3]=physical[:2]
            waves[ident].extend(physical[2:])
    assert len(projected)==sum(len(row)==11 for row in waves.values())
    streams=read('archive')
    for k,row in streams.items():
        if k in docs:
            assert not docs[k][6] and docs[k][:2]==row[:2]
            docs[k][6]=1
    tables={'art':out,'voices':voices,'waves':waves,'documents':docs,'archive':streams}
    if not partial:
        from proof_art import use
        verified=use(out)
        if verified:tables['paint']=verified
    if (QA/'geometry-proof.json').is_file():
        proof=read('geometry-proof')
        assert proof['version']==PIN and proof['sha']==digest(GAME/'WinglessMotion.wdb')
        tables['geometry']=read('geometry')
        assert len(tables['geometry'])==proof['rows']
    import arrivals
    if not partial and arrivals.PROOF.is_file():
        tables['arrivals']=arrivals.index(out)
    updates={}
    pins={}
    for name,table in tables.items():
        raw=json.dumps(table,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
        blob=zstd.compress(raw,level=7)
        updates['fast/'+name+'.idx']=blob
        pins[name]=[len(blob),sha(blob),len(raw),len(table)]
    updates['fast/pins.gd']=('extends RefCounted\nconst TABLES := '+json.dumps(pins,separators=(',',':'))+'\n').encode()
    return updates,tables,files

def prepare(partial=False,certificates=None):
    pk,header,src=pck()
    new=runtime_files(src)
    blobs,tables,files=indices(src,partial)
    new.update(blobs)
    if any(len(row)==10 for row in tables['art'].values()):
        import bandpack
        bandpack.install(new)
        import siblings
        siblings.install(new,tables)
    from archive import install
    install(src,new)
    import motion
    motion.install(src,new)
    import formbank
    formbank.install(src,new)
    import portraits
    portraits.install(src,new)
    import hud
    hud.install(src,new)
    import filters
    filters.install(src,new)
    import books
    books.install(src,new)
    import side
    side.install(src,new)
    from audiodb import install as install_sound, PIN_PATH
    if PIN_PATH.is_file():install_sound(src,new)
    import prefetch
    prefetch.install(src,new)
    if 'paint' in tables:
        import proof_art
        proof_art.install(new)
        import checks
        checks.install(new)
    import prelude
    prelude.install(src,new)
    import score
    score.install(src,new)
    import routebank
    routebank.install(src,new)
    import flow
    flow.install(src,new)
    import literals
    literals.install(src,new)
    import extra_tables
    extra_tables.install(src,new)
    import menus
    menus.install(src,new)
    import focus
    focus.install(src,new)
    import grid
    grid.install(src,new)
    import launch
    launch.install(src,new)
    launch.add_initial_reads(new)
    import cue
    cue.install(src,new)
    import upcoming
    upcoming.install(src,new)
    import optional_views
    optional_views.install(src,new)
    import actions
    actions.install(src,new)
    # Capture hooks authenticate the final presentation source.
    from integrate import include
    include(src,new)
    import early_actor
    early_actor.install(new)
    import paper
    paper.install(new)
    import preshow
    preshow.install(src,new)
    # Seal dynamic CG against the merged readers, including the sound
    # bank routes added to fast/data.gd by the later integration passes.
    import expressions
    expressions.install(src,new)
    import dispatch
    dispatch.install(src,new)
    import trail
    trail.install(src,new)
    import snapshot
    snapshot.install(new)
    import registration
    registration.install(src,new)
    import stagerows
    stagerows.install(new)
    import backdrop
    backdrop.install(new)
    import drawers
    drawers.install(src,new)
    import automatic
    automatic.install(src,new)
    import entrance
    entrance.install(src,new)
    import treatments
    treatments.install(src,new)
    import lazy_titles
    lazy_titles.install(src,new)
    if 'arrivals' in tables:
        import arrivals
        arrivals.install(src,new)
    import mapguide
    mapguide.install(src,new)
    import curtain
    curtain.install(src,new)
    import remake
    remake.install(src,new)
    from qualify import refreshed, qualify_catalogs
    chain=qualify_catalogs(src,new)
    if certificates is not None:certificates.update(chain)
    witnesses,meta=refreshed(src,new)
    new.update(witnesses)
    expressions.check_contract(src|new)
    for k in ('formal/presentation.gd','formal/age_intermission.gd','formal/ui/h12_reading_note.gd','formal/np_r10_audio.gd'):
        assert sha(new[k]).encode() in new['fast/clock.gd'],k
    assert not set(blobs)&set(src)
    assert all(src.get(k)!=v for k,v in new.items())
    return pk,header,src,new,tables,files

def overwrite_scratch(path,data):
    assert path.resolve()==path and path.is_relative_to(QA) and not path.is_relative_to(GAME)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(data)

def probe(partial=False,inventory=False):
    check_root()
    pk,header,src,new,tables,files=prepare(partial)
    if inventory:
        from qualify import trace
        new.update(trace(src|new))
    wire=pk.encode(header,new)
    assert pk.parse(wire)==new
    overwrite_scratch(QA/'runtime.delta.pck',wire)
    data={'base':(SRC/PCK).as_posix(),'delta':(QA/'runtime.delta.pck').as_posix(),'overlay':sha(wire),
          'src':SRC.as_posix(),'game':GAME.as_posix(),'qa':QA.as_posix(),
          'scripts':sorted(k for k in new if k.endswith('.gd')),'files':files,'partial':partial,
          'tables':{k:len(v) for k,v in tables.items()}}
    overwrite_scratch(QA/'probe.json',json.dumps(data,ensure_ascii=False).encode())
    print('QA scripts and indices only',len(wire),data['tables'],data['overlay'])
    return data

if __name__=='__main__':probe('--partial' in sys.argv,'--trace' in sys.argv)
