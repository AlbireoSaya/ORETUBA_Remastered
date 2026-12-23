"""Reuse the existing shared heavy seat and private Win32 desktop launcher."""
from paths import *
import runpy, re, time, contextlib, psutil
host=runpy.run_path(str(ATTACK/'capture-20261213/take/runtime_host.py'))
SDK=host['sdk']
assert host['ROOT']==ROOT
launcher=runpy.run_path(str(ATTACK.parents[1]/'工具/r_private_desktop_process.py'))
if not (ROOT/'.codex/agents/run-editor-easy.py').is_file():
    def bridge(root):
        assert root==ROOT
        return host['workspace_path']
    launcher['_load_base']().bridge_workspace_path=bridge
assert launcher['_resolve_workspace_cwd'](ROOT)==(ROOT,ROOT)
seat=host['heavy']

def environment(out):
    assert out.resolve()==out and out.is_relative_to(LAB) and not out.is_relative_to(GAME)
    out.mkdir(parents=True,exist_ok=False)
    env=host['isolated'](out)
    home=Path(env['USERPROFILE'])
    env.update({'HOME':str(home),'TMPDIR':env['TEMP'],'WFO_OUT':out.as_posix(),
                'WFO_QA':QA.as_posix(),'WFO_ROOT':ROOT.as_posix()})
    return env

def private(cmd,out,env,timeout=240,observe=None,stream=None):
    assert Path(env['J1_OUT'])==out and out.resolve()==out
    for key in ('APPDATA','LOCALAPPDATA','USERPROFILE','TEMP','TMP'):
        assert Path(env[key]).resolve().is_relative_to(out)
    assert Path(cmd[0]).resolve()==Path(cmd[0])
    assert psutil.virtual_memory().available>=2*1024**3
    start=time.perf_counter()
    if timeout<=launcher['MAX_OBSERVED_RUN_SECONDS']:
        receipt=launcher['run_private_observed'](cmd,ROOT,env,timeout=timeout,observer=observe,poll_interval=.1)
    else:
        # Long J1 jobs use the launcher's private process interface. The
        # sampler observes only the encoder pipe that belongs to this lane.
        # Match the OS pipe PID to the private launcher receipt on close.
        from concurrent.futures import ThreadPoolExecutor
        assert stream is not None and observe and 0<timeout<=129900
        assert stream.out==out and env['WINGLESS_MOVIE_STREAM']==stream.id
        with ThreadPoolExecutor(1) as pool:
            task=pool.submit(launcher['run_private'],cmd,ROOT,env,timeout)
            while not task.done():
                elapsed=time.perf_counter()-start
                if stream.status.get('opened'):
                    observe({'elapsed_seconds':elapsed,'pid':stream.status['pid'],'pipe':stream.id})
                elif elapsed>60:
                    (out/'STOP').touch(exist_ok=True)
                time.sleep(.12)
            receipt=task.result()
        if not str(receipt.get('desktop_name','')).startswith('d77_private_') or not receipt.get('pid') or receipt.get('pid')!=stream.status.get('pid'):
            receipt['observer_errors'].append('J1 private desktop or pipe identity missing')
    receipt['elapsed']=time.perf_counter()-start
    save_json(out/'private.json',receipt)
    success=receipt['desktop_owned'] and receipt['desktop_closed'] and receipt['cleanup_ok'] \
        and receipt['desktop_mode']=='private' and not receipt['observer_errors'] \
        and not receipt['timed_out'] and not receipt['launch_error'] and receipt['returncode']==0
    return success

def errors(out):
    data=(out/'engine.log').read_text('utf8',errors='replace') if (out/'engine.log').is_file() else 'ERROR: Missing log'
    return [s for s in data.splitlines() if 'ERROR:' in s or 'SCRIPT ERROR' in s or 'Orphan' in s or 'leaked at exit' in s]

