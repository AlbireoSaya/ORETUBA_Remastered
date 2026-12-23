"""Normal NP source preparation using the reviewed opening lifecycle."""
import importlib.util
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
OPENING = HERE.parent / "story-opening-20261121-r01"


def prepare(runtime, request):
    with (HERE / "profile.json").open(encoding="utf-8") as stream:
        defaults = json.load(stream)["request"]
    unknown = set(request) - (set(defaults) | {"runId"})
    if unknown:
        raise ValueError("Unknown NP host request fields: " + ", ".join(sorted(unknown)))
    if request.get("audit", False) is not False:
        raise ValueError("Use the reviewed opening audit profile for snapshots")
    for key in ("backendExe", "backendSha256"):
        if request.get(key, defaults[key]) != defaults[key]:
            raise ValueError("NP backend must match the host profile pin")
    spec = importlib.util.spec_from_file_location("np_host_reviewed_opening", OPENING / "prepare.py")
    opening = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(opening)
    prepared = opening.prepare(runtime, defaults | request)
    prepared["request"]["openingAdapter"] = opening.storage(OPENING / "adapter.tjs")
    return prepared


def sidecar_result(sidecar):
    return sidecar.summary()
