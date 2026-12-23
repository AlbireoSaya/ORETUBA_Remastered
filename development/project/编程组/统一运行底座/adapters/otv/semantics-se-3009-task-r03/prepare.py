from pathlib import Path
import importlib.util

def prepare(fresh_runtime_dir,request):
    p=Path(r'D:\E盘暂存\codex借用\临时\unified-semantics-20261114\astra-3009-otv-se\task-consumer-r03\prepare_audio.py')
    s=importlib.util.spec_from_file_location('otv_oneshot_prepare',p)
    m=importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m.prepare(fresh_runtime_dir,request)
