"""Isolated release-template audit. No game process unless an operator passes the exact ticket."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, os, re, sys
Q = Path(__file__).resolve().parent
G = Q.parent
ROOT = next(p for p in G.parents if (p/'Galgame.md').is_file())
T = ROOT/'临时/Wingless-Polish-20261221'
W = T/'jump'
R = G.parent/'motion-20261220/regression'
P0 = '09e79587b54e95d1a6a9eb6a68cc8ae888d421998aaa7762a701580af8d1dc34'
SIDE = 'be9773230dd7cf4c7793a2a893de18d3e3d90daccc5f090e9bb1c73673c24e57'
CAT = '77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'
if not (__debug__ and sys.dont_write_bytecode and sys.flags.isolated and os.name=='nt' and ROOT.drive.upper()=='X:'):
    raise SystemExit('use python -B -I -X utf8 on X')
def checked(p, pin):
    if p.resolve(strict=True)!=p or not p.is_relative_to(ROOT) or hashlib.sha256(p.read_bytes()).hexdigest()!=pin:
        raise ValueError('unexpected input '+str(p))
    return p
checked(R/'regress.py','555c6c9151b8fc5ceceaa2471b12710032444e0d4a0b554b5fb43aaaafda7422')
sys.path.insert(0,str(R))
import regress as base
from regress import exact,sha,read,emit,need,PACK,ASSET,I,APP,USER
def blob_sha(raw):
    return hashlib.sha256(raw).hexdigest()
def ticket(obj):
    return blob_sha(json.dumps(obj,sort_keys=True,separators=(',',':')).encode())
def collect(a):
    exact(W)
    for k in ('TEMP','TMP','TMPDIR'):
        os.environ[k]=str(exact(W/'temp',W))
    checked(base.SEAT,'38af6836a85d95f4fe63be8756d1265444a0aed0d1c646bbce2a08360a2829ae')
    checked(I/'base/root.json',base.PINS[I/'base/root.json'])
    raw=checked(base.PROBE,'f84c4a5a92c0bcbd64fca703a7b9cf749947ac6e30d79a9fbc56fa1ab52c3321').read_text('utf8')
    mask=a.case in ('flow','direct','boundary','repeat','masked','entry')
    header=raw[:raw.index('func choose_action(')].replace('/Wingless-FullMotion-20261219/formal/regression/','/Wingless-Polish-20261221/jump/').replace('320000','770000')
    header=header.replace('It never invokes a motion service or writes pixel/audio data.', 'Metadata only. No frame exports or audio output.')
    old=G.parent/'cg-breath-20261220/qa'
    lib=checked(old/'story.gdpart','d928f4ebe88bc9b34b8e7db9c7b513be5934b57afb29f1a11dd0af8438ebba88').read_text('utf8')
    lib=lib[:lib.index('func run_case()')]
    common=exact(G.parent/'jump211-20261220/qa/head.gdpart',G.parent).read_text('utf8').replace('EXPECTED_AGE','false' if mask else 'true')
    body=exact(Q/(a.case+'.gdpart'),Q).read_text('utf8')
    if mask:
        supplied=checked(G.parent/'gallery-20261220/recall/first.gdpart','216c74f3e9f2690446a7303ad62fff82d2f1f6d2b05b34b73473df58817177da').read_text('utf8')
        supplied=supplied[supplied.index('class _OTMask'):supplied.index('var _mask_box')]
        body=supplied+exact(Q/'traced.gdpart',Q).read_text('utf8')+'\n'+body
    else:body=exact(G.parent/'jump211-20261220/qa/ordinary.gdpart',G.parent).read_text('utf8')+'\n'+body
    source=(header+common+'\n'+lib+'\n'+body).encode()
    need(not any(t in source for t in (b'request_age_mode(',b'load_resource_pack(',b'get_desktop',b'get_image(',b'save_png(',b'save_jpg(',b'save_wav(')),'unexpected probe')
    if mask:need(b'install_mask()' in source and b'AudioServer.set_bus_mute(0,true)' in source and b'_StrictMask.new()' in source,'mask required')
    if a.candidate:
        folder=exact(T/'release'/base.leaf(a.candidate),T/'release')
        delta=read(checked(folder/'delta.json',a.delta))
        need(delta['label']==a.candidate and delta['base']==P0 and delta['pck']==a.pack and a.pack!=P0,'candidate identity')
        pack=checked(folder/PACK,a.pack)
    else:
        need(a.pack==P0 and not a.delta,'expected stock')
        pack=checked(ROOT/'临时/Wingless-PortraitReuse-20261220/release2/portrait02'/PACK,P0)
    checked(APP/PACK,P0)
    side=checked(I/'resources/r02'/ASSET,SIDE)
    checked(APP/ASSET,SIDE)
    age=read(checked(base.DATA/'age-rating-r01.json',base.PINS[base.DATA/'age-rating-r01.json']))
    checked(base.DATA/'gallery-catalog/index.json',CAT)
    need(age['gallery_catalog_sha256']==CAT and len(age['all_ages_gallery_entries'])==940 and age['all_ages_recall_entries']==[],'age policy')
    out=W/base.leaf(a.label)
    need(not os.path.lexists(out),'occupied case')
    locks={'probe':blob_sha(source),'runner':sha(Path(__file__).resolve()),'pack':a.pack,'delta':a.delta,
           'catalog':CAT,'side':SIDE,'case':a.case,'label':a.label,'guard':sha(base.SEAT),'policy':base.PINS[base.DATA/'age-rating-r01.json']}
    pin=ticket(locks)
    print('ticket',pin,flush=True)
    if not a.seat:return
    need(pin==a.seat,'invalid ticket')
    import psutil
    need(not any((p.info['name'] or '').lower() in ('wingless.exe','tvp.exe','krkrz.exe') for p in psutil.process_iter(['name'])),'active game')
    out.mkdir()
    base.WORK=W
    base.PROBE=out/'probe.gd'
    with base.PROBE.open('xb') as f:f.write(source)
    host=base.provision(out,pack,{ASSET:side})
    job=out/a.case
    job.mkdir()
    if mask:
        # Synthetic default-mode seed from the previously reviewed, isolated recall harness.
        env=dict(STORY_OUT=str(job),STORY_CASE=a.case,STORY_MODE='live',STORY_PIN=a.pack)
        for key,sub in [('APPDATA','roaming'),('LOCALAPPDATA','local'),('TEMP','temp'),('USERPROFILE','home')]:
            (job/sub).mkdir()
            env[key]=str(exact(job/sub,W))
        env['TMPDIR']=env['TMP']=env['TEMP']
        user=job/'roaming'/USER
        selector=base.DONOR/'formal-save-mode/active.a.dat'
        dest=user/'formal-save-mode/active.a.dat'
        dest.parent.mkdir(parents=True)
        (user/'formal-saves-cleared').mkdir()
        base.copy(selector,dest,base.PINS[selector])
        emit(job/'seed.json',{str(dest.relative_to(user)):sha(dest)})
    else:env=base.seed(job,a.case,'live',a.pack)
    pins={f.name:sha(exact(f,host)) for f in host.iterdir() if f.is_file()}
    need(pins['story_regression.gd']==locks['probe'] and pins[PACK]==a.pack and pins[ASSET]==SIDE,'host mismatch')
    emit(out/'run.json',dict(locks,ticket=pin,files=pins,seed=sha(job/'seed.json')))
    load=importlib.util.spec_from_file_location('qa_seat',base.SEAT)
    seat=importlib.util.module_from_spec(load)
    load.loader.exec_module(seat)
    need(seat.confined.__defaults__==(I,),'unexpected guard root')
    seat.confined.__defaults__=(W,)
    terminal=seat.run([host/'Wingless.exe','--audio-driver','Dummy','--log-file',job/'game.log'],host,env,job,timeout=795)
    need(all(sha(host/n)==v for n,v in pins.items()),'host changed')
    base.terminal_ok(read(job/'seat.json'))
    log=(job/'game.log').read_text('utf8',errors='replace')
    need(log and not re.search(r'SCRIPT ERROR|ERROR:|Parse Error|adaptation|正式剧情停止在',log),'see log')
    result=read(job/'result.json')
    need(result['ok'] and not result['errors'] and all(result['checks'].values()) and result['pin']==a.pack
         and result['all_ages']==(not mask) and result['profile']=='cleared' and result['case']==a.case,'guard failure')
    need(not list(job.glob('*.png')),'unexpected image export')
    files=['game.log','result.json','seat.json','seed.json']
    receipt={n:sha(exact(job/n,job)) for n in files}
    emit(out/'complete.json',dict(run=sha(out/'run.json'),receipt=receipt,exit=terminal['returncode'],scope='collected; verify outcomes separately'))
    print('collected',a.label,sha(out/'complete.json'),receipt['result.json'])
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('label')
    cli.add_argument('case',choices=['flow','direct','boundary','repeat','masked','entry','ordinary_exit','ending','endauto','endfull','movie','same','trial','history','regular','fullrun','first','next','fast','standard'])
    cli.add_argument('--pack',default=P0)
    cli.add_argument('--candidate')
    cli.add_argument('--delta')
    cli.add_argument('--seat')
    collect(cli.parse_args())
