"""Frozen 08 tools and r13 bridge. Offline check first, run only by the appointed operator."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import sys
import zipfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import suite04 as v
from suite04 import (need,read,sha,fixed,signed,HERE,ROOT,RUNS,GAME,I,OUT,DONOR,
                     LABEL,LOAD,BASE,HEX,LOCKS,OWNERS,CASES,SEQUENCE,FIXTURES,prior)

TOOLS='98dd205fed299a90b3fe25274b4d2784b4c8065e39d5b26c90ace4eee5a655ac'
LIBRARY='270759c39e56b41bcd0fdd5dab3f17b60f63f6ce7086e8e4e080265ad88aab63'
ENTRY='22f3469694ba8e239e29dcab1c1b33ee0cf5194d8ce221f653670dfb2011d46c'
REPLACEMENTS={'bridge':'r13','actors':'r08'}

def lock():
    fixed(HERE/'suite04.py',LIBRARY)
    runner,parent=v.baseline()
    runner['suite05.py']=sha(HERE/'suite05.py')
    need(v.release_tools(TOOLS)==ENTRY,'tools08 source')
    with zipfile.ZipFile(RUNS/'tools08.zip')as z:
        data=z.read('proof/checks.json')
        report=json.loads(data)
        need(hashlib.sha256(data).hexdigest()==json.loads(z.read('manifest.json'))['files']['proof/checks.json'],
             'tools08 record')
    inherited={t.split(':')[0]:t for t in parent['modules'] if t.split(':')[0] not in REPLACEMENTS}
    need(inherited==report['fixed_seals'] and len(inherited)==8 and report['candidate_made']is False and
         report['reference_only']==parent['pck'] and set(report['changed_paths'])==v.A08|v.B12 and
         len(parent['overlay'])-len(report['changed_paths'])==148,'08 parent or scope')
    return runner,parent,report

def roster(parent,rows):
    need(type(rows)is list and len(rows)==10 and rows==sorted(rows),'ten sorted full seals')
    old={s.split(':')[0]:s for s in parent['modules']}
    actual={}
    for line in rows:
        owner,tag,h=line.split(':')
        need(owner in OWNERS and owner not in actual and HEX(h),'owner')
        if owner in REPLACEMENTS:
            need(tag==REPLACEMENTS[owner] and h!=old[owner].split(':')[-1],'wrong '+owner+' version')
        else:
            need(line==old[owner],'changed inherited seal '+owner)
        actual[owner]=(tag,h)
    need(actual.keys()==OWNERS,'missing owner')
    return actual

def joined(parent,plan,ledger):
    need(set(plan)=={'base','format','guide','label','modules','measured'} and
         plan['format']=='wingless-reviewed-inputs/1' and plan['label']==ledger['label']==LABEL and
         plan['guide']==ledger['guide']==parent['guide'] and plan['base']==ledger['base']==BASE and
         plan['modules']==ledger['modules'],'designated plan')
    need(ledger['format']=='wingless-motion-candidate/1' and ledger.get('publishable',True)is True and
         not {'diagnostic','diagnostic_marker','qa_patch','qa_marker_sha256'}.intersection(ledger),'production only')
    need(ledger['sidecars']==parent['sidecars'] and set(ledger['sidecars'])=={prior.BUNDLE},'exact r02 sidecar')
    need(isinstance(plan['measured'],dict) and len(plan['measured'])==1 and
         all(row['module']==v.old.PAIR['performance'] and row['decision']=='tested-approved'
             for row in plan['measured'].values()),'measured roll05c')
    actors=roster(parent,plan['modules'])
    diff=v.changed(parent,ledger['overlay'])
    for k in diff:
        earlier=parent['overlay'][k]
        row=ledger['overlay'][k]
        need(row.keys()==earlier.keys() and row['before']==earlier['before'] and row['bytes']>0 and
             HEX(row['sha256']) and row['owner']==('actors' if k in v.A08 else 'bridge'),k)
    return actors,diff

def specification(label,pck,delta,plan_sha,archive,verdict):
    need(label==LABEL and archive==TOOLS and all(HEX(h)for h in (pck,delta,plan_sha,verdict)),'motion08 approvals')
    tools,doc,_=lock()
    folder=v.seat.confined(RUNS/label,RUNS)
    planfile=RUNS/'tools03'/(label+'.plan.json')
    plan=signed(planfile,plan_sha)
    ledger=signed(folder/'delta.json',delta)
    need(ledger['pck']==pck,'explicit PCK')
    owners,diff=joined(doc,plan,ledger)
    runtime=v.sealed(folder,ledger,owners)
    # Never infer approval from the test samples in tools08.zip.
    v.replay(ledger,delta,pck,plan_sha,verdict)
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
    with side.open('rb')as stream:
        need(stream.read(40)==b'WMOTION1'+bytes.fromhex(runtime['motion/resources/index.json']),'sidecar header')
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
    spec=dict(pck=pck,revision=label,delta=delta,plan=plan_sha,qualification=evidence,diagnostic=False,
        release_archive=archive,release_entry=ENTRY,preload=LOAD,verdict=verdict,preload_runner=v.LOADER_SHA,
        pins={k:v.seed(k)[1] for k in FIXTURES},runtime=runtime,tools=tools,locks=LOCKS,
        files={k:sha(x)for k,x in files.items()},cases=CASES,loops=8,timing=prior.timing(),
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
    cli.add_argument('--tools-sha256',default=TOOLS,choices=(TOOLS,))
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
