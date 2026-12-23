"""Validate the cast handoff strictly from published metadata, with no image decoder."""
import argparse
import csv
import hashlib
import json
import re
import sqlite3
from collections import Counter,defaultdict
from pathlib import Path

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file())
C=Path(__file__).resolve().parent.relative_to(ROOT)
Q=C.parent
U=Q.parents[1]
F=Path('成品/我们没有翅膀 重制版/formal_data')
A=U/'游戏资源库/美术'
T=Path('临时/Wingless-Assets-20261219')
ROUTE=dict(zip('asuka kyo misaki hiyoko naru ai kobato'.split(),
               '渡来明日香 山科京 林田美咲 玉泉日和子 凤鸣 香田亚衣 羽田小鸠'.split()))
def require(condition,*diagnostic):
    if not condition:raise ValueError(diagnostic)

def entries(f):
    with f.open(encoding='utf-8-sig') as fp:
        for s in fp:yield json.loads(s)

def index(f):
    data={}
    for x in entries(f):
        k=x['key']
        require(k not in data, 'duplicate',k)
        data[k]=x
    return data

def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def text(f):return f.read_text(encoding='utf-8-sig')
def contains(k, source_keys):
    selected=k.get('selected_source_key')
    return selected in source_keys if selected else bool(set(k['source_keys']) & set(source_keys))

