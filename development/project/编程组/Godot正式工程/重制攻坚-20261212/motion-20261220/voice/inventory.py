"""Join the actual installed manuscript with every formal voice resolver. Metadata only."""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

from envelope import DATA, ROOT, HERE, STAGE, require

RATING = DATA / 'age-rating-r01.json'
PRE = DATA / 'prelude-chapter-finish/prelude-chapter-audio-bindings-r01.json'
MEDIA = DATA / 'presentation-media-index-visual-v2.json'
SOURCES = ['OT','OTA','OTR','OTV','NP','Prelude']
# Explicit stage identities only. An alternate in-world persona or offstage tag
# does not inherit the portrait merely because the recording prefix was reused.
NAMES = {
    'ai':['亚衣'], 'aki':['吉川'], 'ari':['爱丽丝'], 'asu':['明日香'], 'ban':['巴尼Ｄ'],
    'bok':['牧师'], 'chi':['奇肯多'], 'cit':['西特拉斯'], 'dai':['大主教','约瑟夫','帽子男','戴帽子的男人'],
    'eri':['英里子'], 'har':['春惠'], 'hiy':['日和子','玉泉'], 'kakeru':['翔'], 'kan':['可菜'],
    'kaz':['和马'], 'kin':['纪奈子'], 'kob':['小鸠'], 'kur':['藏人','针生'], 'kyo':['狂夜'], 'lr':['ＬＲ２００１'],
    'mar':['马汀内斯'], 'mas':['高内','昌子'], 'men':['面魔'], 'min':['米内奥拉'], 'mis':['美咲','林同学'],
    'mit':['满夜'], 'miy':['京','山科'], 'nar':['鸣'], 'pon':['椪柑'], 'pur':['普纳奇纳'], 'sak':['咲夜'],
    'saw':['泽井'], 'ten':['狩男'], 'yuu':['优']
}
PREF = {k.upper():k for k in NAMES if len(k)==3}
PREF.update(AI_='ai', LR2='lr', KAA='kakeru', KAB='kakeru', DAB='dai')
AWB = {'misaki':'mis','hiyoko':'hiy','masako':'mas','asuka':'asu','miyako':'miy','kobato':'kob',
       'haryu':'kur','sakuya':'sak','kakeru':'kakeru','karube':'ten'}

def read(p):
    return json.loads(p.read_text('utf-8-sig'))


def jsonl(p):
    with p.open('r',encoding='utf-8-sig') as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def manuscript(rated):
    base = DATA/'manuscript-r01'
    refs = read(base/'index.json')['scenes']
    table={}
    for src,series in refs.items():
        for scene,descriptor in series.items():
            if src+':'+scene in rated:
                continue
            encoded=(base/descriptor['file']).read_bytes()
            require(hashlib.sha256(encoded).hexdigest()==descriptor['sha256'],(src,scene))
            doc=json.loads(encoded)
            require((doc['source'],doc['scene'])==(src,scene), scene)
            for step,r in doc['steps'].items():
                name=r.get('voice_hint')
                if name or src=="OTA":
                    table[(src,scene,step)]=(r['seq'],str(name or '').upper(),r.get('speaker') or '')
    return table


