"""Audit the data-facing merge, including deliberate invalid in-memory examples."""
from collections import Counter
from copy import deepcopy
import hashlib, json, sys
from build import OUT, P, Q, F, read, rows, links, coverage, rating, validate, require, sha, encode, write_or_check

def count(keys):
    return dict(sorted(Counter(keys).items()))

def digest(data):
    return hashlib.sha256(encode(data).encode('utf-8')).hexdigest()

def audit():
    data=rows(OUT/'visual.jsonl')
    by_key={x['key']:x for x in data}
    require(len(data)==len(by_key),'duplicate visual keys')
    for x in data:validate(x,False)
    approved={k:r for k,r in by_key.items() if r.get('preview_ok') is True}
    require(not any(x['key'] in approved and (x['age_gate']=='restricted' or x['rating_hits']) for x in links.values()),'restricted')
    previous=rows(OUT/'coverage.jsonl')
    extra=rows(OUT/'supplement_coverage.jsonl')
    trial={r['key']:r for r in previous+extra}
    require(len(trial)==len(previous)+len(extra),'duplicate trial keys')
    for row in trial.values():
        key=row['key']
        require((key in approved)==row['preview_ok'] and row['review']!=row['preview_ok'],key)
        require(row['sha256']==links[key]['sha256'] and row['path']==links[key]['path'],key)
    included=[approved[k] for k in trial if k in approved]
    require(all(x['kind'] in ('cg','cutin') for x in included),'trial kind')
    fifteen=[r['key'] for r in previous if coverage[r['id']]['origin'].startswith('fifteen:')]
    groups=sorted({coverage[r['id']]['origin'] for r in previous if r['key'] in fifteen})
    require(fifteen and all(k in approved for k in fifteen),'missing title scene')
    require(approved['h:ai_37']['person_count']==6 and len(approved['h:ai_37']['people'])==6,'AI group')
    require(approved['h:ai_07']['unidentified_count']==1,'partial figure')
    require(approved['h:kob18c']['kind']=='cutin' and approved['h:kob18c']['person_count']==0,'door')
    require(approved['h:kob18b']['person_count']==1,'sign')
    require('山科京' in approved['h:asu71']['people'] and '针生藏人' in approved['h:asu71']['people'],'ASU71')
    require(approved['h:yy_01']['people']==['凤凰寺翔'],'OT yy_01')
    mapped=next(r for r in extra if r['id']=='cg:ota_yy_01')
    selected=approved[mapped['key']]
    require(selected['person_count']==5 and selected['age_evidence']['selected_source_key']=='CG.cpk::YY_32.png','OTA selected')
    require(selected['sha256']!=approved['h:yy_01']['sha256'],'same-name identity')
    require(not {'h:xx_61','h:xx_66','h:cg_asu01a','h:mis51'} & set(approved),'blocked selected')
    for folder in ('inserts','scenery'):
        for d in rows(Q/folder/'visual.jsonl'):
            require(all(by_key[d['key']].get(f)==v for f,v in d.items()),d['key'])
    failures=[]
    def rejected(title,item):
        try:validate(item,False)
        except (ValueError,KeyError,TypeError):
            failures.append(title)
        else:raise AssertionError(title)
    a=approved['h:cg_asu09']
    for field,value in [('sha256','0'*64),('path',approved['h:asu20']['path']),('review',True),
                        ('person_count',-1),('unidentified_count',80),('kind','uncertain'),('preview_ok',False)]:
        rejected('invalid '+field,dict(a,**{field:value}))
    changed=deepcopy(a)
    changed['age_evidence']['scene']=next(iter(rating['scenes']))
    rejected('restricted scene',changed)
    changed=deepcopy(a)
    changed['age_evidence']['picture']=next(iter(rating['gallery_entries']))
    rejected('restricted picture',changed)
    alias=links['h:e_asu09']
    require(alias['sha256']==a['sha256'],'alias fixture')
    rejected('same digest different field of use',dict(a,key=alias['key'],path=alias['path']))
    altered=deepcopy(selected)
    altered['age_evidence']['selected_source_key']='OT:PIC.LPK/yy_01.elg'
    rejected('same label different original',altered)
    altered=deepcopy(selected)
    altered['age_evidence']['inspected_sha256']='e'*64
    rejected('wrong original inspection digest',altered)
    require(len(links)==3542,'source catalog drift')
    from bg88e import TARGETS, PICTURE, SCENE
    scoped={k for k,x in approved.items() if x['age_evidence']['scene'] in rating['scenes']}
    require(scoped==set(TARGETS),'unexpected post-resume permissions')
    for key in sorted(scoped):
        scoped_row=approved[key]
        require(scoped_row['sha256']==TARGETS[key] and key not in trial,key)
        for field,value in [('native_sites',[19425,28862]),('execution_steps',[179,271]),
                            ('native_resume',19424),('execution_resume',179)]:
            changed=deepcopy(scoped_row)
            changed['age_evidence']['window'][field]=value
            rejected('post-resume '+key[:1]+' invalid '+field,changed)
        changed=deepcopy(scoped_row)
        changed['trial_excluded']=False
        rejected('post-resume '+key[:1]+' trial excluded',changed)
        changed=deepcopy(scoped_row)
        changed['age_evidence']['source_key']='ota:pic.lpk:bg88.elg'
        rejected('post-resume '+key[:1]+' wrong source',changed)
    changed=deepcopy(approved['h:asu20'])
    changed['age_evidence']=deepcopy(approved['h:bg88e']['age_evidence'])
    changed['trial_excluded']=True
    rejected('post-resume permission on other key',changed)
    changed=deepcopy(approved['h:bg88e'])
    changed['age_evidence']['window']['native_sites'].append(28400)
    rejected('extra invocation',changed)
    if 'h:bg40' in approved:
        changed=deepcopy(approved['h:bg40'])
        changed['age_evidence'].pop('selected_art_id')
        rejected('selected job absent for Prelude source',changed)
        changed=deepcopy(approved['h:bg40'])
        changed['age_evidence']['selected_art_id']=approved['h:bg88e']['age_evidence']['art_id']
        rejected('unrelated selected job substituted',changed)
    original=rows(OUT/'r01/visual.jsonl')
    require(all(x==by_key[x['key']] for x in original),'existing visual key drift')
    newer=set(by_key)-{x['key'] for x in original}
    extra_otv=read(OUT/'otv_yy20.json')['key']
    require(extra_otv in newer and extra_otv not in trial and by_key[extra_otv].get('trial_excluded') is True,'unplanned trial')
    require(all(by_key[k]['kind']=='background' for k in newer-{extra_otv}),'non-scenery delta')
    changed=deepcopy(by_key[extra_otv])
    changed.pop('trial_excluded')
    rejected('OTV observation entered trial',changed)
    require(read(OUT/'r01/audit.json')['trial']['trial_keys_sha256']==digest([dict(key=x['key'],sha256=x['sha256'],kind=x['kind']) for x in included]),'trial delta')
    checks={str(p.relative_to(Q)).replace('\\','/'):sha(p) for p in
        [Q/'links/links.jsonl',Q/'links/selected.jsonl',Q/'links/supplement.jsonl',Q/'links/calls.jsonl',
         Q/'inserts/visual.jsonl',Q/'scenery/visual.jsonl',OUT/'coverage.jsonl',OUT/'supplement_coverage.jsonl',
         OUT/'visual.jsonl',OUT/'observations.json',OUT/'inspected.json',OUT/'signed.json',OUT/'supplement.json',
         OUT/'withholds.json',OUT/'anchors.json',OUT/'zones.json',OUT/'baseline.json',OUT/'build.py',
         OUT/'inspect_pixels.py',OUT/'audit.py',OUT/'release.py',OUT/'otv_yy20.json',OUT/'bg88e.py',Q/'scenery_evidence/bg88e.json',OUT/'r01/visual.jsonl',OUT/'r01/audit.json']}
    joined={x['key'] for name in ('inserts','scenery') for x in rows(Q/name/'visual.jsonl')}
    primary=[x for x in data if x['key'] not in joined]
    return dict(
        version='WINGS-ART-01/visual-r02',
        unchanged_r01=len(original),new_scenery=len(newer)-1,additional_otv=1,post_resume_lookup_only=sorted(scoped),unique_primary_keys=len(primary),primary_sha256=digest(primary),
        all_keys=len(links),recorded=len(data),approved=len(approved),review=len(data)-len(approved),
        omitted_closed=len(links)-len(data),approved_by_kind=count(x['kind'] for x in approved.values()),
        approved_by_namespace=count(k[:1] for k in approved),inspections=count(x['inspection'] for x in data),
        unknown_names=sum(1 for x in approved.values() if x['unidentified_count']),
        multiple_figures=sum(1 for x in approved.values() if x['person_count']>1),
        trial=dict(previous=count(x['decision'] for x in previous),extra=count(x['decision'] for x in extra),
                   retained_by_kind=count(x['kind'] for x in included),previous_holds=count(x['basis'] for x in previous if x['review']),
                   title_variants=len(fifteen),title_groups=groups,trial_keys_sha256=digest([dict(key=x['key'],sha256=x['sha256'],kind=x['kind']) for x in included])),
        rejection_cases=failures,sha256=checks,gallery=sha(F/'gallery-catalog/index.json'),rating=sha(F/'age-rating-r01.json'))

if __name__=='__main__':
    report=audit()
    write_or_check(OUT/'audit.json',(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
    print(report['recorded'],report['approved'],report['trial'],len(report['rejection_cases']),report['sha256']['visual/visual.jsonl'])
