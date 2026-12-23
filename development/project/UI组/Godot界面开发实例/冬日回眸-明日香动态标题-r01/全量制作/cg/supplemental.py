"""Extra records corrected from the gallery's background or source categories.

All three sources must agree on identity before the HD image may be read.
No lookup by short filename is allowed. OTA's YY_01 and OT's YY_01 are
different paintings.
"""
import json
import hashlib
from anchors import P,S,ROOT

WORK = next(p for p in S.parents if (p/'资源组').is_dir())
Q = WORK/'资源组/美术统一/素材去重与CG归类_20261219'
CORRECTIONS = P/'catalog/cg.corrections.jsonl'
LINKS = Q/'links/supplement.jsonl'
GAPS = Q/'links/gallery-gaps.jsonl'
VISUAL = Q/'visual/visual.jsonl'
LIBRARY = Q/'library/entries.jsonl'
PHASE01 = ROOT/'临时/Wingless-Assets-20261219/library/phase01/entries.jsonl'
ADMISSION = LIBRARY.with_name('cg-admission.jsonl')


def signed_library(phase01=False):
    path=PHASE01 if phase01 else LIBRARY
    manifest=json.loads(path.with_name('manifest.json').read_text('utf-8-sig'))
    assert hashlib.sha256(path.read_bytes()).hexdigest()==manifest['outputs'][path.name]
    entries=table(path,'key')
    binding=json.loads(ADMISSION.with_suffix('.json').read_text('utf-8-sig'))
    expected='cfee0ce3d25fd08371147dd4274ac17812e016bd35e752471428e5f9cd833b7a'
    assert hashlib.sha256(ADMISSION.read_bytes()).hexdigest()==binding['sha256']==expected
    assert hashlib.sha256((Q/'visual/r01/visual.jsonl').read_bytes()).hexdigest()==binding['visual_sha256']
    if phase01:
        assert manifest['outputs'][path.name]==binding['phase_entries_sha256']
        assert hashlib.sha256(path.with_name('manifest.json').read_bytes()).hexdigest()==binding['phase_manifest_sha256']
    admitted=table(ADMISSION,'key')
    return trial_entries(entries,admitted,phase01)


def trial_entries(entries,admitted,legacy=False):
    for k,v in entries.items():
        if legacy and 'trial_cg_admitted' not in v and 'trial_excluded' not in v:
            # The two signed research snapshots predate these fields. Resolve
            # explicit permissions solely from the frozen 254 source keys.
            v['trial_cg_admitted']=k in admitted
            v['trial_excluded']=False
        assert v.get('trial_cg_admitted') is (k in admitted),k
        assert v.get('trial_excluded') is True or v.get('trial_excluded') is False,k
    assert set(admitted)=={k for k,v in entries.items() if k.startswith(('h:','a:'))
                           and v['kind']=='cg' and v['preview_ok'] is True
                           and v['trial_excluded'] is False}
    for k,frozen in admitted.items():
        assert all(entries[k][name]==value for name,value in frozen.items()),k
    return entries


def table(path,field):
    result={}
    if not path.is_file():
        return result
    for line in path.read_text('utf-8-sig').splitlines():
        if not line.strip():
            continue
        d=json.loads(line)
        assert d[field] not in result, (path.name,d[field])
        result[d[field]]=d
    return result


def approved(row,visual,library):
    """Never inherit clearance by byte equality or by a different scene key."""
    key=row.get('library_key','h:'+row['id'][3:])
    v=visual.get(key,{})
    if not (v.get('key')==key and v.get('kind')=='cg' and v.get('preview_ok') is True and v.get('review') is False
            and v.get('trial_excluded',False) is False
            and v.get('age_gate')=='all_ages' and v.get('age_evidence') and v.get('reason')
            and v.get('evidence') and v.get('path')==row['file'] and v.get('sha256')==row['sha256']):
        return False
    entry=library.get(key,{})
    return (entry.get('key')==key and entry.get('kind')=='cg' and entry.get('preview_ok') is True and entry.get('review') is False
            and entry.get('trial_excluded') is False and entry.get('trial_cg_admitted') is True
            and entry.get('path')==row['file'] and entry.get('sha256')==row['sha256']
            and entry.get('bytes')==row['bytes'] and [entry.get('width'),entry.get('height')]==row['size'])


def intake():
    fixes=table(CORRECTIONS,'id')
    links=table(LINKS,'id')
    gaps=table(GAPS,'id')
    assert not set(gaps).intersection(links)
    links.update(gaps)
    visual=table(VISUAL,'key')
    out={}
    for key,fix in fixes.items():
        match=links.get(key,{})
        if (fix['eligible'] is not True or match.get('decision')!='ordinary' or
                not (match.get('evidence') and match.get('sites'))):
            continue
        v=visual.get(fix['library_key'],{})
        if (v.get('preview_ok') is not True or v.get('review') is not False or
                v.get('kind')!='cg' or v.get('age_gate')!='all_ages' or
                not (v.get('evidence') and v.get('reason') and v.get('age_evidence'))):
            continue
        source='OT' if key=='cg:ot_hiy07' else 'OTA'
        assert fix['source']==match['source']==source and key==match['cg_id']
        assert fix['asset_key']==match['source_key'] and fix['library_key']==match['key']
        assert fix['sha256']==match['sha256']==v['sha256'] and fix['file']==match['path']==v['path'],key
        assert fix['art_id']==match['job_id'] and set(fix['gallery_ids'])==set(match['gallery_ids'])
        assert any(z['scene'] in fix['visits'] and z['role']==fix['origin_role'] for z in match['sites'])
        gate=v['age_evidence']
        assert gate['art_id']==fix['art_id'] and gate['picture'] in fix['gallery_ids'] and gate['scene'] in fix['visits'],key
        out[key]=(fix,match,v)
    return out


def append_reviewed(rows,review,visual_allow):
    entries=intake()
    for variant in visual_allow:
        key='cg:'+variant
        assert key in entries and key not in rows and key not in review,key
        rows[key],review[key],_=entries[key]

