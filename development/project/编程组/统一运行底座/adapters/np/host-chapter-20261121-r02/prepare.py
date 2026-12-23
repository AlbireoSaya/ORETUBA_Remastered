"""Select the next chapter source through the existing chapter prepare hook."""
import importlib.util
from pathlib import Path


HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "host-chapter-20261121-r01"


def prepare(runtime, request):
    spec = importlib.util.spec_from_file_location("np_chapter_host_r01", BASE / "prepare.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.HERE = HERE
    return module.prepare(runtime, request)


def sidecar_result(sidecar):
    return sidecar.summary()
