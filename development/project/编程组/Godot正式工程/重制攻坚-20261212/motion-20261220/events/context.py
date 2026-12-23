"""One OTA-specific cross-name request, proven independently of the source-key join."""
from pathlib import Path
import json
from measure import B, D, LIB, Q, S, OUT, checked, sha, encode, parse, lines, require, write_new, raster, compare
from projection import project

BASE_OTA='54280551c7f95ba7404fe8ea7aafc006465f732ebbe71124988448c2f8a35074'
RID='cg:ota_yy_01'
KEY='ota:pic.lpk:yy_01.elg'
ORIGINAL='picture:800x600:239ad6fd4feddc76d8e6a46aa4766e6e84b38719ef5e9c14d09c75ef8ce7f8b4'
HD='083e9d73a18c29a571b5670836c407d33221ac4a6d1955dc9038067b31886261'
SD='5e359f9267b1eed89096a384077ea71d2f866487e4d50e07f7286c4dbb3ed9da'
USES={77571:('24_1a','tob:15855',SD),82595:('54_1','tob:3856',HD)}

def approved(req,version,visible_hash,granted):
    if version!=BASE_OTA or granted is not True or type(req.get('use_id'))is not int:
        return False
    uid=req['use_id']
    if uid not in USES:
        return False
    scene,site,expected=USES[uid]
    return (req==dict(use_id=uid,source='OTA',scene=scene,site=site,asset_key=KEY,role='background_image')
            and expected==visible_hash)

def cockpit():
    source=checked(B/'formal/ota_original_stage.gd',BASE_OTA).decode()
    body=source[source.index('func _cockpit_texture('):source.index('func _draw(index: int)')]
    require(all(s in body for s in ['"54_1"','"tob:3856"','82595','"OTA"',KEY,'[1934, 1450]'])
            and HD in source and SD in source,'runtime exception')
    trial=next(r for r in parse(S/'catalog/index.json')['cg'] if r['id']==RID)
    card=parse(S/'cg/index.json')['items'][RID]
    adm=next(r for r in lines(Q/'cg-admission.jsonl')if r['sha256']==HD)
    records={r['key']:r for r in lines(Q/'entries.jsonl')}
    original=records['g:'+ORIGINAL]
    master=records[adm['key']]
    pic=next(row for row in parse(D/'gallery-catalog/index.json')['pictures'] if row['id']==ORIGINAL)
    age=parse(D/'age-rating-r01.json')
    require(original['preview_ok'] and master['preview_ok'] and master['trial_cg_admitted']
            and all(v['age_gate']==v['visual_age_gate']=='all_ages'for v in (adm,master,original))
            and ORIGINAL in age['all_ages_gallery_entries'] and ORIGINAL not in age['gallery_entries']
            and KEY not in age['gallery_assets'] and original['source_keys']==[KEY]
            and pic['sources']==['OTA'] and pic['visits']==adm['visits']==['OTA:24_1a','OTA:54_1']
            and pic['image']['sha256']==SD and pic['image']['size']==[800,600]
            and parse(Q/'display.json')['pictures'][ORIGINAL]['kind']=='cg','ordinary gate')
    require(trial['people']==master['people']==original['people'] and len(card['people'])==len(trial['people'])==5
            and trial['context_asset_key']==KEY and trial['context_source']=='OTA'
            and trial['asset_key']==master['selected_source_key']=='CG.cpk::YY_32.png'
            and trial['eligible'] and trial['sha256']==card['sha256']==HD
            and trial['size']==card['size']==[1934,1450] and card['mode']=='motion','team identity')
    uv={}
    reference,alpha=raster(Path(adm['path']),HD,trial['size'])
    for path,h,size in [(D/'media/08'/(HD+'.png'),HD,trial['size']),(D/pic['image']['file'],SD,[800,600])]:
        image,beta=raster(path,h,size)
        require(alpha and beta,'opacity')
        base={'opaque':True,'exact':h==HD,'id':RID,**compare(card,reference,image)}
        uv[h]={'prior':base,'projected':project(card,reference,image,base)}
    seen={}
    for meta in parse(LIB/'index.json')['scenes']:
        if meta['source']!='OTA' or 'OTA:'+meta['scene'] not in pic['visits']:
            continue
        require('OTA:'+meta['scene'] not in age['scenes'],'blocked')
        scene=json.loads(checked(LIB/meta['file'],meta['sha256']))
        for row in scene['selections']:
            request=row['request']
            if request.get('asset_key')!=KEY:
                continue
            uid=request['use_id']
            expect=USES[uid][2]
            require(scene['source']==request['source'] and scene['scene']==request['scene']
                    and approved(request,BASE_OTA,expect,True) and uid not in seen
                    and row['status']=='admitted_rendition' and row['rendition']['operation']=='file'
                    and row['gate_policy']=={'kind':'exact_original_dispatch','requires_original_gate':True}
                    and row['evidence']['native_identity']=='rgba8:800x600:1:'+ORIGINAL.rsplit(':',1)[1]
                    and len(row['rendition']['parts'])==1 and row['rendition']['parts'][0]['sha256']==SD,'site')
            seen[uid]=request
            for changed_hash,version,gate in [(SD if expect==HD else HD,BASE_OTA,True),(expect,'other',True),(expect,BASE_OTA,False)]:
                require(not approved(request,version,changed_hash,gate),'site counterexample')
            for bad in [dict(request,source='OTV'),dict(request,asset_key='CG.cpk::YY_32.png'),dict(request,site='tob:0')]:
                require(not approved(bad,BASE_OTA,expect,True),'bad origin')
    require(set(seen)==set(USES),'set of sites')
    return {'id':RID,'proof':uv,'sites':{str(k):v for k,v in seen.items()},'image':pic['image'],
            'formal':ORIGINAL,'kind':pic['kind'],'base':BASE_OTA,'cockpit':sha(body.encode()),'rejects':12}

if __name__=='__main__':
    doc=cockpit()
    data=encode(doc)
    write_new(OUT/'cockpit01.json',data)
    print(sha(data))
    for key,pair in doc['proof'].items():
        p=pair['projected']
        print(key[:8],p['sheet'],len(p['poses']),len(p['eyes']),max(v['mae']for v in p['poses']),
              all(v['inside'] and v['shift']==[0,0] for v in p['poses']+p['eyes']))
