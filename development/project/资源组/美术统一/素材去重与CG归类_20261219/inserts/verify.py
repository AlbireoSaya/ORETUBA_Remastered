"""Independent checks on safety fields, version identity, scene references and coverage.
Run python -B verify.py from project root. --merged also checks Q/visual.
"""
import argparse
import csv
import re
from collections import Counter
from copy import deepcopy

from build import (
    CALLS, LINKS, RATING, F, Q, OUT, R, SELECTED, HAND_CONTEXT, PICS,
    require, rows, read, proof, sha,
)
from inventory import CUES


def keyed(name):
    data = rows(OUT / name)
    index = {x['key']: x for x in data}
    require(len(data) == len(index), f'duplicate {name}')
    return index


def check_uses():
    """Validate every narrative pointer against an exact, non-restricted use."""
    cues = [*CUES.items(), *((k[0], v) for k, v in HAND_CONTEXT.items())]
    targets = {}
    for idx, txt in cues:
        p = PICS[idx]
        match = re.match(r'(([a-z]+)_(.+?))\s*#(\d+)', txt)
        require(match, txt)
        scene, src, script, seq = match.groups()
        if src not in targets:
            filename = R / f'演出/演出_{src}.tsv'
            with filename.open(encoding='utf-8-sig', newline='') as f:
                targets[src] = {(r['scene_id'], r['seq'], r['target'].replace('\\', '/').split('/')[-1].casefold())
                                for r in csv.DictReader(f, delimiter='\t')}
        require((scene, seq, f"{src}_{p['label'].lower()}.png") in targets[src], (txt, idx))
        suffix = '.sob' if src == 'ot' else ''
        visits = [k for k in p['visits'] if k.startswith(src.upper() + ':') and
                  k.endswith(':' + script + suffix) and k not in RATING['scenes']]
        require(visits, ('bad source', idx, txt))
    return len(cues)


def rejected(row, gallery, needle):
    try:
        proof(row, gallery)
    except ValueError as exc:
        require(needle in str(exc), ('unexpected refusal', exc))
        return
    raise AssertionError('accepted invalid case: ' + needle)


def check_guards():
    def at(n):
        return LINKS['g:' + PICS[n]['id']]
    # Gallery art that a differently sourced master must not inherit.
    wrong = next(r for k, r in LINKS.items() if k.startswith('a:') and r['label'] == 'ZZ_03')
    rejected(wrong, at(749), 'no same-source use')
    # NP end credits share a job with OTV black, without a matching formal all-ages source.
    rejected(LINKS['h:wipe_18'], at(1060), 'no same-source use')
    # All visits restricted. Neither the label nor its job can open this entry.
    rejected(at(844), at(844), 'mixed scene')
    # Independently approved ordinary artwork still needs at least one clean, verified visit.
    mixed = deepcopy(at(77))
    mixed['visits'] = mixed['rating_scene_hits']
    require(mixed['visits'], 'test fixture drift')
    rejected(mixed, mixed, 'no same-source use')
    # A direct restriction must win, even with positive visual and source evidence.
    restricted = deepcopy(at(76))
    restricted['rating_hits'] = ['fixture']
    rejected(restricted, restricted, 'source gate')
    # Do not copy approvals across versions of the same EC28 label.
    rejected(LINKS['h:ec28_altotr'], at(1130), 'gallery gate')
    # Every checked image verifies the local frozen hash before signing.
    edited = deepcopy(at(76))
    edited['sha256'] = '0' * 64
    rejected(edited, edited, edited['key'])
    return 7


def verify(merged):
    require(sha(F / 'age-rating-r01.json') == '550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf',
            'rating changed')
    visual, held = keyed('visual.jsonl'), keyed('closed.jsonl')
    ledger, plates = keyed('cutin-ledger.jsonl'), keyed('plate-extrema.jsonl')
    counts = read(OUT / 'coverage.json')
    usage = {i['key']: i for i in rows(Q / 'kinds/kinds.jsonl')}
    require(len(visual) == 146 and len(held) == 492 and not visual.keys() & held.keys(), 'partition')
    require(len(plates) == 6 and counts['scope'] == len(visual) + len(held), 'scope')
    require(len(ledger) == 172 and set(ledger) == {'g:' + p['id'] for p in PICS if p['kind'] == 'cutin'}, 'seeds')
    related = set(ledger) | {k for x in ledger.values() for k in x['related']}
    require(Counter(k[0] for k in related) == dict(g=172, h=159, a=14), 'related')
    for key, item in {**visual, **held}.items():
        require(item['kind'] == usage[key]['kind'] and item['sha256'] == LINKS[key]['sha256']
                and item['path'] == LINKS[key]['path'], key)
        require(item['evidence'] and item['reason'] and item['preview_ok'] is (key in visual), key)
    for k, x in visual.items():
        a = x['age_evidence']
        g = LINKS['g:' + a['picture']]
        scene, j, sk = a['scene'], a['call_row'], a['source_key']
        require(x['review'] is False and x['age_gate'] == LINKS[k]['age_gate'] == 'all_ages', k)
        require(g['gallery_gate'] == 'all_ages' and g['key'] in LINKS[k]['all_ages_evidence'], k)
        require(scene in g['visits'] and scene in LINKS[k]['visits'] and scene not in RATING['scenes'], k)
        require(j in LINKS[k]['call_rows'] and sk == CALLS[j]['asset_key'] and scene in CALLS[j]['calls'], k)
        require(sk in g['source_keys'] and sk not in RATING['gallery_assets'] and not LINKS[k]['rating_hits'], k)
        require(a['art_id'] in LINKS[k]['job_ids'] or (not a['art_id'] and not LINKS[k]['job_ids']), k)
        if k[0] != 'g':
            require(SELECTED[k]['selected_source_key'] == sk and SELECTED[k]['selected_gate'] == 'all_ages', k)
        require(x['person_count'] == x.get('unidentified_count', 0) in (0, 1), k)
        require(all(x[f] == [] for f in ('primary', 'companions', 'people', 'routes')), k)
    require(sum(v['person_count'] for v in visual.values()) == 17, '14 held objects and 3 face cards')
    require(sum(v['inspection'] == 'original_held' for v in held.values()) == 4, 'hold records')
    require(Counter(v['code'] for v in held.values()) == dict(
        missing_rating=265, selected_version=10, no_ordinary_call=8, embedded_content=4,
        no_frame_evidence=205), 'reason count')
    require(len({v['sha256'] for v in visual.values()}) == 146, 'distinct file count')
    if merged:
        union = {i['key']: i for i in rows(Q / 'visual/visual.jsonl')}
        for k, expected in visual.items():
            actual = union[k]
            require(all(actual.get(field) == value for field, value in expected.items()), k + ' merge mismatch')
            require(actual.get('unidentified_count', 0) == expected.get('unidentified_count', 0), k)
        require(not any(union.get(k, {}).get('preview_ok') for k in held), 'held admission')
    print('PASS', len(ledger), 'gallery entries,', len(related), 'linked keys,', len(visual), 'admitted,',
          len(held), 'held,', check_uses(), 'narrative cues,', check_guards(), 'rejections, merged =', merged)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--merged', action='store_true')
    verify(ap.parse_args().merged)
