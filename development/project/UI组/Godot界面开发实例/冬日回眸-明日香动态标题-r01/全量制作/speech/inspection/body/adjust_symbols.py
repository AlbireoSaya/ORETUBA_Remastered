"""Narrow four-entry boundary correction after the raw and actual gallery reviews."""
from arch_build import OUT
from symbol_bounds import save
from measure import sha
import json,difflib
AFTER=OUT.parent/'face04'
PREV='644acf956d902576c2001afa6d395b8cdfcfe94eff9e460740a55581471c90c9'
MODS={
    'lr201c':('Rect2(579, 96, 73, 82)','Rect2(579, 96, 73, 82), Rect2(729, 62, 104, 93)'),
    'lr201h':('Rect2(737, 71, 78, 85)','Rect2(709, 61, 118, 105)'),
    'min01c':('Rect2(501, 421, 110, 106)','Rect2(501, 421, 150, 106)'),
    'miy04l':('Rect2(661, 244, 79, 79)','Rect2(607, 233, 133, 106)'),
}


def build():
    path=OUT/'slot.gd'
    assert sha(path)==PREV
    old=path.read_text('utf8')
    new=old
    for code,(start,end) in MODS.items():
        q=next(s for s in new.splitlines() if s.startswith('\t"portrait:'+code+'": ['))
        assert q.count(start)==1 and new.count(q)==1
        r=q.replace(start,end)
        assert r.count('Rect2(')<=4
        new=new.replace(q,r)
    assert sum(a!=b for a,b in zip(old.splitlines(),new.splitlines(),strict=True))==4
    AFTER.mkdir(exist_ok=True)
    delta=''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='arch01/slot.gd',tofile='face04/slot.gd'))
    return dict(before=PREV,after=save(AFTER/'slot.gd',new),diff=save(AFTER/'slot.gd.diff',delta),delta=MODS)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(build()))
