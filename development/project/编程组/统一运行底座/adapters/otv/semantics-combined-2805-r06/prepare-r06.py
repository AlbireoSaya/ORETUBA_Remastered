import importlib.util,sys
sys.dont_write_bytecode=True
def prepare(fresh_runtime_dir,request):
    spec=importlib.util.spec_from_file_location("otv_combined_r06",'D:\\E盘暂存\\codex借用\\临时\\unified-semantics-20261114\\executor2805\\combined-r06\\prepare_combined_r06.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    return m.prepare(fresh_runtime_dir,request)
