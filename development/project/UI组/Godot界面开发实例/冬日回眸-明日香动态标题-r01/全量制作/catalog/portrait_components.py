"""Snapshot signatures only for comparing the confirmed Hiyoko glasses correction."""
from inventory import *
OLD=HERE/'portrait-lock.json'
EYES=P/'project/motion/faces/lids.json'
RIG=P/'project/motion/portraits/index.json'
BEFORE=HERE/'portrait-r1-components.json'
def pieces():
    rows=read(RIG)['portraits']
    out={}
    for r in rows:
        eyes=r['facial'].pop('eyes',None)
        out[r['id']]=[r['character_id'],sha(js(r).encode()),sha(js(eyes).encode())]
    lids=read(EYES)
    return dict(rig=digest(RIG),lids=digest(EYES),components=out,
                associations={k:sha(js(p).encode())for k,p in lids.items()})
def initial():
    assert digest(OLD)=='6dc86e287d1758f388bfc5a5b830e75ef0768d9e639946d29f7aac3d26102739'
    data=pieces()
    assert data['rig']==read(OLD)['inputs'][rel(RIG)] and data['lids'].startswith('f484dab3d89199a68074288e')
    assert not BEFORE.exists()
    save(BEFORE,(js(data)+'\n').encode())
    print(data['rig'],data['lids'],digest(BEFORE))
if __name__=='__main__':
    assert __debug__
    initial()
