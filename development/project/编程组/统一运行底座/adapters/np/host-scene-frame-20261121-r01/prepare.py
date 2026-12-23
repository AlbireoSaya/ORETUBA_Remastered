"""Prepare the ordinary chapter host with its source frame layer."""
import importlib.util
from pathlib import Path


HERE = Path(__file__).resolve().parent
CHAPTER = HERE.parent / "host-chapter-20261121-r01"


def prepare(runtime, request):
    spec = importlib.util.spec_from_file_location("np_host_chapter_for_frames", CHAPTER / "prepare.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.HERE = HERE
    prepared = module.prepare(runtime, request)
    path = (CHAPTER / "adapter.tjs").as_posix()
    prepared["request"]["chapterAdapter"] = "file://./" + path[0].lower() + path[2:]
    return prepared


def sidecar_result(sidecar):
    return sidecar.summary()
