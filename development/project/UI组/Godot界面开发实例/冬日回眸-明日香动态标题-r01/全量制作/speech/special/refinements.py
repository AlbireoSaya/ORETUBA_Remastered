"""WINGS-SPEECH-03. Revisions to the immutable first batch in profiles.py."""
from copy import deepcopy
import profiles

def refine():
    rows = deepcopy(profiles.rows)
    # Keep the first pixel of the lower rim at full thickness as the jaw rises.
    for name in ('ban01g', 'chi01a', 'chi01c', 'chi01d', 'chi01f', 'dai01b',
                 'sak01c', 'sak02c', 'ten01g'):
        r = rows['portrait:' + name]
        assert r['kind'] == 'cavity'
        r['carry'] = 1.0
    # These two grins are next to the cigarette. Separate the teeth within the
    # allowed space, leaving the cigarette, goatee, and outer cheek untouched.
    for name in ('chi01b', 'chi01i'):
        r = rows['portrait:' + name]
        assert r['kind'] == 'teeth'
        r['enamel'] = .54
    return rows