def unit(mode,label):
    assert digest(SDK)==host['hashes'][SDK.name]
    assert re.fullmatch('[a-z0-9_-]+',mode) and re.fullmatch('[A-Za-z0-9_-]+',label)
    out=QA/'runs'/label
    env=environment(out)
    env['WFO_MODE']=mode
    safe_write(out/'project.godot',b'config_version=5\n[application]\nconfig/name="Wingless Offline Probe"\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
    probe=HERE/'probe.gd'
    code=probe.read_bytes()
    for addon in sorted(x.name for x in HERE.glob('*.gdpart') if x.name.endswith('_probe.gdpart') or x.name in ('database.gdpart','tiles_trial.gdpart')):
        code+=b'\n\n'+(HERE/addon).read_bytes()
    safe_write(out/'probe.gd',code)
    if mode=='grid':
        import grid
        grid.setup(out)
    if mode=='rating':
        _,_,members=pck()
        safe_write(out/'old_rules.gd',members['formal/age_rating.gd'])
    if mode=='score':
        _,_,members=pck()
        safe_write(out/'old_admission.gd',members['formal/prelude_audio_admitted_catalog.gd'])
    if mode in ('bandlive','bandhandoff'):
        import bandpack
        bandpack.live_test(out)
    if mode.startswith('bands_'):
        folder=QA/'bands'/mode[6:]
        assert (folder/'sizes.json').is_file()
        safe_write(out/'band-folder.txt',folder.as_posix().encode())
        safe_write(out/'reader.gd',b'extends RefCounted\n'+(HERE/'bands.gdpart').read_bytes())
    if mode in ('flow','flowcheck'):
        import flow
        flow.setup(out)
    if mode in ('literals','literalcheck'):
        import literals
        literals.setup(out)
    if mode=='lines':
        _,_,members=pck()
        safe_write(out/'legacy.gd',members['formal/vendor/execution_store.gd'])
    if mode in ('extrabuild','extracheck'):
        import extra_tables
        extra_tables.setup(out)
    if mode in ('poolinfo','pool'):
        _,_,members=pck()
        sample=QA/'windows/rows01/bench/pool.inputs'
        assert digest(sample)=='f07d54423b07f097a04a22ecacc656c45dc94f1c554e0ce8c4722d26b3dab599'
        safe_write(out/'legacy.gd',members['formal/navigation_parts.gd'])
    if mode=='hud':
        _,_,members=pck()
        safe_write(out/'legacy_controls.gd',members['dialogue/dialogue_controls.gd'])
    if mode=='sidebooks':
        _,_,members=pck()
        for key in ('bgm_program','se_program','character_action_model'):
            safe_write(out/('old_'+key+'.gd'),members['formal/otv_'+key+'.gd'])
    if mode in ('filters','paintfx'):
        from filters import NAMES
        pk,_,members=pck()
        for name in NAMES+('ot_portrait_effects',):safe_write(out/('old_'+name+'.gd'),members['formal/'+name+'.gd'])
        if mode=='filters':
            for prefix,rows in [('initial',members),('installed',pk.parse((QA/'runtime.delta.pck').read_bytes()))]:
                text=rows['formal/otr_aya06_runtime.gd'].decode()
                begin=text.index('\tvar mode := int(rule.get("rgb",0))')
                end=text.index('\tvar baked := ImageTexture.create_from_image(im)',begin)
                header='extends RefCounted\nconst FastTint:=preload("res://fast/filters.gd")\nstatic func apply(im:Image,rule:Dictionary)->Image:\n'
                safe_write(out/(prefix+'_aya.gd'),(header+text[begin:end]+'\treturn im\n').encode())
    if mode in ('books','bookcheck'):
        from books import entries
        save_json(out/'files.json',entries())
        if mode=='bookcheck':
            _,_,members=pck()
            safe_write(out/'old_admission.gd',members['formal/prelude_audio_admitted_catalog.gd'])
    if mode in ('poses','rigs','portable','rigcheck','sheet','realrigs'):
        _,_,members=pck()
        safe_write(out/'before.gd',members['motion/actors/body.gd'].replace(b'res://motion/actors/sheet.gd',b'res://before_sheet.gd'))
        safe_write(out/'before_sheet.gd',members['motion/actors/sheet.gd'])
        safe_write(out/'before_map.gd',members['motion/actors/mapped.gd'].replace(
            b'res://motion/actors/sheet.gd',b'res://before_sheet.gd').replace(
            b'res://motion/actors/body.gd',b'res://before.gd'))
        save_json(out/'profiles.json',sorted(k for k in members if k.startswith('motion/identity/profile-') and k.endswith('.json')))
    if mode=='portraits':
        from portraits import maps
        _,_,catalog=pck()
        save_json(out/'profiles.json',maps(catalog))
    if mode in ('qualify','regular','inventory'):
        from qualify import harness
        harness(out,mode)
    if mode not in ('regular','fallback','portable'):
        dll=QA/'native/WinglessRaster.dll'
        assert digest(dll)==json.loads((dll.parent/'build.json').read_bytes())[dll.name]
        code='[configuration]\nentry_symbol = "wingless_raster_init"\ncompatibility_minimum = "4.7"\n[libraries]\nwindows.x86_64 = "' +dll.as_posix()+'"\n'
        safe_write(out/'raster.gdextension',code.encode())
        env["WFO_ACCEL"]="1"
    cmd=[str(SDK),'--headless','--path',out.as_posix(),'--log-file',(out/'engine.log').as_posix(),
         '--script','res://probe.gd','--','--formal-data-root='+(GAME/'formal_data').as_posix(),
         '--np-r10-media-root='+(GAME/'np-media').as_posix()]
    with seat():ok=private(cmd,out,env,timeout=1500 if mode in ('art','imageproof','story','lines','audio','sound','all','mask','portrait','database','poses','rigcheck','rigs') else 200)
    problems=errors(out)
    print(out,ok,'errors',len(problems))
    if problems or not ok:
        print('\n'.join((out/'engine.log').read_text('utf8',errors='replace').splitlines()[:32])[:2500])
    assert ok and not problems and (out/'result.json').exists()
    result=json.loads((out/'result.json').read_bytes())
    print(str(result)[:890])
    assert result.get('ok')==True
if __name__=='__main__':unit(*sys.argv[1:])
