from pathlib import Path
import hashlib,importlib.util
P=Path(r"D:\E盘暂存\codex借用\临时\unified-semantics-20261114\executor2806\resume-20261114-170041\prepare_audio_source_r05.py")
def module():
 if hashlib.sha256(P.read_bytes()).hexdigest()!="7ffe5b56fbc1cd074f5b9696cd563a6c94f5978a228be44a2a0e8f276af03800":raise ValueError("NP audio prepare source drift")
 s=importlib.util.spec_from_file_location('np_audio_source2806_prepare',P);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def prepare(run_dir,request):return module().prepare(run_dir,request)
def sidecar_result(sidecar):return sidecar.summary()
