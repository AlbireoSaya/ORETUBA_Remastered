"""WINGS-SPEECH-03 compositor. Hard-link only approved immutable assets into the task's private working directory."""
from review import *
COMBO=U/'combo'
PACKAGE_GROUP=os.environ.get('WINGS_SPEECH_CANDIDATE','build01')
if PACKAGE_GROUP not in ('build01','build02','build03','build04'):
    raise RuntimeError('Unknown private package')
NEXT=U/('Windows' if PACKAGE_GROUP=='build01' else 'Windows-'+PACKAGE_GROUP)/'AsukaMotion.pck'
ALLOWED={f'motion/{q}' for q in ['actors/slot.gd','actors/stage.gd','faces/face.gd','faces/portrait.gdshader','faces/speech.gd',
 'faces/speech.gdshaderinc','faces/speech.json','gateway/gallery.gd','gateway/sheet.gd']}
SIDE={'motion/faces/speech.gd.uid','motion/faces/speech.gdshaderinc.uid'}
EVENT={'motion/cg/paper.gdshader','motion/cg/index.json','motion/cg/surface.gd'}
EXTRA=EVENT|{'motion/faces/eyes.gdshaderinc','motion/faces/lids.json','motion/faces/joins.json','routes/eyes/lid.gdshader','motion/portraits/index.json','motion/gateway/catalogue.gd',
             'motion/faces/companion.gd','motion/actors/display.gdshader','actor/face/portrait.gdshader'}
SHARED={'.png','.wav','.ogg','.otf'}
previous=[]
def project_source(folder):
    return {p.relative_to(folder).as_posix():sha(p) for p in sorted(folder.rglob('*')) if p.is_file() and '.godot' not in p.parts}
def prepare():
    original=read(U/'baseline.json')['inputs']
    assert project_source(SRC)==original
    assert COMBO.resolve()==COMBO and SD.resolve()==SD
    inputs=project_source(SD/'project')
    assert ALLOWED<=inputs.keys()<=ALLOWED|EXTRA,(inputs.keys()^ALLOWED)
    for k in inputs:
        assert physical(SD/'project'/k)
    share=0
    for k,h in (original|inputs).items():
        src=(SD/'project' if k in inputs else SRC)/k
        assert sha(src)==h
        dest=COMBO/k
        assert dest.resolve()==dest and dest.is_relative_to(COMBO)
        if src.suffix in SHARED:
            assert k not in inputs
            dest.parent.mkdir(exist_ok=True,parents=True)
            if not dest.exists():os.link(src,dest)
            assert src.samefile(dest)
            share+=src.stat().st_size
        else:
            if dest.exists() and sha(dest)!=h:
                old=U/'history'/(sha(dest)+dest.suffix)
                if not old.exists():put(old,dest.read_bytes())
            put(dest,src.read_bytes())
    assert inputs==project_source(SD/'project')
    source=project_source(COMBO)
    assert (original|inputs).items()<=source.items()
    assert source.keys()-(original|inputs).keys()<=SIDE
    dump(U/'overlay.json',dict(original=sha(U/'baseline.json'),overlay=inputs,shared=share,raw=ASSET_PIN))
    print('overlay', {k:v[:10] for k,v in inputs.items()},'shared',share,flush=True)

def validate(mode):
    assert mode in ('sample','import','perf') and guard.app_idle()
    expected=read(U/'baseline.json')['inputs']
    assert base()==project_source(SRC)==expected
    src=guard.source()
    projected=expected|read(U/'overlay.json')['overlay']
    assert projected.items()<=src.items() and (src.keys()-projected.keys())<=SIDE
    if mode!='import':assert src.keys()-projected.keys()==SIDE
    guard.BASELINE={'project/'+k:v for k,v in src.items()}
    validate_base(mode)
    assert guard.app_idle()
