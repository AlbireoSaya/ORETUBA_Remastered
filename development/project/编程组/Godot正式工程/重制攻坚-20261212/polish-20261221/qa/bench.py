"""Isolated release-template audit. No game process unless an operator passes the exact ticket."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, os, re, sys
Q = Path(__file__).resolve().parent
G = Q.parent
ROOT = next(p for p in G.parents if (p/'Galgame.md').is_file())
T = ROOT/'临时/Wingless-Polish-20261221'
W = T/'qa'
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
    header=raw[:raw.index('func choose_action(')].replace('/Wingless-FullMotion-20261219/formal/regression/','/Wingless-Polish-20261221/qa/').replace('320000','770000')
    header=header.replace('It never invokes a motion service or writes pixel/audio data.', 'Metadata only. No frame exports or audio output.')
    old=G.parent/'cg-breath-20261220/qa'
    lib=checked(old/'story.gdpart','d928f4ebe88bc9b34b8e7db9c7b513be5934b57afb29f1a11dd0af8438ebba88').read_text('utf8')
    lib=lib[:lib.index('func run_case()')]
    common=checked(G.parent/'jump211-20261220/qa/head.gdpart','09be33f8720e8fa24e62b49e12887aed01885dc4998e1e0e5010a47af5690d0f').read_text('utf8').replace('EXPECTED_AGE','true')
    body=exact(Q/'bench.gdpart',Q).read_text('utf8')
    collect_trace='data.perf=preload("res://formal/portrait_reuse.gd").profile()' if re.fullmatch(r'(before|after)[0-9]{2}',a.candidate or '') else 'data.perf={}'
    body=body.replace('__COLLECT__',collect_trace)
    source=(header+common+'\n'+lib+'\n'+body).encode()
    need(b'game.all_ages_enabled()' in source and not any(t in source for t in (b'request_age_mode(',b'load_resource_pack(',b'get_desktop',b'get_image(',b'save_png(',b'save_jpg(',b'save_wav(')),'unexpected probe')
    if a.candidate:
        folder=exact(T/'release'/base.leaf(a.candidate),T/'release')
        delta=read(checked(folder/'delta.json',a.delta))
        need(delta['label']==a.candidate and delta['base']==P0 and delta['pck']==a.pack and a.pack!=P0,'candidate identity')
        pack=checked(folder/PACK,a.pack)
    else:
        need(a.pack==P0 and not a.delta,'base')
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
    env=base.seed(job,a.case,'live',a.pack)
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
         and result['all_ages']==True and result['profile']=='cleared' and result['case']==a.case,'guard failure')
    need(not list(job.glob('*.png')),'unexpected image export')
    files=['game.log','result.json','seat.json','seed.json']
    receipt={n:sha(exact(job/n,job)) for n in files}
    emit(out/'complete.json',dict(run=sha(out/'run.json'),receipt=receipt,exit=terminal['returncode'],scope='collected; verify outcomes separately'))
    print('collected',a.label,sha(out/'complete.json'),receipt['result.json'])
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('label')
    cli.add_argument('case',choices=['bench','ot','intro','extra'])
    cli.add_argument('--pack',default=P0)
    cli.add_argument('--candidate')
    cli.add_argument('--delta')
    cli.add_argument('--seat')
    collect(cli.parse_args())
