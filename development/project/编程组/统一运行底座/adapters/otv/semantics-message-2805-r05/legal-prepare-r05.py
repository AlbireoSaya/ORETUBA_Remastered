from pathlib import Path
import importlib.util,sys
sys.dont_write_bytecode=True
P=Path('D:\\E盘暂存\\codex借用\\临时\\unified-semantics-20261114\\executor2805\\message-window-r05\\prepare_message_r05.py')
def prepare(fresh_runtime_dir,request):
    s=importlib.util.spec_from_file_location("otv_message_prepare_r05",P)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
    return m.prepare(fresh_runtime_dir,request)
