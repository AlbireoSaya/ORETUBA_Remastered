"""Companion check for normal all-ages gallery entries with no eye motion.
Use the unchanged 100% viewer and natural playback. No motion or clock overrides."""
import argparse,re,sys,os,json,hashlib
from pathlib import Path
from PIL import Image
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
import observe as o, register as r
sys.path.insert(0,str(Q))
from receipts import candidate
from register import need,read,checked,digest,exact,emit,W,T,PACK,POLICY,CAT,DATA,MAPPING
PROBE='ae6c0add00c12eb076513539e36a8aa419561e9c094035e1e9a2d9bf6aab3d8c'
checked(Q/'observe.py','41db9922857cb70c4c84a37e33a65a5e3f9f379bf31553d5459061bea56a2523')
POOL={i['slot']:i for i in r.INVENTORY['gallery'] if i['mode']=='breath' and i['eyes']==0}
REUSE={624,625,626,1097}
NORMAL=set(POOL)-REUSE
need(len(POOL)==57 and len(NORMAL)==53 and not ({994,981}&set(POOL)),'restricted list')
origin=o.source
def register(a):
    o.base.leaf(a.label)
    need(a.kind=='ordinary' and not a.uses and a.version!='rev00','type')
    meta=candidate(a.version)
    need(a.delta==meta['delta'],'wrong candidate')
    pack=checked(T/'release'/a.version/PACK,meta['pack'])
    files=r.release.pk.parse(pack.read_bytes())
    links,cards=r.release.load_card_data(files)
    groups=r.release.membership(links)
    need(len(links['gallery'])==225 and len(links['story'])==381,'inventory')
    age=read(checked(DATA/'age-rating-r01.json',POLICY))
    checked(DATA/'gallery-catalog/index.json',CAT)
    need(age['gallery_catalog_sha256']==CAT and len(age['all_ages_gallery_entries'])==940 and not age['all_ages_recall_entries'],'age policy')
    allowed=set(age['all_ages_gallery_entries'])-set(age['gallery_entries'])
    need(set(groups['gallery'])<=allowed,'unrated picture')
    selection=sorted(NORMAL) if not a.slots else [int(i) for i in a.slots.split(',')]
    need(selection and set(selection)<=NORMAL and len(selection)==len(set(selection)),'unknown picture')
    spec=dict(pck=meta['pack'],version=a.version,kind=a.kind,cg_count=225,group_count=127,cards={},eyes={},tags={},ids={},titles={},targets={},full=[],slots={},configs={})
    for n in selection:
        m=MAPPING[n];row=m['row'];uid=row['id'];cfg=POOL[n]
        need(uid in allowed and uid in links['gallery'] and uid==cfg['picture_id'] and uid not in spec['cards'] and row['label']!='AI_34','unapproved art')
        entry=links['gallery'][uid]
        need(entry['mode']=='breath' and cfg['card']==entry['id'] and entry['image']==row['image'],'profile')
        checked(DATA/row['image']['file'],row['image']['sha256'])
        tag=f's{n:04d}_'+row['label']
        need(re.fullmatch(r'[A-Za-z0-9_-]+',tag) and tag not in spec['tags'].values(),'collision')
        spec['cards'][uid]=[row['label'],row['image']['sha256']]
        spec['titles'][uid]=m['title'];spec['tags'][uid]=tag;spec['ids'][uid]=uid
        spec['targets'][uid]=entry;spec['slots'][uid]=n;spec['eyes'][uid]=[]
    need(set(spec['slots'].values())==set(selection),'scope')
    dest=W/'spec'/(a.label+'.json')
    if dest.exists():
        prior=read(exact(dest))
        need(prior==spec and list(prior['tags'])==list(spec['tags']),'witness drift')
    else:emit(dest,spec)
    return pack,spec,digest(dest)
