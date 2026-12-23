"""Local, post-resume evidence for the three independently inspected BG88E renditions.
No other picture, original, scene, call or version is admitted by this check.
"""
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import sqlite3

Q=Path(__file__).resolve().parent.parent.relative_to(Path.cwd())
F=Path('成品/我们没有翅膀 重制版/formal_data')
W=Path('工程/我们没有翅膀——格雷塔迦露德与柳木原')
EVIDENCE=Q/'scenery_evidence/bg88e.json'
JOB='background-d294033701624f44'
SOURCE='ota:pic.lpk:bg88e.elg'
SCENE='OTA:50_1'
RGBA='31a7923d6b97c7910a6c360999204369dbfdfa37a8dc6ac21af8d2ba163e7f1b'
PICTURE='picture:800x600:'+RGBA
IDENTITY='rgba8:800x600:1:'+RGBA
SELECTED='a:'+(W/'资源组/游戏资源库/美术/现行/背景/2026-11-27-1022/bg88e__background-d294033701624f44_1.png').as_posix()
TARGETS={
    'g:'+PICTURE:'39fcbe2b1a137d1eac36e8530c59e0028ad5fab232b1a51a83e222198fcdfdcd',
    'h:bg88e':'b3776ad0857579179fc2c3e8f37bbea96c4701909eb9be13e5aa539a32633d9a',
    SELECTED:'530e4efafdfd0bf0d5febc504fe35639bb15650b5c79be2d6901c766926bc8c1'}
WINDOW=dict(type='after_last_resume',native_sites=[26823,28862],native_resume=20651,
            execution_steps=[246,271],execution_resume=180,evidence=EVIDENCE.as_posix())
SCRIPT='fbe323efd6c0a65e0d670bbf06212823beec96c750979a81a821c0b06a8ee62a'
USES=((26823,81994,80,650,55,246,151),(28862,82015,89,697,64,271,167))
ASSET='legacy_game:story_assets/bg__bg88e.jpg'

def require(ok, location):
    if not ok: raise ValueError('BG88E '+str(location))

def read(path, expected):
    raw=path.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==expected,path)
    return json.loads(raw)

