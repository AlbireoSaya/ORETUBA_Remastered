"""Offline contract unit tests. No game, runnable ledger, desktop or user state."""
from copy import deepcopy
import argparse
import hashlib
import json
import suite02 as s
from selfcheck import reject

def inspect():
    tools=s.env()
    # Exercise only the pure join on in-memory records. No mock PCK or release file.
    fixture={'format':'wingless-motion-candidate/1','base':s.BASE,'modules':[],'overlay':{},'sidecars':{}}
    versions={'actors':'r05','identity':'r03','resources':'r02'}
    for owner in sorted(s.OWNERS):
        revision=versions.get(owner,'r01')
        path=s.F/owner/'seals'/(revision+'.json')
        seal=s.read(path)
        fixture['modules'].append(':'.join([owner,revision,s.sha(path)]))
        fixture['overlay'].update({k:{**v,'owner':owner} for k,v in seal['files'].items()})
        if owner=='resources':
            entry=seal['sidecars'][s.BUNDLE]
            fixture['sidecars'][s.BUNDLE]={**entry,'source':s.TARGET.relative_to(s.ROOT).as_posix()}
    runtime=s.qualified(fixture)
    s.need(set(runtime)==set(s.RUNTIME)and len(runtime)==17,'pin count')
    new=fixture['sidecars'][s.BUNDLE]
    side=s.fixed(s.TARGET,new['sha256'])
    s.need(side.stat().st_size==new['bytes'],'actual sidecar')
    with side.open('rb')as fp:
        s.need(fp.read(40)==b'WMOTION1'+bytes.fromhex(runtime['motion/resources/index.json']),'registered sidecar')
    bad=[]
    for name,value in [('format','wingless-motion-combined-diagnostic/1'),('diagnostic',True),('diagnostic_marker','qa'),
                       ('publishable',False),('qa_marker_sha256','a'*64),('base','b'*64)]:
        bad.append((name,{**fixture,name:value}))
    for k in ('motion/resources/contract.gd','motion/resources/index.json','motion/faces/companion.gd',
              'motion/faces/lids.json','motion/faces/joins.json','motion/identity/source-OTV.json'):
        d=deepcopy(fixture)
        d['overlay'][k]['sha256']='c'*64
        bad.append((k,d))
    for key,value in [('source',(s.I/'resources'/s.BUNDLE).relative_to(s.ROOT).as_posix()),('bytes',79992215),('sha256','f'*64)]:
        d=deepcopy(fixture)
        d['sidecars'][s.BUNDLE][key]=value
        bad.append(('sidecar.'+key,d))
    d=deepcopy(fixture)
    d['modules'].append(d['modules'][0])
    bad.append(('duplicate',d))
    for owner,v in [('resources','r01'),('actors','r04'),('identity','r02')]:
        d=deepcopy(fixture)
        src=s.F/owner/'seals'/(v+'.json')
        d['modules']=[x if not x.startswith(owner+':') else ':'.join((owner,v,s.sha(src)))for x in d['modules']]
        d['overlay'].update({k:{**r,'owner':owner}for k,r in s.read(src)['files'].items()})
        bad.append(('legacy.'+owner,d))
    for key,d in bad:
        s.need(reject(lambda:s.qualified(d)),key)
    s.need(s.timing()['fixed_ms']==250480 and s.timing()['runner_limit_s']==535,'timings')
    return dict(scope='offline metadata unit test only',candidate_pck_tested=False,engine_tested=False,
        runtime_join_fields=len(runtime),rejected=[k for k,d in bad],timing=s.timing(),sidecar=new,
        resources=s.RES,previous_tests=s.HISTORY,tools=tools,tests=s.sha(s.HERE/'selfcheck02.py'))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--record',action='store_true')
    args=parser.parse_args()
    report=inspect()
    path=s.OUT/'offline02.json'
    if args.record:
        s.emit(path,report)
    if path.exists():
        s.need(s.read(path)==report,'test drift')
    print('offline only',report['runtime_join_fields'],len(report['rejected']),report['timing'])
