"""Reuse the official OT resource/CPU preflight for the private profile."""
import importlib.util
from pathlib import Path


def base_prepare():
    path = Path(__file__).resolve().parents[1] / "prepare.py"
    spec = importlib.util.spec_from_file_location("ot3111_opening_base_prepare", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare(fresh_runtime_dir, request):
    return base_prepare().prepare(fresh_runtime_dir, request)


def sidecar_result(sidecar):
    return base_prepare().sidecar_result(sidecar)