def ota_voices(rated,table):
    # Same op24 -> ota_page.voice_site edge as OTACompiledProgram.normalize().
    # Some source operands (notably AI_) are missing from manuscript voice_hint.
    result={}
    base=DATA/'ota-compiled-r01'
    for row in read(base/'manifest.json')['scenes']:
        scene=row['scene']
        if 'OTA:'+scene in rated:
            continue
        raw=(base/row['file']).read_bytes()
        require(hashlib.sha256(raw).hexdigest()==row['sha256'],scene)
        doc=json.loads(raw)
        require(doc['scene']==scene,scene)
        pages=defaultdict(list)
        for line in doc['steps']:
            pc=line.get('ota_page',{}).get('voice_site')
            if line.get('kind')=='line' and isinstance(pc,int) and pc>=0:
                pages[pc].append(line)
        for op in doc['steps']:
            site=op.get('origin',{}).get('site',{})
            if not isinstance(site,dict) or site.get('opcode')!=24:
                continue
            pc=site['offset']
            if len(pages[pc])!=1 or op['id']!=f'ota:{scene}:{pc}':
                continue
            line=pages[pc][0]
            entry=table.get(('OTA',scene,line['id']))
            if not entry or entry[0]!=line.get('line_ref',{}).get('seq'):
                continue
            args=op['args']
            refs=[r for r in args.get('resources',[]) if r.get('role')=='voice_line']
            if len(refs)!=1:
                continue
            ref=refs[0]
            asset=ref['asset_key']
            name=asset.split(':')[-1].split('.')[0].upper()
            if (ref.get('scene')!=scene or ref.get('file_pc')!=pc or ref.get('site')!=f'tob:{pc}'
                or ref.get('condition',{}).get('voice_context')!='ordinary_page'
                or name not in [x.get('control_or_resource') for x in args.get('parameters',[])]
                or (entry[1] not in ('',name) and not any(p.get("decoded")=="亜衣" for p in args.get("parameters",[])))):
                continue
            key=(scene,op['id'],asset,ref['use_id'])
            require(key not in result,key)
            result[key]=(line['id'],entry[0],name,entry[2],entry[1])
    return result


def regular(rated, table):
    original=ota_voices(rated,table)
    by_name = defaultdict(list)
    for (src,scene,step),(seq,name,speaker) in table.items():
        by_name[src,scene,name].append((step,seq,speaker))
    for entry in read(MEDIA)['scenes']:
        src,scene=entry['source'],entry['scene']
        asset_list=read(DATA/entry['file'])
        if isinstance(asset_list,dict):
            asset_list=asset_list['assets']
        scene_images={a['reference'].get('asset_key','').lower() for a in asset_list if a.get('kind')=='image'}
        for item in asset_list:
            if item.get('kind')!='audio':
                continue
            r=item['reference']
            key=r.get('asset_key') or ''
            product=(r.get('product_asset') or '').lower()
            if not (('voice.lpk' in key.lower()) or key.startswith('VOICE.AWB::@id=') or 'vo__' in product):
                continue
            step=r.get('step_id','')
            path=item.get('files',{}).get('main','').removeprefix('res://')
            row=dict(source=src,scene=scene,path=path,asset=key,step=step,route='catalog')
            if src+':'+scene in rated:
                row['reason']='rated_scene'
                yield row
                continue
            if src=='OTV':
                name=key.split('=')[-1]
                role=re.fullmatch(r'legacy_game:story_assets/vo__otv_(\d+)_([a-z]+)_\d+\.ogg',product)
                if not role or not name.isdigit() or int(role[1])!=int(name):
                    row['reason']='native_auxiliary'
                else:
                    row['role']=AWB.get(role[2],'')
            elif src=='NP':
                name=product.split('vo__np_')[-1].split('.')[0].upper()
            else:
                name=re.split(r'[:/]',key)[-1].split('.')[0].upper()
                if not key.lower().startswith(src.lower()+':voice.lpk') or not key.lower().endswith('.ogg'):
                    row['reason']='non_voice_operand'
            if row.get('reason'):
                yield row
                continue
            row['name']=name
            exact=table.get((src,scene,step))
            if src=='OTA' and (scene,step,key,r.get('use_id')) in original:
                story,seq,called,speaker,hint=original[(scene,step,key,r['use_id'])]
                # Two AI_ rows have image keys as legacy hints: CIT030 and CIN155B.
                # Only allow an original named voice with independent same-scene image evidence.
                if hint not in ('',called):
                    image='ota:chr.lpk:'+hint.lower()+'.elg'
                    if image not in scene_images or speaker!='亚衣' or not called.startswith('AI_'):
                        row['reason']='native_hint_conflict'
                        yield row
                        continue
                    row.update(legacy_image_hint=image)
                row.update(route='ota_native',story=story,use=r['use_id'])
                exact=(seq,called,speaker)
            if not exact and src in ('OTA','OTR'):
                matches=by_name.get((src,scene,name),[])
                if len(matches)==1:
                    story,seq,speaker=matches[0]
                    row.update(route='native',story=story)
                    exact=(seq,name,speaker)
            if not exact or exact[1]!=name or r.get('legacy_seq',exact[0])!=exact[0]:
                row['reason']='no_unique_line'
            else:
                row.update(seq=exact[0],speaker=exact[2])
                if item.get('status')!='staged' or item.get('operation')!='file' or item.get('reason') in ('explicit_product_fallback','unbound'):
                    row['reason']='non_exact_binding'
            yield row