@lru_cache(maxsize=1)
def verify_origin():
    info=read(EVIDENCE,'4e626eaf1dbe3eafdbfc665fb26f0c6b2c67a82f2bb9c5021c11436e61e44cfd')
    require(info['placement_scope']==WINDOW and info['scene']==SCENE and info['picture']==PICTURE
        and info['native_identity']==IDENTITY and info['source_key']==SOURCE and info['art_id']==JOB
        and info['gallery_index']==835 and info['call_row']==1197 and info['scope']=='only_listed_background_calls','evidence')
    require({z['key']:z['sha256'] for z in info['targets']}==TARGETS,'keys')
    age=read(F/'age-rating-r01.json','550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf')
    index=read(F/'gallery-catalog/index.json',age['gallery_catalog_sha256'])
    picture=index['pictures'][835]
    require(picture['id']==PICTURE and picture['visits']==[SCENE] and picture['image']['sha256']==TARGETS['g:'+PICTURE],'gallery')
    require(PICTURE in age['all_ages_gallery_entries'] and PICTURE not in age['gallery_entries']
            and SOURCE not in age['gallery_assets'],'rating')
    chapter=read(F/'ota-compiled-r01/scenes/OTA-60f8732fb9610a2ec83e.json',
                 'e94ee5478f306b5a2a3a4e3094be7b167aacef85682d9ca257f09e2c42621001')
    stage=read(F/'执行稿/r07/scenes/OTA-60f8732fb9610a2ec83e.json',
               'a70a83cb208c353b5bbb38d3b1b79099faab18446d2f14bd8122a5e40b543958')['steps']
    images=read(F/'image-library/scenes/OTA-a2282887f7bfc5e2ef3809f9.json',
                'e50112d7028b754073bbc2fb8b95b323da642097b33375b9a28a2608c3d9c6f3')['selections']
    body=chapter['steps']
    segments=age['scenes'][SCENE]['ranges']
    require([(r['start'],r['resume']) for r in segments]==[
        (body[463]['id'],body[467]['id']),(stage[168]['id'],stage[169]['id']),
        (body[491]['id'],body[495]['id']),(stage[179]['id'],stage[180]['id'])],'four ranges')
    require(body[495]['id']=='ota:50_1:20651' and stage[180]['id']==body[496]['id']=='line-67','last resume')
    require([i for i,s in enumerate(stage) if s.get('media',{}).get('product_asset')==ASSET]==[246,271],'stage occurrences')
    require([i for i,z in enumerate(images) if z['request'].get('asset_key')==SOURCE]==[80,89],'actual calls')
    db=Path('工具/五源素材索引/asset-index.sqlite3').absolute().as_uri()+'?mode=ro'
    with sqlite3.connect(db,uri=True) as conn:
        query="SELECT use_id,record_json FROM asset_use WHERE source='OTA' AND scene='50_1' AND asset_key=? AND status='direct'"
        originals={k:json.loads(v) for k,v in conn.execute(query,(SOURCE,))}
    require(set(originals)=={81994,82015},'original uses')
    for offset,uid,pick,step,control,place,layer in USES:
        origin=originals[uid]
        request=images[pick]['request']
        media=chapter['native_controls'][control]['step']['media']
        require(offset>WINDOW['native_resume'] and step>496 and place>WINDOW['execution_resume'],'post-resume')
        require(origin['file_pc']==offset and origin['source_sha256']==SCRIPT and origin['opcode']==34
                and origin['key']==SOURCE and origin['role']=='background_image',uid)
        require(body[step]['id']==chapter['original_pc_to_step'][str(offset)]=='ota:50_1:'+str(offset)
                and body[step]['origin']['source_sha256']==SCRIPT and body[step]['origin']['site']['offset']==offset,step)
        require(stage[place]['id']==f'g08:ota_50_1:stage[{layer}]' and stage[place]['command']=='stage.background'
                and stage[place]['media']['product_asset']==ASSET,place)
        for ref in (media,request,body[step]['args']['resources'][0]):
            require((ref['site'],ref['asset_key'],ref['source'],ref['scene'],ref['use_id'])
                    ==('tob:'+str(offset),SOURCE,'OTA','50_1',uid),step)
        require(images[pick]['evidence']['native_identity']==IDENTITY and
                images[pick]['rendition']['parts'][0]['sha256']==TARGETS[SELECTED],pick)
    return {z['key']:z['path'] for z in info['targets']}

def validate_excerpt(row,link,selected,calls):
    key=row['key']
    age=row['age_evidence']
    require(key in TARGETS and TARGETS[key]==link['sha256']==row['sha256'],key)
    require(row['kind']=='background' and row['person_count']==0 and not row['people'] and
            row.get('trial_excluded') is True and row.get('preview_ok') is True and row.get('review') is False,key)
    require(age.get('exception')=='post_last_local_range' and age.get('window')==WINDOW and age['scene']==SCENE
            and age['source_key']==SOURCE and age['picture']==PICTURE and age['art_id']==JOB and age['call_row']==1197,key)
    require(link['rating_scene_hits']==[SCENE] and link['age_gate']=='all_ages' and not link['rating_hits'] and
            link['source_keys']==[SOURCE] and link['call_rows']==[1197] and link['job_ids']==[JOB],key)
    require(calls[1197]['asset_key']==SOURCE and calls[1197]['calls']=={SCENE:[
        ['tob:26823','background_image','81994','586/selections/80'],
        ['tob:28862','background_image','82015','586/selections/89']]},key)
    require(row['inspection']=='original' and age['gallery_source_key']==SOURCE and age['gallery_call_row']==1197,key)
    if key=='g:'+PICTURE:require(age['picture']==PICTURE and PICTURE.endswith(RGBA),key)
    else:require(age['native_identity']==IDENTITY,key)
    if not key.startswith('g:'):
        target=selected[key]
        require(age['selected_scene']==SCENE and age['selected_source_key']==SOURCE
                and target['selected_source_key']==SOURCE and target['selected_gate']=='all_ages'
                and target['selected_gallery_keys']==['g:'+PICTURE] and target['selected_unrated_visits']==[],key)
    require(verify_origin()[key]==row['path']==link['path'],key)
