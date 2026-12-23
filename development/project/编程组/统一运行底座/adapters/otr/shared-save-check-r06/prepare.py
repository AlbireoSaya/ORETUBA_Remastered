from pathlib import Path
import importlib.util
p=Path(__file__).resolve().parent.parent/'shared-save-r06/prepare_slots.py'
spec=importlib.util.spec_from_file_location('otr_shared_slot_preparation',p)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
prepare=mod.prepare
