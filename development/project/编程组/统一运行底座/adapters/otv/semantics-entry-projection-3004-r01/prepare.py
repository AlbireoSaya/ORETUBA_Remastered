from pathlib import Path
import importlib.util

def prepare(fresh_runtime_dir,request):
    path=Path(__file__).resolve().parent.parent/'semantics-eye-normal-3004-r01/prepare.py'
    spec=importlib.util.spec_from_file_location('normal_eye3004_frontend',path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.prepare(fresh_runtime_dir,request)
