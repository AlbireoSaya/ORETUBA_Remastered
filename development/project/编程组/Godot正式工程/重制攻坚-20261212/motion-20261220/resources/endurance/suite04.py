"""Formal tools03-motion08. Read-only checks; only an appointed private-seat operator may run."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import suite03 as old
from suite03 import (need,signed,sha,fixed,read,prior,F,I,ROOT,HERE,OUT,RUNS,GAME,DONOR,
                     BASE,HEX,OWNERS,RUNTIME,LOCKS,CASES,FIXTURES,SEQUENCE,seat,seed,execute)

LABEL='tools03-motion08'
LOAD='load-motion08'
SOURCE=F/'release/tools08'
LOADER=F/'release/diagnostic/preload_host.py'
LOADER_SHA='f0b807ac1ece6dfc00ec25a8d65fc122e444f8cc9f2cb95fb3703f8462fa5a89'
OLD_ENTRY='d9fd3da8cff49eacff64a1c75cec8274fd79b48ca5c7f50a2eedff3cfd97097b'
D06='83f880a42c9001d277e033e2f2740a4139a17ad4a2619b8d930f44b3dc76b765'
A08={'motion/faces/face.gd'}
B12={'motion/bridge.gd','formal/presentation.gd','formal/player.gd'}

def baseline():
    fixed(HERE/'suite03.py',OLD_ENTRY)
    fixed(LOADER,LOADER_SHA)
    tools,rule=old.tools()
    tools['suite04.py']=sha(HERE/'suite04.py')
    doc=signed(RUNS/'tools03-motion06/delta.json',D06)
    need(doc['label']=='tools03-motion06'and doc['sidecars']==rule['sidecars']and
         len(doc['overlay'])==152 and doc['guide']==rule['guide'],'06 parent')
    return tools,doc

def release_tools(pin):
    need(HEX(pin),'approved tools08 archive')
    with zipfile.ZipFile(fixed(RUNS/'tools08.zip',pin))as z:
        locks=json.loads(z.read('manifest.json'))['files']
        files={k:v for k,v in locks.items()if '/'not in k}
        need({'context08.py','motion08.py','pair08.py'}<=set(files),'incomplete tool set')
        for k,h in files.items():
            need(Path(k).name==k and HEX(h),'tool key')
            fixed(SOURCE/k,h)
    return files['motion08.py']

def roster(doc,specs):
    need(type(specs)is list and specs==sorted(specs)and len(specs)==10,'sorted ten full modules')
    parent={line.split(':')[0]:line for line in doc['modules']}
    keys={}
    for line in specs:
        k,t,h=line.split(':')
        need(k in OWNERS and k not in keys and HEX(h),'bad owner')
        if k in ('actors','bridge'):
            need(t=={'actors':'r08','bridge':'r12'}[k] and h!=parent[k].split(':')[-1],'wrong replacement')
        else:
            need(line==parent[k],'unapproved change '+k)
        keys[k]=(t,h)
    need(keys.keys()==OWNERS,'incomplete')
    return keys

def changed(doc,overlay):
    before=doc['overlay']
    need(before.keys()==overlay.keys() and all(before[k]['owner']==overlay[k]['owner'] for k in before),'ownership')
    diff={k for k in before if before[k]!=overlay[k]}
    need(diff==A08|B12 and all(before[k]['sha256']!=overlay[k]['sha256'] for k in diff),
         'requires three bridge members and one actor face')
    return sorted(diff)

def joined(doc,plan,ledger):
    need(set(plan)=={'label','base','format','modules','guide','measured'} and
         plan['format']=='wingless-reviewed-inputs/1' and plan['label']==ledger['label']==LABEL and
         plan['guide']==ledger['guide']==doc['guide'] and plan['base']==ledger['base']==BASE and
         plan['modules']==ledger['modules'],'approved plan')
    need(ledger['format']=='wingless-motion-candidate/1' and ledger.get('publishable',True)is True and
         not {'diagnostic','diagnostic_marker','qa_patch','qa_marker_sha256'}.intersection(ledger),'production only')
    need(ledger['sidecars']==doc['sidecars'] and set(ledger['sidecars'])=={prior.BUNDLE},'wrong sidecar')
    need(len(plan['measured'])==1 and all(r['module']==old.PAIR['performance'] and r['decision']=='tested-approved'
         for r in plan['measured'].values()),'measured performance')
    return roster(doc,plan['modules']),changed(doc,ledger['overlay'])

def sealed(folder,ledger,owners):
    indexed={}
    for owner,(tag,h)in owners.items():
        obj=signed(folder/'seals'/(owner+'.json'),h)
        need(obj['format']=='wingless-motion-seal/1' and obj['module']==owner and obj['version']==tag and
             obj['base']==BASE and not (obj['files'].keys()&indexed.keys()),'full archived seal '+owner)
        extras={}
        if owner=='resources':
            extras={prior.BUNDLE:{**ledger['sidecars'][prior.BUNDLE],'source':'I/r02/'+prior.BUNDLE}}
        need(obj['sidecars']==extras,'extra sidecar')
        indexed.update({k:{**v,'owner':owner}for k,v in obj['files'].items()})
    need(len(indexed)==152 and indexed==ledger['overlay'],'actual owner signatures')
    return {k:indexed[k]['sha256']for k in RUNTIME}

def preload_scope(verdict,expected,ledger,delta):
    scripts={k:r['sha256']for k,r in ledger['overlay'].items() if k.endswith('.gd')}
    need(verdict['ok']is True and verdict['label']==expected['label']==ledger['label']==LABEL and
         verdict['pck']==expected['pck']==ledger['pck'] and verdict['delta']==expected['delta']==delta,
         'preload does not belong to candidate')
    need(expected['markers']is False and expected['runner']==LOADER_SHA and expected['seat']==LOCKS['seat.py']
         and verdict['scripts']==len(scripts)==81 and expected['scripts']==scripts and
         verdict['prelude']==len(expected['parents'])==10 and set(expected['parents'])<=set(scripts)
         and expected['order']==sorted(expected['parents'])+sorted(scripts.keys()-expected['parents'].keys()),
         'preload coverage')

def replay(ledger,delta,pck,plan_pin,verdict_pin):
    load=RUNS/LOAD
    verdict=signed(load/'verdict.json',verdict_pin)
    expected=signed(load/'expected.json',verdict['bindings']['expected.json'])
    preload_scope(verdict,expected,ledger,delta)
    # Neither command has a build, launch, or install action.
    for cmd in ([SOURCE/'motion08.py','check',LABEL,'--plan-sha256',plan_pin,'--sha256',delta,'--archived'],
                [LOADER,LABEL,delta,pck,LOAD,'--replay',verdict_pin]):
        subprocess.run([sys.executable,'-B','-I','-X','utf8',*cmd],check=True,cwd=ROOT,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    fixed(load/'verdict.json',verdict_pin)

def specification(label,pck,delta,plan_sha,archive,verdict):
    need(label==LABEL and all(HEX(h)for h in (pck,delta,plan_sha,archive,verdict)),'motion08 approvals')
    tools,doc=baseline()
    entry=release_tools(archive)
    folder=seat.confined(RUNS/label,RUNS)
    planfile=RUNS/'tools03'/(label+'.plan.json')
    plan=signed(planfile,plan_sha)
    ledger=signed(folder/'delta.json',delta)
    need(ledger['pck']==pck,'explicit PCK')
    owners,diff=joined(doc,plan,ledger)
    runtime=sealed(folder,ledger,owners)
    replay(ledger,delta,pck,plan_sha,verdict)
    approval=RUNS/'tools03'/(label+'.qualification.json')
    evidence=sha(approval)
    proof=signed(approval,evidence)
    need(proof['plan_sha256']==plan_sha and proof['delta_sha256']==delta and proof['pck']==pck and
         proof['diagnostic']is False and proof['label']==label,'qualification')
    fixed(planfile,plan_sha)
    fixed(folder/'delta.json',delta)
    pack=fixed(folder/'Wingless.pck',pck)
    need(pack.stat().st_size==ledger['bytes'] and not pack.samefile(GAME/'Wingless.pck'),'isolated candidate')
    extra=ledger['sidecars'][prior.BUNDLE]
    side=fixed(prior.TARGET,extra['sha256'])
    need(side.relative_to(ROOT).as_posix()==extra['source'] and side.stat().st_size==extra['bytes'],'resource file')
    with side.open('rb') as stream:
        need(stream.read(40)==b'WMOTION1'+bytes.fromhex(runtime['motion/resources/index.json']),'sidecar header')
    files={'Wingless.pck':pack,prior.BUNDLE:side}
    fixed(GAME/'Wingless.pck',BASE)
    for name,row in read(I/'base/data.json').items():
        fixed(GAME/name,row['sha256'])
    for name,row in read(I/'base/root.json').items():
        if name.endswith(('.exe','.dll')):where=DONOR
        elif name.startswith('wingless_display') or name=='override.cfg':where=I/'base/backup'
        else:continue
        files[name]=fixed(where/name,row['sha256'])
        need(not files[name].samefile(GAME/name),'isolated '+name)
    spec=dict(pck=pck,revision=label,delta=delta,plan=plan_sha,qualification=evidence,diagnostic=False,
        release_archive=archive,release_entry=entry,preload=LOAD,verdict=verdict,preload_runner=LOADER_SHA,
        pins={k:seed(k)[1]for k in FIXTURES},runtime=runtime,tools=tools,locks=LOCKS,
        files={k:sha(v)for k,v in files.items()},cases=CASES,loops=8,timing=prior.timing(),
        modules=plan['modules'],changed_from_06=diff)
    need(spec['files']['Wingless.pck']==pck and spec['files'][prior.BUNDLE]==extra['sha256'],'manifest changed')
    return hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest(),spec,files

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    cli.add_argument('action',choices=('check','run'))
    cli.add_argument('revision',choices=(LABEL,))
    cli.add_argument('sha256')
    cli.add_argument('delta')
    cli.add_argument('--plan-sha256',required=True)
    cli.add_argument('--tools-sha256',required=True)
    cli.add_argument('--verdict-sha256',required=True)
    cli.add_argument('--batch')
    cli.add_argument('--handoff')
    args=cli.parse_args()
    if args.action=='run':
        need(HEX(args.handoff or '') and re.fullmatch('[a-z][a-z0-9_-]{1,30}',args.batch or ''),'assigned seat handoff')
        need(not (OUT/args.batch).exists(),'batch exists')
    key,spec,files=specification(args.revision,args.sha256,args.delta,args.plan_sha256,args.tools_sha256,args.verdict_sha256)
    if args.action=='check':
        print('offline only',key,'changes',spec['changed_from_06'],'timing',spec['timing'])
        sys.exit(0)
    need(key==args.handoff,'wrong handoff')
    batch=OUT/args.batch
    batch.mkdir()
    seat.confined(batch,OUT)
    emit(batch/'suite.json',dict(spec=spec,handoff=key,cases=SEQUENCE))
    for case in SEQUENCE:
        execute(case,batch/case,spec,files)
    header=read(batch/'suite.json')
    need(header['cases']==SEQUENCE and header['spec']['loops']==8 and header['spec']==json.loads(json.dumps(spec))
         and header['handoff']==key,'three full cases')
    prior.evaluator.audit(batch,True)
    old.all_cycles(read(batch/'report.json')['records'])
    print('Complete production run',key,sha(batch/'report.json'))
