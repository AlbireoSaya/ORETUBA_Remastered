"""Verify before/after real full-body samples, excluding the separate eye and speech channels."""
from measure import HERE, T, ROOT, SCALES, PHASES, sha, read, lines, receipt, roster, summarize, json_value
import json
from collections import Counter
import numpy as np

KNOWN={'parts02':'861bc6e93b17623a12d0d5ed93e0181a0a228d304b6e717262052dc7d6e72b7e',
       'parts03':'45bf1c39bac6a85129544e6918edc8d557b2d3b65f53841d6f4adb3822119eb7'}


def audit():
    rows,profiles,manifest=roster()
    bodies={}
    receipts={}
    truth={}
    for label,h in KNOWN.items():
        report=T/'speech/inspection/body'/(label+'-body.json')
        assert sha(report)==h
        folder,probe=receipt(label,'inspector',manifest)
        bundle=probe['details']['landmarks']
        assert probe['window']==[1440,1080] and bundle['ok'] and not bundle['failures']
        body=read(report)
        assert body['run']==label and body['inspector']==sha(HERE/'inspector.gd')
        assert body['marks']==bundle['marks']==sha(folder/'landmarks.jsonl')
        assert body['binary']==sha(folder/'body.mesh')
        assert body['rows'].keys()==rows.keys()
        receipts[label]=dict(result=sha(folder/'result.json'),probe=sha(folder/'probe.json'),
                             landmarks=body['marks'],mesh=body['binary'],body_audit=h)
        bodies[label]=body
        truth[label]=lines(folder/'landmarks.jsonl')
    old,new=bodies.values()
    assert old['binary']==new['binary'] and old['pairs']==new['pairs'] and len(new['pairs'])==235
    moved=Counter()
    samples=Counter()
    present={}
    for a,b in zip(*truth.values(),strict=True):
        assert a['id']==b['id'] and a['t']==b['t'] and (a['id'],a['t']) not in present
        k=b['id'];t=b['t'];present[k,t]=True
        lhs=a['body'];rhs=b['body']
        assert a['ready'] and b['ready'] and lhs['ok'] and rhs['ok']
        if k in SCALES and t!=PHASES[-1]:
            visible=lhs.pop('body_pixels')
            assert visible!=rhs.pop('body_pixels') and len(visible)==64
            moved[k]+=1
            if t==PHASES[0]:
                for field in ('z','mapped_pivot','band'):
                    x=lhs['meta'].pop(field);y=rhs['meta'].pop(field)
                    assert x!=y
                    if field=='z':assert abs(y-SCALES[k])<1e-6
        elif t!=PHASES[-1]:
            assert len(lhs['body_pixels'])==64
            samples['matching_rgb']+=1
        assert lhs==rhs,(k,t)
        samples['whole_state_after_exceptions']+=1
    assert len(present)==1667*6 and moved.keys()==SCALES.keys() and set(moved.values())=={5}
    assert samples['matching_rgb']==8270
    rig=new['metrics']
    assert len(rig)==440 and len(old['metrics'])==440
    assert sum(r['vertices'] for r in rig.values())==1194808
    assert sum(r['triangles'] for r in rig.values())==2298456
    assert all(r['min_area']>0 and r['ink_smin']>0 for r in rig.values())
    assert all(r['body_stamps']==5 for r in new['rows'].values())
    assert {k for k,v in new['rows'].items()if v!=old['rows'][k]}==moved.keys()
    return dict(receipts=receipts,unchanged_rigs=True,pairs=len(new['pairs']),matching=samples,frame_bands_changed=moved,
                visible_samples=8335,grid_samples=10002,vertices=sum(r['vertices']for r in rig.values()),
                triangles=sum(r['triangles'] for r in rig.values()),summary=summarize(new))

if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(audit(),ensure_ascii=False,default=json_value))