def launch(cmd,cwd,env,**kw):
    d=Path(env['ASUKA_OUTPUT'])
    assert cwd==COMBO and cmd[1:3]==['--path',str(COMBO)] and '--audio-driver' in cmd and 'Dummy' in cmd
    assert d.parent==U and d.resolve()==d and 'WINGS_EDITOR_INPUTS' not in env
    cases=env['W14_CASES'].split(',')
    if 'target' in cases:
        pick=U/'selections'/(d.name+'.json')
        assert physical(pick) and pick.resolve()==pick
        keys=read(pick)
        valid={r['id'] for r in read(COMBO/'motion/catalog/index.json')['portraits'] if r['eligible']}
        assert keys and len(set(keys))==len(keys) and set(keys)<=valid
        put(d/'target.json',pick.read_bytes())
    if 'alllines' in cases:
        seq=U/'selections/all-lines.json'
        assert physical(seq) and sha(seq)=='f9c3dd9dd77fee2b9f7c37c2a9abaf5ac5ac2217d4e38acbb6d91d265ee44f3b'
        assert 'tracks' in cases and 'har' in cases
        put(d/'all-lines.json',seq.read_bytes())
    if 'intermediate' in cases:
        assert 'packed' in cases and 'landmarks' in cases
        reuse=[]
        refpack=sha(NEXT)
        refsource=project_source(COMBO)
        for name,count in [('blinkfinal',16),('blinkextra',169)]:
            ref=U/name
            assert read(ref/'pack-read.json')['sha256']==refpack
            assert read(ref/'result.json')['after']==refsource
            assert not read(ref/'probe.json')['errors'] and read(ref/'probe.json')['details']['naturaleyes']['ok']
            assert sha(ref/'target.json')==sha(U/'selections'/(name+'.json'))
            subset=read(ref/'target.json')
            assert len(subset)==count
            reuse.extend(subset)
        assert len(set(reuse))==185
        sub=d/'intermediate'
        sub.mkdir()
        dump(sub/'reuse.json',reuse)
    argv=list(cmd)
    at=COMBO
    if cases==['build']:
        assert argv[-1]=='--import' and not NEXT.exists() and NEXT.parent.resolve()==NEXT.parent
        assert not list(NEXT.parent.glob('*.exe')) and shutil.disk_usage(U).free>2**30
        argv[-1:]=['--export-pack','Windows Desktop',str(NEXT)]
    if 'packed' in cases:
        assert physical(NEXT) and NEXT.resolve()==NEXT and not list(NEXT.parent.glob('*.exe'))
        receipts=[p for p in U.glob('*/staged.json') if read(p).get('pack')==sha(NEXT)]
        assert len(receipts)==1 and read(receipts[0])['source']==guard.source()
        at=U/'pack-test'
        assert not list(at.iterdir())
        argv[1:3]=['--path',str(at),'--main-pack',str(NEXT)]
        dump(d/'pack-read.json',dict(sha256=sha(NEXT),empty=str(at),receipt=sha(receipts[0]),assets=sha(U/'Windows/AsukaMotion.assets')))
    if '--script' in cmd:
        assert cmd[cmd.index('--script')+1]==str(S/'工具/十四景采样.gd')
        argv[argv.index('--script')+1]=str(P/'tests/probe.gd' if 'legacy' in cases else SD/'tests/opening.gd')
        if 'navigation' in cases:
            from navigation import navigation
            assert {'legacy','smoke','controls'}<=set(cases)<={'legacy','smoke','controls','archive','packed','navigation'}
            argv[argv.index('--script')+1]=str(navigation(d))
        if 'latency' in cases:
            assert set(cases)=={'packed','latency'}
            sealed=E/'装载补测/latency-r2/tests'
            files=manifest_rows(E/'配套清单.sha256')
            for short in ['plan.json','probe.gd']:
                fixed=sealed/short
                assert files[fixed.relative_to(S).as_posix()]==sha(fixed)
            old_plan=read(sealed/'plan.json')
            assert Path(old_plan['helper']).resolve()==P/'tests/coverage.gd'
            argv[argv.index('--script')+1]=str(sealed/'probe.gd')
            dump(d/'reference.json',dict(files={name:sha(sealed/name)for name in ['plan.json','probe.gd']},
                base=sha(E/'装载补测/slow01/result.json')))
    assert guard.app_idle() and (U/'Windows/AsukaMotion.assets').samefile(BASE_ASSETS)
    helpers={p.relative_to(SD).as_posix():sha(p) for p in SD.glob('*/*') if p.parent.name in ['tests','delivery','gateway','bridge'] and p.is_file()}
    for area,active in [('stage',{'stagecheck','stageclock','stagebus','stagefringe','stagephase','stageblink'}),('event',{'event','stress'}),('eyes',{'landmarks','panelblink'}),('body',{'landmarks','changes','peaks','edges','fit','fit2','retire','expression','symbols','arch'})]:
        if set(cases)&active:
            for h in (SD/'inspection'/area).rglob('*.gd'):helpers[h.relative_to(SD).as_posix()]=sha(h)
    if 'menu' in cases:helpers['inspection/menu/menu_probe.gd']=sha(SD/'inspection/menu/menu_probe.gd')
    if 'menulabels' in cases:helpers['inspection/menu/menu_labels_probe.gd']=sha(SD/'inspection/menu/menu_labels_probe.gd')
    if 'truepairs' in cases:helpers['inspection/body-02/truepairs.gd']=sha(SD/'inspection/body-02/truepairs.gd')
    if 'regions' in cases:helpers['inspection/body-02/regions.gd']=sha(SD/'inspection/body-02/regions.gd')
    if 'critical-event' in cases or 'event-external' in cases:
        rev=next(x.split('-')[1] for x in cases if x.startswith('revision-'))
        assert re.fullmatch('[0-9][0-9]',rev)
        if 'event-external' in cases:
            origin=U.parent/'inspection/eventcritical/revisions'/rev
            assert origin.resolve()==origin and 'packed' not in cases
            refs={}
            for k in ('candidate.gd','selection.json'):
                assert physical(origin/k) and (origin/k).resolve().parent==origin
                refs[k]=sha(origin/k)
                put(d/k,(origin/k).read_bytes())
                assert sha(d/k)==refs[k]
            dump(d/'event-helper.json',refs)
        else:
            rel='inspection/eventcritical/revisions/'+rev+'/candidate.gd'
            assert physical(SD/rel)
            helpers[rel]=sha(SD/rel)
    if 'stagemiy' in cases:
        src=U.parent/'inspection/stage/blink-lines/r11/continuous.gd'
        assert physical(src) and src.resolve()==src and 'packed' not in cases and 'stageblink' in cases
        assert sha(src)=='1ace039891ac62fc25bb068c2924fc701d125fb0e1cf4ce8bb766b9455dba7cc'
        put(d/'miy_probe.gd',src.read_bytes())
        dump(d/'stage-helper.json',{'miy_probe.gd':sha(src)})
        assert sha(d/'miy_probe.gd')==sha(src)
    if 'safety' in cases:
        src=U.parent/'renderer/eyes/safe03/probe.gd'
        digest='db3c08e6e792d232252c12061153add546e534a1992097f64ce08ac3aa0ce22f'
        if d.name=='safe05':
            assert cases==['safety'] and read(U/'overlay.json').get('trial')
            src=U.parent/'renderer/eyes/wide69/probe.gd'
            digest='1427d0d8cd692075f2cbbf13a7100f9affb37911f8a61b1246fc41565e54f98a'
        if d.name in ('threshold67','threshold68','threshold69','threshold70'):
            assert cases==['safety'] and read(U/'overlay.json').get('trial')
            src=U/'threshold-test01/threshold.gd'
            digest='d6f552eb0caa9fccacf39345525df8dcd0beb45bd00710f7ad3a5df044f7fecd'
            if d.name in ('threshold69','threshold70'):
                src=U/'threshold-test02/threshold.gd'
                digest='84989e6bd256d774463bb5ea180ba9c592f22a7a05725acbd7f9873596c99563'
            inspector='inspection/eyes/inspector.gd'
            helpers[inspector]=sha(SD/inspector)
            assert helpers[inspector]=='923d291111d4260453d3a9c8edd56aa24ab7fec0334959fdc231c30cca16d66a'
        assert physical(src) and src.resolve()==src and 'packed' not in cases
        assert sha(src)==digest
        put(d/'safe_probe.gd',src.read_bytes())
        dump(d/'safety-helper.json',{'safe_probe.gd':digest})
        assert sha(d/'safe_probe.gd')==sha(src)==digest
    if 'statusid' in cases:
        src=U.parent/'inspection/status-id/status_id.gd'
        if 'r02' in cases:src=src.parent/'r02/status_id.gd'
        assert physical(src) and src.resolve()==src and 'packed' not in cases
        put(d/'status_id.gd',src.read_bytes())
        dump(d/'status-helper.json',{'status_id.gd':sha(src)})
        assert sha(d/'status_id.gd')==sha(src)
    if 'tracks' in cases:helpers['voice/times.json']=sha(SD/'voice/times.json')
    if d.name=='retire04':
        assert PACKAGE_GROUP=='build04' and cases==['menu','retire','cohort','families','packed']
        from patch04 import private_hosts
        helpers.update(private_hosts(d))
        argv[argv.index('--script')+1]=str(d/'tests/opening.gd')
    old={k:sha(P/k) for k in ['tests/probe.gd','gateway/controls.gd','gateway/self_test.gd','gateway/alias05.gd','actors/exercise.gd']}
    old.update({q.relative_to(P).as_posix():sha(q)for q in (P/'tests').glob('*.gd')})
    old['actors/geometry.gd']=sha(P/'actors/geometry.gd')
    pins=manifest_rows(E/'候选-r2/验证清单.sha256')
    assert all(pins['全量制作/'+k]==h for k,h in old.items())
    dump(d/'r2-tests.json',old)
    dump(d/'actual.json',dict(cmd=argv,cwd=str(at),case=env['W14_CASES'],baseline=sha(U/'baseline.json'),
        overlay=read(U/'overlay.json'),assets=ASSET_PIN,guard=sha(S/'工具/十四景运行.py'),helpers=helpers,
        old_tests=old,old_tests_file=sha(d/'r2-tests.json')))
    for k,h in helpers.items():
        f=U/'scripts'/(h+Path(k).suffix)
        if not f.exists():put(f,(SD/k).read_bytes())
        assert sha(f)==h
    def go():
        return launch_private(argv,at,env,**kw)
    if 'replay' in cases:
        import replay
        assert 'movie'in cases or 'video'in cases
        if 'video'in cases:replay.FRAMES=1080
        result=replay.compare(d,go)
    elif 'movie' in cases:
        import movie
        assert 'legacy'in cases
        (d/'frames').mkdir()
        movie.PROJ=SRC
        movie.TRACKS=[SRC/'actor/voice/asuka.wav',SRC/'motion/voices/ai.ogg',SRC/'motion/voices/hiy.ogg']
        result=movie.render(d,go)
    elif 'video' in cases:
        from clip import record
        result=record(d,go)
    else:result=go()
    assert all(sha(P/k)==h for k,h in old.items())
    return result
