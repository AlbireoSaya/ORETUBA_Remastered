"""Read the exact deployed image references and motion registry from a candidate."""
from pathlib import Path
import json,sys,re,math,hashlib
Q=Path(__file__).resolve().parent
D=Q.parents[1]
sys.path.insert(0,str(Q))
from win_e import T,W,checked,exact,digest,base,ROOT,P0
from regress import need,read,emit,PACK,APP,DATA
S=D/'gallery-revision-20261222'
checked(S/'release/revision.py','a0499677be93e1ebb9b167edbda66f53ee96621b14c0bc21a0f56ebb7315719c')
sys.path.insert(0,str(S/'release'))
import revision as release
from revision import MAPPING
import os
for var in ('TEMP','TMP','TMPDIR'):os.environ[var]=str(W/'temp')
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

BOOK='a3e0fb10335beaf5c7511fc301f16bf8b879ec7f79452ae91cf424a617ae386e'
INVENTORY=read(checked(Q.parent/'integration/baseline.json',BOOK))
STATIC={981}
TARGET=set(INVENTORY['active'].values())
need(len(TARGET)==174 and 994 in TARGET and 981 not in TARGET,'scope')
def register(a):
    base.leaf(a.label)
    need(re.fullmatch(r'rev[0-9]{2}',a.version),'version')
    folder=exact(T/'release'/a.version,T/'release')
    meta=read(checked(folder/'delta.json',a.delta))
    need(meta['base']==P0 and meta['label']==a.version,'wrong archive')
    plain=a.version=='rev00'
    if plain:
        need(meta['pck']==P0 and meta['integration_delta']==BOOK and meta['manifest']==INVENTORY['manifest'],'baseline')
        doc=INVENTORY
    else:
        root=Q.parent/'integration'/('r'+a.version[-2:])
        manifest=read(checked(root/'manifest.json',meta['manifest']))
        need(manifest['delta_sha256']==meta['integration_delta'] and manifest['base']==P0 and manifest['version']==root.name,'manifest')
        doc=read(checked(root/'delta.json',meta['integration_delta']))
    pack=checked(folder/PACK,meta['pck'])
    files=release.pk.parse(pack.read_bytes())
    need(len(files)==meta['items'] and (plain or all(release.sha(files[k])==pin for k,pin in manifest['files'].items())),'wrong package')
    links,cards=release.load_card_data(files)
    groups=release.membership(links)
    age=read(checked(DATA/'age-rating-r01.json',POLICY))
    checked(DATA/'gallery-catalog/index.json',CAT)
    need(age['gallery_catalog_sha256']==CAT and len(age['all_ages_gallery_entries'])==940 and age['all_ages_recall_entries']==[],'age policy')
    allowed=set(age['all_ages_gallery_entries'])-set(age['gallery_entries'])
    need(set(groups['gallery'])<=allowed and len(links['gallery'])==225+plain and len(links['story'])==381+2*plain,'unexpected gallery')
    kinds={'story','gallery','natural','catalog','cue','dense','scriptdense'}
    need(a.kind in kinds,'test type')
    story=a.kind in ('story','scriptdense','cue')
    category='prelude' if a.kind=='cue' else 'story' if story else 'gallery'
    cfg=[c for c in INVENTORY['configs'] if c['source']==category and c['mode']=='motion' and c['slot']!=981]
    options={c['slot'] for c in cfg}
    if a.kind=='catalog':
        chosen=[981]
        need(not plain and not a.slots,'single still')
    else:
        chosen=[int(n) for n in a.slots.split(',')] if a.slots else [n for n in doc['incremental']['slots'] if n in options]
        need(chosen and set(chosen)<=TARGET and set(chosen)<=options,'not an eye candidate')
    need(len(chosen)==len(set(chosen)),'duplicate')
    if a.kind=='natural':need(994 not in chosen,'restricted to fixed eye areas')
    spec=dict(pck=meta['pck'],version=a.version,kind=a.kind,cg_count=225+plain,group_count=127+plain,cards={},eyes={},tags={},ids={},titles={},targets={},full=[],slots={},configs={})
    def admit(s):
        m=MAPPING[s];row=m['row'];k=row['id']
        need(k in allowed,'not admitted')
        checked(DATA/row['image']['file'],row['image']['sha256'])
        spec['cards'][k]=[row['label'],row['image']['sha256']]
        spec['titles'][k]=m['title']
        return k
    if story:spec['story']={}
    if a.kind=='catalog':
        spec['dynamic']=sorted(groups['gallery'])
        spec['removed']=sorted(set(map(str,doc['removed_uses'])),key=int)
        need(spec['removed']==['81463','81508'] and all(u not in links['story'] for u in spec['removed']),'still in story')
        k=admit(981)
        need(k not in groups['gallery'],'still in gallery')
        spec['tags'][k]='XX_67';spec['ids'][k]=k;spec['slots'][k]=981
    else:
        for s in chosen:
            k=admit(s)
            for c in cfg:
                if c['slot']!=s:continue
                positions=list(map(str,c['positions']))
                for uid in positions if a.uses or a.kind=='cue' else positions[:1]:
                    if a.uses and uid not in a.uses.split(','):continue
                    entry=links[category][uid]
                    tag=c['label']+('_'+uid.replace('.sob:','_') if story else '')
                    need(c['card']==entry['id'] and entry['mode']=='motion','action profile')
                    need(re.fullmatch(r'[a-zA-Z0-9_-]+',tag) and tag not in spec['tags'].values(),'tag')
                    spec['tags'][uid]=tag
                    spec['ids'][uid]=k
                    spec['slots'][uid]=s
                    spec['configs'][uid]=c['config']
                    spec['targets'][uid]=entry
                    if story:
                        need(c['sha']==entry['sha'] and c['size']==entry['size'],'source')
                        checked_art(entry)
                        aliases=positions[1:] if not a.uses and a.kind!='cue' else []
                        need(all({n:v for n,v in links[category][d].items() if n!='request'}=={n:v for n,v in entry.items() if n!='request'} for d in aliases),'ambiguous variant')
                        spec['story'][uid]=dict(picture=k,entry=entry,aliases=aliases,tag=tag)
                    boxes=[eye_box(entry if story else entry|{'size':entry['image']['size']},eye)
                           for person in cards[entry['id']]['people'] for eye in person.get('eyes',[])]
                    need(0<len(boxes)==c['eyes']<=8 and all(len(b)==4 and all(0<=v<=3840 for v in b) and b[2]>0 and b[3]>0 for b in boxes),'eye bounds')
                    spec['eyes'][uid]=boxes
    need(set(chosen)==set(spec['slots'].values()),'unserved slot')
    if a.uses:need(story and set(a.uses.split(','))==set(spec['story']),'missing request')
    dest=W/'spec'/(a.label+'.json')
    if dest.exists():
        prior=read(exact(dest))
        need(prior==spec and list(prior['tags'])==list(spec['tags']),'occupied witness')
    else:emit(dest,spec)
    return pack,spec,digest(dest)
