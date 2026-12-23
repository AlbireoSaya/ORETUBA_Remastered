"""Delegate the existing branch-owned preparation from the new profiles."""
from pathlib import Path
import importlib.util

path = Path(__file__).resolve().parents[1] / 'route-continuation-r02/prepare.py'
spec = importlib.util.spec_from_file_location('otr_r03_prior_prepare', path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
prepare = module.prepare
