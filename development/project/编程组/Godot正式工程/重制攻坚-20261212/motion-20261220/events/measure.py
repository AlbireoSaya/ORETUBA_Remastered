"""Read-only event identity audit. Only approved pairs enter numeric comparison."""
from __future__ import annotations
from collections import Counter, defaultdict
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import math
import numpy as np
from PIL import Image, ImageChops, ImageStat

ROOT = Path.cwd().resolve()
HERE = Path(__file__).resolve().parent
W = HERE.parents[4]
I = ROOT / '临时/Wingless-FullMotion-20261219/formal'
B = I / 'base/project'
S = W / 'UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/project/motion'
Q = W / '资源组/美术统一/素材去重与CG归类_20261219/library'
D = ROOT / '成品/我们没有翅膀 重制版/formal_data'
LIB = D / 'image-library'
OUT = I / 'events'
PIN = {
    S/'catalog/index.json': '8fa832d5cbce9fcd248abfebc0a2a3826dd838d93dbc951a5eb9285ec300c355',
    S/'cg/index.json': '93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d',
    Q/'entries.jsonl': '1434045deee6f1ccad2db516058043ea3a08ea0132bc15dd2af705e8c3375fb9',
    Q/'cg-admission.jsonl': 'cfee0ce3d25fd08371147dd4274ac17812e016bd35e752471428e5f9cd833b7a',
    Q/'display.json': 'ddffb2c0da286f0209884893f0db4cdc7f77ccec27f648eb9eaf300ee2af7c01',
    D/'age-rating-r01.json': '550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf',
    D/'gallery-catalog/index.json': '77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059',
    LIB/'index.json': '0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d',
    B/'gallery/viewer.gd': '4a7e0aa5aa9370cd371b8645932a3ee9ce4fa78fdcca79fc48ee8edd8025dcc9',
    B/'formal/otv_full_stage_host.gd': '12925ab4896b246cbd61f850622d2d187108bd0be28f2d1547acc3f5ac002bde',
}
ROLES = {'OT': {'named_cg_or_overlay','sprite_effect_layer'}, 'OTA':{'background_image'},
         'OTR':{'background_image'}, 'NP':{'scene_main'}, 'OTV':{'stage-background','stage-sprite','staged-picture'}}

def require(ok, detail):
    if not ok:
        raise ValueError(str(detail))

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def checked(path, expected=None):
    data = path.read_bytes()
    require(sha(data) == (expected or PIN[path]), path)
    return data

def parse(path):
    return json.loads(checked(path))

def lines(path):
    return [json.loads(line) for line in checked(path).splitlines() if line.strip()]

def encode(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)+'\n').encode()

def write_new(path, data):
    if path.is_file() and path.read_bytes()==data:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(data)