def prelude(rated,table):
    originals=defaultdict(list)
    for (src,scene,step),(seq,name,speaker) in table.items():
        if src=='Prelude':
            originals[scene,name].append((step,seq,speaker))
    bindings={x['source_original_sha256']:x for x in read(PRE)['bindings']}
    for r in jsonl(DATA/'audio-program.jsonl'):
        if r.get('operation')!='voice_body':
            continue
        scene, name = r['scene'],r['voice_name'].upper()
        ref = r['media'][0]
        item = bindings.get(ref['sha256'],{})
        path = item.get('runtime_relative_path','')
        row = dict(source='Prelude',scene=scene,name=name,path=path,asset=ref['source_asset_key'],original=ref['sha256'],step=r['id'],route='prelude')
        sol = originals.get((scene,name),[])
        if len(sol)>1:
            pc=int(r['origin_site']['offset'])-4
            sol=[s for s in sol if s[0]==f'prelude:{scene}:text:{pc}:0']
        if 'Prelude:'+scene in rated:
            row['reason']='rated_scene'
        elif len(sol)!=1:
            row['reason']='no_unique_line'
        else:
            step,seq,speaker=next(iter(sol))
            row.update(seq=seq,speaker=speaker,step=step,op=r["id"])
            if (item.get('catalog_byte_sha256')!=Path(path).stem
                    or ref['source_asset_key'] not in item.get('source_asset_keys',[])
                    or ref.get('member','').lower()!=name.lower()+'.ogg'
                    or item.get('content_grade') not in ('exact_complete_file_sha256','exact_vorbis_packets_excluding_comment_container')):
                row['reason']='non_exact_binding'
        yield row


def select():
    rated=read(RATING)['scenes']
    table=manuscript(rated)
    rows=list(regular(rated,table))+list(prelude(rated,table))
    aliases={r['old_uri'][6:]:r['chosen_uri'][6:] for r in read(DATA/'audio-exact-byte-aliases.json')['aliases']}
    retained={r['old_uri'][6:]:r for r in read(DATA/'audio-payload-r01.json')['entries']}
    denied={Path(r['path']).stem for r in rows if r.get('reason')=='rated_scene'}
    ids=defaultdict(set)
    for row in rows:
        if row.get('reason'):
            continue
        name=row['name']
        actor=row.get('role') if row['source']=='OTV' else PREF.get(name[:3])
        if not actor:
            row['reason']='unmapped_actor'
        elif row['speaker'] not in NAMES[actor]:
            row['reason']='speaker_not_explicit' if not any(row['speaker'] in v for v in NAMES.values()) else 'speaker_conflict'
        elif not re.fullmatch(r'[A-Z0-9_]{3}\d+[A-D]?',name) and row['source']!='OTV':
            row['reason']='non_literal_request'
        else:
            row['actor']=actor
            path=row['path']
            if path in retained:
                receipt=retained[path]
                if receipt['owner'].get('scene')!=row['scene'] or receipt['owner'].get('asset_key')!=row['asset']:
                    row['reason']='payload_owner_mismatch'
                    continue
                path=receipt['read_uri'][6:]
                row['retained']=True
            physical=aliases.get(path,path)
            key=Path(path).stem
            require(re.fullmatch('[a-f0-9]{64}',key) and Path(physical).stem==key,key)
            row['physical']=physical
            row['key']=key
            ids[key].add(actor)
            if key in denied:
                row['reason']='shared_with_rated'
    for r in rows:
        if not r.get('reason') and len(ids[r['key']])!=1:
            r['reason']='ambiguous_identity'
    return rows
