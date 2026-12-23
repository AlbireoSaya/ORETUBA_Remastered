"""G1. Build or replay the signed viewer-only map from the project root, python -B."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse, json, sys
HERE = Path(__file__).resolve().parent
M = HERE.parents[1] / 'motion-20261220/events'
sys.path.insert(0, str(M))
from measure import (ROOT,D,LIB,Q,OUT,PIN,parse,checked,lines,require,encode,sha,
                     write_new,raster,compare)
from projection import MEASURE,project
from build import PROJECTION, CONTEXT, decision, build_map, add_cockpit
from context import ORIGINAL, RID, SD, HD, KEY
from registration import register

B = ROOT / '临时/Wingless-Hotfix-20261220/base'
T = ROOT / '临时/Wingless-Gallery-20261220/mapping'
MP = M / 'project/motion/events'
OLD = '95de82d480ab507a2e67c5511bed3d3255c58f926617b0a4e3aa5295377b9bc0'
INDEX = '93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d'
RES = 'd99019d31f04ee5016678c7b5b78bd1667f8bdd7ae125456e886f2039261d0bb'
VIS = '05ed1a317d764dcd90d61905dfa2d0091705fccaee1b51d9b9a11a93dd58e36b'
PINS = {
    'motion/events.gd':'ddaae742897632e1e3655dc1e46bd3745a567931e185e894fb2ba20483e7de76',
    'motion/events/contract.gd':'6a8b060f2ae7d5ef5cd82186d5052dcd57c2e1906979d858633c6bfce71015c8',
    'motion/events/surface.gd':'f79c3b462b953c2e0694131c83d6c7c9e98d9388c3f9be47e5dd79a6cbf0374e',
    'motion/events/plain.gdshader':'09999b006195e1e353fe27b6d01b89b933e5076a43c01c082be4238857a0dd68',
    'formal/gallery_catalog.gd':'cf6044faf307fc9f101666bf1ecc127c3d1a481b82da05c04a0869c84b3e71d9',
    'formal/ui/gallery.gd':'8fcfefb9467fed53619df4124edbf13ca781fd326ea9ac1ebec79e00a0319441',
}
FIELDS = ['routes','sources','visits','gates','label']
FILES = ['motion/events.gd','motion/events/contract.gd','motion/events/links.json']


def runtime_checks():
    for name,digest in PINS.items():
        checked(B/name,digest)
    gd = (HERE/'project/motion/events.gd').read_text('utf-8')
    old = (B/'motion/events.gd').read_text('utf-8')
    require(gd[gd.index('func _watch('):]==old[old.index('func _watch('):], 'mount/guard changed')
    require(gd[gd.index('func _prepare('):gd.index('# Only the catalogue')]==
            old[old.index('func _prepare('):old.index('func gallery(')], 'story display changed')
    query = gd[gd.index('static func _gallery_entry('):gd.index('func gallery_state(')]
    require(all(s not in query for s in ('Media.', '_prepare(', 'verify.', 'texture', 'Motion.service', '_resolve')),
            'list side effect')
    require('verify.call(true) != true' in gd and '_size_ok(node.texture,entry.image.size)' in gd
            and 'entry.mode=="breath"' in gd, 'viewer binding')
    plain = (B/'motion/events/plain.gdshader').read_text('utf-8')
    require('min(UV,1.-UV)*cg_sheet.zw' in plain and 'motion *= smoothstep(vec2(0.),vec2(63.,65.),edge)' in plain
            and 'COLOR = texture(TEXTURE,UV)' in plain,'unprotected physical edge')
    require(RES in (B/'motion/resources/contract.gd').read_text('utf-8'),'media table')
    require(PIN[D/'gallery-catalog/index.json'] in (B/'formal/gallery_catalog.gd').read_text('utf-8'),'wrong catalogue')


def gallery_checks(links,pictures,blocked):
    def match(row):
        key = row.get('id')
        entry = links['gallery'].get(key)
        return bool(entry and row == dict(links['gallery_scope'][key],id=key,kind=entry['kind'],image=entry['image']))
    permitted = set(links['gallery'])
    require({k for k,r in pictures.items() if match(r)} == permitted and not permitted & blocked, 'scope')
    cases = Counter()
    order = sorted(permitted)
    for n,key in enumerate(order):
        pic = pictures[key]
        other = pictures[order[n-1]]
        image = pic['image']
        bad = {'unknown':dict(pic,id='bad'), 'other_id':dict(pic,id=other['id']),
               'variant':dict(pic,image=other['image']), 'recall':dict(pic,kind='recall'),
               'sha':dict(pic,image=dict(image,sha256='0'*64)), 'path':dict(pic,image=dict(image,file='changed')),
               'size':dict(pic,image=dict(image,size=[image['size'][0]+.25,image['size'][1]])),
               'extra_image':dict(pic,image=dict(image,crop=[1,2])), 'label':dict(pic,label='bad'),
               'gates':dict(pic,gates=[['bad',0]]), 'source':dict(pic,sources=['other']),
               'visits':dict(pic,visits=['other']), 'route':dict(pic,routes=pic['routes']+['__wrong__']),
               'short':{f:v for f,v in pic.items() if f!='image'}}
        for name,row in bad.items():
            require(not match(row),(key,name))
            cases[name]+=1
    return dict(cases)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    ap.add_argument('--pixels',action='store_true',help='repeat all 235 master/album geometric measurements')
    args = ap.parse_args()
    def save(rel,data):
        if args.check:
            require((HERE/rel).read_bytes()==data,rel)
        else:
            write_new(HERE/rel,data)
    runtime_checks()
    cards,base,receipt = build_map()
    add_cockpit(cards,base,receipt)
    require(base == json.loads(checked(MP/'links.json',OLD)), 'baseline links')
    require(cards == json.loads(checked(MP/'index.json',INDEX))['items'], 'original cards')
    resources = json.loads(checked(M.parent/'resources/project/motion/resources/index.json',RES))['refs']
    moving = {k for k,v in cards.items() if v['mode']=='motion'}
    require(len(moving)==236 and {e['id'] for e in base['story'].values()}==moving,'story coverage')
    for key in moving:
        card = cards[key]
        people = card['people']
        require(resources[key] == card['sha256'] and 0<len(people)<=10 and sum(len(x.get('eyes',[])) for x in people)<=8
                and sum(len(x.get(k,[])) for x in people for k in ('head','arm','coat','pin','lock','cuts'))<=80,key)
    records = json.loads(checked(OUT/'measure01.json',MEASURE))
    projected = json.loads(checked(OUT/'projection01.json',PROJECTION))['pairs']
    cockpit = json.loads(checked(OUT/'cockpit01.json',CONTEXT))
    pictures = {r['id']:r for r in parse(D/'gallery-catalog/index.json')['pictures']}
    slots = {pid:n for n,pid in enumerate(pictures)}
    age = parse(D/'age-rating-r01.json')
    blocked = set(age['gallery_entries'])
    approved = set(age['all_ages_gallery_entries']) - blocked
    masters = {r['selected_source_key']:r for r in lines(Q/'cg-admission.jsonl')}
    visual = {r['key']:(n,r) for n,r in enumerate(map(json.loads,checked(Q.parent/'visual/visual.jsonl',VIS).splitlines()),1)}
    entries = {r['key']:r for r in lines(Q/'entries.jsonl')}
    groups = defaultdict(list)
    checked_pairs = set()
    rasters = set()
    def plate(pid):
        pic = pictures[pid]
        image = pic['image']
        require(pid in approved and entries['g:'+pid]['age_gate']=='all_ages' and
                not entries['g:'+pid]['conflicts'] and set(pic)==set(FIELDS+['image','id','kind']),pid)
        img,opaque = raster(D/image['file'],image['sha256'],image['size'])
        require(opaque and pid==f'picture:{img.width}x{img.height}:'+sha(img.convert('RGBA').tobytes()),pid)
        rasters.add(pid)
        return img
    for r in records['gallery']:
        pid,rid,pair = r['formal'],r['id'],r['pair']
        pic = pictures[pid]
        adm = masters[r['asset']]
        number,v = visual[adm['key']]
        evidence = v['age_evidence']
        require(v['review'] is False and v['preview_ok'] is True and v['age_gate']=='all_ages'
                and adm['sha256']==v['sha256']==cards[rid]['sha256'] and adm['path']==v['path']
                and evidence['picture']==pid and evidence['selected_source_key']==r['asset']
                and evidence['scene'] in pic['visits'] and evidence['scene'] not in age['scenes']
                and r['asset'] not in age['gallery_assets'] and r['source'] in pic['sources'],adm['key'])
        uses = [x['request'] for x in base['story'].values() if x['request']['asset_key']==r['asset'] and x['id']==rid]
        require(uses and all(u['source']==r['source'] and u['source']+':'+u['scene'] in pic['visits'] for u in uses),pid)
        prior = records['comparisons'][pair]
        proj = projected[pair]
        state = decision(prior,proj)
        require(state in ('motion','breath') and proj['id']==rid and r['image']==pic['image']
                and pair==adm['sha256']+'/'+pic['image']['sha256'],pair)
        if pair not in checked_pairs:
            art = plate(pid)
            if args.pixels:
                master,opaque = raster(Path(adm['path']),adm['sha256'],cards[rid]['size'])
                require(opaque,adm['key'])
                actual = dict(id=rid,**compare(cards[rid],master,art))
                require(all(prior[k]==v for k,v in actual.items()) and
                        project(cards[rid],master,art,actual)==proj,pair)
            else:
                checked(Path(adm['path']),adm['sha256'])
            checked_pairs.add(pair)
        groups[pid].append(dict(id=rid,asset=r['asset'],source=r['source'],master=adm['key'],visual_line=number,
            scene=evidence['scene'],story_uses=sorted(u['use_id'] for u in uses),pair=pair,
            projection=proj['project'],rect=[round(x,4)for x in proj['rect']],mode=state,
            sheet=proj['sheet'],joints=len(proj['poses']),eyes=len(proj['eyes']),
            max_pose_error=max(v['mae'] for v in proj['poses']),max_eye_error=max((v['mae'] for v in proj['eyes']),default=None)))
    require(len(checked_pairs)==235 and len(rasters)==len(groups)==228,'plate count')
    require(not any(q['image']['sha256']==HD for q in pictures.values()), 'new HD gallery plate')
    require(ORIGINAL not in groups and '77571' not in base['story'] and base['story']['82595']['sha']==HD, 'OTA scope')
    plate(ORIGINAL)
    registration = register(pictures[ORIGINAL],cards[RID],cockpit)
    adm = next(v for v in masters.values() if v['sha256']==HD)
    number,v = visual[adm['key']]
    require(v['preview_ok'] and not v['review'] and v['sha256']==HD and v['age_gate']=='all_ages','OTA approval')
    corr=registration['new']
    groups[ORIGINAL].append(dict(id=RID,asset=KEY,source='OTA',master=adm['key'],visual_line=number,
        scene='OTA:54_1',story_uses=[82595],pair=HD+'/'+SD,projection=corr['project'],rect=corr['rect'],
        mode='breath',sheet=corr['sheet'],joints=len(corr['poses']),eyes=len(corr['eyes']),
        max_pose_error=max(v['mae'] for v in corr['poses']),max_eye_error=max(v['mae'] for v in corr['eyes'])))
    links = dict(base,gallery={},gallery_scope={})
    audit = []
    actual = set()
    dual = []
    for key,rows in sorted(groups.items(),key=lambda pair:slots[pair[0]]):
        pic = pictures[key]
        options = {x['id'] for x in rows}
        require(len({x['mode'] for x in rows})==1, 'contradictory motions')
        if len(options)>1:
            require(len(options)==len(rows)==2 and pic['sources'][:2]==['OT','OTA']
                    and {x['source'] for x in rows}=={'OT','OTA'},key)
            dual.append(key)
        winner = min(rows,key=lambda r:pic['sources'].index(r['source']))
        actual.add(winner['id'])
        entry = {k:winner[k] for k in ['id','mode','rect']}
        entry.update(kind=pic['kind'],image=pic['image'])
        links['gallery'][key]=entry
        links['gallery_scope'][key]={f:pic[f] for f in FIELDS}
        for rid in sorted(options):
            refs=[r for r in rows if r['id']==rid]
            old = key in base['gallery']
            detail = entries['g:'+key]
            audit.append(dict(id=rid,used=winner['id'],formal=key,slot=slots[key],label=pic['label'],
                image=pic['image'],kind=pic['kind'],scope=links['gallery_scope'][key],
                prior='existing' if old else ('unshifted_sd_mismatch' if key==ORIGINAL else
                      'two_masters' if key in dual else 'engineering_preview_unset'),
                mode=entry['mode'],active_rect=entry['rect'],gallery_preview_unchanged=detail['preview_ok'],
                prior_review=detail['pending'],native='rgba8:'+key.split(':')[1]+':1:'+key.split(':')[2],
                reason=('sd_translation_fixed_expression' if key==ORIGINAL else 'shared_first_source' if key in dual
                        else 'original' if old else 'same_original_raster_and_audited_master'),
                sources=refs))
    require(len(actual)==len(groups)==229 and len(dual)==7 and
            len(audit)==len(rasters)+len(dual)==236 and {r['id'] for r in audit}==moving,'coverage')
    require(all(links['gallery'][k]==e for k,e in base['gallery'].items()) and
            len(base['gallery'])==74 and links['story']==base['story'] and len(base['story'])==440,'regression')
    require(sum(v['prior']=='existing' for v in audit)==74,'baseline')
    negatives=gallery_checks(links,pictures,blocked)
    data=encode(links)
    require(len(data)<1048576,'reader limit')
    contract=(B/'motion/events/contract.gd').read_bytes()
    require(contract.count(OLD.encode())==1 and INDEX.encode() in contract,'only links can change')
    save('project/motion/events/links.json',data)
    save('project/motion/events/contract.gd',contract.replace(OLD.encode(),sha(data).encode()))
    save('production.txt', ('\n'.join(FILES)+'\n').encode())
    save('masters.jsonl', b''.join(encode(x) for x in sorted(audit,key=lambda x:x['id'])))
    save('ota-registration.json',encode(registration))
    summary=dict(files={name:sha((HERE/'project'/name).read_bytes()) for name in FILES},
            base={'links':OLD,'index':INDEX,'resources':RES,'measure':MEASURE,'projection':PROJECTION,
                  'visual':VIS,'context':CONTEXT,**PINS},
            unchanged_static=sorted(set(cards)-moving), catalogue=len(pictures), unchanged_story=len(links['story']),
            gallery=len(groups), previous=74, added=len(groups)-74, main_drawings=len(audit),selected=len(actual),
            shared=dual, old_hold=Counter(r['prior'] for r in audit), projection=Counter(v['sources'][0]['projection'] for v in audit),
            modes=Counter(v['kind']+'/'+v['mode'] for v in links['gallery'].values()),
            rejected_catalogue=len(pictures)-len(groups), blocked=len(blocked),rejects=negatives,
            evidence={n:sha((HERE/n).read_bytes()) for n in ['masters.jsonl','ota-registration.json','production.txt',
                                                              'assemble.py','registration.py']})
    save('seal.json',encode(summary))
    print('G1',sha(encode(summary)),summary['modes'],summary['old_hold'],summary['projection'],
          'all pixel projections replayed' if args.pixels else 'using pinned projections',flush=True)

if __name__=='__main__':
    main()
