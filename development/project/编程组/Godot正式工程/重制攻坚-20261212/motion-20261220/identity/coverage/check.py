"""Reproduce and validate the identity:r01 cross-source page audit. Run from the Galgame root with Python -B."""
import sys
if sys.flags.optimize or not sys.dont_write_bytecode:
    raise SystemExit('Run with python -B and without -O.')
from replay import *

def read_only_test():
    assert sha(I / 'base/backup/Wingless.pck') == 'ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0'
    assert sha(I / 'reviews/actors-r01/prelude.json') == 'f1ecf2c4f679d591c33b11a5ef007a18d29c987bc402256937c50358a7242f6b'
    assert sha(I / 'streaming/ot-ops-r01.json') == '554013dee7075447bf35c214ac345f980628531f0927fd687b5fcb88bac0dab1'
    for file in ['np_r10_presentation.gd', 'otr_stage_renderer.gd', 'otr_stage_pages.gd', 'otr_portrait_model.gd', 'otr_visual_dispatcher.gd', 'otr_effect_preview.gd', 'otr_visual_live_presentation.gd', 'otv_full_stage_host.gd', 'ota_foreground_rows.gd', 'r24_stage.gd', 'otr_aya06_program.gd']:
        tracked(B / file)
    for file in ['prelude_motion_model.gd']:
        tracked(B.parent / file)
    for version in ['r01', 'r02']:
        seal = load(F / 'actors/seals' / (version + '.json'))
        if version == 'r01':
            for name, spec in seal['files'].items():
                if name.endswith('.gd') and (name.startswith('formal/') or name.startswith('prelude_stage')):
                    frozen('actors', name, spec)

def cases():
    """Record negative controls, including delayed stale slots and the separate graphic-only R24 handler."""
    sc = 'np-v101-bgi1539:data01100.arc:a03_a0'
    data = unpack('np_r10_data/a03_a0.json')
    span = [t for t in data['steps'] if 14980 <= t.get('np_node', {}).get('site', {}).get('CODE', -1) <= 47264]
    assert len(span) == 274 and all((x['np_node']['next'] == y['id'] for x, y in zip(span, span[1:])))
    sem = {s['np_node']['site']['CODE']: s['np_node']['semantics'] for s in span}
    assert sem[14980]['asset_uses'] == [717321] and sem[14980]['source_push_order'][18] == 1 and (sem[47264]['rule'] == 'draw_scene')
    intervening = [pc for pc, x in sem.items() if x.get('rule') == 'draw_bustshot' and x['source_push_order'][0] == 5 and (pc != 14980)]
    assert len(intervening) == 39 and all((sem[pc]['source_push_order'][18] == 0 for pc in intervening))
    assert not any((s.get('rule') in ('draw_scene', 'fade_scene') for pc, s in sem.items() if pc != 47264))
    assert sem[15316]['asset_uses'] == [717323, 717324]
    j = load(D / 'otr-r24/source-evidence.json')['ordered_records']
    q = [p['request'] for p in load(D / 'otr-r24/r24-picture-donor-evidence.json')['rows'] if p['request']['role'] == 'character_image']
    assert len(j) == 152 and len(q) == 1 and (q[0]['asset_key'] == 'OTR:chr.lpk:cin048.elg')
    assert [p['pc'] for p in j if p['op'] == 73] == [1167] and (not any((p['op'] == 103 for p in j)))
    assert 's03_24.tob' not in set((k[0] for k in refs['OTR']))
    return {'NP': {'scene': sc, 'chain_steps': len(span), 'deferred_site': 14980, 'deferred_use': 717321, 'motion_reuse_at_15316': 717324, 'intervening_immediate_slot5': intervening, 'consumed_site': 47264}, 'R24': {'rows': len(j), 'op93': [p['pc'] for p in j if p['op'] == 93], 'op73': q, 'op103': 0, 'eligible_body': False}}

def event_key(v):
    return (v['src'], v['scene'], v['pc'], v['slot'], v['to_slot'], v['previous'], v['current'])

def counts(values):

    def npage(q):
        return len({(x['scene'], x['pc']) for x in q})
    return {'pairs': len(values), 'page_or_action_sites': npage(values), 'scenes': len({v['scene'] for v in values}), 'same_bg_single': sum((v['bg'] == 'same' and (not v['other_layers']) for v in values)), 'same_bg_multiple': sum((v['bg'] == 'same' and bool(v['other_layers']) for v in values)), 'changed_bg_single': sum((v['bg'] == 'changed' and (not v['other_layers']) for v in values)), 'changed_bg_multiple': sum((v['bg'] == 'changed' and bool(v['other_layers']) for v in values)), 'unknown_bg': sum((v['bg'] == 'unknown' for v in values)), 'point': Counter((v['point'] for v in values)), 'clothes_changed': sum((v['costume'] for v in values)), 'camera_changed': sum((v['camera'] for v in values)), 'duration_ms': Counter((str(v['duration_ms']) for v in values)), 'mixture': Counter((v['mixture'] for v in values))}

