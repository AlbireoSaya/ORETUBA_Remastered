"""Pack a fixed diagnostic overlay only. Never accepts a delivery target."""
from pathlib import Path
import hashlib
import sys
import json
import re
from diagnose import F, HERE

if __name__ == '__main__':
    label, pin = sys.argv[1:]
    if not re.fullmatch('profile-(?:base|test)[0-9]+', label):
        raise ValueError('expected trace label')
    folder = HERE / label
    raw = (folder / 'diagnostic.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError('changed diagnostic source list')
    table = json.loads(raw)
    changes = {}
    for name, row in table.items():
        file = folder / 'project' / name
        if not file.resolve(strict=True).is_relative_to(folder / 'project'):
            raise ValueError(name)
        data = file.read_bytes()
        if hashlib.sha256(data).hexdigest() != row['diagnostic']:
            raise ValueError(name)
        changes[name] = data
    sys.path.insert(0, str(F.parent / 'release'))
    from motion_pack import diagnostic
    path = diagnostic('performance', label, changes)
    delta = json.loads(path.with_name('delta.json').read_bytes())
    assert delta['diagnostic'] and not delta['publishable']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == delta['pck']
    print(label, delta['pck'], delta['bytes'])
