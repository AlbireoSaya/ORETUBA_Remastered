from pathlib import Path
import importlib.util
import json
import hashlib

def prepare(fresh_runtime_dir,request):
    root=Path(r'D:\E盘暂存\codex借用\临时\unified-semantics-20261114\astra-3009-otv-se\task-consumer-r03')
    spec=importlib.util.spec_from_file_location('reuse_3009_audio',root/'prepare_audio.py')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    result=mod.prepare(fresh_runtime_dir,request)
    rows=json.loads((root/'media-121.json').read_bytes())
    assert len(rows)==1 and rows[0]['id']==121
    wav=root/'media'/rows[0]['name']
    assert hashlib.sha256(wav.read_bytes()).hexdigest()==rows[0]['wav_sha256']
    result['request']['audioRows']=rows
    return result
