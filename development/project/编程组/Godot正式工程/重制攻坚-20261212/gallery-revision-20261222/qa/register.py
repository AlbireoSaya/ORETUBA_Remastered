"""Read the exact deployed image references and motion registry from a candidate."""
from pathlib import Path
import json,sys,re,math,hashlib
Q=Path(__file__).resolve().parent
D=Q.parents[1]
sys.path.insert(0,str(Q))
from win_e import T,W,checked,exact,digest,base,ROOT,P0
from regress import need,read,emit,PACK,APP,DATA
sys.path.insert(0,str(Q.parent/'release'))
import revision as release
from revision import MAPPING,STATIC,TARGET,work
CAT='77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'
POLICY=base.PINS[DATA/'age-rating-r01.json']
ORDER=(192,195,196,197,577,578,999,613,615,981)
def eye_box(r,eye):
    x,y,w,h=r['rect'];tw,th=r['size'];vx,vy=eye.get('metric',[1,1]);u,v=eye['origin'];c=math.cos(eye['angle']);s=math.sin(eye['angle']);f=eye['factor']
    knots=eye.get('knots') or [eye['lo']+i*(eye['hi']-eye['lo'])/(len(eye['line'])-1)for i in range(len(eye['line']))]
    coord=[((u+(a*c-b*s)*f/vx-x)*tw/w,(v+(a*s+b*c)*f/vy-y)*th/h)for a,z in zip(knots,eye['line'])for b in z]
    xs,ys=zip(*coord);j=max(0,int(min(xs)-6));k=max(0,int(min(ys)-6))
    return [j,k,math.ceil(max(xs)+6)-j,math.ceil(max(ys)+6)-k]
def checked_art(r):
    pin=r['sha']
    path='media' if r['request']['use_id']==82595 else 'image-library/objects'
    checked(DATA/path/pin[:2]/(pin+'.png'),pin)
