"""Second diagnostic entry, scheduled on the same shared seat as fixture.py."""
import argparse
import re
import os
import sys
import json
from pathlib import Path
from fixture import BIN,BASE,EXTRAS,ENV,SCENE,START,METRICS,seat,authorize,digest,fingerprints
from measure import HERE,I,D,OUT,ROOT,encode,sha,checked,write_new,require
from context import HD
from upgrade import make

STAGE='9ec28b423de4a6a6610edd1e496bac00aec521d40583573724f55b91d374c57b'
def inputs(source):
    project,manifest,files=authorize(source)
    require(manifest['context'] and int(manifest['revision'])>=41,'revised overlay')
    require(digest(D/'media/08'/(HD+'.png'))==HD,'cockpit')
    stage=json.loads(checked(D/'stage-program.candidate.json',STAGE))
    sample=next(r for sc in stage['scenes']if sc['scene']=='M01_02' for r in sc['rows']if 84597 in r['all_original_use_ids'])
    require(sample['task']=='Task1030' and sample['site']['line']==815 and sample['kind']=='SpriteBG','OTV sample')
    files['media/08/'+HD+'.png']=HD
    files['stage-program.candidate.json']=STAGE
    return project,manifest,files,sample

def runners():
    return {name:digest(HERE/name) for name in ['measure.py','fixture.py','fixture2.py','build.py','projection.py','context.py','upgrade.py','probe.gd']}

def prepare(out,source):
    project,manifest,files,sample=inputs(source)
    base=json.loads((I/'base/root.json').read_bytes())
    require(not os.path.lexists(out) and base['Wingless.pck']['sha256']==BASE,'fresh seat')
    probe=make()
    out.mkdir()
    host=out/'host'
    host.mkdir()
    for sub in set(ENV.values()):
        (out/sub).mkdir()
    for name,r in base.items():
        if name=='Wingless.pck':
            path=I/'base/backup'/name
        elif name.endswith(('.dll','.exe')):
            path=BIN/name
        else:
            continue
        require(path.resolve(strict=True)==path and not path.samefile(D.parent/name) and digest(path)==r['sha256'],name)
        os.link(path,host/name)
    write_new(host/'override.cfg',START)
    write_new(host/'event_fixture.tscn',SCENE)
    write_new(host/'event_fixture.gd',probe)
    write_new(host/'otv_sample.json',encode(sample))
    prev=OUT/'candidate03'
    contract=json.loads(checked(prev/'manifest.json','3ca4feab3a1d3fed4550f7bf065b093c4950fee92cb00d7a095701a956ebd30c'))
    write_new(host/'old_events.gd',checked(prev/'project/motion/events.gd',contract['files']['motion/events.gd']))
    for name,h in manifest['files'].items():
        dest={'gallery/viewer.gd':'event_viewer.gd','formal/otv_full_stage_host.gd':'event_otv.gd'}.get(name,name)
        write_new(host/dest,checked(project/name,h))
    for mod,paths in EXTRAS.items():
        for rel in paths:
            write_new(host/rel,(HERE.parent/mod/'project'/rel).read_bytes())
    req={'base':BASE,'source':source.name,'manifest':digest(source/'manifest.json'),
         'seat':digest(METRICS/'seat.py'),'runner':runners(),'host':fingerprints(host),'approved':files,
         'args':['Wingless.exe','--audio-driver','Dummy','--log-file','game.log'],'timeout':53}
    raw=encode(req)
    write_new(out/'handoff.json',raw)
    print('handoff',sha(raw),'probe',sha(probe),'runner',req['runner']['fixture2.py'],'pck',BASE)

def run(out,token):
    req=json.loads(checked(out/'handoff.json',token))
    require(req['runner']==runners() and req['seat']==digest(METRICS/'seat.py') and req['base']==BASE,'runner drift')
    source=OUT/req['source']
    require(digest(source/'manifest.json')==req['manifest'],'candidate drift')
    _,_,files,_=inputs(source)
    host=out/'host'
    require(files==req['approved'] and fingerprints(host)==req['host'],'fixture changed')
    require(not (out/'game.log').exists() and not (out/'proof.json').exists(),'seat consumed')
    env={k:str(out/directory)for k,directory in ENV.items()}
    env.update(EVENT_ROOT=str(D),EVENT_OUTPUT=str(out))
    cmd=[str(host/'Wingless.exe'),'--audio-driver','Dummy','--log-file',str(out/'game.log')]
    answer=seat.run(cmd,host,env,out,timeout=req['timeout'])
    proof=json.loads((out/'proof.json').read_bytes())if (out/'proof.json').is_file()else {}
    errors=[r for r in (out/'game.log').read_text('utf8',errors='replace').splitlines()if 'ERROR' in r or 'EVENT FAIL' in r]
    frames={p.name:digest(p)for p in out.glob('*.png')}
    ok=answer['returncode']==0 and not errors and proof.get('ok') is True and fingerprints(host)==req['host']
    ok=ok and set(frames)=={'mis72a.png','ai_07.png','asu61.png','ota_yy_01.png'}
    write_new(out/'result.json',encode({'handoff':token,'ok':ok,'errors':errors[:20],
               'returncode':answer['returncode'],'proof':proof,'frames':frames}))
    print('events',ok,answer['returncode'],proof.get('checks'),errors[:4])
    require(ok,'see game.log')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['prepare','run'])
    parser.add_argument('label')
    parser.add_argument('--source',default='candidate04')
    parser.add_argument('--handoff')
    a=parser.parse_args()
    require(sys.dont_write_bytecode and ROOT.drive.upper()=='X:' and __debug__,'X: -B')
    require(all(Path(os.environ[k]).resolve().is_relative_to(OUT)for k in ('TEMP','TMP')),'events temp')
    require(all(re.fullmatch(r'[a-z][a-z0-9_-]*',v)for v in [a.label,a.source]),'label')
    if a.action=='prepare':
        prepare(OUT/a.label,OUT/a.source)
    else:
        require(a.handoff and re.fullmatch('[a-f0-9]{64}',a.handoff),'seat owner only')
        run(OUT/a.label,a.handoff)
