"""Conservative named candidates. Never promote a character family, voice or crop to visible cast."""
import csv
import json
import re
from collections import defaultdict
from pathlib import Path
from affiliations import HEROES, direct_keys, record_ref, check

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file())
C=Path(__file__).resolve().parent.relative_to(ROOT)
U=C.parents[2]
W=U.parent
POSES=U/'演出/头像族判读.tsv'
ROSTERS=U/'05_章节总表.tsv'
TERMS=W/'作品skill/术语表.md'
VOICE=W/'UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/全量制作/voices/provenance.json'
WINDOWS=U/'美术统一/1080p批量超分/等比超分/裁剪/窗口清单.jsonl'
OTHER_FAMILIES={'ari','eri','har','kin','mas','ten','aki','yuu'}

def actor_table(inputs,plans,plan_path):
    codebook={}
    for job in plans.values():
        code=job.get('character_id')
        if code:
            if code in codebook:check(job['character']==codebook[code]['actor'], 'name mismatch',code)
            else:
                codebook[code]=dict(actor=job['character'],asset_code=code,
                                    gallery_tag=HEROES.get(code),
                                    evidence=[record_ref(plan_path,job['_line'])])
    for n,row in enumerate(csv.DictReader(inputs.raw(POSES).splitlines(),delimiter='\t'),2):
        if row['族'] in codebook and row['置信度'] in ('高','中'):
            codebook[row['族']]['evidence'].append(record_ref(POSES,n))
    actors=json.loads(inputs.raw(VOICE))
    for code,role in codebook.items():
        actor=actors.get(code)
        if actor is None:continue
        check(actor['actor']==role['actor'], 'voice and art actor mismatch',code)
        role['speaker_alias']=actor.get('speaker')
        role['evidence'].append(VOICE.as_posix()+'#'+code)
    terms=inputs.raw(TERMS).splitlines()
    for role in codebook.values():role['display_name']=role['actor']
    check('鳳 翔' in terms[219] and '凤凰寺翔' in terms[219] and '咲夜' in terms[316],
          'display name authority')
    codebook['kakeru']['display_name']='凤凰寺翔'
    codebook['kakeru']['evidence'].append(record_ref(TERMS,220))
    codebook['sak']['evidence'].append(record_ref(TERMS,317))
    check(codebook['kyo']['actor']=='狂夜' and not codebook['kyo']['gallery_tag'],'voice alias collision')
    check(codebook['miy']['actor']=='山科京' and codebook['miy']['gallery_tag']=='kyo','miy identity')
    return {k:codebook[k] for k in sorted(codebook)}

def visit(v):
    code,_,rest=v.partition(':')
    return ('otp' if code=='Prelude' else code.lower(),rest.split(':')[-1].split('.')[0].lower())

def roster_evidence(inputs,records,links,roles):
    """Use the archive member + identity table + a speaking role in its own original scene.

    Agreement gives a named search lead only. It is not independent screen evidence.
    """
    roster={}
    for n,r in enumerate(csv.DictReader(inputs.raw(ROSTERS).splitlines(),delimiter='\t'),2):
        roster[(r['源代号'],r['script'].lower())]=(n,set(r['登场人物'].split('、')))
    for rec in records:
        if rec['kind']!='cg' or rec['people'] or rec['basis'] in ('static_composition','documented_reflection'):
            continue
        link=links[rec['key']]
        for o in link['origins']:
            if o['asset_key'] not in direct_keys(link):continue
            m=re.fullmatch(r'(?:e_)?([a-z]+)_?[0-9]{2}[a-z]?',Path(o['name']).stem.lower())
            if not m or m[1] not in OTHER_FAMILIES:continue
            role=roles[m[1]]
            allowed={role['actor'],role.get('speaker_alias')}
            witnesses=[]
            for v in link['visits']:
                if not v.startswith(o['source']+':'):continue
                n,cast=roster.get(visit(v),(None,set()))
                if cast & allowed:witnesses.append(n)
            if not witnesses: continue
            if role['actor'] not in rec['candidates']:rec['candidates'].append(role['actor'])
            rec['candidate_evidence'].append(dict(
                people=[role['actor']],via='named_family_and_scene',asset_key=o['asset_key'],
                refs=[C.as_posix()+'/identities.json#'+m[1],
                      ROSTERS.as_posix()+'#L'+','.join(map(str,sorted(set(witnesses))))]))
            if 'family_with_speaker' not in rec['flags']:
                rec['flags'].append('family_with_speaker')
                rec['reason']+='该原档角色代号与同场名单吻合，仅作待核线索。'

def variant_hints(inputs,records,links,affiliation):
    """A crop group alone is unsafe. Also require exact original gallery list and a signed sibling."""
    windows=inputs.index(WINDOWS,'job_id')
    by_slot=defaultdict(set)
    rows={}
    for rec in records:
        k=rec['key']
        link=links[k]
        if rec['kind']!='cg' or not link['job_ids']:continue
        job=link['job_ids'][0]
        if job not in windows:continue
        win=windows[job]
        source=win['source_key']
        item=affiliation.members.get(source)
        if not item or item['source']!='OTV': continue
        # A variant hint applies inside the selected work order's source family.
        # It must never become a direct identification in a different port.
        for slot in item['slots']:
            token=(slot['page'],slot['list'],str(win['lock_id']))
            rows[k]=(token,slot['variant'],item['reference'],record_ref(WINDOWS,win['_line']))
            if rec['basis']=='direct' and rec['people'] and not rec['review']:
                by_slot[token].add((slot['variant'],job,k,tuple(rec['people'])))
    for rec in records:
        k=rec['key']
        if k not in rows or rec['kind']!='cg' or rec['basis'] in ('static_composition','documented_reflection'):
            continue
        if rec['person_count']==len(rec['people']): continue
        token,index,ref,crop_ref=rows[k]
        job=links[k]['job_ids'][0]
        signs=sorted(sig for sig in by_slot.get(token,()) if sig[0]!=index and sig[1]!=job)
        if not signs: continue
        # Multiple sibling versions must agree. No union of changing rosters.
        stable=set.intersection(*(set(s[3]) for s in signs))
        suggest=sorted(stable-set(rec['people']))
        if not suggest: continue
        rec['candidate_evidence'].append(dict(
            people=suggest,via='cgmode_same_list_and_crop_lock',witness=signs[0][2],
            witness_variant=signs[0][0],target_variant=index,
            refs=[ref,crop_ref,rows[signs[0][2]][2],rows[signs[0][2]][3]]))
        for n in suggest:
            if n not in rec['candidates']:rec['candidates'].append(n)
        rec['flags'].append('sibling_hint')
        rec['reason']+='原作同一画廊格及同一取景组的另一个差分提供候选，当前差分仍须独立核对。'
