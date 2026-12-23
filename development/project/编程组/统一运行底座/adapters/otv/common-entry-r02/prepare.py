"""Prepare the ordinary source VM, including compatibility for older scene libraries."""
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
OTV = HERE.parent

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

paths = load("otv_common_paths", HERE / "resources.py")
current_path = paths.current_path
legacy = load("otv_prepare_basics", OTV / "prepare.py")
checkpoint = load("otv_checkpoint_basics", OTV / "checkpoint_resources.py")
tjs = legacy.tjs
sha = checkpoint.sha

def ordinary_frontend():
    eye = load("otv_mode_zero", OTV / "semantics-eye-normal-3004-r01/prepare.py")
    scene = load("otv_source_builder", paths.PROGRAM / "工具/otv_scene_frontend.py")
    cg, system = scene.eye_file_tables()
    tables = "var OTV_EYE_CG_FILES=" + tjs(list(cg)) + ";\nvar OTV_EYE_SYSTEM_FILES=" + tjs(list(system)) + ";\n"
    src = eye.build_frontend()
    src = eye.replace_once(src, 'OtvSceneStateSetTitle(otvStr(OTV_SCENE.scene_name), "startup", -1);',
                          'OtvSceneStateSetTitle(OtvStartupTitle(OTV_SCENE), "startup", -1);')
    src = eye.replace_once(src, 'if(hasResHook) OtvResHookTask(t);',
                          'if(ty=="EyeCatch") OtvEyeFile(t);\n\tif(hasResHook) OtvResHookTask(t);')
    src = eye.replace_once(src, 'if(res == "" && ("" + t.eyecatch_index) == "32")',
                          'if(res == "" && ("" + t.eyecatch_mode) == "0" && ("" + t.eyecatch_index) == "32")')
    src = eye.replace_once(src, 'if(res == "" && ("" + t.eyecatch_index) == "-1")',
                          'if(res == "" && ("" + t.eyecatch_mode) == "0" && ("" + t.eyecatch_index) == "-1")')
    return tables + (HERE / "scene_fields.tjs").read_text("utf8") + "\n" + src

def prepare_checkpoint_resources(blob, roots):
    index_path = current_path(checkpoint.INDEX)
    raw = index_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != checkpoint.INDEX_SHA256:
        raise ValueError('OTV checkpoint resource index changed')
    index = json.loads(raw.decode('utf-8-sig'))
    by_consumer = {}
    for entry in index['entries'].values():
        consumer = entry.get('consumer', '')
        if consumer:
            by_consumer.setdefault(consumer, []).append(entry)
    text = blob.decode('utf-16') if blob[:2] in (b'\xff\xfe', b'\xfe\xff') else blob.decode('utf-8-sig')
    paths = sorted(set(re.findall(r'"(assets/otv/[^"\r\n]+)"', text)))
    items = []
    for consumer in paths:
        if '..' in Path(consumer).parts:
            raise ValueError('OTV checkpoint resource parent path forbidden')
        existing = [Path(roots[k])/consumer for k in ('demandCache', 'priorCache', 'assetBase')]
        found = next((p for p in existing if p.is_file()), None)
        if found is not None:
            items.append({'consumer':consumer, 'action':'shared', 'path':str(found), 'sha256':sha(found)})
            continue
        candidates = by_consumer.get(consumer, [])
        identities = {(e.get('sha256'), e.get('bytes')) for e in candidates}
        if len(identities) != 1:
            raise ValueError('OTV checkpoint resource missing/ambiguous binding: '+consumer)
        entry = candidates[0]
        if entry.get('mode') != 'local' or entry.get('verify') != 'ok':
            raise ValueError('OTV checkpoint resource not verified local: '+consumer)
        source_root = current_path(index['roots'][entry['root']]).resolve()
        source = (source_root/entry['local']).resolve()
        if not source.is_relative_to(source_root) or not source.is_file():
            raise ValueError('OTV checkpoint resource source unavailable: '+consumer)
        if source.stat().st_size != entry['bytes'] or sha(source) != entry['sha256']:
            raise ValueError('OTV checkpoint resource source mismatch: '+consumer)
        dest = Path(roots['demandCache'])/consumer
        dest.parent.mkdir(parents=True, exist_ok=True)
        with source.open('rb') as src, dest.open('xb') as dst:
            shutil.copyfileobj(src, dst)
        if sha(dest) != entry['sha256']:
            raise ValueError('OTV checkpoint resource copy mismatch: '+consumer)
        items.append({'consumer':consumer, 'action':'copied_verified', 'path':str(dest),
                      'source':str(source), 'source_key':entry['key'], 'sha256':entry['sha256'], 'bytes':entry['bytes']})
    return {'schema':'otv-checkpoint-resource-preflight/1', 'index':str(index_path),
            'index_sha256':checkpoint.INDEX_SHA256, 'items':items,
            'copied_bytes':sum(x.get('bytes',0) for x in items if x['action']=='copied_verified')}


def prepare(fresh_runtime_dir, request):
    run = Path(fresh_runtime_dir).resolve()
    run.mkdir(parents=True, exist_ok=True)
    profile = json.loads((HERE/'profile.json').read_text('utf-8'))
    roots = dict(profile['resourceRoots'])
    roots = {k:str((HERE/v).resolve()) if not Path(v).is_absolute() else str(Path(v)) for k,v in roots.items()}
    roots['input'] = str(run)
    # S2905-media-r03 is independently reviewed. Reuse its sealed validator
    # and shared exact WAV/SLI cache; do not copy or re-encode loop media here.
    validator_path = OTV/'semantics-media-r03/validate_exact_media_r03.py'
    spec = importlib.util.spec_from_file_location('otv_exact_loop_media_r03', validator_path)
    validator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validator)
    exact_media = validator.validate(roots['seLoopMedia'])
    (run/'exact-loop-preflight.json').write_text(json.dumps(exact_media,indent=2),'utf-8')
    frontend = ordinary_frontend()
    with (run/'otv_task_scene_frontend.tjs').open('x', encoding='utf8', newline='\n') as output:
        output.write(frontend)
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
    cmd = [sys.executable, '-X', 'utf8', roots['resourceService'], '--preflight', '--write-sentinel',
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
        src = current_path(request['checkpoint'])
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
