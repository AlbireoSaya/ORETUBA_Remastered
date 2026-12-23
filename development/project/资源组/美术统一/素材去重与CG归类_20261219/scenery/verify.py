"""Read the local classification and placement tables only. Does not open images or access a cache."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
Q = HERE.parent
EXPECTED = {
    'visual.jsonl': '13a8e1a113afcc950399c4526cf0b7133ebf9ab0fb2d54acc0ac0c4ecd99fa67',
    'withheld.jsonl': 'f45809acc31d63893f9dbbbb57d5ecc6496d30c18343c5d30d519e49bb7e58f3',
    '../scenery_evidence/evidence.jsonl': 'f9e67223f20f96dec32b196e3fa9bd2e827462411aac56b345f2225ce01a6de9',
    '../scenery_evidence/bg88e.json': '4e626eaf1dbe3eafdbfc665fb26f0c6b2c67a82f2bb9c5021c11436e61e44cfd',
}

def require(test, key):
    if not test:
        raise ValueError(f'Background evidence changed: {key}')

def records(path):
    return [json.loads(s) for s in path.read_text('utf-8-sig').splitlines() if s]

def index(path):
    rows = records(path)
    by_key = {r['key']: r for r in rows}
    require(len(rows) == len(by_key), path)
    return by_key

def main():
    for filename, expected in EXPECTED.items():
        require(sha256((HERE / filename).read_bytes()).hexdigest() == expected, filename)
    approved = index(HERE / 'visual.jsonl')
    closed = index(HERE / 'withheld.jsonl')
    links = index(Q / 'links/links.jsonl')
    gallery = {r['gallery_index']: r for k, r in links.items() if k.startswith('g:')}
    calls = records(Q / 'links/calls.jsonl')
    selected = index(Q / 'links/selected.jsonl')
    evidence = records(Q / 'scenery_evidence/evidence.jsonl')
    window = json.loads((Q / 'scenery_evidence/bg88e.json').read_text('utf-8-sig'))
    scoped_keys = {r['key'] for r in window['targets']}
    keys = {k for k, row in index(Q / 'kinds/kinds.jsonl').items() if row['kind'] == 'background'}
    require(len(approved) == 781 and len(closed) == 79 and not (approved.keys() & closed.keys()), 'partition')
    require(keys == approved.keys() | closed.keys(), 'background coverage')
    require(scoped_keys == {r['key'] for r in evidence if r['placement_status'] == 'scoped_call_verified'}, 'BG88E')
    for k, r in approved.items():
        u = links[k]
        a = r['age_evidence']
        g = 'g:' + a['picture']
        require(g in u['all_ages_evidence'] and r['sha256'] == u['sha256'] and r['path'] == u['path'], k)
        require(r['preview_ok'] is True and r['review'] is False and r['age_gate'] == u['age_gate'] == 'all_ages', k)
        require(not u['rating_hits'] and not u['review_labels'] and not u['gates'], k)
        require(r['kind'] == 'background' and r['person_count'] == 0 and all(r[f] == [] for f in ['people','routes','primary','companions']), k)
        require(calls[a['call_row']]['asset_key'] == a['source_key'] and a['call_row'] in u['call_rows'], k)
        original = calls[a['gallery_call_row']]
        require(original['asset_key'] == a['gallery_source_key'] and a['scene'] in original['calls'] and a['scene'] in links[g]['visits'], k)
        if k in scoped_keys:
            require(r.get('trial_excluded') is True and a.get('window') == window['placement_scope'] and a.get('exception') == 'post_last_local_range', k)
            require(a['scene'] == window['scene'] and a['source_key'] == window['source_key'] and r['inspection'] == 'original', k)
        else:
            require('window' not in a and 'exception' not in a and a['scene'] not in links[g]['rating_scene_hits'], k)
        if k != g:
            s = selected[k]
            require(a['source_key'] == a['selected_source_key'] == s['selected_source_key'] and s['selected_gate'] != 'restricted', k)
            canvas, pixels = a['picture'].removeprefix('picture:').split(':')
            require(a['native_identity'] == f'rgba8:{canvas}:1:{pixels}', k)
            require(any(o['asset_key'] == a['source_key'] and o['native_identity'] == a['native_identity'] for o in u['origins']), k)
            if k in scoped_keys:
                require(a['selected_scene'] == window['scene'] and s['selected_gate'] == 'all_ages', k)
            elif s['selected_unrated_visits']:
                require(a['selected_scene'] in s['selected_unrated_visits'], k)
            else:
                require(a['selected_scene'] == '' and s['selected_gate'] == 'unknown', k)
    for k, r in closed.items():
        u = links[k]
        require(r['preview_ok'] is False and r['reason'] and r['references'] and r['sha256'] == u['sha256'], k)
        if r['category'] in {'room_unconfirmed', 'unresolved_inset'}:
            i, j = (357, 393) if r['category'] == 'room_unconfirmed' else (415, 469)
            require(k == gallery[i]['key'] or k in gallery[i]['related_keys'], k)
            require(j in u['call_rows'] and calls[j]['asset_key'] in u['source_keys'], k)
        else:
            row = evidence[int(r['references'][0].split('#L')[-1]) - 1]
            require(row['key'] == k and row['placement_status'] == 'metadata_only' and row['reason'] == r['reason'] and row['sha256'] == r['sha256'], k)
    print(f'{len(keys)} backgrounds = {len(approved)} inspected + {len(closed)} metadata only')
    print('Inspection', dict(Counter(r['inspection'] for r in approved.values())))
    print('Withheld', dict(Counter(r['category'] for r in closed.values())))

if __name__ == '__main__':
    main()

