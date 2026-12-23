"""BAN01 actual visibility. Offline proof by default, private release seat by assignment only."""
import argparse
import hashlib
from pathlib import Path
from types import SimpleNamespace
import re
from hiy07 import F,I,HERE,WORK,LABEL,PACK,DELTA,MARKER,base,isolate,combined,need,sha,exact,read,output
import speaking

SRC=HERE/'ban07.gdpart'
OLD=I/'regression/talk07'
SLOT=OLD/'talk/roaming'/base.USER/'formal-saves-cleared/slot-02.a.save'
PIN='9a22632c1dd15f4f53250cc760609e5c305d0fd98766b88418fcb54a6e4bc9b0'
DIRECT='683051b6851d9bb9710ee52c3b844821477f4c0f8b6bdb497772a20ee05f363a'
BOK='OT:CHR.LPK/ban01.elg'
SCENE='s03_03e.sob'

def offline():
    checks=isolate.configure()
    source=isolate.merged(SRC,'banview','ban_probe',[('/formal/regression/', '/formal/voice/visible/')])
    combined.parse_gd(source)
    ext=SRC.read_text('utf8')
    need(':=' not in ext and ext.count('.save_png(')==1 and ext.count('.get_image()')==1,'probe syntax')
    for line in source.decode().splitlines():
        need(' ' not in line[:len(line)-len(line.lstrip())],'indent')
    for line in ext.splitlines():
        if line.lstrip().startswith(('const ','var ')):
            need(re.match(r'^\t*(const|var) \w+:\w+(?:=| =|$)',line),'declaration')
    dp=I/'release'/LABEL/'delta.json'
    need(sha(dp)==DELTA,'delta')
    d=read(dp)
    need(d['diagnostic'] and not d['publishable'] and d['pck']==PACK and d['qa_marker_sha256']==MARKER,'wrong trial')
    need(sha(OLD/'complete.json')=='6365e423b92b388656ee1d85a6ce13c09dea8685be8da67d8dc670f6eb6deba9'
         and sha(OLD/'talk/verified.json')=='9f388a66d9589900fda153d0bb442b029dcc196ebce5b7feb57e32fea02ea1de','old verification')
    old=read(OLD/'talk/verified.json')
    need(sha(OLD/'run.json')==old['run'] and sha(exact(SLOT,OLD))==PIN,'slot or donor')
    run=read(OLD/'run.json')
    need(run['pck']==PACK and run['version']==LABEL and run['mode']=='live' and
         run['checks']['trial']['generated']==sha(OLD/'probe.gd'),'prior trial')
    need(sha(OLD/'talk/ban.json')==old['summary']['ban']['sha256'],'donor actor')
    records=read(OLD/'talk/ban.json')
    need(records['checks']['wrote'] and records['checks']['reloaded'] and records['all_ages'] and
         [c['position'] for c in records['cards'] if c['tag'] in ['anchor','restore']]==[['OT',SCENE,'line-415']]*2,'wrong donor')
    anchor=speaking.inputs('ban')
    need(anchor==run['checks']['speakers']['ban'] and anchor['voice']==DIRECT and anchor['request']['asset_key']==BOK,
         'actor identity')
    scripts={n:sha(F/'regression'/n) for n in ['isolate.py','combined.py','speaking.py']}
    checks['given']=dict(delta=DELTA,pck=PACK,slot=PIN,source=sha(SRC),launcher=sha(Path(__file__)),
                         imports=scripts,boot=sha(HERE/'hiy07.py'),probe=hashlib.sha256(source).hexdigest(),
                         original=old['run'],request=anchor['request'],voice=DIRECT)
    return checks,source

def seed(job,env):
    base.copy(SLOT,job/'roaming'/base.USER/'formal-saves-cleared'/SLOT.name,PIN)

def assess(job,r):
    need(sha(SLOT)==PIN and r['checks']['ordinary-target'] and set(r['shots'])=={'open','rest','static'},'target')
    cards={c['tag']:c for c in r['cards']}
    need(cards['anchor']['position']==['OT',SCENE,'line-415'] and cards['anchor']['bridge_mode']=='high','start')
    data={}
    for name,shot in r['shots'].items():
        file=exact(job/(name+'.png'),job)
        digest=sha(file)
        need(shot['sha256']==digest and shot['location']==['OT',SCENE,'line-424'] and
             shot['policy']['mode']==('static' if name=='static' else 'high') and shot['tree']['branch'],'shot')
        if name!='static':
            a=[x for x in shot['pose']['actors'] if x.get('character_id')=='ban']
            need(all(x['character_id']=='ban' or x['mouth']==0 for x in shot['pose']['actors']),'speaker overlap')
            need(shot['file_voice']==f'res://media/68/{DIRECT}.ogg' and shot['audio']['playing'] and len(a)==1 and
                 a[0]['id']=='portrait:ban01' and a[0]['character_id']=='ban' and
                 (a[0]['mouth']>.77 if name=='open' else a[0]['mouth']<.02),'speaking')
        data[name]=dict(frame=shot['frame'],time=shot['audio'].get('seconds'),pixels=shot['texture_size'],
                        sha256=digest,actors=shot['pose']['actor_count'],live_nodes=shot['pose']['live_nodes'])
    return dict(artifact='diagnostics only, not visual approval',source_slot=PIN,shots=data)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--label',default='banview07')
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
        job,r=isolate.launch(opts,'banview',source,checks,seed_extra=seed,timeout=160)
        isolate.close(job,assess(job,r))

if __name__=='__main__':main()
