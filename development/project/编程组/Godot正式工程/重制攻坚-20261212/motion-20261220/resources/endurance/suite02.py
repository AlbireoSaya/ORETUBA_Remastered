"""Formal r02 three-case run. Only the assigned seat operator may call run."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import sys

from suite import (HERE,ROOT,I,F,OUT,M,BASE,KEYS,CASES,FIXTURES,LOCKS,DONOR,GAME,
                   seat,seed,fixed,read,need,sha,emit,execute)
sys.path.insert(0,str(HERE))
import report as evaluator
need(Path(evaluator.__file__).resolve()==HERE/'report.py','wrong evaluator')

RES='fe14e2dc917ef516405fdb24d6b6a10fda7478800e273735045ffec6550756f4'
ACT='34fe6af636f8a11105129005575fb7192d2608043e55d6c4806b766a319e72df'
DATA='57f0908fd8831b31a82073a40720a6dcc5491cc388dae76c2f28d386ef13e6bb'
HISTORY='2a64ddac776abfab802f560884265894b58e729dd7f85131fdb45629ca332bc7'
RUNTIME=KEYS+['motion/resources/contract.gd','motion/faces/companion.gd',
              'motion/faces/lids.json','motion/faces/joins.json','motion/identity/source-OTV.json']
BUNDLE='WinglessMotion.assets'
TARGET=I/'resources/r02'/BUNDLE
OWNERS=set('actors bridge endings events identity options resources title voice'.split())

def timing():
    pair=1600+8*(4800+3700+2*390)
    intro=1600+8*(2800+2700+2*390+1300+1450+3*(340+280)+2*260+740)
    need(list(CASES)==['pair-low','pair-off','intro-low'],'sequence')
    return {'minimum_requested_wait_ms':[pair,pair,intro],'fixed_ms':2*pair+intro,
            'runner_limit_s':sum(r[2]for r in CASES.values()),
            'probe_limit_s':[r[2]-8 for r in CASES.values()]}

def env():
    need(sys.dont_write_bytecode and ROOT.drive.upper()=='X:' and seat.I==I,'python -B on X')
    seat.confined(OUT)
    for k in ('TEMP','TMP','TMPDIR'):
        need(Path(os.environ[k]).resolve()==OUT,'set temporary folder to endurance')
    old=read(fixed(OUT/'offline01.json',HISTORY))
    for name,h in old['tooling'].items():
        fixed(HERE/name,h)
    for name,h in LOCKS.items():
        fixed(M/name,h)
    return {k:sha(HERE/k)for k in ('probe.gd','prior.py','suite.py','suite02.py','report.py')}

def qualified(ledger):
    need(ledger['format']=='wingless-motion-candidate/1' and ledger['base']==BASE
         and not ledger.get('diagnostic') and not ledger.get('diagnostic_marker')
         and ledger.get('publishable',True) is True and not ledger.get('qa_marker_sha256'),
         'formal non-diagnostic candidate only')
    modules={}
    for line in ledger['modules']:
        owner,version,h=line.split(':')
        need(owner not in modules and re.fullmatch('[a-z][a-z0-9_-]*',owner)and
             re.fullmatch('[a-z][a-z0-9_-]*',version) and re.fullmatch('[0-9a-f]{64}',h),'module identity')
        modules[owner]=(version,h)
    need(OWNERS<=modules.keys() and modules['resources']==('r02',RES),'r02 plus complete owners')
    seals={}
    for owner in ('resources','actors','identity'):
        version,h=modules[owner]
        seal=read(fixed(F/owner/'seals'/(version+'.json'),h))
        need(seal['module']==owner and seal['version']==version and seal['base']==BASE,owner)
        for name,record in seal['files'].items():
            need(ledger['overlay'][name]=={**record,'owner':owner},'owner overlay '+name)
        seals[owner]=seal
    # Actor or identity patches outside this resource interface are allowed if
    # they retain the signed owner mapping, actor sampling code and donor tables.
    for owner,v,h in [('actors','r05',ACT),('identity','r03',DATA)]:
        previous=read(fixed(F/owner/'seals'/(v+'.json'),h))['files']
        if owner=='actors':
            selected=['motion/faces/'+s for s in ('companion.gd','lids.json','joins.json','speech.gd','speech.json')]
        else:
            selected=[k for k in previous if '/profile-'in k or k.endswith('/source-OTV.json')]
        need(selected and all(previous[k]==seals[owner]['files'][k]for k in selected),owner+' changed resource inputs')
    r=seals['resources']['sidecars'][BUNDLE]
    need(r['source']=='I/r02/'+BUNDLE and ledger['sidecars'][BUNDLE]==
         {**r,'source':TARGET.relative_to(ROOT).as_posix()},'r02 sidecar pin')
    return {k:ledger['overlay'][k]['sha256'] for k in RUNTIME}

def make_spec(revision,pin,delta):
    tools=env()
    need(re.fullmatch('[a-z][a-z0-9_-]{1,40}',revision),'revision')
    path=seat.confined(I/'release'/revision,I/'release')
    ledger=read(fixed(path/'delta.json',delta))
    need(ledger['pck']==pin and ledger['label']==revision,'wrong release')
    runtime=qualified(ledger)
    pack=fixed(path/'Wingless.pck',pin)
    need(ledger['bytes']==pack.stat().st_size and not pack.samefile(GAME/'Wingless.pck'),'isolated candidate')
    files={'Wingless.pck':pack}
    for name,r in ledger['sidecars'].items():
        need(re.fullmatch(r'Wingless[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+',name) and name not in files,name)
        v=ROOT/r['source']
        need(v.is_relative_to(I)and not v.is_relative_to(I/'base')and '..'not in v.parts,'sidecar scope')
        need(fixed(v,r['sha256']).stat().st_size==r['bytes'],'sidecar length')
        files[name]=v
    need(files[BUNDLE]==TARGET,'sidecar')
    fixed(GAME/'Wingless.pck',BASE)
    for name,row in read(I/'base/data.json').items():
        fixed(GAME/name,row['sha256'])
    for name,row in read(I/'base/root.json').items():
        if name.endswith(('.exe','.dll')):where=DONOR
        elif name.startswith('wingless_display') or name=='override.cfg':where=I/'base/backup'
        else:continue
        files[name]=fixed(where/name,row['sha256'])
        need(not files[name].samefile(GAME/name),'isolated '+name)
    spec=dict(pck=pin,revision=revision,delta=delta,diagnostic=False,pins={k:seed(k)[1]for k in FIXTURES},
              runtime=runtime,tools=tools,locks=LOCKS,files={k:sha(v)for k,v in files.items()},
              cases=CASES,loops=8,timing=timing(),modules=ledger['modules'])
    key=hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()
    return key,spec,files

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('check','run'))
    parser.add_argument('revision')
    parser.add_argument('sha256')
    parser.add_argument('delta')
    parser.add_argument('--handoff')
    parser.add_argument('--batch')
    parser.add_argument('--case',action='append',choices=CASES)
    args=parser.parse_args()
    key,spec,files=make_spec(args.revision,args.sha256,args.delta)
    if args.action=='check':
        print('offline only',key,spec['timing'])
        sys.exit(0)
    need(args.handoff==key and re.fullmatch('[a-z][a-z0-9_-]{1,30}',args.batch or ''),'seat handoff')
    cases=args.case or list(CASES)
    need(len(set(cases))==len(cases),'duplicate case')
    batch=OUT/args.batch
    batch.mkdir()
    seat.confined(batch,OUT)
    emit(batch/'suite.json',dict(spec=spec,handoff=key,cases=cases))
    for case in cases:
        execute(case,batch/case,spec,files)
    evaluator.audit(batch,True)