def build():
    read_only_test()
    r06_scan()
    rmore_scan()
    snapshot = deepcopy(stats['OTR'])
    events0 = events.copy()
    events.clear()
    rmore_scan(checkpoint=False)
    primary = lambda v: v['pose'] and v['slot'] == v['to_slot']
    no_check = {event_key(x): x for x in events if primary(x)}
    with_check = {event_key(x): x for x in events0 if primary(x) and x['method'].startswith('live.')}
    assert with_check.keys() <= no_check.keys()
    mismatch = [no_check[k] for k in sorted(no_check.keys() - with_check.keys())]
    assert [(q['scene'], q['pc']) for q in mismatch] == [('s03c_17c.tob', 21945)]
    stats['OTR'] = snapshot
    events[:] = events0
    pre_scan()
    ota_scan()
    np_scan()
    otv_scan()
    original = sample_targets(events)
    assert hashlib.sha256(original).hexdigest() == 'abc20e0c007728d11006ee0eda1d67cfbf4adc534dad72aabf2c8dc3dfbe550e'
    assert len({event_key(v) for v in events}) == len(events)
    references = {}
    for src in refs:
        pending = set(refs[src]) - routed[src]
        assert all((src == 'NP' and key[3] == 'synchronized_face_crop' for key in pending))
        references[src] = {'scenes': len({k[0] for k in refs[src]}), 'roles': Counter((k[3] for k in refs[src])), 'matched_full_body': len(routed[src]), 'face_only': len(pending), 'table_rows': len(refs[src])}
    ot = load(I / 'streaming/ot-ops-r01.json')
    assert len(source('OT')) == ot['summary']['identity_sites'] == 13974
    for v in ot['rows']:
        a = profiles[v['old']['id']]
        b = profiles[v['new']['id']]
        assert 'OT:' + v['scene'] not in rated and a['actor_id'] == b['actor_id'] and (a['character_id'] == b['character_id']) and (a['pose_id'] != b['pose_id'])
    pre = load(I / 'reviews/actors-r01/prelude.json')
    overlap = {(v['scene'], v['pc']) for v in events if v.get('adjacent_evidence')}
    alpha = [v for v in pre['pairs'] if (v[0], v[6]) not in overlap]
    assert len(overlap) == 609 and [v[6] for v in alpha] == [51592, 52348, 53012]
    summary = {'scope': 'static program positions, no execution or visibility claims', 'identity': sha(FI / 'seals/r01.json'), 'actors_r01': sha(F / 'actors/seals/r01.json'), 'actors_r02': sha(F / 'actors/seals/r02.json'), 'base_pck': sha(I / 'base/backup/Wingless.pck'), 'targets': hashlib.sha256(original).hexdigest(), 'other_sources': references, 'OT_reference': {'summary': ot['summary'], 'categories': ot['categories']}, 'source_operations': stats, 'control': cases(), 'OTR_checkpoint_alternative_only': mismatch, 'Prelude': {'strict_reference_total': len(pre['pairs']), 'strict_included': len(overlap), 'strict_alpha_at_risk': alpha}, 'same_actor_and_slot': {}, 'by_method': {}, 'exclusions': {}}
    for src in refs:
        chosen = [x for x in events if x['src'] == src]
        use = [x for x in chosen if primary(x)]
        summary['same_actor_and_slot'][src] = counts(use)
        summary['exclusions'][src] = {'cross_slot': sum((i['slot'] != i['to_slot'] for i in chosen)), 'same_pose_in_slot': sum((not i['pose'] and i['slot'] == i['to_slot'] for i in chosen))}
        summary['by_method'][src] = {k: counts([i for i in use if i['method'] == k]) for k in sorted({i['method'] for i in use})}
    assert sum((v['matched_full_body'] for v in references.values())) + 13974 == 24456
    rows = ''.join((js(v) + '\n' for v in sorted(events, key=event_key))).encode()
    summary['rows_sha256'] = hashlib.sha256(rows).hexdigest()
    summary['rows_with_controls'] = len(events)
    entries = {'targets-r01.json': original, 'rows-r01.jsonl.gz': gzip.compress(rows, compresslevel=9, mtime=0), 'summary-r01.json': (json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode(), 'inputs-r01.json': (js(pins) + '\n').encode()}
    return entries
if __name__ == '__main__':
    assert sys.argv[1:] in [[], ['--verify'], ['--emit']]
    data = build()
    if '--emit' in sys.argv:
        IC.mkdir(parents=True, exist_ok=True)
    for name, body in data.items():
        f = IC / name
        if not f.exists() and '--emit' in sys.argv:
            with f.open('xb') as output:
                output.write(body)
        raw = f.read_bytes()
        if name.endswith('.gz'):
            assert gzip.decompress(raw) == gzip.decompress(body)
        else:
            assert raw == body
        print(name, len(raw), sha(f))
