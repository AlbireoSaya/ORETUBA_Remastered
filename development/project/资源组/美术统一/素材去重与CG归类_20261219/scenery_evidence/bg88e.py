"""Check the two specific post-resume BG88E placements. No media or dialogue access."""
from pathlib import Path
import sys
import argparse
from collections import Counter
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'links'))
from build import ROOT, Q, R, F, RATING, GALLERY, U, FIVE, database, read, lines, sha, compact, check, save

E=Q/'scenery_evidence'
L=Q/'links'
DATA=Path('临时/Wingless-Assets-20261219/scenery/no-placement-r01.jsonl')
KEY='ota:pic.lpk:bg88e.elg'
JID='background-d294033701624f44'
SCENE='OTA:50_1'
EXPECTED={'ota:50_1:19425':'ota:50_1:19558','ota:50_1:20523':'ota:50_1:20651',
          'g08:ota_50_1:stage[105]':'line-63','g08:ota_50_1:stage[112]':'line-67'}


def case():
    check(sha(DATA)=='a49c6a9b006fc68dcd02e158b142d81f232b440f52e30c48f2861348af377197','request changed')
    rating=read(RATING)
    check(rating['gallery_catalog_sha256']==sha(GALLERY),'rating catalog hash')
    photo=read(GALLERY)['pictures'][835]
    gid=photo['id']
    check(gid in rating['all_ages_gallery_entries'] and gid not in rating['gallery_entries']
          and photo['sources']==['OTA'] and photo['visits']==[SCENE] and photo['kind']=='background'
          and KEY not in {s.casefold() for s in rating['gallery_assets']},'gallery position 835')
    gate=rating['scenes'][SCENE]
    check(not gate.get('full') and len(gate['ranges'])==4 and
          {r['start']:r['resume'] for r in gate['ranges']}==EXPECTED,'not the reviewed intervals')
    links={x['key']:x for x in lines(L/'links.jsonl')}
    native='rgba8:'+gid.split(':')[1]+':1:'+gid.split(':')[2]
    targets=[]
    for row in lines(DATA):
        if row['gallery_indices']!=[835]:
            continue
        x=links[row['key']]
        check(row['path']==x['path'] and row['sha256']==x['sha256'] and
              x['source_keys']==[KEY] and x['origins'][0]['native_identity']==native and
              x['job_ids']==[JID] and x['call_rows']==[1197] and x['age_gate']=='all_ages' and not x['rating_hits']
              and x.get('selected_source_key',KEY)==KEY,'target binding')
        targets.append({k:x[k] for k in ('key','path','sha256','width','height')})
    check(len(targets)==3 and {x['key'][0] for x in targets}=={'g','h','a'} and
          targets[0]['key']=='g:'+gid,'target count')
    master=next(x for x in targets if x['key'].startswith('a:'))
    call=list(lines(L/'calls.jsonl'))[1197]
    check(call['asset_key']==KEY and list(call['calls'])==[SCENE],'source key')
    rec=read(F/'image-library/index.json')['scenes'][586]
    recording=F/'image-library'/rec['file']
    check(sha(recording)==rec['sha256'],'instruction payload')
    selections=read(recording)['selections']
    manifest=F/'执行稿/r07/manifest.json'
    meta=next(s for s in read(manifest)['scenes'] if s['source']+':'+s['scene']==SCENE)
    execution=manifest.parent/meta['file']
    check(sha(execution)==meta['sha256'],'execution file')
    steps=read(execution)['steps']
    indices={x['id']:i for i,x in enumerate(steps)}
    formal=[[indices[k],indices[v]] for k,v in EXPECTED.items() if k.startswith('g08:')]
    original=[[int(k.split(':')[-1]),int(v.split(':')[-1])] for k,v in EXPECTED.items() if k.startswith('ota:')]
    check(formal==[[168,169],[179,180]] and original==[[19425,19558],[20523,20651]],'gated positions')
    native_end=max(r[1] for r in original)
    formal_end=max(r[1] for r in formal)
    # Verify all background swaps after the final restoration across both coordinate systems.
    with database(FIVE) as db:
        swaps=[(int(pos.split(':')[-1]),k,uid) for k,uid,pos in db.execute(
            "SELECT asset_key,use_id,json_extract(site_json,'$') FROM asset_use "
            "WHERE source='OTA' AND scene='50_1' AND kind='image' AND resolved=1 "
            "AND json_extract(record_json,'$.role')='background_image' ORDER BY use_id")
            if int(pos.split(':')[-1])>native_end]
    renders=[(i,x['id'],x['media']['product_asset']) for i,x in enumerate(steps)
             if i>formal_end and x.get('command')=='stage.background']
    check(len(swaps)==len(renders)==6,'post-resume placements')
    join=[]
    for (site,k,uid),(step,id_,product) in zip(swaps,renders,strict=True):
        stem=k.removeprefix('ota:pic.lpk:').removesuffix('.elg')
        check(product=='legacy_game:story_assets/bg__'+stem+'.jpg',('background order',site,step))
        if k!=KEY:
            continue
        coord,role,use,at=next(t for t in call['calls'][SCENE] if t[0]=='tob:'+str(site))
        ix=int(at.split('/')[-1])
        selection=selections[ix]
        req=selection['request']
        check((req['asset_key'],req['source']+':'+req['scene'],req['site'],req['role'],req['use_id'])
              ==(KEY,SCENE,coord,'background_image',uid) and role=='background_image' and uid==int(use)
              and selection['evidence']['native_identity']==native
              and [x['sha256'] for x in selection['rendition']['parts']]==[master['sha256']],'bound rendition')
        join.append(dict(native_site=site,use_id=uid,selection=ix,step=step,step_id=id_,
                         role=role,product_asset=product,rendition_sha256=master['sha256']))
    check([(u['native_site'],u['step'],u['selection']) for u in join]==[(26823,246,80),(28862,271,89)],'positions')
    wave=U/'1080p批量超分/lanes/background-wave10/receipts.jsonl'
    visual=list(lines(wave))[27]
    check(visual['job_id']==JID and '黄昏商街' in (visual.get('visual_review') or visual.get('reason','')),'location')
    scope=dict(type='after_last_resume',native_sites=[u['native_site'] for u in join],native_resume=native_end,
               execution_steps=[u['step'] for u in join],execution_resume=formal_end,
               evidence=(E/'bg88e.json').as_posix())
    return dict(version='WINGS-ART-01/scenery-evidence-r1',scope='only_listed_background_calls',preview_ok=False,
                review='independent_visual_required',picture=gid,gallery_index=835,scene=SCENE,art_id=JID,
                source_key=KEY,call_row=1197,native_identity=native,placement_scope=scope,
                restricted_intervals=dict(native=original,execution=formal,convention='[start,resume)'),
                matched_after_resume=len(swaps),calls=join,targets=targets,location='黄昏商街',
                location_reference=wave.as_posix()+'#L28',instruction_file=recording.as_posix(),
                execution_file=execution.as_posix(),input_hashes={p.as_posix():sha(p) for p in
                  (DATA,GALLERY,RATING,L/'calls.jsonl',L/'links.jsonl',recording,execution,wave)})


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--write',action='store_true')
    result=case()
    if ap.parse_args().write:
        save(E/'bg88e.json',(compact(result)+'\n').encode())
    check(result==read(E/'bg88e.json'),'changed placement')
    print(sha(E/'bg88e.json'),compact(result['placement_scope']))
