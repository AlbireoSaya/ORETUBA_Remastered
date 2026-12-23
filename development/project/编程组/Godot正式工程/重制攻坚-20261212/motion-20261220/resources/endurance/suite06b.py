"""Production 09. Five externally supplied pins, a single offline handoff and the intact 3 x 8 runner."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from suite05 import (v,lock as history,fixed,signed,read,sha,need,HEX,HERE,ROOT,I,RUNS,BASE,
                     GAME,DONOR,OUT,CASES,SEQUENCE,LOCKS,FIXTURES,prior)
from suite04 import F

LABEL='tools03-motion09'
LOAD='load-motion09'
SOURCE=F/'release/tools09b'
BRIDGE='bridge:r13:b6a51a0b403b602d0e8d188a38ff9c7d67f21f75ac5ea69a948b8b50c5c349e4'
ACTOR={'motion/faces/face.gd','motion/faces/portrait.gdshader'}
BRFILES={'formal/player.gd','formal/presentation.gd','motion/bridge.gd'}
LAST='73c43a379e085ea01a89c8fa01a2e48f1782d8839f3952fb384fa77f2424f3a8'

def inputs(label,*pins):
    need(label==LABEL and len(pins)==5 and all(type(h)is str and HEX(h) for h in pins),'five 09 pins required')

def reference():
    fixed(HERE/'suite05.py',LAST)
    scripts,parent,evidence=history()
    scripts['suite06.py']=sha(HERE/'suite06.py')
    bridge=signed(F/'bridge/seals/r13.json',BRIDGE.split(':')[-1])
    need(bridge['files'].keys()==BRFILES and set(v.old.RUNTIME)>=ACTOR|BRFILES,'reference files')
    return scripts,parent,evidence['fixed_seals'],bridge['files']

def locked_tools(pin):
    # Do not read an interim calibration until the externally approved archive and all its sources match.
    with zipfile.ZipFile(fixed(RUNS/'tools09b.zip',pin))as z:
        locks=json.loads(z.read('manifest.json'))['files']
        names={k for k in locks if '/' not in k}
        need({'context09.py','pair09.py','motion09.py','lock09.py','bind09.py',
              'domain09.py','calibration09.json'}<=names,'tools09 coverage')
        for key in names:
            need(Path(key).name==key and HEX(locks[key]),'archive member')
            fixed(SOURCE/key,locks[key])
    calibration=signed(SOURCE/'calibration09.json',locks['calibration09.json'])
    need(calibration['format']=='wingless-formal-registration/1' and calibration['bridge']==BRIDGE and
         re.fullmatch('actors:r09:[a-f0-9]{64}',calibration['actors']) and calibration['files'].keys()==ACTOR,
         'registration identity')
    return locks,calibration

def members(parent,overlay,bridge,faces):
    before=parent['overlay']
    need(len(before)==152 and before.keys()==overlay.keys(),'152 members')
    diff={k for k in before if before[k]!=overlay[k]}
    need(diff==BRFILES|ACTOR,'five changed and 147 unchanged')
    for k in diff:
        owner='bridge' if k in BRFILES else 'actors'
        expected=bridge[k]if owner=='bridge'else faces[k]
        r=overlay[k]
        need(r=={**expected,'owner':owner} and r.keys()==before[k].keys() and r['owner']==before[k]['owner']
             and r['before']==before[k]['before'] and r['bytes']>0 and HEX(r['sha256'])
             and r['sha256']!=before[k]['sha256'],k)
    return sorted(diff)

def roster(rows,inherited,actor):
    need(len(inherited)==8 and re.fullmatch('actors:r09:[a-f0-9]{64}',actor)and
         rows==sorted([*inherited.values(),BRIDGE,actor]),'ten exact production seals')
    return {a:(t,h) for a,t,h in (row.split(':') for row in rows)}

def permissions(plan,ledger,parent):
    need(set(plan)=={'format','label','guide','base','measured','modules'} and
         plan['format']=='wingless-reviewed-inputs/1' and plan['base']==ledger['base']==BASE and
         plan['label']==ledger['label']==LABEL and plan['guide']==ledger['guide']==parent['guide'] and
         plan['modules']==ledger['modules'],'plan')
    need(ledger['format']=='wingless-motion-candidate/1' and ledger.get('publishable',True)is True
         and not {'diagnostic','qa_patch','diagnostic_marker','qa_marker_sha256'}.intersection(ledger)
         and ledger['sidecars']==parent['sidecars'] and set(ledger['sidecars'])=={prior.BUNDLE},'production only')
    need(isinstance(plan['measured'],dict) and len(plan['measured'])==1 and all(r['decision']=='tested-approved'
         and r['module']==v.old.PAIR['performance']for r in plan['measured'].values()),'roll05c')

def coverage(ledger,delta,verdict,expected):
    scripts={k:r['sha256']for k,r in ledger['overlay'].items()if k.endswith('.gd')}
    need(verdict['ok']is True and ledger['label']==verdict['label']==expected['label']==LABEL and
         verdict['delta']==expected['delta']==delta and ledger['pck']==verdict['pck']==expected['pck'],'09 preload identity')
    need(expected['markers']is False and expected['runner']==v.LOADER_SHA and expected['seat']==LOCKS['seat.py']
         and expected['scripts']==scripts and verdict['scripts']==len(scripts)==81 and
         verdict['prelude']==len(expected['parents'])==10 and expected['parents'].keys()<=scripts.keys()
         and expected['order']==sorted(expected['parents'])+sorted(scripts.keys()-expected['parents'].keys()),
         'preload coverage')

def replay(ledger,delta,plan_pin,verdict_pin):
    folder=RUNS/LOAD
    proof=signed(folder/'verdict.json',verdict_pin)
    coverage(ledger,delta,proof,signed(folder/'expected.json',proof['bindings']['expected.json']))
    for cmd in ([SOURCE/'motion09.py','check',LABEL,'--plan-sha256',plan_pin,'--sha256',delta,'--archived'],
                [v.LOADER,LABEL,delta,ledger['pck'],LOAD,'--replay',verdict_pin]):
        subprocess.run([sys.executable,'-B','-I','-X','utf8',*cmd],cwd=ROOT,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    fixed(folder/'verdict.json',verdict_pin)

def files_for(folder,ledger,runtime):
    pack=fixed(folder/'Wingless.pck',ledger['pck'])
    need(pack.stat().st_size==ledger['bytes']and not pack.samefile(GAME/'Wingless.pck'),'candidate isolation')
    extra=ledger['sidecars'][prior.BUNDLE]
    side=fixed(prior.TARGET,extra['sha256'])
    need(side.relative_to(ROOT).as_posix()==extra['source']and side.stat().st_size==extra['bytes'],'resources r02')
    with side.open('rb')as stream:
        need(stream.read(40)==b'WMOTION1'+bytes.fromhex(runtime['motion/resources/index.json']),'header')
    files={'Wingless.pck':pack,prior.BUNDLE:side}
    fixed(GAME/'Wingless.pck',BASE)
    for name,row in read(I/'base/data.json').items():
        fixed(GAME/name,row['sha256'])
    for name,row in read(I/'base/root.json').items():
        if name.endswith(('.exe','.dll')):where=DONOR
        elif name.startswith('wingless_display')or name=='override.cfg':where=I/'base/backup'
        else:continue
        files[name]=fixed(where/name,row['sha256'])
        need(not files[name].samefile(GAME/name),'isolated '+name)
    return files

def specification(label,pck,delta,plan_sha,archive,verdict):
    inputs(label,pck,delta,plan_sha,archive,verdict)
    scripts,parent,inherited,bridge=reference()
    locks,calibration=locked_tools(archive)
    folder=v.seat.confined(RUNS/label,RUNS)
    planfile=RUNS/'tools03'/(label+'.plan.json')
    plan=signed(planfile,plan_sha)
    ledger=signed(folder/'delta.json',delta)
    need(ledger['pck']==pck,'explicit PCK')
    permissions(plan,ledger,parent)
    owners=roster(plan['modules'],inherited,calibration['actors'])
    diff=members(parent,ledger['overlay'],bridge,calibration['files'])
    runtime=v.sealed(folder,ledger,owners)
    replay(ledger,delta,plan_sha,verdict)
    approval=RUNS/'tools03'/(label+'.qualification.json')
    evidence=sha(approval)
    proof=signed(approval,evidence)
    need(proof['plan_sha256']==plan_sha and proof['delta_sha256']==delta and proof['pck']==pck and
         proof['diagnostic']is False and proof['label']==label,'qualification')
    fixed(planfile,plan_sha)
    fixed(folder/'delta.json',delta)
    files=files_for(folder,ledger,runtime)
    spec=dict(pck=pck,revision=label,delta=delta,plan=plan_sha,qualification=evidence,diagnostic=False,
        release_archive=archive,release_entry=locks['motion09.py'],calibration=locks['calibration09.json'],
        preload=LOAD,verdict=verdict,preload_runner=v.LOADER_SHA,pins={k:v.seed(k)[1]for k in FIXTURES},
        runtime=runtime,tools=scripts,locks=LOCKS,files={k:sha(x)for k,x in files.items()},
        cases=CASES,loops=8,timing=prior.timing(),modules=plan['modules'],changed_from_06=diff)
    need(spec['files']['Wingless.pck']==pck and spec['files'][prior.BUNDLE]==ledger['sidecars'][prior.BUNDLE]['sha256'],
         'manifest changed')
    return hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest(),spec,files

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    cli.add_argument('action',choices=('check','run'))
    cli.add_argument('revision',choices=(LABEL,))
    cli.add_argument('sha256')
    cli.add_argument('delta')
    for name in ('plan','tools','verdict'):
        cli.add_argument('--'+name+'-sha256',required=True)
    cli.add_argument('--batch')
    cli.add_argument('--handoff')
    args=cli.parse_args()
    if args.action=='run':
        need(HEX(args.handoff or '') and re.fullmatch('[a-z][a-z0-9_-]{1,30}',args.batch or ''),'assigned handoff')
        need(not(OUT/args.batch).exists(),'batch exists')
    key,spec,files=specification(args.revision,args.sha256,args.delta,args.plan_sha256,args.tools_sha256,args.verdict_sha256)
    if args.action=='check':
        print('offline only',key,'changes',spec['changed_from_06'],'timing',spec['timing'])
        sys.exit(0)
    need(key==args.handoff,'wrong handoff')
    batch=OUT/args.batch
    batch.mkdir()
    v.seat.confined(batch,OUT)
    v.emit(batch/'suite.json',dict(spec=spec,handoff=key,cases=SEQUENCE))
    for case in SEQUENCE:
        v.execute(case,batch/case,spec,files)
    header=read(batch/'suite.json')
    need(header['cases']==SEQUENCE and header['spec']['loops']==8 and header['spec']==json.loads(json.dumps(spec))
         and header['handoff']==key,'three complete cases')
    prior.evaluator.audit(batch,True)
    v.old.all_cycles(read(batch/'report.json')['records'])
    print('Complete production run',key,sha(batch/'report.json'))
