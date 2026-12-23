"""WINGS-ART-01/kinds self-tests. Read-only unless --report is requested."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

sys.dont_write_bytecode = True
import build as b

TARGET = b.OUT / 'kinds.jsonl'
SELF_TEST = b.OUT / 'selftest.json'
RATINGS = {'high': 3531, 'medium': 11}
LOCATIONS = {'h:bg83a', 'h:bg87', 'h:bg88a', 'h:bg89a'}
INSETS = {'h:cin025', 'h:cin030', 'h:cin032', 'h:cin047', 'h:cin074d', 'h:cin155b', 'h:cin202'}
MEDIUM = LOCATIONS | INSETS
SPLIT = {
    'g': {'cg':655, 'background':319, 'cutin':178, 'other':7},
    'h': {'cg':681, 'background':295, 'cutin':212, 'other':173},
    'a': {'cg':703, 'background':246, 'cutin':30, 'other':43},
}
TYPES = {'cg','background','cutin','other','uncertain'}


def counted(items):
    return dict(sorted(Counter(items).items()))


def test_delta(s, kinds):
    changed={key for key,row in kinds.items() if key.startswith('g:') and row['old_kind']=='background'
             and row['kind']=='cg'}
    assert changed==set(s.delta) and len(changed)==17
    assert s.age['gallery_catalog_sha256']==b.PIN_GALLERY
    assert Counter(x['old_reason'] for _,x in s.delta.values()) == {
        'no_all_ages_cg':9, 'restricted_or_uncertain':7, 'no_matching_hd_source':1}
    db=sqlite3.connect((b.ROOT/b.ORIG).resolve().as_uri()+'?mode=ro&immutable=1',uri=True)
    try:
        for key,(n,x) in s.delta.items():
            g=s.bykey[key][1]
            assert x['old_kind']==g['old_kind'] and x['kind']==kinds[key]['kind']
            assert x['source']=='OTA' and x['asset_key'] in g['source_keys']
            assert g['gallery_index']+1==x['gallery_ordinal']
            assert x['label']==g['label'] and x['visits']==g['visits']
            assert key[2:] in s.age['all_ages_gallery_entries'] and x['all_ages_entry']
            assert x['preview_ok'] is False
            proof=x['support']
            asset, raw=db.execute("SELECT asset_key,record_json FROM asset_use "
                "WHERE source='OTA' AND scene='gallery' AND use_id=?", (proof['asset_use'],)).fetchone()
            item=json.loads(raw)
            assert asset==proof['thumb'] and item['site']==proof['gallery_site']
            assert item['role']=='system.gallery_scene_thumb'
            assert (asset.replace(':sys.lpk:',':pic.lpk:')==x['asset_key'])==proof['exact_thumb_name']
            job=proof['job_id']
            assert g['job_ids']==[job] and s.byjob[job]['key']==x['current_key']
            event_line,event=s.events[job]
            assert event_line==proof['event_inventory_line']
            assert {m['key'] for m in event['members']}==set(proof['source_members'])
            assert x['asset_key'] in proof['source_members']
            assert kinds[x['current_key']]['kind']=='cg'
            assert b.ref(b.DELTA,n) in kinds[key]['evidence']
            if x['hd_key']:
                h=s.bykey[x['hd_key']][1]
                assert x['hd_line']==s.hd[x['hd_key']][0]
                assert x['asset_key'] in h['source_keys'] and h['job_ids']==[job]
                assert kinds[h['key']]['kind']=='cg'
            else:
                assert x['label']=='YY_01' and x['hd_line'] is None
                assert 'CG.cpk::YY_32.png' in proof['source_members']
                assert x['asset_key'] not in s.bykey['h:yy_01'][1]['source_keys']
                assert s.bykey['h:yy_01'][1]['job_ids']!=[job]
    finally:
        db.close()
    return {'gallery':len(changed),'same_source_hd':16,'hd_name_collision':1,
            'current':len(changed),'preview_authorizations':0}


def verify():
    s=b.Sources()
    original=b.records(TARGET)
    rebuilt=[b.classify(s,n,r) for n,r in enumerate(s.links,1)]
    assert original==rebuilt
    regenerated=''.join(b.compact(r)+'\n' for r in rebuilt).encode('utf-8')
    assert regenerated==(b.ROOT/TARGET).read_bytes()
    kinds={r['key']:r for r in original}
    assert len(kinds)==len(original)==3542
    assert list(kinds)==list(s.bykey)
    expected_g={'g:'+r['id'] for r in s.gallery}
    expected_a={'a:'+(b.Z/m['selected_paths'][0]).as_posix() for _,m in s.jobs.values()
                if m['category'] in ('cg','background')}
    assert expected_g|set(s.hd)|expected_a==set(kinds)
    assert len(expected_g)==1159 and len(s.hd)==1361 and len(expected_a)==1022
    assert len(json.loads(b.read(b.CURRENT))['recalls'])==26
    assert sum(len(v['origins']) for v in s.links if v['key'].startswith('g:'))==1544
    assert not any(r['review'] or r.get('candidate_kind') for r in original)
    assert {r['key'] for r in original if 'same_location_only' in r['flags']}==LOCATIONS
    assert sum('nonconstant_rgb' in r['flags'] for r in original)==2
    assert {r['key'] for r in original if r['confidence']=='medium'}==MEDIUM
    assert counted(r['confidence'] for r in original)==RATINGS
    evidence=set()
    groups={group:defaultdict(set) for group in ['source_asset','native_identity','job','file_sha256']}
    legacy={}
    for n,(v,k) in enumerate(zip(s.links,original),1):
        key=v['key']
        assert k['old_kind']==v['old_kind'] and k['changed']==(k['kind']!=k['old_kind'])
        assert k['kind'] in TYPES and k['reason'] and k['subtype'] and k['rule']!='pending'
        assert k['review']==(k['kind']=='uncertain')==(k['confidence']=='low')
        assert not set(k).intersection({'preview_ok','age_gate','gates','routes','people','visits','path'})
        assert k['evidence'][0]==b.ref(b.LINKS,n) and len(k['evidence'])>=3
        assert len(set(k['evidence']))==len(k['evidence'])
        for ref in k['evidence']:
            name,where=ref.split('#',1)
            assert where and name and not Path(name).is_absolute() and '..' not in Path(name).parts
            evidence.add(Path(name))
        assert k['kind']!='cg' or any(t.startswith(str(b.ORIG.as_posix())+'#asset_use=') or
               t.startswith(str(b.PREGAL.as_posix())+'#file+') or
               t.startswith(str(b.PRE_CUE.as_posix())+'#') for t in k['evidence'])
        masked=dict(v,old_kind='__removed__',old_routes=[],label='__removed__',
                    visits=[],old_kind_raw='__removed__',gallery_members=[])
        test=b.classify(s,n,masked)
        assert all(test[f]==k[f] for f in k if f not in {'changed','old_kind'}), key
        if v['link_status']=='legacy_only':
            assert not v['source_keys'] and not v['call_rows']
            raw=v['legacy_record']
            src=raw['entry_source']
            if src not in legacy:
                data=json.loads(b.read(b.R/'krkr素材库'/src/'_清单.json'))
                legacy[src]=data['entries'] if isinstance(data,dict) else data
            m=legacy[src][raw['entry']]
            assert (m['archive'],m['orig_name'],m['out_bytes'])==(
                raw['archive'],raw['original_name'],raw['extracted_bytes']), key
        for origin in v['origins']:
            groups['source_asset'][origin['source'],origin['asset_key']].add(key)
            if origin['native_identity']:
                groups['native_identity'][origin['native_identity']].add(key)
        for job in v['job_ids']:
            groups['job'][job].add(key)
        groups['file_sha256'][v['sha256']].add(key)
    assert all((b.ROOT/path).is_file() for path in evidence)
    assert all(path.suffix in {'.json','.jsonl','.md','.tsv','.sqlite3','.sob'} for path in evidence)
    group_stats={}
    for name,items in groups.items():
        for item,keys in items.items():
            assert len({kinds[key]['kind'] for key in keys})==1, (name,item,keys)
        group_stats[name]={'groups':len(items),'shared':sum(len(i)>1 for i in items.values()),
                           'conflicting_kinds':0}
    assert len(groups['source_asset'])==len(s.calls)==2696
    assert len(groups['native_identity'])==1890 and len(groups['job'])==1162
    counts={}
    for tier in 'gha':
        rows=[r for r in original if r['key'][0]==tier]
        counts[tier]={
            'total':len(rows),'old':counted(r['old_kind'] for r in rows),
            'kind':counted(r['kind'] for r in rows),
            'delta':counted(r['old_kind']+' -> '+r['kind'] for r in rows if r['changed']),
            'changed':sum(r['changed'] for r in rows)}
        assert counts[tier]['kind']==SPLIT[tier]
    assert sum(k['changed'] for k in original)==523
    added={v['job_ids'][0] for v,k in zip(s.links,original) if k['key'].startswith('a:')
           and k['old_kind']=='background' and k['kind']=='cg'}
    assert len(added)==205
    sources=counted(s.events[j][1]['source'] for j in added)
    assert sources=={'OTA':169,'OTV':34,'OT':2}
    assert len(s.events)==758 and len(s.byjob)==1022
    assert counted(kinds[s.byjob[job]['key']]['kind'] for job in s.events)=={
        'cg':703,'cutin':30,'other':25}
    assert counted(kinds[s.byjob[job]['key']]['kind'] for job in set(s.byjob)-set(s.events))=={
        'background':246,'other':18}
    assert all(kinds['g:'+s.gallery[n]['id']]['kind']=='other' for n in (434,1054))
    assert len([k for k in original if k['rule']=='prelude_special'])==2
    assert len([k for k in original if k['rule']=='phone_note'])==18
    assert all(kinds[x]['kind']=='background' for x in LOCATIONS)
    assert all(kinds[x]['kind']=='cutin' for x in INSETS)
    for name in LOCATIONS:
        x=s.bykey[name][1]
        c=s.geom[name][1]
        assert kinds[c['picture']]['kind']=='background'
        assert x['age_gate']=='unknown' and not x['call_rows']
        assert not x['job_ids'] and not x['source_keys']
        assert f"{c['stable_regions']}/{c['occupied_regions']}" in kinds[name]['reason']
        assert f"{c['signed_dice']:.5f}" in kinds[name]['reason']
    for name,(n,plate) in s.plates.items():
        if name.startswith('a:'):
            assert b.ref(b.PLATES,n) in kinds[name]['evidence']
            assert kinds[name]['subtype']=='近实色底板'
    delta=test_delta(s,kinds)
    return {
        'status':'PASS', 'scope':'metadata-only', 'bytes_rebuilt':len(regenerated),
        'input_sha256':{p.as_posix():b.sha(p) for p in
             [b.LINKS,b.CALLS,b.CURRENT,b.PROFILE,b.OLDG,b.DELTA,b.H,b.CUT,b.JOB,b.X,b.PREGAL,b.PLATES,b.GEO]},
        'sha256':hashlib.sha256(regenerated).hexdigest(),
        'counts':counts,'confidence':RATINGS,'source_current_background_to_cg':sources,
        'gallery_original_addresses':1544,'gallery_recalls':26,'linked_rows':len(s.links),
        'legacy_only':sum(v['link_status']=='legacy_only' for v in s.links),
        'with_master_job':sum(bool(v['job_ids']) for v in s.links),
        'group_checks':group_stats,'gallery_ota_delta':delta,
        'all_evidence_files_found':len(evidence),
        'masked_old_labels_routes_visits_unchanged':len(original),
        'flags':counted(f for r in original for f in r['flags']),
        'rules':counted(k['rule'] for k in original),'pending':[],
        'medium':sorted(MEDIUM),'review_required':0,
        'changed_confirmed_or_probable':sum(r['changed'] and not r['review'] for r in original),
        'runtime_tested':False,'opened_raster':False,'preview_authorizations':0}


def main():
    if not __debug__:
        raise RuntimeError('Run without -O, checks rely on assertions.')
    parser=argparse.ArgumentParser(description='完整复算与交叉核对，默认只读。')
    parser.add_argument('--report',action='store_true')
    args=parser.parse_args()
    report=verify()
    data=(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode('utf-8')
    path=b.ROOT/SELF_TEST
    if args.report and not path.exists():
        with path.open('xb') as f:
            f.write(data)
    if path.exists():
        assert data==path.read_bytes(), 'Self-test report has changed'
    freeze=b.ROOT/b.OUT/'freeze.json'
    if freeze.exists():
        for name,expected in json.loads(freeze.read_text('utf-8-sig'))['files'].items():
            assert b.sha(b.OUT/name)==expected, name
    print(report['status'],report['linked_rows'],report['sha256'])
    print(json.dumps(report['counts'],ensure_ascii=False,sort_keys=True))


if __name__=='__main__':
    main()