def inventory():
    cards = parse(S/'cg/index.json')['items']
    catalog = parse(S/'catalog/index.json')['cg']
    trial = {row['sha256']: row for row in catalog}
    require(len(cards)==len(catalog)==len(trial)==242, 'unexpected trial inventory')
    for digest,row in trial.items():
        card=cards[row['id']]
        require(row['eligible'] is True and row['file']=='res://motion/assets/'+digest+'.blob'
                and all(row[k]==card[k] for k in ['size','sha256','mode']), row['id'])
    entries={r['key']:r for r in lines(Q/'entries.jsonl')}
    admission=lines(Q/'cg-admission.jsonl')
    selected={r['selected_source_key']:r for r in admission}
    require(len(entries)==3542 and len(admission)==len(selected)==254 and set(trial)=={r['sha256'] for r in admission},'inventory')
    pictures={r['id']:r for r in parse(D/'gallery-catalog/index.json')['pictures']}
    age=parse(D/'age-rating-r01.json')
    changes=parse(Q/'display.json')
    require(age['gallery_catalog_sha256']==changes['catalog_sha256']==PIN[D/'gallery-catalog/index.json'],'gallery build')
    approved=set(age['all_ages_gallery_entries'])-set(age['gallery_entries'])
    denied=set(age['gallery_assets'])
    sources={}
    pairs={}
    gallery=[]
    story=[]
    skips=Counter()
    for a in admission:
        r=entries[a['key']]
        require(r['trial_cg_admitted'] is True and all(a[k]==r[k] for k in a),a['key'])
        require(a['age_gate']==a['visual_age_gate']=='all_ages' and a['preview_ok'] is True and not a['review'],a['key'])
        key=a['selected_source_key']
        t=trial[a['sha256']]
        require([a['width'],a['height']]==t['size'] and key not in denied,key)
        if a['selected_gate']!='all_ages' or not r['selected_gallery_keys']:
            skips['no_approved_original_id']+=1
            continue
        require(len(r['selected_gallery_keys'])==1,key)
        g=entries[r['selected_gallery_keys'][0]]
        pic=pictures[g['id']]
        image=pic['image']
        require(g['id'] in approved and g['age_gate']=='all_ages' and key in g['source_keys']
                and a['selected_source'] in pic['sources'] and g['sha256']==image['sha256']
                and [g['width'],g['height']]==image['size'] and pic['gates']==g['gates']
                and pic['kind']==g['old_kind'] and g['kind']==g['compat_kind']=='cg'
                and changes['pictures'].get(g['id'],pic)['kind']=='cg',key)
        sources[key]=(a,t,pic,g)
        if t['mode']!='motion':
            skips['trial_static_gallery']+=1
            continue
        ref=(t['sha256'],image['sha256'])
        pairs[ref]=(t['id'],Path(a['path']),D/image['file'],image['size'])
        gallery.append(dict(id=t['id'],source=a['selected_source'],asset=key,formal=g['id'],image=image,
                            kind=pic['kind'],visual=g['preview_ok'],pair='/'.join(ref)))
    for meta in parse(LIB/'index.json')['scenes']:
        scene=json.loads(checked(LIB/meta['file'],meta['sha256']))
        require(all(scene[k]==meta[k] for k in ('scene','source')),meta['file'])
        for row in scene['selections']:
            req=row['request']
            src,key=req['source'],req['asset_key']
            if key not in sources:
                continue
            if src+':'+req['scene'] in age['scenes'] or key in denied:
                skips['source_denied']+=1
                continue
            if req['role'] not in ROLES.get(src,()):
                skips['unrelated_role']+=1
                continue
            a,t,pic,g=sources[key]
            if t['mode']!='motion':
                skips['trial_static_story']+=1
                continue
            rend=row.get('rendition') or {}
            if row['status']!='admitted_rendition' or rend.get('operation')!='file' or len(rend.get('parts',[]))!=1:
                skips['non_file_or_unavailable']+=1
                continue
            part=rend['parts'][0]
            ident='rgba8:'+pic['id'].split(':')[1]+':1:'+pic['id'].split(':')[2]
            require(row['gate_policy']=={'kind':'exact_original_dispatch','requires_original_gate':True}
                    and row['evidence']['native_identity']==ident and not row['source_crop']
                    and src==a['selected_source']==meta['source'] and req['scene']==meta['scene']
                    and set(req)=={'asset_key','source','scene','site','role','use_id'} and type(req['use_id']) is int
                    and part['path']=='objects/'+part['sha256'][:2]+'/'+part['sha256']+'.png',req)
            ref=(t['sha256'],part['sha256'])
            pairs[ref]=(t['id'],Path(a['path']),LIB/part['path'],part['raster_size'])
            story.append(dict(id=t['id'],source=src,request=req,formal=pic['id'],hash=part['sha256'],
                              size=part['raster_size'],pair='/'.join(ref)))
    require(len(story)==len({row['request']['use_id']for row in story})==439, 'story count')
    return cards,pairs,gallery,story,dict(skips)

def raster(path,digest,size):
    with Image.open(BytesIO(checked(path,digest))) as art:
        require(art.format=='PNG' and list(art.size)==size and art.mode in ('RGB','RGBA'),path)
        opaque=art.mode=='RGB' or art.getchannel('A').getextrema()==(255,255)
        return art.convert('RGB'),opaque

