"""Offline NP configuration plus an owned retained-VM poll/cleanup hook.

No game process is started here. The common CLI launches U/game and polls the
returned sidecar at <=50ms, then calls finish_after_source in its finally block.
"""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / 'Galgame.md').is_file())
BACKEND = ROOT / 'tmp/ISSUE-20261011-02-thread1148-ascii/target-e-run09/x86_64-pc-windows-gnu/debug/np-retained-session.exe'
BACKEND_SHA = 'ade4864d7c3aa1f356562b2b2bf65a2910d21afe5aa489fdf06b7a2ed35fca14'
ASSETS = ROOT / '工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/krkr素材库'
SCRIPT_ROOT = Path(r'D:\E盘暂存\codex借用\其他gal\NP\NavelPLUS_V101')
BOOTSTRAP = HERE / 'backend/runtime-input-bootstrap-r02.json'
PINNED_RESOURCES = {
    ROOT/'工程/涅布＊普拉斯/游戏本体/sysprg.arc': '9d3a3ef7c7671ea316f7f063378bd8b416012646be02afd7b6135246d7d11a79',
    ASSETS/'np/pic/np_ef05a.png': 'a64fb0f5c3c70399e71addebef3eecee75408ac6641f909121540c0258499c54',
    ROOT/'工程/涅布＊普拉斯/解包/data01100.arc/a01_a0': 'dfe40042656295ab5fe66c80259b5cebc94cc68daa8c3ec9d90abe576ecba7bc',
    SCRIPT_ROOT/'data01100.arc': 'cc5f09a52e0fe91f776ae506cc8c16e2c4728448818c0f0da1e6e1ba79a5b1a4',
}

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def storage(path: Path) -> str:
    value=path.resolve().as_posix()
    return 'file://./'+value[0].lower()+value[2:]

def tjs(value: object) -> str:
    # TJS accepts \u escapes only differently; retain UTF-8 literal text.
    return json.dumps(value, ensure_ascii=False)

def prepare(run_dir: Path | str, request: dict) -> dict:
    run_dir=Path(run_dir).resolve()
    run_dir.mkdir(parents=True,exist_ok=True)
    scenario=request.get('scenario','controlled_retry')
    semantic_services=request.get('semanticServices',False)
    if not isinstance(semantic_services,bool): raise ValueError('semanticServices must be boolean')
    semantic_byte66=request.get('semanticByte66')
    if semantic_services and (not isinstance(semantic_byte66,int) or isinstance(semantic_byte66,bool) or not 0<=semantic_byte66<=255):
        raise ValueError('semanticByte66 must explicitly declare controlled source state 0..255')
    if scenario not in {'controlled_retry','controlled_asym','controlled_unknown_override'}:
        raise ValueError('scenario is outside accepted r09 source-model sample')
    run_id=request.get('runId',run_dir.name)
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',run_id):
        raise ValueError('NP runId must be a 1..64-character safe identifier')
    backend=Path(request.get('backendExe',BACKEND))
    expected=request.get('backendSha256',BACKEND_SHA)
    if sha(backend)!=expected.lower():
        raise ValueError('NP retained backend SHA mismatch')
    # Current code is pinned as one version even when running the retained U1
    # scenario. The old migration map remains historical U1 evidence.
    manifest=json.loads((HERE/'semantic-files-r01.json').read_text(encoding='utf-8'))
    for row in manifest['files']:
        if sha(HERE/row['target'])!=row['sha256']:
            raise ValueError('NP migrated source drift: '+row['target'])
    for path,digest in PINNED_RESOURCES.items():
        if sha(path)!=digest: raise ValueError('NP resource pin mismatch: '+str(path))
    if not SCRIPT_ROOT.is_dir(): raise FileNotFoundError(SCRIPT_ROOT)
    pythonw=Path(sys.executable).with_name('pythonw.exe')
    if not pythonw.is_file(): raise FileNotFoundError('hidden Python client runtime: '+str(pythonw))
    session_parent=run_dir/'retained'
    session_parent.mkdir(exist_ok=False)
    (session_parent/'inbox').mkdir()
    values={
        'attempt_id':run_id,'scenario':scenario,'backend_exe':backend.as_posix(),
        'python_exe':pythonw.as_posix(),'client_script':(HERE/'transport/io_client.py').as_posix(),
        'bootstrap_pin':BOOTSTRAP.as_posix(),'bootstrap_pin_sha256':sha(BOOTSTRAP),
        'session_parent':session_parent.as_posix(),'inbox_dir':(session_parent/'inbox').as_posix(),
        'source_sha256':'01e07b4176a52a27b19b2fc2d7b37a85ec26377024f68e60740a47b9652f451e',
        'framework_sha256':'bd36809703ad4ff4aeef5fdbca87e0e0c113509541051cd40c0a79fb3427e8e9',
        'startup_timeout_ms':45000,'call_timeout_ms':20000,'close_timeout_ms':15000,
        'semantic_services':semantic_services,'semantic_byte66':semantic_byte66,
    }
    config=run_dir/'np_backend_config.tjs'
    with config.open('x',encoding='utf-8') as f:
        f.write('global.NPRetainedBackendConfig = %[\n'+',\n'.join(
            tjs(k)+' => '+tjs(v) for k,v in values.items())+'\n];\n')
    spec=importlib.util.spec_from_file_location('unified_np_stdio_host',HERE/'transport/stdio_host.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sidecar=module.RetainedStdioHostR05(session_parent,backend,BOOTSTRAP,sha(BOOTSTRAP),semantic_services=semantic_services)
    merged=dict(request,scenario=scenario,runId=run_id,backendConfig=storage(config),
        assetRoot=ASSETS.as_posix(),scriptRoot=str(SCRIPT_ROOT))
    return {'request':merged,'resourceRoots':{'npRuntime':storage(HERE/'runtime'),'assets':storage(ASSETS)},
        'width':1280,'height':720,'timeoutMs':70000,'sidecar':sidecar}

def sidecar_result(sidecar) -> dict:
    return sidecar.summary()
