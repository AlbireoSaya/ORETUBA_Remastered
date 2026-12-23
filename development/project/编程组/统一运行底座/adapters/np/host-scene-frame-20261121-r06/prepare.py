"""Bind the new source to the existing ordinary host and receiver timeline."""
import importlib.util
from pathlib import Path


HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "host-scene-frame-20261121-r05"


def prepare(runtime, request):
    spec = importlib.util.spec_from_file_location("np_host_scene_receiver", BASE / "prepare.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.HERE = HERE
    result = module.prepare(runtime, request)
    path = (BASE / "adapter.tjs").as_posix()
    result["request"]["sceneFrameBase"] = "file://./" + path[0].lower() + path[2:]
    return result


def sidecar_result(sidecar):
    return sidecar.summary()
