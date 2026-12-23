from pathlib import Path
import importlib.util


def prepare(fresh_runtime_dir, request):
    base = Path(__file__).resolve().parents[1] / "prepare.py"
    spec = importlib.util.spec_from_file_location("unified_ot_base_prepare", base)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.prepare(fresh_runtime_dir, request)
