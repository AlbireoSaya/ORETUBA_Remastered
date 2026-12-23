"""Reuse the verified slot binding and runtime wrapper for a separate diagnostic."""
from pathlib import Path
import importlib.util

path = Path(__file__).resolve().parents[1] / 'route-continuation-r02/prepare.py'
spec = importlib.util.spec_from_file_location('otr_mid_branch_prepare_base', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
prepare = module.prepare
