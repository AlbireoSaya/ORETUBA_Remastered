"""Create a fresh isolated lower-lip variant from the tested truepairs02 overlay."""
from build import DST, PIN
from measure import sha
from artwork import CANDIDATE
import difflib


def source():
    path=DST/'slot.gd'
    assert sha(path)==CANDIDATE
    original=path.read_text('utf8')
    candidate=original.replace('a small left cheek mark outside this box.',
                               'cheek and lower lip edges in the feathered margin.')
    candidate=candidate.replace('area.grow_side(SIDE_LEFT, 48.0)','area.grow_individual(48.0, 0.0, 0.0, 32.0)')
    assert sum(a!=b for a,b in zip(original.splitlines(),candidate.splitlines(),strict=True))==2
    return original,candidate


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    before,after=source()
    diff=''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),
         'body-02/slot.gd','body-02/lip/slot.gd'))
    folder=DST/'lip'
    folder.mkdir()
    for name,content in [('slot.gd',after),('slot.gd.diff',diff)]:
        file=folder/name
        with file.open('xb') as stream:
            stream.write(content.encode())
        print(file.name,sha(file))
