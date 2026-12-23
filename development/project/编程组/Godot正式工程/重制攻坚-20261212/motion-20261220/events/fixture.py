"""Prepare an isolated scene. The designated seat operator alone runs the signed request."""
import argparse
import json
import hashlib
import os
import re
import sys
from pathlib import Path
from measure import I, HERE, ROOT, OUT, D, PIN, checked, encode, sha, require, write_new

METRICS=HERE.parent/'metrics'
sys.path.insert(0,str(METRICS))
import seat
assert Path(seat.__file__).resolve()==METRICS/'seat.py'
BASE='ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0'
BIN=ROOT/'临时/Wingless-Settings-20261220/qa/host'
SIGNALS={53467:'cg:ai_07',61135:'cg:asu61',700399:'cg:ai_31',84597:'cg:mis72a',717536:'cg:ore09a'}
EXTRAS={
    'actors':['motion/actors/hooks.gd'],
    'bridge':['motion/bridge.gd'],
    'resources':['motion/asset_io.gd','motion/resources/contract.gd','motion/resources/index.json'],
    'title':['routes/eyes/skin.gdshaderinc']
}
START=b'[application]\nrun/main_scene="res://event_fixture.tscn"\n'
SCENE=b'[gd_scene load_steps=2 format=3]\n\n[ext_resource type="Script" path="res://event_fixture.gd" id="1_probe"]\n\n[node name="EventFixture" type="Node"]\nscript = ExtResource("1_probe")\n'
ENV={'APPDATA':'roaming','LOCALAPPDATA':'local','USERPROFILE':'home','TEMP':'temp','TMP':'temp','TMPDIR':'temp'}

def digest(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file,'sha256').hexdigest()

def fingerprints(host):
    return {p.relative_to(host).as_posix():digest(p) for p in host.rglob('*') if p.is_file()}

def authorize(source):
    manifest=json.loads((source/'manifest.json').read_bytes())
    root=source/'project' if manifest['candidate'] else HERE/'project'
    require(all(digest(root/n)==v for n,v in manifest['files'].items()),'event inputs')
    for path,sig in PIN.items():
        require(digest(path)==sig,path)
    links=json.loads((root/'motion/events/links.json').read_bytes())
    meta=json.loads((OUT/'measure01.json').read_bytes())
    age=json.loads((D/'age-rating-r01.json').read_bytes())
    allow={r['formal']:r['id'] for r in meta['gallery'] if r['visual'] and r['formal'] in links['gallery']}
    require(len(allow)==74 and len(SIGNALS)==5,'normal only')
    files={}
    for key,rid in SIGNALS.items():
        row=links['story'][str(key)]
        req=row['request']
        identity=next(r['formal']for r in meta['story']if r['request']==req)
        require(req['source']+':'+req['scene'] not in age['scenes'] and req['asset_key'] not in age['gallery_assets']
                and identity in age['all_ages_gallery_entries'] and identity not in age['gallery_entries']
                and allow[identity]==rid==row['id']==links['gallery'][identity]['id'],'grant drift')
        stamp=row['sha']
        files['image-library/objects/'+stamp[:2]+'/'+stamp+'.png']=stamp
        if key==53467:
            image=links['gallery'][identity]['image']
            files[image['file']]=image['sha256']
    for name,sig in files.items():
        require(digest(D/name)==sig,name)
    return root,manifest,files

def prepare(arg,out):
    source=OUT/arg.source
    root,manifest,files=authorize(source)
    base=json.loads((I/'base/root.json').read_bytes())
    require(not os.path.lexists(out) and base['Wingless.pck']['sha256']==BASE,'fresh seat')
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
    write_new(host/'event_fixture.gd',(HERE/'probe.gd').read_bytes())
    for rel,sig in manifest['files'].items():
        target={'gallery/viewer.gd':'event_viewer.gd','formal/otv_full_stage_host.gd':'event_otv.gd'}.get(rel,rel)
        write_new(host/target,checked(root/rel,sig))
    for mod,paths in EXTRAS.items():
        for rel in paths:
            write_new(host/rel,(HERE.parent/mod/'project'/rel).read_bytes())
    instructions={'base':BASE,'source':arg.source,'manifest':digest(source/'manifest.json'),
                  'seat':digest(METRICS/'seat.py'),'runner':digest(Path(__file__)),
                  'measure':digest(HERE/'measure.py'),'host':fingerprints(host),'approved':files,
                  'args':['Wingless.exe','--audio-driver','Dummy','--log-file','game.log'],'timeout':42}
    payload=encode(instructions)
    write_new(out/'handoff.json',payload)
    print('event handoff',sha(payload),'probe',digest(host/'event_fixture.gd'),'pck',digest(host/'Wingless.pck'))

def execute(arg,out):
    # Explicit handoff and independent recheck before entering the shared seat.
    request=json.loads(checked(out/'handoff.json',arg.handoff))
    require(request['runner']==digest(Path(__file__)) and request['seat']==digest(METRICS/'seat.py')
            and request['measure']==digest(HERE/'measure.py') and request['base']==BASE,'runner drift')
    source=OUT/request['source']
    require(digest(source/'manifest.json')==request['manifest'],'source drift')
    _,_,files=authorize(source)
    host=out/'host'
    require(files==request['approved'] and fingerprints(host)==request['host'],'fixture changed')
    require(not (out/'game.log').exists() and not (out/'proof.json').exists(),'seat consumed')
    env={k:str(out/directory)for k,directory in ENV.items()}
    env.update(EVENT_ROOT=str(D),EVENT_OUTPUT=str(out))
    cmd=[str(host/'Wingless.exe'),'--audio-driver','Dummy','--log-file',str(out/'game.log')]
    answer=seat.run(cmd,host,env,out,timeout=request['timeout'])
    proof=json.loads((out/'proof.json').read_bytes())if (out/'proof.json').is_file()else {}
    log=(out/'game.log').read_text('utf8',errors='replace')
    errors=[r for r in log.splitlines()if 'ERROR' in r or 'EVENT FAIL' in r]
    ok=answer['returncode']==0 and not errors and proof.get('ok') is True and fingerprints(host)==request['host']
    write_new(out/'result.json',encode({'handoff':arg.handoff,'ok':ok,'errors':errors[:20],
               'returncode':answer['returncode'],'proof':proof}))
    print('events',ok,answer['returncode'],proof.get('checks'),errors[:5])
    require(ok,'see game.log')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['prepare','run'])
    parser.add_argument('label')
    parser.add_argument('--source',default='candidate02')
    parser.add_argument('--handoff')
    args=parser.parse_args()
    require(sys.dont_write_bytecode and ROOT.drive.upper()=='X:' and __debug__,'X: -B')
    require(all(Path(os.environ[k]).resolve().is_relative_to(OUT)for k in ('TEMP','TMP')),'events temp')
    require(all(re.fullmatch(r'[a-z][a-z0-9_-]*',v)for v in [args.label,args.source]),'label')
    out=OUT/args.label
    if args.action=='prepare':
        prepare(args,out)
    else:
        require(args.handoff and re.fullmatch('[a-f0-9]{64}',args.handoff),'seat owner handoff required')
        execute(args,out)
if __name__=='__main__':
    main()