def boxes(card):
    x0,y0,w,h=card['rect']
    for actor in card['people']:
        for e in actor.get('eyes',[]):
            mx,my=e.get('metric',[1.,1.])
            dx=max(abs(e['lo']),abs(e['hi']))*e['factor']
            dy=max(max(abs(y) for y in point) for point in e['line'])*e['factor']+3
            u,v=(e['origin'][0]-x0)/w,(e['origin'][1]-y0)/h
            cs,sn=abs(math.cos(e['angle'])),abs(math.sin(e['angle']))
            rx,ry=(dx*cs+dy*sn)/(w*mx),(dx*sn+dy*cs)/(h*my)
            yield u,v,rx,ry

def mean_diff(one,two):
    return round(sum(ImageStat.Stat(ImageChops.difference(one,two)).mean)/3.,4)

def compare(card,orig,shown):
    # Same UV corresponds to the same point on the two complete sheets.
    # A 16:9 sheet may include bars. Also measure the two central crops,
    # without equating either alternative with a verified drawing.
    metrics={}
    aspect=(orig.width*shown.height)/(orig.height*shown.width)
    def small(pic):
        return pic.resize((360,270),Image.Resampling.BOX)
    metrics['sheet']=mean_diff(small(orig),small(shown))
    if aspect>1.1:
        dx=round(orig.width*(1-1/aspect)*.5)
        dy=round(shown.height*(1-1/aspect)*.5)
        metrics['crop_trial']=mean_diff(small(orig.crop((dx,0,orig.width-dx,orig.height))),small(shown))
        metrics['crop_formal']=mean_diff(small(shown.crop((0,dy,shown.width,shown.height-dy))),small(orig))
    metrics['eye']=[]
    for u,v,rx,ry in boxes(card):
        def window(art):
            a,b=max(0,round((u-rx)*art.width)),max(0,round((v-ry)*art.height))
            c,d=min(art.width,round((u+rx)*art.width)),min(art.height,round((v+ry)*art.height))
            if a>=c or b>=d:
                return None
            return art.crop((a,b,c,d)).resize((48,32),Image.Resampling.BILINEAR)
        eye=[window(img)for img in (orig,shown)]
        if None in eye:
            metrics['eye'].append([False,None,None,[]])
            continue
        lhs,rhs=[np.asarray(img,dtype=np.float32) for img in eye]
        diff=np.abs(lhs-rhs)
        # The best integer offset detects shifted eyes, including a changed crop
        # in a picture which is otherwise almost identical.
        shifts=[(float(np.mean(np.abs(lhs[2:-2,2:-2]-rhs[2+y:30+y,2+x:46+x]))),x,y)
                for y in range(-2,3) for x in range(-2,3)]
        center=shifts[12][0]
        best=min(shifts,key=lambda t:(round(t[0],3),t[1]**2+t[2]**2))
        metrics['eye'].append([0<=u<=1 and 0<=v<=1,round(float(diff.mean()),3),
                         round(float(np.percentile(diff,95)),2),[best[1],best[2],round(center-best[0],3)]])
    return metrics

def measure():
    cards,pairs,gallery,story,skips=inventory()
    print('candidates',len(pairs),len(gallery),len(story),skips,flush=True)
    results={}
    for (h1,h2),(rid,one,two,size) in sorted(pairs.items()):
        card=cards[rid]
        orig,alpha=raster(one,h1,card['size'])
        shown,beta=raster(two,h2,size)
        comparison=compare(card,orig,shown)
        results[h1+'/'+h2]=dict(id=rid,opaque=alpha and beta,exact=h1==h2,
                                trial=card['size'],formal=size,**comparison)
    data=encode(dict(schema='wingless-events-measure/1',gallery=gallery,story=story,
                     skipped=skips,comparisons=results))
    write_new(OUT/'measure01.json',data)
    print('measured',len(results),sha(data))

if __name__=='__main__':
    measure()
