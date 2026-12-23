"""Read-only tools06 preflight. Only the assigned operator can use run with a separate handoff."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import suite02 as prior
from suite import F,HERE,ROOT,I,OUT,GAME,DONOR,BASE,LOCKS,CASES,FIXTURES,seed,seat,execute,read,fixed,need,sha,emit

T=F/'release/tools06'
RUNS=I/'release'
ARCHIVE='83ea10341f887e97015466798683ff67d54c2e67d49cf97a2523efa9af1bbf94'
SCOPE='b8b41242f9239d268371f44d84b9d60d1814a77716f4a91726deb078b18c181b'
PREVIOUS='d0be5911aec8714f0b3283016164a30e67cafc7644a881810ae93e109b37813f'
EYES={'motion/faces/'+n for n in ('face.gd','portrait.gdshader','joins.json')}
OWNERS=prior.OWNERS|{'performance'}
PAIR={'bridge':'bridge:r10:010ef0accb91832baacba05ab0732a4f11cfa5cafb0a6ed7a62c433f56e8afc7',
      'performance':'performance:roll05c:d7aaa49ee04ac350100730a4cceff6e71a83f2d1db52e4a07a16764ed4bbe010',
      'events':'events:r04:33e5a01594552c8d57dc750adb9f549b99ee045dc002372e7482433d60217041'}
RUNTIME=sorted(set(prior.RUNTIME)|EYES|{'formal/presentation.gd','formal/presentation_stage.gd',
                                        'formal/presentation_catalog.gd','formal/unified_picture_store.gd'})
HEX=re.compile('[0-9a-f]{64}').fullmatch
SEQUENCE=['pair-low','pair-off','intro-low']

def canon(obj):
    return (json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def signed(path,h):
    need(HEX(h),'digest')
    raw=fixed(path,h).read_bytes()
    obj=json.loads(raw)
    need(raw==canon(obj) and hashlib.sha256(raw).hexdigest()==h,'canonical '+path.name)
    return obj

def tools():
    files=prior.env()
    old=read(fixed(OUT/'offline02.json',PREVIOUS))
    need(files==old['tools'] and list(CASES)==SEQUENCE and old['timing']==prior.timing(),'observer or timing drift')
    files['suite03.py']=sha(HERE/'suite03.py')
    with zipfile.ZipFile(fixed(RUNS/'tools06.zip',ARCHIVE)) as z:
        locked=json.loads(z.read('manifest.json'))['files']
        for name in ('context06.py','motion06.py','pair06.json','selftest06.py'):
            fixed(T/name,locked[name])
        fixed(I/'performance/roll05c-sign01.json',locked['proof/roll05c-sign01.json'])
    rule=read(fixed(F/'release/tools05/scope05.json',SCOPE))
    need(rule['modules']['resources']=='resources:r02:'+prior.RES and rule['modules']['identity']=='identity:r03:'+prior.DATA,
         'identity, resource pair')
    return files,rule

def roster(rule,modules):
    need(type(modules)is list and len(modules)==10 and modules==sorted(modules),'ten sorted seals')
    exact=rule['modules']|PAIR
    actual={}
    for line in modules:
        owner,tag,h=line.split(':')
        need(owner in OWNERS and owner not in actual and HEX(h),'owner signature')
        if owner=='actors':
            need(re.fullmatch('r[0-9]{2,3}',tag) and int(tag[1:])>=7 and h!=exact[owner].split(':')[-1],
                 'retired actor')
        else:need(line==exact[owner],'unexpected '+owner)
        actual[owner]=(tag,h)
    need(actual.keys()==OWNERS,'exact owners')
    return actual

def delta_scope(before,now):
    need(before.keys()==now.keys() and len(now)==42,'actor footprint')
    changed={k for k in now if now[k]!=before[k]}
    need(changed and changed<=EYES and all(now[k]['sha256']!=before[k]['sha256']for k in changed),
         'nonempty actor eye change only')
    return sorted(changed)

def join(rule,plan,ledger):
    need(set(plan)=={'format','label','guide','base','measured','modules'} and
         plan['format']=='wingless-reviewed-inputs/1' and plan['base']==BASE and plan['guide']==rule['guide'] and
         plan['label']==ledger['label'] and plan['modules']==ledger['modules'],'reviewed plan')
    need(ledger['format']=='wingless-motion-candidate/1' and ledger['base']==BASE and ledger['guide']==plan['guide'] and
         not any(k in ledger for k in ('diagnostic','diagnostic_marker','qa_patch','qa_marker_sha256')) and
         ledger.get('publishable',True)is True,'production only')
    need(ledger['sidecars']==rule['sidecars'] and set(ledger['sidecars'])=={prior.BUNDLE},'one approved sidecar')
    actual=roster(rule,plan['modules'])
    need(isinstance(plan['measured'],dict) and len(plan['measured'])==1 and
         all(t['decision']=='tested-approved' and t['module']==PAIR['performance']for t in plan['measured'].values()),
         'measured pair')
    return actual

def inspect_seals(rule,actual,ledger,folder):
    expected={}
    changes=[]
    for owner,(tag,h)in actual.items():
        obj=signed(folder/'seals'/(owner+'.json'),h)
        need(obj['format']=='wingless-motion-seal/1' and obj['module']==owner and obj['version']==tag and obj['base']==BASE,
             owner+' signature')
        side={}
        if owner=='resources':
            side={prior.BUNDLE:{**rule['sidecars'][prior.BUNDLE],'source':'I/r02/'+prior.BUNDLE}}
        need(obj['sidecars']==side and not (expected.keys()&obj['files'].keys()),owner+' overlap')
        expected.update({k:{**v,'owner':owner}for k,v in obj['files'].items()})
        if owner=='actors':
            _,old,h0=rule['modules'][owner].split(':')
            historical=signed(F/'actors/seals'/(old+'.json'),h0)
            changes=delta_scope(historical['files'],obj['files'])
    need(len(expected)==152 and expected==ledger['overlay'],'candidate signed members')
    return changes,{k:expected[k]['sha256']for k in RUNTIME}

def official(label,pin,plan_pin):
    cmd=[sys.executable,'-B','-I','-X','utf8',str(T/'motion06.py'),'check',label,
         '--plan-sha256',plan_pin,'--sha256',pin,'--archived']
    subprocess.run(cmd,cwd=ROOT,check=True,creationflags=subprocess.CREATE_NO_WINDOW)

def specification(label,pck,delta,plan_sha):
    versions,rule=tools()
    need(re.fullmatch('tools03-[a-z0-9][a-z0-9_-]*',label)and all(HEX(x)for x in (plan_sha,pck,delta)),'approved pins')
    folder=seat.confined(RUNS/label,RUNS)
    planpath=RUNS/'tools03'/(label+'.plan.json')
    plan=signed(planpath,plan_sha)
    ledger=signed(folder/'delta.json',delta)
    need(plan['label']==label and ledger['pck']==pck,'candidate selection')
    actual=join(rule,plan,ledger)
    changes,runtime=inspect_seals(rule,actual,ledger,folder)
    # tools06 "check --archived" reconstructs the recipe from the actual packed members,
    # checks measured evidence, ordered calls, all actor links and the full resource boundary.
    official(label,delta,plan_sha)
    proof_path=RUNS/'tools03'/(label+'.qualification.json')
    evidence=sha(proof_path)
    proof=signed(proof_path,evidence)
    need(proof['plan_sha256']==plan_sha and proof['delta_sha256']==delta and proof['pck']==pck and
         proof['diagnostic']is False and proof['label']==label,'qualification')
    fixed(planpath,plan_sha)
    fixed(folder/'delta.json',delta)
    pack=fixed(folder/'Wingless.pck',pck)
    need(pack.stat().st_size==ledger['bytes'] and not pack.samefile(GAME/'Wingless.pck'),'isolated candidate')
    extra=ledger['sidecars'][prior.BUNDLE]
    side=fixed(prior.TARGET,extra['sha256'])
    need(side.relative_to(ROOT).as_posix()==extra['source'] and side.stat().st_size==extra['bytes'],'resource file')
    with side.open('rb')as stream:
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
              release_archive=ARCHIVE,pins={k:seed(k)[1]for k in FIXTURES},runtime=runtime,tools=versions,
              locks=LOCKS,files={k:sha(v)for k,v in files.items()},cases=CASES,loops=8,timing=prior.timing(),
              modules=plan['modules'],actor_changes=changes)
    need(spec['files']['Wingless.pck']==pck and spec['files'][prior.BUNDLE]==extra['sha256'],'manifest changed')
    return hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest(),spec,files

def all_cycles(result):
    need(set(result)==set(SEQUENCE) and all([r['round']for r in row['cycles']]==list(range(1,9))
         for row in result.values()),'eight complete cycles per path')

def complete(batch):
    header=read(batch/'suite.json')
    need(header['cases']==SEQUENCE and header['spec']['loops']==8 and header['spec']['release_archive']==ARCHIVE,
         'three full cases')
    prior.evaluator.audit(batch,True)
    all_cycles(read(batch/'report.json')['records'])
    print('Complete production run',header['handoff'],sha(batch/'report.json'))

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    cli.add_argument('action',choices=('check','run'))
    cli.add_argument('revision')
    cli.add_argument('sha256')
    cli.add_argument('delta')
    cli.add_argument('--plan-sha256',required=True)
    cli.add_argument('--batch')
    cli.add_argument('--handoff')
    args=cli.parse_args()
    if args.action=='run':
        need(HEX(args.handoff or '')and re.fullmatch('[a-z][a-z0-9_-]{1,30}',args.batch or ''),'assigned seat handoff')
        need(not(OUT/args.batch).exists(),'batch already exists')
    key,spec,files=specification(args.revision,args.sha256,args.delta,args.plan_sha256)
    if args.action=='check':
        print('offline only',key,'actor change',spec['actor_changes'],'timing',spec['timing'])
        sys.exit(0)
    need(key==args.handoff,'wrong approved handoff')
    batch=OUT/args.batch
    batch.mkdir()
    seat.confined(batch,OUT)
    emit(batch/'suite.json',dict(spec=spec,handoff=key,cases=SEQUENCE))
    for case in SEQUENCE:
        execute(case,batch/case,spec,files)
    complete(batch)
