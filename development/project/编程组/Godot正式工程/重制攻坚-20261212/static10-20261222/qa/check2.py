"""Ten requested static groups. Private Windows desktop and isolated all-ages progress."""
from pathlib import Path
import sys,json,argparse,os,re,hashlib
Q=Path(__file__).resolve().parent
D=Q.parents[1]
L=D/'lid-follow-20261222'
sys.path.insert(0,str(Q))
from win_e import T,W,checked,exact,digest,base,ROOT,P0,SIDE,SEAT,private_seat,provision,ASSET,I
from regress import need,read,emit,PACK,APP,DATA
checked(Q/'win_e.py','497b26411ed4bbef10caa259627040d46bf5d9e63c34782a4fab12985119a493')
checked(Q.parent/'release/statics.py','3a29cd526843f5a6d0129b44329c7e24d84b79e6c49dd83c7dec07ec08dcf575')
sys.path.insert(0,str(Q.parent/'release'))
import statics as b
for k in ('TEMP','TMP','TMPDIR'):os.environ[k]=str(W/'temp')
need(base.WORK==W and P0==b.PIN and DATA==APP/'formal_data' and b.GAME==APP and b.T==T,'root identities')
CAT='77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'
POLICY=base.PINS[DATA/'age-rating-r01.json']
def register(a):
    base.leaf(a.label)
    need(a.kind=='catalog' and a.version=='rev01' and not a.slots and not a.uses,'test scope')
    folder=exact(T/'release'/a.version,T/'release')
    meta=read(checked(folder/'delta.json',a.delta))
    need(meta['base']==P0 and meta['label']==a.version and meta['pck']=='146d1e4b582df0f7c179c11d9b1e51a419574ea29c1657e45c665f3767477be8','wrong archive')
    pack=checked(folder/PACK,meta['pck'])
    before,old=b.source()
    raw=pack.read_bytes()
    after=b.pk.parse(raw)
    plan=read(checked(folder.parent/'rev01.plan.json',meta['plan_sha256']))
    need(plan['manifest']=='6773e46527650239ece26e55f23145b66e6581f53ade7988a5c7f317268d3a02' and
         b.delta(before,old,raw,after,plan)==meta,'candidate drift')
    links,_,removed=b.validate(old,after)
    original,_=b.load_card_data(old)
    age=read(checked(DATA/'age-rating-r01.json',POLICY))
    checked(DATA/'gallery-catalog/index.json',CAT)
    need(age['gallery_catalog_sha256']==CAT and len(age['all_ages_gallery_entries'])==940 and age['all_ages_recall_entries']==[],'age policy')
    allowed=set(age['all_ages_gallery_entries'])-set(age['gallery_entries'])
    need(set(original['gallery'])<=allowed,'not approved')
    spec=dict(pck=meta['pck'],version=a.version,kind=a.kind,cg_count=206,group_count=117,cards={},eyes={},tags={},titles={},slots={},
              keep={},routes={},dynamic=sorted(links['gallery']),omit=['03_03b.sob:352','03_03i.sob:6736','03_03i.sob:7688','03_03i.sob:7996','03_03i.sob:8304','staff.sob:1300'])
    controls={627:1143,728:984}
    for n in sorted(b.SLOTS)+list(controls):
        m=b.MAPPING[n];row=m['row'];k=row['id']
        need(k in allowed and k in original['gallery'],'outside all ages')
        checked(DATA/row['image']['file'],row['image']['sha256'])
        if n in controls:
            spec['keep'][k]=dict(entry=links['gallery'][k],tag='control'+str(n),title=m['title'],next=b.MAPPING[controls[n]]['row']['id'],image=row['image']['sha256'])
            continue
        spec['cards'][k]=[row['label'],row['image']['sha256']]
        spec['tags'][k]=row['label']
        spec['titles'][k]=m['title']
        spec['slots'][k]=n
    need(set(spec['cards'])==set(removed['gallery']) and len(set(spec['tags'].values()))==19 and set(spec['titles'].values())==b.TITLES,'inventory')
    refs=b.membership(original)|dict(prelude=b.previous.CUES)
    for kind in ['story','prelude']:
        for key in list(removed[kind])+(['24334','12807'] if kind=='story' else list(links['prelude'])):
            v=original[kind][key]
            pin=v['sha']
            file=('media' if key=='82595' else 'image-library/objects')+'/'+pin[:2]+'/'+pin+'.png'
            checked(DATA/file,pin)
            slot=refs[kind][key]
            need(b.MAPPING[slot]['row']['id'] in allowed and slot in b.SLOTS|{627,728,1134},'route outside scope')
            spec['routes'][key]=dict(entry=v,file=file,slot=slot,kind=kind,retained=key in links[kind])
    need(len(spec['routes'])==37 and sum(a['retained']for a in spec['routes'].values())==4,'hooks')
    dest=W/'spec'/(a.label+'.json')
    if dest.exists():need(read(exact(dest))==spec,'changed case')
    else:emit(dest,spec)
    return pack,spec,digest(dest)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def source(a,s):
    checked(base.SEAT,SEAT)
    checked(I/'base/root.json',base.PINS[I/'base/root.json'])
    header=checked(base.PROBE,'f84c4a5a92c0bcbd64fca703a7b9cf749947ac6e30d79a9fbc56fa1ab52c3321').read_text('utf8')
    header=header[:header.index('func choose_action(')].replace('/Wingless-FullMotion-20261219/formal/regression/','/Wingless-Static10-20261222/qa/').replace('folder.begins_with("X:/")','folder.begins_with("E:/")').replace('320000','770000')
    header=header.replace('It never invokes a motion service or writes pixel/audio data.','Capture only registered all-ages pictures on the private desktop.')
    common=checked(D/'gallery-20261220/qa/common.gdpart','0d424ee8261c1ba79fc594cf7588fa3ad8c611861e4393688f37e4b7c75cbe37').read_text('utf8')
    common=common[:common.index('func shot(')]+common[common.index('func selected('):]
    prefix=checked(L/'qa/still.gdpart','1388076ea7373bf46e264e059d73a8796d0402d0522ccfb62cbe7591069284b9').read_text('utf8').split('func run_case()')[0]
    prefix=re.sub(r'(?m)^const LEAD:=.*$','const LEAD:='+json.dumps(b.MAPPING[627]['row']['id']),prefix)
    prefix=prefix.replace('from NAR01','from a retained motion')
    body=prefix+checked(Q/'routes2.gdpart','fc4b285f20d071af4e997b4b00f8569628a5906f0b49a455c2b6d7ce298f77ba').read_text('utf8')
    tokens=dict(WITNESS=s['cards'],TAGS=s['tags'],COUNT=s['cg_count'],TITLES=s['titles'],DYNAMIC=s['dynamic'],REMOVED=[],
                ROUTES=s['routes'],KEEP=s['keep'],OMIT=s['omit'])
    for key,value in tokens.items():body=body.replace('__'+key+'__',json.dumps(value,ensure_ascii=False,allow_nan=False))
    raw=(header+common+'\n'+body).encode()
    need(b'game.all_ages_enabled()' in raw and not re.search(rb'__[A-Z]+__',raw) and not any(t in raw for t in
         (b'request_age_mode(',b'load_resource_pack(',b'get_desktop',b'save_jpg(',b'save_wav(',b'apply_frame(',b'set_process(')),'unapproved probe')
    return raw