def register(a):
    base.leaf(a.label)
    need(re.fullmatch(r'rev[0-9]{2}',a.version),'version')
    folder=exact(T/'release'/a.version,T/'release')
    meta=read(checked(folder/'delta.json',a.delta))
    root=Q.parent/'integration'/('r'+a.version[-2:])
    manifest=read(checked(root/'manifest.json',meta['manifest']))
    need(manifest['delta_sha256']==meta['integration_delta'] and manifest['base']==meta['base']==P0 and
         manifest['version']==root.name and meta['label']==a.version,'wrong manifest')
    doc=read(checked(root/'delta.json',meta['integration_delta']))
    pack=checked(folder/PACK,meta['pck'])
    files=release.pk.parse(pack.read_bytes())
    need(len(files)==meta['items'] and all(release.sha(files[k])==pin for k,pin in manifest['files'].items()),'wrong package')
    links,cards=release.load_card_data(files)
    groups=release.membership(links)
    age=read(checked(DATA/'age-rating-r01.json',POLICY))
    checked(DATA/'gallery-catalog/index.json',CAT)
    need(age['gallery_catalog_sha256']==CAT and len(age['all_ages_gallery_entries'])==940 and age['all_ages_recall_entries']==[],'age policy')
    allowed=set(age['all_ages_gallery_entries'])-set(age['gallery_entries'])
    need(set(groups['gallery'])<=allowed and len(links['gallery'])==226,'unexpected gallery')
    kinds={'story','plot','gallery','natural','catalog','action','hair','hairplot','browse','paired','tour','prelude','cold','warm','cue','trail'}
    need(a.kind in kinds,'test type')
    story=a.kind in ('story','plot','hairplot','cue','trail')
    lids=a.kind in ('gallery','story','natural')
    if a.kind=='catalog':
        chosen=sorted(STATIC)
        need(not a.slots,'complete static batch')
    else:
        chosen=[int(n) for n in a.slots.split(',')] if a.slots else [n for n in doc['incremental']['slots'] if n in TARGET]
        need(chosen and set(chosen)<=TARGET,'outside scope')
    need(994 not in chosen and len(set(chosen))==len(chosen),'reserved or duplicate')
    spec=dict(pck=meta['pck'],version=a.version,kind=a.kind,cg_count=226,cards={},eyes={},tags={},ids={},titles={},targets={},full=[],slots={})
    def admit(s):
        row=MAPPING[s]['row'];k=row['id']
        need(k in allowed and MAPPING[s]['title']==work[s]['鉴赏标题'] and row['label']==work[s]['原标签'],'not admitted')
        checked(DATA/row['image']['file'],row['image']['sha256'])
        spec['cards'][k]=[row['label'],row['image']['sha256']]
        spec['titles'][k]=MAPPING[s]['title']
        return k
    if a.kind=='catalog':
        spec['dynamic']=sorted(groups['gallery'])
        spec['removed']=sorted(set(map(str,doc['removed_uses'])),key=int)
        spec['summary']={kind:{m:sum(1 for row in links[kind].values() if row['mode']==m) for m in ('motion','breath')} for kind in groups}
        need(len(spec['removed'])==128 and all(u not in links['story'] for u in spec['removed']),'still in story')
    if a.kind=='trail':
        from trails import trail
        spec['trail']=trail(chosen)
    if story:spec['story']={}
    def record(s,k,uid,entry):
        tag=work[s]['原标签']+('_'+uid.replace('.sob:','_') if story else '')
        need(re.fullmatch(r'[a-zA-Z0-9_-]+',tag) and tag not in spec['tags'].values(),'unsafe tag')
        spec['tags'][uid]=tag
        spec['ids'][uid]=k
        spec['slots'][uid]=s
        if entry:
            spec['targets'][uid]=entry
            if lids:
                boxes=[eye_box(entry if story else entry|{'size':entry['image']['size']},eye)
                       for person in cards[entry['id']]['people'] for eye in person.get('eyes',[])]
                need(0<len(boxes)<=8 and all(len(b)==4 and all(0<=v<=3840 for v in b) and b[2]>0 and b[3]>0 for b in boxes),'eye bounds')
                spec['eyes'][uid]=boxes
        if story:
            checked_art(entry)
            spec['story'][uid]=dict(picture=k,entry=entry,aliases=[],tag=tag)
    seen={}
    for s in chosen:
        row=MAPPING[s]['row'];k=row['id']
        if a.kind=='catalog':
            need(k not in groups['gallery'],'still in gallery')
            record(s,admit(s),k,None)
        elif a.kind in ('cue','trail'):
            need(set(chosen)<={652,1111,1134,1143} and not a.uses,'Prelude calls')
            for uid,entry in links['prelude'].items():
                if a.kind=='trail' and uid not in spec['trail']['sites'].values():continue
                req=entry['request']
                if req['asset_key'].lower()!='prelude:pic.lpk/'+work[s]['原标签'].lower()+'.elg':continue
                role='background_prepare' if uid=='p03_01d.sob:16908' else 'named_picture'
                source='bg_prepare' if role=='background_prepare' else 'shot_named'
                need(req['use_id'] is None and req['role']==role and req['site']['coordinate']=='CODE' and
                     uid==req['scene']+':'+str(req['site']['pc']) and any(m['request']==req|{'role':source} and not m['rated_script'] and m['part']==entry['sha'] and m['raster']==entry['size']
                     for m in MAPPING[s]['calls']),'unrecognized cue')
                record(s,admit(s),uid,entry)
        elif story:
            for uid in sorted((u for u,slot in groups['story'].items() if slot==s),key=int):
                entry=links['story'][uid]
                if lids and entry['mode']!='motion':continue
                if a.uses and uid not in a.uses.split(','):continue
                proof=json.dumps([k,{n:v for n,v in entry.items() if n!='request'}],sort_keys=True)
                if not a.uses and proof in seen:
                    spec['story'][seen[proof]]['aliases'].append(uid)
                    continue
                seen[proof]=uid
                record(s,admit(s),uid,entry)
        else:
            entry=links['gallery'][k]
            if lids and entry['mode']!='motion':continue
            record(s,admit(s),k,entry)
    need(spec['tags'] and len(set(spec['tags'].values()))==len(spec['tags']),'no cases')
    if a.uses:need(story and set(a.uses.split(','))==set(spec['story']),'missing request')
    if a.slots:need(set(chosen)==set(spec['slots'].values()),'some explicitly requested slots omitted')
    if a.kind in ('tour','prelude','cold','warm'):
        need(chosen==[1143] and a.slots=='1143','only authorized Kyo song')
        pre=APP/'prelude-source'
        checked(pre/'integration/full-pack/scenes/p02_01a.sob.json','c8e6366118b2a3f717dc04171fed7621cdc400ca38024069993377c3cc774929')
        checked(pre/'stage-work/p02-p04-next/p02_01a-stage-program.json','d7d943b0560244938f8e6a060214fb0874a09061d652cc85264c07bca556b3db')
        spec['prelude']=links.get('prelude',{})
    if a.kind in ('action','plot','hair','hairplot','paired','cue'):
        from clocks import phases
        spec['phases']={k:phases(s,k if story else '') for k,s in spec['slots'].items()}
    dest=W/'spec'/(a.label+'.json')
    if dest.exists():
        prior=read(exact(dest))
        need(prior==spec and list(prior['tags'])==list(spec['tags']),'occupied witness')
    else:emit(dest,spec)
    return pack,spec,digest(dest)
