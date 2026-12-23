"""One isolated, ordinary Prelude scene in the exact combined05 trial. Offline by default."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
F=HERE.parents[1]
ROOT=next(x for x in HERE.parents if (x/'Galgame.md').is_file())
I=ROOT/'临时/Wingless-FullMotion-20261219/formal'
WORK=I/'voice/visible'
if not (__debug__ and sys.dont_write_bytecode and ROOT.drive.upper()=='X:' and os.name=='nt'):
    raise RuntimeError('Windows X: python -B -X utf8 required')
TEMP=WORK/'temp'
TEMP.mkdir(exist_ok=True)
if TEMP.resolve(strict=True)!=TEMP:raise RuntimeError('untrusted temporary path')
for k in ('TEMP','TMP','TMPDIR','APPDATA','LOCALAPPDATA','USERPROFILE','HOME','XDG_CACHE_HOME'):
    os.environ[k]=str(TEMP)
sys.path.insert(0,str(F/'regression'))
import regress as base
import isolate
import combined
from regress import need,read,exact,sha

base.WORK=isolate.WORK=WORK
SRC=HERE/'hiy.gdpart'
LABEL='combined05'
DELTA='276343df4c4663f11f873ec3cf06e9e4413f7db39a0b5094eabc3b689c16020b'
PACK='20e6edbbb970b74e60f5fdf34c23008c4d426b724d9bd3a1a0bdf3ce9014a954'
MARKER='1c88f81bd586bf30925af7665c314bfa6433023babec09d7b59019efd075b18a'
STEP='prelude:p03_01c.sob:text:9348:0'
VOICE='6ebe31f0a99000ccceb729b0ddec57770ca8a91873c3c82d9dfc8722937d4862'
NODE='Prelude:p03_01c.sob'
ID='portrait:hiy07c'
PIC='Prelude:CHR.LPK/hiy07c.elg'
V=I/'voice/r03'

def serialized(x):
    return (json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()

def output(p,data):
    need(exact(p.parent,WORK).is_relative_to(WORK),p)
    b=serialized(data)
    if p.exists():
        need(exact(p,WORK).read_bytes()==b,'would touch historical output')
    else:
        with p.open('xb')as h:h.write(b)
    return sha(p)

def offline():
    checks=isolate.configure()
    source=isolate.merged(SRC,'hiy','hiy_story',[('/formal/regression/', '/formal/voice/visible/')])
    combined.parse_gd(source)
    index=I/'release'/LABEL/'delta.json'
    need(sha(index)==DELTA,'wrong trial delta')
    d=read(index)
    verdict=I/'release/load-05/verdict.json'
    need(sha(verdict)=='a7f1a106c6b4488801bedd1522ecee5c0136f498301d397c12fb0d2d8a45fbc9','preload identity')
    guard=read(verdict)
    need(guard['ok'] and guard['pck']==PACK and guard['delta']==DELTA and guard['prelude']==10 and guard['scripts']==78,'preload gate')
    checks['preload']=sha(verdict)
    need(d['diagnostic'] and not d['publishable'] and d['pck']==PACK and d['qa_marker_sha256']==MARKER,'unconfirmed trial')
    need('actors:r03:508963997d5bcda8e6c9d264c44ad9a29b9b5d5ec5e0e0bc89a2e2f12b8db660' in d['modules']
         and 'voice:r01:263caeeaa923fb30a4dae25da4bbcd2952b87475544edd666f258e80bf7a4e0f' in d['modules'],'wrong owners')
    need('candidate_stage_p020304.gd'in d['changes'],'candidate adapter absent')
    req=read(WORK/'best.json')['hiy']
    need(sha(WORK/'evidence.json')=='e96d0e7f0e04114b885ba48a879a6db5db4156312292926c85cd3b2f1a9caf16','evidence identity')
    need(sha(WORK/'best.json')==read(WORK/'evidence.json')['outputs']['best.json'],'modified fixture')
    need(req['step']==STEP and req['id']==ID and req['request']==PIC and req['voice_key']==VOICE and
         req['stage']['pc']==9308 and req['stage']['next_image_pc']==9488 and req['name']=='HIY0069','premise')
    gate=read(base.DATA/'age-rating-r01.json')
    need(NODE not in gate['chapter_ids'] and NODE not in gate['scenes'],'rating')
    ref=read(base.DATA/'流程图/chapter-directory-r01.json')['chapters'][NODE]
    need(ref['entry_step']==req['entry'] and NODE.encode() in (base.DATA/'chapter-entry/chapter-entry-r01.bin').read_bytes(),'real entry')
    manifest=base.DATA/'prelude-image-admission'
    selection=next(x for x in read(manifest/'index.json')['scenes']if x['scene']==req['scene'])
    table=manifest/selection['file']
    need(sha(table)==selection['sha256'] and selection['source_sha256']==req['stage']['source_sha256'],'formal stage')
    call=read(table)['calls']['9308']
    row=call['rows'][0]
    need(not call['held'] and call['method']=='actor_pose_cross' and row['request']['asset_key']==PIC and
         row['parts']['main']['raster_size']==[730,1148] and row['parts']['main']['sha256']=='48b600ed23d94abc25488bee1b1670031b44156fdb10fbfd970907ecb5ce3f65','face source')
    profile=read(F/'identity/project/motion/identity/profile-hiy.json')[ID]
    need(profile['sha256']==row['parts']['main']['sha256'] and profile['facial']['mouth']['rect']==[361.,363.,30.,13.],'profile')
    need(V.joinpath('summary.json').exists() and sha(F/'voice/project/motion/voice/curves.bin')==read(V/'audit-final.json')['data'],'clock')
    checks['given']=dict(delta=DELTA,pck=PACK,probe=hashlib.sha256(source).hexdigest(),adapter=sha(SRC),
                         launcher=sha(Path(__file__)),verifier=sha(HERE/'timing.py'),isolate=sha(F/'regression/isolate.py'),combined=sha(F/'regression/combined.py'),
                         voice=VOICE,step=STEP,pose=row['parts']['main']['sha256'],node=NODE,
                         selector='cleared_catalog_confirmed',authoritative_stage=sha(table))
    return checks,source

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--label',default='proof01')
    ap.add_argument('--scheduled',action='store_true')
    ap.add_argument('--expected')
    opt=ap.parse_args()
    checks,source=offline()
    proof=output(WORK/(base.leaf(opt.label)+'-proof.json'),checks)
    print('offline',proof,flush=True)
    if opt.scheduled:
        need(proof==opt.expected,'approval signature missing')
        opts=SimpleNamespace(version=LABEL,delta=DELTA,sha=PACK,mode='live',scheduled=True,label=opt.label)
        combined.authorize(DELTA)
        job,r=isolate.launch(opts,'hiy',source,checks,timeout=300)
        from timing import verify
        summary=verify(job,r)
        isolate.close(job,summary)

if __name__=='__main__':main()