def verify(s,result,job):
    from PIL import Image
    need(result['ok'] and not result['errors'] and all(result['checks'].values()) and result['pin']==s['pck'] and result['all_ages']==True
         and result['profile']=='cleared' and result['case']=='lids' and (result['groups'],result['ages'])==(688,940),'guard failure')
    samples=result['samples']
    need(set(samples)==set(s['tags'].values()) and result['dynamic']==s['dynamic'] and result['index']==dict(count=206,groups=117,display=206,
         caption='动态，已解锁 206 张',story=356,prelude=2),'wrong index or subjects')
    shots={'dynamic-index.png':None}
    for k,tag in s['tags'].items():
        item=samples[tag]
        need(item['id']==k and item['source']==s['cards'][k][1] and item['title']==s['titles'][k] and item['status'].startswith('原画') and
             item['mode']=='still' and item['before']==item['after'] and item['quiet'] and item['zoom']=='100%','static '+tag)
        shots[tag+'-ui.png']=None
        shots[tag+'-still.png']=item['before']
    need(len(result['keep'])==2,'controls')
    for k,v in s['keep'].items():
        tag=v['tag'];item=result['keep'][tag]
        need(item['id']==k and item['name']==v['entry']['id'] and item['image']==v['image'] and item['title']==v['title'] and
             item['mode']=='playing' and item['a']!=item['b'],'moving '+tag)
        for suffix in ('a','b'):shots[tag+'-'+suffix+'.png']=item[suffix]
    need(set(result['hooks'])==set(s['routes']),'incomplete hook coverage')
    for k,v in s['routes'].items():
        need(result['hooks'][k]==dict(slot=v['slot'],expected=v['retained'],tagged=v['retained'],grouped=v['retained'],
             kind=v['kind'],sha=v['entry']['sha'],texture_unchanged=True),'event admission '+k)
    need(len(shots)==43 and sorted(shots)==sorted(result['screens'])==sorted(i.name for i in job.glob('*.png')),'unexpected shots')
    for file,pixel_hash in shots.items():
        need(re.fullmatch(r'[a-zA-Z0-9_-]+\.png',file),'shot name')
        with Image.open(checked(job/file,result['screens'][file])) as image:
            need(image.size==(1920,1080) and (pixel_hash is None or sha(image.tobytes())==pixel_hash),'frame identity '+file)
    return list(shots)
