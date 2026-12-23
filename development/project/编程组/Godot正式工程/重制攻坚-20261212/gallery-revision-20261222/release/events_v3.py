"""Admit the ten reviewed stage requests with the literal source gallery mapping."""
from pathlib import Path
import hashlib,json,re,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
src=HERE/'events_v2.py'
if src.resolve(strict=True)!=src or hashlib.sha256(src.read_bytes()).hexdigest()!='3bbb5cf8ce2ab69ec8bde96268223d6618b403e09f3e468750cecb69760e37ba':
    raise SystemExit('event builder drift')
import events_v2 as v2
from events_v2 import (r,B,D,ROOT,T,OUT,GAME,PRE,PACK,EXE,PIN,PARENT,BASE,PRIOR,PLAN,BASELINE,pinned,plain,emit,
                      g,h,f,pk,pub,e,v1,require,digest,canonical,sha,E,STATIC,TARGET,MAPPING,membership,
                      load_card_data,archived,signatures)
BUILDER=digest(HERE/'events_v3.py')
STAGE=v2.STAGE|{'candidate_stage_03.gd','candidate_stage_p04trans69.gd'}
CUES=v2.CUES|{'03_03b.sob:104':652,'03_03b.sob:1028':652,'p03_01d.sob:16908':1134,'p04_01c.sob:11092':1134}
def cues(new,links,cards):
    rows=links.get('prelude',{})
    require(rows.keys()==CUES.keys(),'Prelude cues')
    for key,slot in CUES.items():
        scene,pc=key.split(':');pc=int(pc)
        entry=rows[key];req=entry['request'];picture=MAPPING[slot]['row']
        role='background_prepare' if key=='p03_01d.sob:16908' else 'named_picture'
        source='bg_prepare' if role=='background_prepare' else 'shot_named'
        require(req['scene']==scene and req['source']=='Prelude' and req['use_id'] is None
                and req['site']=={'coordinate':'CODE','pc':pc} and req['role']==role and
                req['asset_key'].lower()=='prelude:pic.lpk/'+picture['label'].lower()+'.elg','source '+key)
        original=[c for c in MAPPING[slot]['calls'] if c['request']==req|{'role':source} and
                  not c['rated_script'] and c['status']=='held_prelude_activation' and c['native']==picture['id']]
        require(len(original)==1 and original[0]['part']==entry['sha'] and original[0]['raster']==entry['size'],'admission '+key)
        require(entry['id'] in cards and entry['mode']=='motion' and entry['processing_word']==int(pc in (5516,7204)),'mode '+key)
        require(all(re.fullmatch(r'[a-f0-9]{64}',entry[k]) for k in ['source_sha256','raw_sha256','sha','admission_index_sha256']),'hash '+key)
        require(entry['id']==links['gallery'][picture['id']]['id'] and entry['size'] in ([800,600],[1600,1200]),'calibration '+key)
    require(STAGE<=new.keys(),'stage adapter')
    return len(rows)
def plan(label,pin,old):
    spec,changes=r.plan(label,pin,old)
    links,cards=load_card_data(old|changes)
    cues(old|changes,links,cards)
    doc=json.loads(pinned(B/'integration'/('r'+label[-2:])/'delta.json',spec['integration_delta']))
    require(len(doc['prelude'])==len(CUES) and {row['site']:row['slot'] for row in doc['prelude']}==CUES,'stage manifest')
    for row in doc['prelude']:
        entry=links['prelude'][row['site']]
        require(entry['id']==row['card'] and all(entry[k]==row[k] for k in ['size','rect','sha','mode','processing_word']),'stage detail '+row['site'])
    return spec,changes
v2.ALLOWED.update(STAGE)
v2.cues=cues
v1.plan=plan
r.BUILDER=v1.BUILDER=BUILDER
if __name__=='__main__':r.main()
