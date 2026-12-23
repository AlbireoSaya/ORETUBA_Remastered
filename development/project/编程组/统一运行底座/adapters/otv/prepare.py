"""Build small, isolated OTV request files for the common KRKR host.

No old game, runner, or startup is launched. The native service preflight
validates its frozen indexes and writes a new task-owned sentinel/cache.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import subprocess
import sys

HERE = Path(__file__).resolve().parent

def prepare_checkpoint_resources(blob, roots):
    spec = importlib.util.spec_from_file_location('otv_checkpoint_resources', HERE/'checkpoint_resources.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    return helper.prepare_checkpoint_resources(blob, roots)

def tjs(value):
    if value is None: return 'null'
    if value is True: return 'true'
    if value is False: return 'false'
    if isinstance(value, (int, float)): return str(value)
    if isinstance(value, str): return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list): return '[' + ','.join(map(tjs, value)) + ']'
    if isinstance(value, dict):
        return '%[' + ','.join(tjs(str(k))+'=>'+tjs(v) for k,v in value.items()) + ']'
    raise TypeError(type(value))

def prepare(fresh_runtime_dir, request):
    run = Path(fresh_runtime_dir).resolve()
    run.mkdir(parents=True, exist_ok=True)
    profile = json.loads((HERE/'profile-r01.json').read_text('utf-8'))
    roots = dict(profile['resourceRoots'])
    roots = {k:str((HERE/v).resolve()) if not Path(v).is_absolute() else str(Path(v)) for k,v in roots.items()}
    roots['input'] = str(run)
    # S2905-media-r03 is independently reviewed. Reuse its sealed validator
    # and shared exact WAV/SLI cache; do not copy or re-encode loop media here.
    validator_path = HERE/'semantics-media-r03/validate_exact_media_r03.py'
    spec = importlib.util.spec_from_file_location('otv_exact_loop_media_r03', validator_path)
    validator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validator)
    exact_media = validator.validate(roots['seLoopMedia'])
    (run/'exact-loop-preflight.json').write_text(json.dumps(exact_media,indent=2),'utf-8')
    mode = request.get('mode', 'natural')
    if mode not in ('natural', 'resume'):
        raise ValueError('OTV supports natural entry or validated scene-entry resume only')
    if request.get('scene','') == 'M01_01' and mode != 'resume':
        raise ValueError('M01_01 requires an actual checkpoint from S01_14J2 proof3')
    for forbidden in ['component', 'midstory', 'seam', 'nojump']:
        if request.get(forbidden): raise ValueError('Not a unified legal entry: '+forbidden)
    task = run/'resource-task'
    for directory in ['cache/resources','requests','responses','evidence']:
        (task/directory).mkdir(parents=True, exist_ok=True)
    roots['demandCache'] = str(task/'cache/resources')
    request['mode'] = mode
    request['auto'] = bool(request.get('auto', False))
    request['resourceTaskRoot'] = task.as_posix()
    request['outputRoot'] = run.as_posix()
    for name in ['pythonw', 'resourceService', 'sharedResources']:
        request[name] = Path(roots[name]).as_posix()
    # The preflight is an existing, source-owned bounded resource validator.
    cmd = [sys.executable, roots['resourceService'], '--preflight', '--write-sentinel',
           '--task-root', str(task), '--shared-root', roots['sharedResources'],
           '--shared-root', roots['priorCache'], '--json']
    result = subprocess.run(cmd, capture_output=True, encoding='utf-8', errors='replace',
                            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    (run/'resource-preflight.json').write_text(result.stdout, 'utf-8')
    if result.returncode:
        raise RuntimeError('OTV resource preflight failed; see '+str(run/'resource-preflight.json'))
    def write(name, variable, value):
        dest = run/name
        if dest.exists(): raise FileExistsError(dest)
        dest.write_text('var '+variable+' = '+tjs(value)+';\n','utf-8')
    write('otv_scene_library_root.tjs', 'OTV_LIB_ROOT', Path(roots['library']).as_posix())
    # No test config is present for natural production entry. Explicit drive
    # retains the mature source's normal-input and scene-entry capture paths.
    drive = request.get('drive')
    if drive is not None:
        drive = dict(drive)
        if drive.get('nojump', 0): raise ValueError('OTV nojump is not a legal route input')
        if mode == 'resume': drive['mode'] = 'resume'
    elif mode == 'resume':
        drive = {'mode':'resume', 'stop':'', 'stop_scene':'', 'select':-1}
    if mode == 'resume':
        src = Path(request['checkpoint'])
        blob = src.read_bytes()
        expected = request.get('checkpointSha256','')
        actual = hashlib.sha256(blob).hexdigest()
        if len(expected) != 64 or expected != actual:
            raise ValueError('OTV checkpoint SHA256 missing or mismatched')
        inherited = prepare_checkpoint_resources(blob, roots)
        (run/'checkpoint-resources.json').write_text(json.dumps(inherited,ensure_ascii=False,indent=2),'utf-8')
        dest = run/'otv_resume_state.tjs'
        if dest.exists(): raise FileExistsError(dest)
        dest.write_bytes(blob)
        request['checkpoint'] = str(dest)
        (run/'checkpoint-input.json').write_text(json.dumps({'source':str(src),'sha256':actual,'scope':'scene-entry; engine validates schema/digest/entry proof'},ensure_ascii=False,indent=2),'utf-8')
    if drive is not None:
        for key in ['prefix_capture_path','prefix_capture_report_path']:
            if key in drive: drive[key] = (run/Path(drive[key]).name).as_posix()
        write('otv_test_drive.tjs','OTV_TEST_DRIVE',drive)
    # Roots are resolved by the common namespace service at runtime. This
    # mirror is only for deterministic candidate ordering/fallback diagnostics.
    request['roots'] = {k:Path(v).as_posix() for k,v in roots.items()}
    sidecar = {'schema':'u2805-prepared/1','mode':mode,'auto':request['auto'],
               'resource_preflight_returncode':result.returncode,'historical_startup':False,
               'asset_bytes_copied':inherited['copied_bytes'] if mode == 'resume' else 0,
               'source_scene_count':463,'misaki_target_count':27}
    (run/'otv-prepare-receipt.json').write_text(json.dumps(sidecar,indent=2),'utf-8')
    return {'request':request, 'resourceRoots':roots, 'width':1280, 'height':720,
            'prepareReceipt':str(run/'otv-prepare-receipt.json')}
