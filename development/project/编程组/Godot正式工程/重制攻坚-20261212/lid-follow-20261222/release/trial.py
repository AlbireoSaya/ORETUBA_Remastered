"""E-only proof of a same-volume NTFS switch and its reverse. No access for writing to the product directory."""
from pathlib import Path
import sys,os,hashlib,argparse,json,re
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
for fn,sha in [('staging.py','f73506a2cffdac359c383da84f0f6db63ec8e438b62f6b12ca09977aa51ffefe'),('follow.py','de37ba58608a3ee45f9d23e0b22c166bb566d758953f9e112e34bb5309e6f2ae')]:
    p=HERE/fn
    if p.resolve(strict=True)!=p or hashlib.sha256(p.read_bytes()).hexdigest()!=sha:raise SystemExit('source changed')
import staging as w,follow as b
from follow import plain,pinned,require,OUT,PACK,BASELINE,digest,canonical,emit
def setup(a):
    require(re.fullmatch('trial[0-9]{2}[a-z]?',a.case) and a.case[5:7]==a.label[-2:] and re.fullmatch(r'rev[0-9]{2}',a.label),'case')
    require(OUT==Path('E:/Wingless-LidFollow-20261222/release') and plain(OUT,directory=True)==OUT,'E trial only')
    v=w.volume(OUT);x=w.volume(HERE)
    require(x['serial']!=v['serial'] and x['cluster']==v['cluster']==4096,'wrong test volume')
    meta=json.loads(pinned(OUT/a.label/'delta.json',a.delta))
    require(meta['base']==b.PIN and meta['label']==a.label and meta['pck']==a.pck and meta['builder']==b.BUILDER,'candidate')
    expected=dict(sha256=a.pck,bytes=meta['bytes'])
    require(digest(plain(OUT/a.label/PACK))==a.pck and digest(plain(OUT/'rev00'/PACK))==b.PIN,'staging sources')
    xold=w.report(b.GAME/PACK,BASELINE[PACK],False)
    return OUT/a.case,expected,dict(formal_before=xold,volume_test=v,volume_target=x,version=a.label,pck=a.pck,delta=a.delta,case=a.case,
                                 script=digest(HERE/'trial.py'),staging=digest(HERE/'staging.py'))
def forward(a):
    root,new,record=setup(a)
    require(not os.path.lexists(root),'occupied trial')
    root.mkdir()
    plain(root,directory=True)
    target=root/PACK
    stage=root/'stage.pck'
    raw=OUT/'rev00'/PACK
    record['prior']=w.write_new(raw,target,BASELINE[PACK],False)
    record['stage']=w.write_new(OUT/a.label/PACK,stage,new,True)
    require(record['stage']['file']!=record['prior']['file'] and stage.stat().st_dev==target.stat().st_dev and not stage.samefile(OUT/a.label/PACK),'independent trial files')
    emit(root/'intent.json',canonical(record))
    w.report(target,BASELINE[PACK],False)
    w.report(stage,new,True)
    os.replace(stage,target)
    current=w.report(target,new,True)
    require(record['stage']['file']==current['file'] and not os.path.lexists(stage),'compression changed during rename')
    snap=dict(intent=digest(root/'intent.json'),current=current,real_before=record['formal_before'])
    emit(root/'switched.json',canonical(snap))
    print('rotated only',root,'new',current,'peak',record['stage']['peak_file'],'proof',digest(root/'switched.json'))
def staged(a,links):
    root,new,record=setup(a)
    plain(root,directory=True)
    snap=json.loads(pinned(root/'switched.json',a.proof))
    intent=json.loads(pinned(root/'intent.json',snap['intent']))
    require(all(intent[k]==v for k,v in record.items() if k not in ['volume_test','volume_target']),'trial mismatch')
    current=w.report(root/PACK,new,True,links)
    require(current|{'links':1}==snap['current'] and snap['real_before']==record['formal_before'],'drift')
    return root,current,record
def reverse(a):
    root,current,record=staged(a,2)
    qa=b.T/'qa'/a.case
    meta=json.loads(pinned(qa/'complete.json',a.complete))
    require(meta['exit']==0 and (qa/'host'/PACK).samefile(root/PACK) and meta['run']==digest(qa/'run.json'),'test run')
    result=json.loads(pinned(qa/'lids/result.json',meta['receipt']['result.json']))
    terminal=json.loads(pinned(qa/'lids/seat.json',meta['receipt']['seat.json']))['terminal']
    require(terminal['desktop_closed'] and terminal['cleanup_ok'] and not terminal['timed_out'] and terminal['returncode']==0 and
       result['ok'] and result['all_ages'] and result['pin']==a.pck and result['index']['display']==225,'smoke test')
    restored=root/'recovery.pck'
    prior=w.write_new(OUT/'rev00'/PACK,restored,BASELINE[PACK],False)
    require(prior['file']!=current['file'] and not restored.samefile(OUT/'rev00'/PACK),'recovery')
    staged(a,2)
    os.replace(restored,root/PACK)
    before=w.report(root/PACK,BASELINE[PACK],False)
    require(before['file']==prior['file'] and not os.path.lexists(restored),'rollback identity')
    new=w.report(qa/'host'/PACK,dict(sha256=a.pck,bytes=current['bytes']),True)
    require(new['file']==current['file'] and not (qa/'host'/PACK).samefile(OUT/a.label/PACK),'independent compressed package')
    require(w.report(b.GAME/PACK,BASELINE[PACK],False)==record['formal_before'],'live product changed')
    emit(root/'restored.json',canonical(dict(verified=a.proof,trial=a.case,smoke=a.complete,restored=before,retained=new,formal_unchanged=record['formal_before'])))
    print('verified E rollback',root,digest(root/'restored.json'))
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    cli.add_argument('action',choices=['forward','reverse'])
    for k in ['case','label','delta','pck']:cli.add_argument(k)
    for k in ['proof','complete']:cli.add_argument('--'+k)
    a=cli.parse_args()
    if a.action=='forward':forward(a)
    else:reverse(a)
