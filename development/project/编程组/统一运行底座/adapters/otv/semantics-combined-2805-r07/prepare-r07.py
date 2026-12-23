import importlib.util
from pathlib import Path
def prepare(fresh_runtime_dir,request):
    p=Path('D:\\E盘暂存\\codex借用\\临时\\unified-semantics-20261114\\executor2805\\combined-r07\\prepare_combined_r07.py')
    s=importlib.util.spec_from_file_location("otv_r07_prepare",p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
    return m.prepare(fresh_runtime_dir,request)
