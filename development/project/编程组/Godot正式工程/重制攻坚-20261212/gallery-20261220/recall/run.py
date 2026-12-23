"""Recall-only derivative of hotfix qa/run.py. Isolated X host, no frame/audio export."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, os, re, sys
Q=Path(__file__).resolve().parent
Y=Q.parent.parent/'hotfix-20261220'
ROOT=next(p for p in Y.parents if (p/'Galgame.md').is_file())
Z=ROOT/'临时/Wingless-Hotfix-20261220'
W=ROOT/'临时/Wingless-Gallery-20261220/recall'
F=Y.parent/'motion-20261220'
R=F/'regression'
sys.path.insert(0,str(R))
import regress as base
from regress import exact,sha,read,emit,need,PACK,ASSET,I,APP,USER
P0='95bf49de2aab279d98bfa649040407098a46a64bc289067433157b4239b7c53b'
SIDE='be9773230dd7cf4c7793a2a893de18d3e3d90daccc5f090e9bb1c73673c24e57'
def checked(p,h):
    need(sha(exact(p))==h,'digest '+str(p))
    return p
def text(p,h):
    return checked(p,h).read_text('utf-8')
def launch(a):
    need(sys.dont_write_bytecode and __debug__ and os.name=='nt' and W==exact(W),'host')
    for k in ('TEMP','TMP','TMPDIR'):
        need(exact(Path(os.environ[k]),W)==W/'temp',k)
    checked(R/'regress.py','555c6c9151b8fc5ceceaa2471b12710032444e0d4a0b554b5fb43aaaafda7422')
    checked(base.SEAT,'38af6836a85d95f4fe63be8756d1265444a0aed0d1c646bbce2a08360a2829ae')
    raw=text(base.PROBE,'f84c4a5a92c0bcbd64fca703a7b9cf749947ac6e30d79a9fbc56fa1ab52c3321')
    source=raw[:raw.index('func mark(')].replace('/Wingless-FullMotion-20261219/formal/regression/','/Wingless-Gallery-20261220/recall/').replace('320000','130000')
    source+=text(Y/'ctrl/hold.gdpart',a.ctrl)+'\n'
    source+=text(Y/'qa/quick.gdpart','3c2b84fcf0782c97d6df0a07f34a28a1d52c350c3fc669f2a2c2d3bf57d57c50').split('func _frame_stat(')[0]+'\n'
    source+=text(exact(Q/a.fragment,Q),a.fragment_sha)
    source=source.replace('HOTFIX_ENTRY','run_'+a.entry).encode()
    pin=hashlib.sha256(source).hexdigest()
    if a.pack==P0:
        pack=checked(I/'release/tools03-motion09'/PACK,P0)
        checked(APP/PACK,P0)
    else:
        pack=checked(exact((ROOT/'临时'/a.candidate/PACK),ROOT/'临时'),a.pack)
    side=checked(I/'resources/r02'/ASSET,SIDE)
    checked(APP/ASSET,SIDE)
    checked(base.DATA/'age-rating-r01.json',base.PINS[base.DATA/'age-rating-r01.json'])
    out=W/base.leaf(a.label)
    need(not os.path.lexists(out),'occupied')
    locks={'probe':pin,'runner':sha(Path(__file__).resolve()),'pack':a.pack,'side':SIDE,'ctrl':a.ctrl,'entry':a.entry,'label':a.label,'guard':sha(base.SEAT)}
    print('audit',json.dumps(locks),flush=True)
    if not a.seat:return
    need(pin==a.seat,'invalid ticket')
    out.mkdir()
    # Preserve the existing host and seat: confine both strictly to this owner's X experiment tree.
    base.WORK=W
    base.PROBE=out/'probe.gd'
    with base.PROBE.open('xb') as f:f.write(source)
    host=base.provision(out,pack,{ASSET:side})
    job=out/a.entry
    job.mkdir()
    if a.entry=="recall":
        env=dict(STORY_OUT=str(job),STORY_CASE=a.entry,STORY_MODE='live',STORY_PIN=a.pack)
        for k,sub in [('APPDATA','roaming'),('LOCALAPPDATA','local'),('TEMP','temp'),('USERPROFILE','home')]:
            (job/sub).mkdir()
            env[k]=str(exact(job/sub,W))
        env['TMPDIR']=env['TMP']=env['TEMP']
        user=job/'roaming'/USER
        target=user/'formal-save-mode/active.a.dat'
        target.parent.mkdir(parents=True)
        (user/'formal-saves-cleared').mkdir()
        donor=base.DONOR/'formal-save-mode/active.a.dat'
        base.copy(donor,target,base.PINS[donor])
        emit(job/'seed.json',{str(target.relative_to(user)):sha(target)})
    pins={f.name:sha(exact(f,host)) for f in host.iterdir() if f.is_file()}
    need(pins['story_regression.gd']==pin and pins[PACK]==a.pack and pins[ASSET]==SIDE,'host mismatch')
    emit(out/'run.json',dict(locks,files=pins,seed=sha(job/'seed.json')))
    load=importlib.util.spec_from_file_location('qa_seat',base.SEAT)
    seat=importlib.util.module_from_spec(load)
    load.loader.exec_module(seat)
    need(seat.confined.__defaults__==(I,),'original root changed')
    seat.confined.__defaults__=(W,)
    terminal=seat.run([host/'Wingless.exe','--audio-driver','Dummy','--log-file',job/'game.log'],host,env,job,timeout=145)
    need(all(sha(host/n)==v for n,v in pins.items()),'host changed')
    base.terminal_ok(read(job/'seat.json'))
    log=(job/'game.log').read_text('utf8',errors='replace')
    need(log and not re.search(r'SCRIPT ERROR|ERROR:|Parse Error',log),'see log')
    result=read(job/'result.json')
    need(result['ok'] and result['pin']==a.pack and result['all_ages']==False and result['profile']=='cleared','guard failure')
    receipt={n:sha(job/n) for n in ('game.log','result.json','seat.json','seed.json')}
    emit(out/'complete.json',dict(run=sha(out/'run.json'),receipt=receipt,exit=terminal['returncode'],scope='collected; inspect behavioral outcomes separately'))
    print('collected',a.label,sha(out/'complete.json'),receipt['result.json'])
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('label')
    cli.add_argument('entry',choices=['recall'])
    cli.add_argument('ctrl')
    cli.add_argument('--pack',default=P0)
    cli.add_argument('--candidate')
    cli.add_argument('--fragment')
    cli.add_argument('--fragment-sha')
    cli.add_argument('--seat')
    launch(cli.parse_args())
