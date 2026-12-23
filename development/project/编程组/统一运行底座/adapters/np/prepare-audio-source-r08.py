from pathlib import Path
import hashlib,importlib.util
P=Path('D:\\E盘暂存\\codex借用\\临时\\unified-semantics-20261114\\executor2806\\resume-20261114-170041\\prepare_audio_source_r08.py')
def module():
 if hashlib.sha256(P.read_bytes()).hexdigest()!='c1080deb5e32c92db818979f83db1b04b3fcff8ec18937a9822f07e8718fdbfd':raise ValueError("NP audio prepare source drift")
 s=importlib.util.spec_from_file_location("np_audio_source2806_prepare_r08",P);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def prepare(run_dir,request):return module().prepare(run_dir,request)
def sidecar_result(sidecar):return sidecar.summary()
