"""Image-r01 preparation plus the existing audio sidecar result contract.

Keeps the immutable r01 converter and the same DemandLifecycle instance.
No second service, cleanup implementation, resource copy or result inference.
"""
from pathlib import Path
import importlib.util

HERE = Path(__file__).resolve().parent


def _module(filename, name):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare(fresh_runtime_dir, request):
    return _module("prepare_body_images_2803_r01.py", "ot_body_images_r02_delegate").prepare(
        fresh_runtime_dir, request
    )


def sidecar_result(sidecar):
    return _module("prepare.py", "ot_body_images_r02_audio_result").sidecar_result(sidecar)
