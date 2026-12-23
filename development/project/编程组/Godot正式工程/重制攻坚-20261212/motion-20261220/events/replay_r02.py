"""Verify the archived r01 review surface, then stage only the authorized five-file r02 delta."""
from measure import HERE,OUT,I,sha,json,checked,encode,write_new,require
import argparse

OLD='09aa5568b444c45a5b629483245c7d1440ef47138ed681ab3a372e0eac46a227'
BEFORE='3ca4feab3a1d3fed4550f7bf065b093c4950fee92cb00d7a095701a956ebd30c'
AFTER='740705a3ea07cb1e5ac245dfc0b4399f6801df5e94e773ede7aa9a855d55792a'
PROOF='f1c8d9d4d2dcb6001ce8641e3ccebe4726e9e19945e8199981518e1105b6a606'
EDGES='8c1b253f351fa1301ea21d127611d7a6974bd26b7457e06cc3472711aa471be5'
DELTA={'gallery/viewer.gd','motion/events.gd','motion/events/contract.gd',
       'motion/events/paper.gdshader','motion/events/surface.gd'}

def replay(stage=False):
    source=OUT/'candidate03'
    target=OUT/'candidate04'
    current=HERE/'project'
    seal=json.loads(checked(HERE/'seals/r01.json',OLD))
    prior=json.loads(checked(source/'manifest.json',BEFORE))
    upgrade=json.loads(checked(target/'manifest.json',AFTER))
    require(prior['revision']=='33' and upgrade['revision']=='41' and upgrade['candidate'],'inputs')
    require(set(prior['files'])==set(upgrade['files'])==set(seal['files']),'file set')
    require(set(k for k,v in prior['files'].items()if upgrade['files'][k]!=v)==DELTA,'changed files')
    require(len(prior['files'])==9 and {k:v['sha256']for k,v in seal['files'].items()}==prior['files'],'r01 source')
    checked(I/'release/combined01/seals/events.json',OLD)
    evidence=json.loads(checked(OUT/'seat02/result.json',PROOF))
    require(evidence['ok'] and evidence['proof']['checks']==123,'fixture')
    handoff=json.loads(checked(OUT/'seat02/handoff.json',evidence['handoff']))
    require(handoff['manifest']==AFTER and handoff['host']['old_events.gd']==prior['files']['motion/events.gd'],'AB probe')
    for k,h in evidence['frames'].items():
        checked(OUT/'seat02'/k,h)
    checked(target/'audit.json','a011ff0c97fb8ed1316b33f448d68da931f7c094da0f0318a46ac5568bdeb0ee')
    checked(target/'edges.json',EDGES)
    pending={}
    for name,stamp in prior['files'].items():
        original=checked(source/'project'/name,stamp)
        stamped=upgrade['files'][name]
        revised=checked(target/'project'/name,stamped)
        test={'gallery/viewer.gd':'event_viewer.gd','formal/otv_full_stage_host.gd':'event_otv.gd'}.get(name,name)
        require(handoff['host'][test]==stamped and checked(OUT/'seat02/host'/test,stamped)==revised,test)
        if stage:
            require((current/name).read_bytes()==original,'current source changed '+name)
            if name in DELTA:
                pending[name]=revised
    archive={'prior':OLD,'review':'candidate03/project','prior_manifest':BEFORE,'next_manifest':AFTER,
             'baseline':'combined01/seals/events.json','files':prior['files'],'changed':sorted(DELTA),
             'fixture':PROOF,'edge_check':EDGES,'production':False}
    if stage:
        require(not (HERE/'seals/r02.json').exists(),'already sealed')
        write_new(OUT/'r01-retained.json',encode(archive))
        for name,blob in pending.items():
            checked(current/name,prior['files'][name])
            (current/name).write_bytes(blob)
        for name,h in upgrade['files'].items():
            checked(current/name,h)
    else:
        require((OUT/'r01-retained.json').read_bytes()==encode(archive),'archive drift')
        pinned=json.loads((HERE/'seals/r02.json').read_bytes())
        require({n:r['sha256']for n,r in pinned['files'].items()}==upgrade['files'],'r02 source')
    print('original',OLD,'overlay',AFTER,'delta',len(DELTA),'archive',sha(encode(archive)))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--stage',action='store_true')
    replay(parser.parse_args().stage)
