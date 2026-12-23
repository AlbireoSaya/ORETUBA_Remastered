"""Relocation-only nested profile hook; uses the single S2922 preparation."""
from pathlib import Path
import importlib.util
P=Path(__file__).resolve().parent.parent/'np_audio_semantics_2922_prepare_r01.py'
spec=importlib.util.spec_from_file_location('np2922_single_prepare',P)
M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
prepare=M.prepare
sidecar_result=M.sidecar_result