def source(a,s):
    head=origin(argparse.Namespace(kind='catalog'),s).decode()
    head=head[:head.index('# Inventory and actual 100% stills.')]
    prior=checked(r.S/'qa/action.gdpart',PROBE).read_text('utf8')
    body=prior[:prior.index('\tvar record:Dictionary')]+'''
    if plot or entry.mode!="breath" or selected().label=="AI_34":return false
    var record:Dictionary=service._live[pic.get_instance_id()]
    if not service._same(entry,record.entry):return false
    var layer=pic.get_node_or_null("MotionEvent")
    if not is_instance_valid(layer) or not layer._mesh.is_visible_in_tree() or layer._mesh.texture!=pic.texture:return false
    detail.source=entry.image.sha256
    detail.shader=layer._mat.shader.resource_path
    await settle(3)
    detail.frame_a=Engine.get_frames_drawn()
    detail.a=snap(id,tag+"-a")
    if detail.a.is_empty():return false
    await wait_s(.78)
    await settle(2)
    if not alive(id) or viewer._motion_mode()!="playing" or not layer._mesh.is_visible_in_tree() or layer._mesh.texture!=pic.texture:return false
    detail.frame_b=Engine.get_frames_drawn()
    detail.b=snap(id,tag+"-b")
    detail.changed=detail.a!=detail.b
    report()
    return not detail.b.is_empty() and detail.frame_b>detail.frame_a

'''.replace('    ','\t')+prior[prior.index('func run_case()'):]
    for k,v in dict(WITNESS=s['cards'],TAGS=s['tags'],TITLES=s['titles'],TARGETS=s['targets'],IDS=s['ids'],PHASES={},STORY={},COUNT=225).items():
        body=body.replace('__'+k+'__',json.dumps(v,ensure_ascii=False,allow_nan=False))
    text=head+body+'\n# Registered all-ages gallery checks '+digest(Q/'ordinary.py')+'\n'
    need('game.all_ages_enabled()' in text and 'if plot or entry.mode!="breath" or selected().label=="AI_34":return false' in body and
         not re.search(r'__[A-Z]+__',text) and not any(k in text for k in ('apply_frame(','set_process(','set_shader','time_scale=','time_scale =','_mount(','request_age_mode(','load_resource_pack(')),'unsafe observation')
    return text.encode()
def verify(s,z,job):
    need(z['ok'] and not z['errors'] and all(z['checks'].values()) and z['pin']==s['pck'] and z['all_ages'] and z['profile']=='cleared' and z['case']=='lids','terminal')
    need(z['groups']==688 and z['ages']==940 and z['index']['groups']==127 and z['index']['display']==z['index']['count']==225,'counts')
    samples=z['samples']
    need(set(samples)==set(s['tags'].values()) and set(s['slots'].values())<=NORMAL,'samples')
    shots=[]
    for uid,tag in s['tags'].items():
        n=s['slots'][uid];p=samples[tag];row=MAPPING[n]['row'];v=POOL[n]
        need(p['id']==uid==row['id'] and row['label']!='AI_34' and p['mode']=='breath' and p['title']==s['titles'][uid] and
             not p['plot'] and p['name']==v['card'] and p['zoom']=='100%' and p['source']==row['image']['sha256'] and
             p['shader'].removeprefix('res://motion/events/').removesuffix('.gdshader') in v['programs'] and p['frame_b']>p['frame_a'],'identity '+tag)
        for side in ('a','b'):
            name=tag+'-'+side+'.png'
            with Image.open(checked(job/name,z['screens'][name]))as im:
                need(im.mode=='RGBA' and im.size==(1920,1080) and o.sha(im.tobytes())==p[side],'frame '+name)
            shots.append(name)
        need((p['a']!=p['b'])==p['changed'],'change')
    need(set(shots)==set(z['screens'])=={f.name for f in job.glob('*.png')},'unlisted capture')
    print('unchanged frame pairs',[tag for tag,p in samples.items() if not p['changed']])
    return shots
if __name__=='__main__':
    cli=argparse.ArgumentParser(allow_abbrev=False)
    for k in ('label','kind','version','delta'):cli.add_argument(k)
    for k in ('slots','uses','seat'):cli.add_argument('--'+k)
    o.register=register;o.source=source;o.verify=verify
    o.main(cli.parse_args())