def main(a):
    checked(APP/PACK,P0)
    pack,s,witness=register(a)
    raw=source(a,s)
    out=W/base.leaf(a.label)
    need(not os.path.lexists(out),'occupied case')
    checked(APP/ASSET,SIDE)
    locks=dict(label=a.label,version=a.version,kind=a.kind,case='lids',pack=s['pck'],delta=a.delta,probe=sha(raw),witness=witness,
               guard=SEAT,policy=POLICY,catalog=CAT,side=SIDE,runner=digest(Q/'check2.py'),adapter=digest(Q/'win_e.py'),registration=digest(Q/'check2.py'))
    pin=sha(json.dumps(locks,sort_keys=True,separators=(',',':')).encode())
    print('ticket',pin,'pictures',len(s['cards']),'renders',len(s['tags']),'eyes',sum(map(len,s['eyes'].values())),flush=True)
    if not a.seat:return
    need(pin==a.seat,'invalid ticket')
    import psutil
    def clear():
        busy=[(p.pid,p.info['name']) for p in psutil.process_iter(['name']) if (p.info['name'] or '').lower() in ('wingless.exe','tvp.exe','krkrz.exe')]
        need(not busy,('active game',busy))
    clear()
    pack,side=provision(pack)
    out.mkdir()
    base.WORK=W
    base.PROBE=out/'probe.gd'
    with base.PROBE.open('xb') as f:f.write(raw)
    host=base.provision(out,pack,{ASSET:side})
    job=out/'lids'
    job.mkdir()
    env=base.seed(job,'lids','live',s['pck'])
    pins={f.name:digest(exact(f,host)) for f in host.iterdir() if f.is_file()}
    need(pins['story_regression.gd']==locks['probe'] and pins[PACK]==s['pck'] and pins[ASSET]==SIDE,'host mismatch')
    emit(out/'run.json',dict(locks,ticket=pin,files=pins,seed=digest(job/'seed.json')))
    seat=private_seat()
    clear()
    terminal=seat.run([host/'Wingless.exe','--audio-driver','Dummy','--log-file',job/'game.log'],host,env,job,timeout=795)
    need(all(digest(host/n)==v for n,v in pins.items()),'host changed')
    base.terminal_ok(read(job/'seat.json'))
    log=(job/'game.log').read_text('utf8',errors='replace')
    need(log and not re.search(r'SCRIPT ERROR|ERROR:|Parse Error|adaptation|正式剧情停止在',log),'see log')
    result=read(job/'result.json')
    shots=verify(s,result,job)
    files=['game.log','result.json','seat.json','seed.json']+shots
    receipt={n:digest(exact(job/n,job)) for n in files}
    emit(out/'complete.json',dict(run=digest(out/'run.json'),receipt=receipt,exit=terminal['returncode'],scope='collected; see result and images for assessment'))
    print('collected',a.label,'shots',len(shots),digest(out/'complete.json'),receipt['result.json'])
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    for k in ('label','kind','version','delta'):cli.add_argument(k)
    for k in ('slots','uses','seat'):cli.add_argument('--'+k)
    main(cli.parse_args())
