"""Reuse the fixed six decoded body assets already exercised by 3001."""
from pathlib import Path
import hashlib
import importlib.util
import json

SOURCE_CONFIG = Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114/unified-startup-2807/runtime/unified-20261115-010418-ea93dd69/ot-00-ea93dd69/resolved-config.json")
CONFIG_SHA = "e311366ea4b9eba60f2a8b84fe17ef5bc979042873ac197f23485d0e3b13e274"
CACHE = Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114/ot-source-image-2803/bytes-r01")

def base_prepare():
    source = Path(__file__).resolve().parents[1] / "prepare.py"
    spec = importlib.util.spec_from_file_location("ot3112_base_prepare", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def sidecar_result(sidecar):
    return base_prepare().sidecar_result(sidecar)

def prepare(fresh_runtime_dir, request):
    prepared = base_prepare().prepare(fresh_runtime_dir, request)
    raw = SOURCE_CONFIG.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CONFIG_SHA:
        raise ValueError("OT body image config drift")
    image = json.loads(raw)["request"]["imageSemantics"]
    for row in image["dataIndex"].values():
        if hashlib.sha256((CACHE / row["file"]).read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("OT body image cache drift: " + row["file"])
    prepared["request"]["imageSemantics"] = image
    prepared.setdefault("resourceRoots", {})["ot.image-data"] = str(CACHE)
    return prepared