def inspect(label):
    d=U/label
    result=read(d/'result.json')
    actual=read(d/'actual.json')
    after=result['after']
    mode='import' if '--import' in actual['cmd'] or '--export-pack' in actual['cmd'] else 'sample'
    assert mode=='import' or result['source_unchanged']
    assert not result['errors'] and after==project_source(COMBO)
    old=read(U/'baseline.json')['inputs']
    delta={k for k in after if after[k]!=old.get(k)}
    assert delta<=ALLOWED|SIDE|EXTRA,delta
    if mode!='import':
        probe=read(d/'probe.json')
        assert not probe['errors']
        if '--main-pack'in actual['cmd']:
            assert read(d/'pack-read.json')['sha256']==sha(NEXT)
            assert probe.get('packed',False) or probe['details'].get('binary',False) or probe['details']['pack']['project_binary']
    assert all(p not in (d/'godot.log').read_text('utf8') for p in ['SHADER ERROR','Parse Error:','ObjectDB instances leaked','still in use at exit'])
    print('done',label,'changed',len(delta),sha(d/'result.json'))
def dispatch(label,flags):
    assert re.fullmatch(r'[a-z0-9_-]+',label) and not (U/label).exists()
    assert guard.app_idle(),'Study active'
    # Avoid reading the 2 GiB asset pin when a different team already has the seat.
    # The shared runner obtains and holds its own full-duration ticket after validation.
    with guard.BASE['SLOT']['heavy_slot']() as available:
        guard.check(available,'Shared Windows seat busy')
    init()
    guard.PROJECT=COMBO
    guard.TEMP=U
    guard.HOST=U/'sdk'
    guard.validate_base=validate
    guard.LAUNCH['run_private_observed']=launch
    mode='import' if flags in ['import','build'] else ('perf' if set(flags.split(','))&{'stageclock','stagebus','perf','daily','clock_controls','clock_test'} else 'sample')
    guard.run(SimpleNamespace(mode=mode,label=label,actions=[],capture=False,frames=0,scenes='',cases=flags,
        timeout=1000 if any(c in flags for c in ['event','landmarks','changes','alllines','stageblink','panelblink']) else (540 if any(c in flags for c in ['range:','all','video','legacy','visible','symbols']) else 140),verified='',script=''))
    inspect(label)
    if 'replay'in flags.split(','):return
    if 'movie' in flags.split(','):
        import movie
        movie.check(U/label)
    if 'video' in flags.split(','):
        from clip import verify
        verify(U/label)
if __name__=='__main__':
    label,flags=sys.argv[1:3]
    if '--compose' in sys.argv:prepare()
    dispatch(label,flags)