def validate_references(folder,rows,panels,role_index):
    # Resolve all public paths, row locators, JSON item IDs and indexed use IDs,
    # allowing only the compiled metadata inputs and this package's own tables.
    files=json.loads(text(folder/'inputs.json'))
    allowed={name.split('#',1)[0] for name in files}
    own={C/name:folder/name for name in ['pages.jsonl','identities.json','summary.json']}
    allowed.update(p.as_posix() for p in own)
    refs=set()
    for row in rows.values():
        refs.update(row['evidence'])
        refs.update(r['reference'] for r in row['gallery_evidence'])
        for c in row['candidate_evidence']:refs.update(c['refs'])
    for role in role_index.values():refs.update(role['evidence'])
    for p in panels.values():
        if p['source'] in ('OTV','OTR'):refs.update(p['evidence'])
    grouped=defaultdict(set)
    for raw in refs:
        name,mark=raw.split('#',1)
        require(name in allowed and mark and not Path(name).is_absolute() and '..' not in Path(name).parts,
                'undeclared proof',raw)
        grouped[Path(name)].add(mark)
    sql_count=0
    for claimed,marks in grouped.items():
        f=own.get(claimed,claimed)
        require(f.is_file(),'missing evidence',f)
        if f.suffix=='.sqlite3':
            requested={int(s) for v in marks for s in v.removeprefix('asset_use/use_id=').split(',')}
            require(all(v.startswith('asset_use/use_id=') for v in marks),'SQL anchor')
            connection=sqlite3.connect(f.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
            try:
                for uid in sorted(requested):
                    rec=connection.execute('select source,scene,kind from asset_use where use_id=?',(uid,)).fetchone()
                    require(rec and rec[2]=='image' and rec[:2] in {
                         ('OTV','@system/cg-gallery'),('OTR','gallery.sob'),('OTA','gallery'),
                         ('NP','np-v101-bgi1539:data01100.arc:setupforomake')},'SQL location',uid)
                    sql_count+=1
            finally:connection.close()
            continue
        data=f.read_bytes()
        if claimed not in own:require(hashlib.sha256(data).hexdigest()==files[claimed.as_posix()],
                                      'input receipt drift',claimed)
        line_count=len(data.decode('utf-8-sig').splitlines())
        structure=None
        for v in marks:
            if re.fullmatch(r'L[0-9]+(?:[,-][0-9]+)*',v):
                require(all(0<int(i)<=line_count for i in re.findall(r'[0-9]+',v)),'line outside source',f,v)
            else:
                if structure is None:structure=json.loads(data)
                if v.startswith('recalls/'):
                    ids={r['id'] for r in structure['recalls']}
                    require(set(v.removeprefix('recalls/').split(','))<=ids,'recall ID',v)
                elif v.isdigit():require(int(v)<len(structure),'record index',f,v)
                else:require(v in structure,'missing property',f,v)
    return dict(locators=len(refs),files=len(grouped),indexed_uses=sql_count)

def verify(folder):
    links=index(Q/'links/links.jsonl')
    cast=index(folder/'cast.jsonl')
    anomalies=index(folder/'anomalies.jsonl')
    essential=index(folder/'conflicts.jsonl')
    visual=index(Q/'visual/visual.jsonl')
    kinds=index(Q/'kinds/kinds.jsonl')
    memberships={}
    for p in (folder/'pages.jsonl',Q/'original_ot/pages.jsonl',Q/'original_ota/pages.jsonl',Q/'original_extra/pages.jsonl'):
        if folder!=C and not p.is_file():continue
        ref=C/'pages.jsonl' if p==folder/'pages.jsonl' else p
        for line,item in enumerate(entries(p),1):
            a=item['asset_key']
            require(a not in memberships,'repeated source membership',a)
            memberships[a]=dict(item,reference=ref.as_posix()+'#L'+str(line))
    coverage=Counter(d['source'] for d in memberships.values())
    require(coverage['OTV']==358 and coverage['OTR']==511,'missing native page',coverage)
    if folder==C:
        require(coverage==Counter(OTV=358,OTR=511,OT=853,OTA=207,Prelude=177,NP=84),'page coverage',coverage)
    role_index=json.loads(text(folder/'identities.json'))
    require(len(role_index)==32 and role_index['miy']['actor']=='山科京'
            and role_index['miy']['gallery_tag']=='kyo' and role_index['kyo']['actor']=='狂夜'
            and role_index['kyo']['gallery_tag'] is None,'role map')
    native={}
    by_stem=defaultdict(dict)
    for l in links.values():
        for o in l['origins']:
            a=o['asset_key']
            require(native.setdefault(a,o['native_identity'])==o['native_identity'],'ambiguous native',a)
            if a in memberships and o['source'] in ('OT','OTA','Prelude','NP'):
                by_stem[Path(o['name']).stem.lower()][a]=o['native_identity']
    cases={k:d for k,d in by_stem.items() if len(set(d.values()))>1}
    dangerous={a for d in cases.values() for a in d}
    require(len(cases)==30 and len(dangerous)==69,'name collision scope')
    gallery_counts=Counter()
    gallery_refs=0
    gallery=json.loads(text(F/'gallery-catalog/index.json'))['pictures']
    groups=defaultdict(list)
    pictures={}
    for p in gallery:
        k='g:'+p['id']
        pictures[k]=p
        groups[p['label']].append(k)
    with (U/'美术统一/清单_CG背景.tsv').open(encoding='utf-8-sig',newline='') as fp:
        hd={'h:'+Path(row['统一名']).stem.lower() for row in csv.DictReader(fp,delimiter='\t')}
    current={'a:'+(A/r['path']).as_posix() for r in entries(A/'索引.jsonl')
             if r['path'].startswith(('现行/事件CG/','现行/背景/'))}
    require((len(pictures),len(hd),len(current))==(1159,1361,1022),'source scope')
    require(cast.keys()==links.keys()==kinds.keys()==(pictures.keys()|hd|current),'full universe')
    require(list(cast)==list(links),'key order')
    require([k for k in cast if k.startswith('g:')]==list(pictures),'gallery order')
    require(visual.keys()<=cast.keys(),'uncovered visual')
    require(essential.keys()<=anomalies.keys()=={k for k,r in cast.items() if r['flags']},'exception index')
    expected_actions=Counter()
    protected=0
    partial=0
    same_ref=0
    role_count=Counter()
    for k,r in cast.items():
        src=links[k]
        require(src['sha256']==r['sha256'] and src['old_routes']==r['old_routes'],'provenance', k)
        require(r['evidence'] and all('#' in t and '\\' not in t for t in r['evidence']), 'evidence',k)
        require(isinstance(r['reason'],str) and len(r['reason'])>3,'explanation',k)
        require(type(r['review']) is bool and r['confidence'] in ('low','medium','high'),'confidence',k)
        require(not ({'preview_ok','gates','image','unlocked','access','rating_override'} & set(r)), 'access leakage',k)
        for name in ('people','primary','companions','candidates','narrative','pov','routes','story_routes','recall_routes',
                     'personal_gallery','personal_gallery_selected','gallery_candidates','archival_gallery','personal_routes'):
            seq=r[name]
            require(type(seq) is list and len(seq)==len(set(seq)) and all(type(v) is str and v for v in seq),'invalid list',name,k)
        people=set(r['people'])
        require(set(r['primary'])<=people and set(r['companions'])==people-set(r['primary']), 'membership',k)
        require(not people & set(r['candidates']), 'candidate included as fact', k)
        require(set(r['candidates'])=={a for note in r['candidate_evidence'] if note['via'] and note['refs']
                for a in note['people']},'candidate traceability',k)
        require(not {'群像','街头','街头群像','柳木原','餐厅','京','明日香','亚衣','小鸠','美咲','春惠','纪奈子'} & people,
                'not a complete person name',k)
        role_count.update(people)
        n=r['person_count']
        require((n is None and r['count_source'] is None) or
                (type(n) is int and n>=len(people) and r['count_source']), 'person count', k)
        require(r['unidentified_count']==(None if n is None else n-len(people)),'unknown person count',k)
        witness=visual.get(r['observed_key'])
        if n is not None and len(people)<n and r['kind']=='cg':
            partial+=1
            require(r['review'] or (witness and not witness['review'] and witness['person_count']==n),
                    'unmarked partial people',k)
        named=[t for t,s in ROUTE.items() if s in people]
        routes=r['routes']
        if r['kind']!='cg':require(not routes,'non-event tags',k)
        elif named:require(routes==named,'wrong seven-person tags',k,named,routes)
        elif routes:
            require(routes==['other'] and (bool(people) or r['basis']=='documented_reflection' or
                    (witness and not witness['review'] and witness['routes']==['other'])), 'unsupported other',k)
        require('kyo' not in routes or '山科京' in people,'miy vs kyo',k)
        selected_origins={src['selected_source_key']} if src.get('selected_source_key') else set(src['source_keys'])
        selected_ids={native[a] for a in selected_origins if a in native}
        require(type(r['person_count_is_lower_bound']) is bool and
                r['person_count_is_lower_bound']==bool(witness and r['basis'] in ('direct','same_source')
                                                       and witness.get('person_count_is_lower_bound')),
                'unknown lower bound',k)
        if r['reviewed_gallery']:
            require(any(o['source']=='NP' and o['asset_key'] in selected_origins for o in src['origins'])
                    and r['kind']=='cg' and not r['personal_gallery'] and any('修改-02.md#L13' in s for s in r['evidence']),
                    'NP reviewed source',k)
        facts,selected,possible=set(),set(),set()
        selected_records=[memberships[a] for a in selected_origins if a in memberships]
        expected_selected={t for d in selected_records if not d['review'] and d['confidence']=='high'
                           for t in d['routes'] if t in ROUTE}
        if r['kind']!='cg':
            require(not r['personal_gallery'] and not r['personal_gallery_selected'] and not r['gallery_candidates'],
                    'non-cg personal navigation',k)
        for e in r['gallery_evidence']:
            gallery_refs+=1
            a=e['asset_key']
            panel=memberships[a]
            require(all(e[t]==panel[t] for t in ('source','page','confidence','via','reference','review')),'page != source',k,a)
            require(e['route'] in (panel['routes'] or [None]),'page role',k,a)
            require(all(e[t]==panel[t] for t in ('tab','subpage','slot','variant_ordinal') if t in panel),'page locator',k,a)
            if e['route'] in ROUTE:possible.add(e['route'])
            if e['scope']=='same_native_picture':
                require(a not in selected_origins and e['native_identity']==native[a] and native[a] in selected_ids,
                        'native cross-version bytes',k,a)
            elif e['scope']=='selected':require(a in selected_origins,'wrong selected version',k,a)
            else:require(e['scope']=='other_port' and not e['confirmed'],'unproven port',k,a)
            if not e['confirmed']: continue
            require(panel['confidence']=='high' and not panel['review'] and e['route'] in ROUTE,'weak page',k,a)
            if e['source']=='OT':
                require(a.startswith('OT:PIC.LPK/') and panel['tab'] in range(1,6)
                        and any(p['role']=='viewer' for p in panel['positions']),'OT composite collision',k,a)
            if e['source']=='OTA':require(panel['page'] in range(4) and panel['group_kind']=='个人组','OTA mixed group',k,a)
            facts.add(e['route'])
            if e['scope']=='selected':selected.add(e['route'])
        require(set(r['archival_gallery'])==facts and expected_selected==selected and
                possible-facts==set(r['gallery_candidates']),'original navigation mismatch',k)
        if facts:gallery_counts['archival']+=1
        if r['kind']=='cg':
            require(set(r['personal_gallery'])==facts and selected==set(r['personal_gallery_selected']),
                    'personal navigation mismatch',k)
        if facts and r['kind']=='cg':
            gallery_counts['confirmed']+=1
            gallery_counts['selected' if selected else 'other_exact_native']+=1
            if not r['people']:gallery_counts['without_screen_names']+=1
        personal=r['personal_routes']
        basis=r['personal_basis']
        require(personal==[t for t in ROUTE if t in personal],'personal order',k)
        if r['kind']!='cg':
            require(not personal and basis=='not_cg','non-cg personal route',k)
        elif r['primary']:
            leaders=[t for t,n in ROUTE.items() if n in r['primary']]
            require(personal==leaders and basis==('primary' if leaders else 'primary_non_hero'),
                    'companion counted as a leader',k)
        elif personal:
            if basis=='reviewed_np':require(personal==r['reviewed_gallery'],'audited scope',k)
            else:require(set(personal)==facts and basis==('original_selected' if selected else 'original_same_native'),
                         'untraceable personal route',k)
            require('conflicting_observations' not in r['flags'] and not r['gallery_candidates'],
                    'personal contradiction',k)
        else:
            require(basis in ('conflicting','unconfirmed','reviewed_np_other'),'no primary',k)
            if basis=='unconfirmed':require(not facts and not r['reviewed_gallery'],'dropped page',k)
        require(not any(ROUTE[t] in r['companions'] for t in personal),'companion entered personal CG',k)
        if src['age_gate']=='restricted':
            protected+=1
            require(k not in visual and not people and not routes and r['review'], 'rating boundary',k)
        if k in visual:
            v=visual[k]
            require(r['observed_key']==k and r['basis']=='direct' and r['sha256']==v['sha256'],'direct binding',k)
            for name in ('people','primary','person_count','kind'):
                require(r[name]==v[name],'visual mismatch',name,k)
            require(not v['review'] or r['review'],'cleared visual hold',k)
        elif r['basis']=='same_source':
            v=visual[r['observed_key']]
            ref=links[v['key']]
            roots=[ref['selected_source_key']] if ref.get('selected_source_key') else ref['source_keys']
            require(v['key'] in src['related_keys'] and contains(src,roots),'alias scope',k)
            require(r['people']==v['people'] and r['person_count']==v['person_count'],'alias content',k)
            same_ref+=1
        if r['basis']=='same_art':
            require(not people and not routes and r['review'] and n is None,'cross-port transfer',k)
        if r['kind']!=kinds[k]['kind']:
            require(r['review'] and 'kind_vs_visual' in r['flags'],'silent kind deviation',k)
        if k in pictures:
            p=pictures[k]
            require(r['old_routes']==p['routes'] and p['image']['sha256']==r['sha256'],'old metadata drift',k)
            if r['routes']!=p['routes'] and (r['routes'] or r['kind']!='cg') and not r['review']:
                expected_actions['gallery_tag_changes']+=1
        if k in anomalies: require(anomalies[k]['flags']==r['flags'], 'issue drift',k)
        if k in essential: require(essential[k]==anomalies[k], 'priority issue drift',k)
    report=json.loads(text(folder/'summary.json'))
    changes=report['gallery_personal_changes']
    before={k for k,card in pictures.items() if set(card['routes']) & ROUTE.keys()}
    after={k for k in pictures if cast[k]['personal_routes']}
    require(len(before)==changes['old_personal_cg'] and len(after)==changes['current_personal_cg'] and
            len(after-before)==changes['gained_personal_entry'] and
            len(before-after)==sum(v for k,v in changes.items() if k.startswith('removed_to_')),
            'gallery personal summary')
    differences={k for k,picture in pictures.items() if set(picture['routes']) & ROUTE.keys()!=set(cast[k]['personal_routes'])}
    require(differences<=essential.keys(),'missing key changes',differences-essential.keys())
    references=validate_references(folder,cast,memberships,role_index)
    def gallery_row(name,source=None):
        selected=[k for k in groups[name] if not source or source in pictures[k]['sources']]
        require(len(selected)==1,'ambiguous example',name,source)
        return cast[selected[0]]
    examples=[]
    def case(name,condition):
        require(condition,'regression',name)
        examples.append(name)
    case('KOB18A_B_C',gallery_row('KOB18A')['routes']==['kobato']
         and all(not gallery_row(s)['routes'] and gallery_row(s)['kind']=='cutin' for s in ('KOB18B','KOB18C'))
         and gallery_row('KOB18C')['person_count']==0
         and all(cast[k]['person_count']==1 and cast[k]['people']==['羽田小鸠']
                 for k in ('h:kob18b',gallery_row('KOB18B')['key']))
         and all(cast[k]['person_count']==0 and not cast[k]['people']
                 for k in ('h:kob18c',gallery_row('KOB18C')['key'])))
    inserts=[v for k,v in cast.items() if v['kind']!='cg' and v['archival_gallery']]
    case('original_gallery_inserts',len(inserts)==6 and all(
        r['kind']=='cutin' and not r['routes'] and not r['personal_gallery']
        and r['archival_gallery']==['kobato'] and links[r['key']]['label'].upper() in ('KOB18B','KOB18C')
        for r in inserts))
    case('OT_other_keeps_other_port',gallery_row('AI_01')['personal_gallery']==['ai']
         and 'selected_original_group_differs' in gallery_row('AI_01')['flags'])
    case('MIY01_05',gallery_row('MIY05')['routes']==['kyo'] and gallery_row('MIY01','OTV')['people']==['山科京'])
    case('ASU71_ports',gallery_row('ASU71','OTV')['routes']==['asuka','kyo']
         and gallery_row('ASU71','OTA')['people']==[] and gallery_row('ASU71','OTA')['review'])
    case('YY_01_ports',gallery_row('YY_01','OTA')['person_count']==5 and '霍克' in gallery_row('YY_01','OTA')['people']
         and '霍克' not in gallery_row('YY_01','OT')['people'])
    case('AI_37_ensemble',set(gallery_row('AI_37')['primary'])=={'香田亚衣','中田可菜'}
         and len(gallery_row('AI_37')['people'])==6
         and {(a['source'],a['page']) for a in gallery_row('AI_37')['native_gallery']}=={('OTR',6),('OTV',7)}
         and 'original_page_differs' in gallery_row('AI_37')['flags'])
    case('HIY09_foreground',{'玉泉日和子','千岁鹫介'}<=set(gallery_row('HIY09')['people']))
    case('XX_02_03_substitutions',gallery_row('XX_02')['routes']==['asuka','kyo','hiyoko']
         and gallery_row('XX_03')['routes']==['hiyoko','naru','kobato'])
    case('OTA_background_to_ensemble',gallery_row('XX_64')['routes']==['naru','ai','kobato']
         and gallery_row('XX_62')['routes']==['naru','ai'] and gallery_row('XX_63')['routes']==['kobato'])
    case('NAR07',gallery_row('NAR07')['routes']==['naru','ai'])
    case('MIS63',gallery_row('MIS63')['routes']==['misaki','hiyoko'] and gallery_row('MIS63')['person_count']==3)
    case('ORE09',all('voice_not_visual_evidence' in gallery_row(s)['flags']
         and gallery_row(s)['basis']=='direct' for s in ('ORE09A','ORE09B')))
    direct_scenery=[]
    for k,v in visual.items():
        data=v['age_evidence']
        if not data.get('art_id') and data.get('selected_art_id') and links[k]['job_ids']:
            origin=links[k]
            anchor=links['g:'+data['picture']]
            require(origin['job_ids']==[data['selected_art_id']] and
                    data['source_key']==data['selected_source_key']==origin['selected_source_key'] and
                    data['gallery_source_key'] in anchor['source_keys'] and
                    native[data['source_key']]==native[data['gallery_source_key']]==data['native_identity'] and
                    v['kind']=='background' and not cast[k]['personal_routes'] and not cast[k]['people'],
                    'selected background variant',k)
            direct_scenery.append((k[0],origin['label'].lower()))
    case('Prelude_backdrop_selected_jobs',sorted(direct_scenery)==
          [('a','bg40'),('a','bg47'),('h','bg40'),('h','bg47')])
    case('no_speaker_as_subject',all(not cast[k]['routes'] and (not cast[k]['people']
          or cast[k]['observed_key'] in visual) for k in cast if cast[k]['kind']=='background'))
    case('personal_actors_vs_companions',all(row['personal_routes']==leaders and row['routes']==seen for row,leaders,seen in [
         (gallery_row('ASU01','OTV'),['asuka'],['asuka','kyo']),
         (gallery_row('AI_07'),['ai'],['ai','kobato']),
         (gallery_row('KOB69'),['kobato'],['asuka','hiyoko','naru','kobato']),
         (gallery_row('MIS79'),['misaki','hiyoko'],['misaki','hiyoko']),
         (gallery_row('NAR07'),['naru','ai'],['naru','ai'])]))
    case('nonhero_primary',gallery_row('AKI61')['personal_basis']=='primary_non_hero'
         and not gallery_row('AKI61')['personal_routes'])
    case('personal_non_cg_and_uncertain',not gallery_row('KOB18B')['personal_routes']
         and not gallery_row('KOB18C')['personal_routes'] and not gallery_row('MIY51')['personal_routes'])
    case('gallery_separate_from_screen',gallery_row('MIY05')['personal_gallery']==['kyo']
         and not gallery_row('AI_37')['personal_gallery']
         and not gallery_row('XX_64')['personal_gallery'] and gallery_counts['without_screen_names']>0)
    case('NP_reviewed_without_original_tabs',Counter(tuple(r['reviewed_gallery']) for k,r in cast.items()
           if k.startswith('g:') and r['reviewed_gallery'])=={('asuka',):44,('asuka','hiyoko'):2,('other',):2})
    case('YY20_other_framing',cast['h:yy_20']['person_count']==7 and cast['h:e_yy_20']['person_count']==6
          and all(cast['h:'+name]['person_count_is_lower_bound'] for name in ('yy_20','e_yy_20')))
    final_yy20=[c for k,c in cast.items() if k.startswith('a:') and
                'YY_20__background-17976d930415d3b6_1.png' in k]
    case('independent_YY20_OTV',len(final_yy20)==1 and final_yy20[0]['person_count']==9
         and final_yy20[0]['unidentified_count']==7 and final_yy20[0]['person_count_is_lower_bound']
         and final_yy20[0]['people']==['森里和马','巴尼Ｄ'] and final_yy20[0]['basis']=='direct'
         and final_yy20[0]['personal_basis']=='primary_non_hero'
         and visual[final_yy20[0]['key']]['trial_excluded'] is True)
    notes={k:r for k,r in cast.items() if any(n['via']=='original_action_context' for n in r['candidate_evidence'])}
    if folder==C or notes:
        extra=index(Q/'personal_evidence/delta.jsonl')
        case('35_unresolved_original_keys',notes.keys()==extra.keys() and len(notes)==35 and
             all(k.startswith('g:') and r['personal_basis']=='unconfirmed' and not r['people'] and not r['routes']
                 and not r['personal_routes'] and r['review'] and r['candidates']==extra[k]['candidates']
                 and r['sha256']==extra[k]['sha256'] and r['old_routes']==extra[k]['old_routes'] and
                 not extra[k]['can_identify_screen'] and all(n['action_candidates']==extra[k]['action_candidates']
                 for n in r['candidate_evidence'] if n['via']=='original_action_context') for k,r in notes.items()))
    case('30_original_name_collisions',all(
            r['observed_key'] in (None,k) or r['basis']!='same_source' or
            set(links[k]['source_keys']) & set(links[r['observed_key']]['source_keys'])
            for k,r in cast.items() if set(links[k]['source_keys']) & dangerous))
    case('no_navigation_by_name',all('kyo' not in r['routes'] or '山科京' in r['people'] for r in cast.values()))
    case('name_consistency',role_index['kakeru']['display_name']=='凤凰寺翔'
          and not {'佐久间咲夜','凤翔','大主教'} & set(role_count))
    case('sibling_not_screen',all(not set(x['people']) & set(c['people']) for x in cast.values()
         for c in x['candidate_evidence']))
    require(protected>=222 and same_ref and partial,'missing protection or alias cases')
    return dict(task='WINGS-ART-01/cast',scope=len(cast),cast_sha256=sha(folder/'cast.jsonl'),
                old_gallery_sha256=sha(F/'gallery-catalog/index.json'),visual_rows=len(visual),
                distinct_screen_names=len(role_count),named=sum(bool(x['people']) for x in cast.values()),
                membership_sources=dict(coverage),membership_evidence=gallery_refs,personal_gallery=dict(gallery_counts),
                resolved_references=references,collision_groups=len(cases),collision_origins=len(dangerous),
                protected_metadata_only=protected,verified_source_aliases=same_ref,partial_people_rows=partial,
                reviewed_np=sum(bool(r['reviewed_gallery']) for r in cast.values()),
                personal_cg=sum(bool(r['personal_routes']) for r in cast.values()),
                gallery_personal_change_count=len(differences),supplemental_key_count=len(notes),
                personal_cg_by_basis=dict(Counter(r['personal_basis'] for r in cast.values())),
                evidence_rows=sum(bool(r['evidence']) for r in cast.values()),examples=examples,
                evidence_backed_changes=expected_actions['gallery_tag_changes'],result='pass')

if __name__=='__main__':
    require(Path.cwd().resolve()==ROOT,'Run in the project root')
    parser=argparse.ArgumentParser()
    parser.add_argument('--draft',action='store_true')
    parser.add_argument('--record',action='store_true')
    args=parser.parse_args()
    target=T/'cast' if args.draft else C
    result=verify(target)
    body=(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode()
    path=target/'verification.json'
    if args.record:
        if not args.draft and (C/'freeze.sha256').exists():
            require(path.read_bytes()==body,'frozen verification')
        else:path.write_bytes(body)
    if not args.draft:
        require(path.read_bytes()==body,'receipt mismatch')
        if (C/'cg-lock.json').exists():
            from seal import ensure
            ensure((C/'cast.jsonl').read_bytes())
        if (C/'freeze.sha256').exists():
            for line in text(C/'freeze.sha256').splitlines():
                digest,name=line.split('  ',1)
                require(sha(C/name)==digest,'freeze mismatch',name)
    print(body.decode('utf-8'))
