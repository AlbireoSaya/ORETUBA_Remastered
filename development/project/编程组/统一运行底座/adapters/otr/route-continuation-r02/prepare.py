from pathlib import Path
import importlib.util

base = Path(__file__).resolve().parent.parent / 'shared-save-r06/prepare_slots.py'
spec = importlib.util.spec_from_file_location('otr_r02_restore_slots', base)
original = importlib.util.module_from_spec(spec)
spec.loader.exec_module(original)

def prepare(runtime, request):
    result = original.prepare(runtime, request)
    result['resourceRoots']['post17Capture'] = str(runtime)
    # The reused r06 fixture resolves check.tjs through post17Capture.
    client = request['continuationClient']
    (runtime / 'check.tjs').write_text('Scripts.execStorage('+client+');\n', encoding='utf-8')
    return result
