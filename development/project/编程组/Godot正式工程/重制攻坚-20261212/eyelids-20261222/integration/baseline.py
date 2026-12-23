"""Immutable eyelids07 inputs and actual material selection for ordinary CG."""
import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path

if not __debug__ or not sys.dont_write_bytecode:
    raise SystemExit('Run python -B -I -X utf8 without -O.')

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
ROOT = next(p for p in HERE.parents if (p / 'Galgame.md').exists())
GAME = ROOT / '成品/我们没有翅膀 重制版'
DATA = GAME / 'formal_data'
OLD = D / 'eyelids-20261221'
BASE = OLD / 'integration/r07'
PREFIX = 'motion/events/'
PIN = '6cc77f14c59fbd5c115b66819298451e3e47af8699d70d7cee89e8d11b76d93f'
OLD_MANIFEST = 'f6f62103a303151fd887523cdd0caeed0b7aaf0faa745b5a06b991613a8e70ed'
SIGNATURES = {
    BASE / 'manifest.json': OLD_MANIFEST,
    OLD / 'reviews/eyelids07-逐图.tsv': 'c44c51dd7a44e9aa78ff01d1547f970bbe4002abdd1dd4ad59b0367d2ac404ca',
    OLD / 'integration/allages-map.json': '8b46f76bb6457de8444c3d0a2e30783e3dc79fb950d072c7c7ac7ff649f569d7',
    DATA / 'age-rating-r01.json': '550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf',
    DATA / 'gallery-catalog/index.json': '77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059',
}
PILOT = {653, 797, 999, 1079}


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def pack(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n').encode()


def tsv(rows):
    stream = io.StringIO(newline='')
    csv.writer(stream, delimiter='\t', lineterminator='\n').writerows(rows)
    return stream.getvalue().encode('utf-8-sig')


def save(path, blob, emit):
    if emit and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(blob)
    assert path.read_bytes() == blob, path


def eyes(card):
    return sum(len(p.get('eyes', [])) for p in card['people'])


def atlas_slice(blob, proof):
    start, size = proof['offset'], proof['bytes']
    assert 0 <= start < start + size <= len(blob)
    assert size == 4 * proof['region'][2] * proof['region'][3]
    buf = blob[start:start + size]
    assert sha(buf) == proof['digest']
    return buf


def verify_atlas(blob, cards):
    intervals = set()
    for c in cards.values():
        if 'iris_patch' in c:
            p = c['iris_patch']
            atlas_slice(blob, p)
            intervals.add((p['offset'], p['bytes']))
    cursor = 0
    for off, size in sorted(intervals):
        assert off == cursor
        cursor += size
    assert cursor == len(blob)
    return len(intervals)


for path, expected in SIGNATURES.items():
    assert sha(path.read_bytes()) == expected, path
meta = load(BASE / 'manifest.json')
files = {}
for member, digest in meta['files'].items():
    assert member.startswith(PREFIX)
    contents = (BASE / 'project' / member).read_bytes()
    assert sha(contents) == digest, member
    files[member[len(PREFIX):]] = contents
assert len(files) == 11
links = json.loads(files['links.json'])
cards = json.loads(files['index.json'])['items'] | json.loads(files['lids.json'])
assert len(cards) == 312 and verify_atlas(files['iris.bin'], cards) == 184
controls = files['surface.gd'].decode()
def gd_map(name):
    return json.loads(controls.split('const ' + name + ' := ', 1)[1].split('\n}', 1)[0] + '}')


finish = gd_map('FINISH')
custom = gd_map('CUSTOM_PICTURES')


def programs(card, link):
    """Include both custom (before first full draw) and paper when reachable."""
    if card.get('soft'):
        return ['soft_lids']
    if 'paired' in card:
        return ['paired']
    changes = card.get('finish', finish.get(card['sha256'], {}))
    simple = card['sha256'] != '2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd'
    for i, eye in enumerate(e for p in card['people'] for e in p.get('eyes', [])):
        settings = changes.get(str(i), {})
        aperture = settings.get('aperture', [])
        simple &= (eye.get('style', -1) == 0 and settings.get('code', 0) == 1
                   and len(aperture) == 4 and aperture[3] == 0 and len(eye.get('knots', [])) == 17)
    if simple:
        return ['basic']
    digest = link['image']['sha256'] if 'image' in link else link['sha']
    size = link['image']['size'] if 'image' in link else link['size']
    proof = [card['sha256'], *size, *link['rect']]
    return ['paper', 'custom'] if custom.get(digest) == proof else ['paper']


mapping = {m['slot']: m for m in load(OLD / 'integration/allages-map.json')}
with (OLD / 'reviews/eyelids07-逐图.tsv').open(encoding='utf-8-sig') as stream:
    review = {int(row['槽位']): row for row in csv.DictReader(stream, delimiter='\t')}
assert len(mapping) == 433 and len(review) == 281
assert len(set(m['row']['id'] for m in mapping.values())) == 433
named = {s for s, m in mapping.items() if m['target']}
flagged = {s for s, r in review.items() if r['07图库结论'] == '应优化'}
plot_flags = {s for s, r in review.items() if r['07剧情结论'] == '应优化'}
assert (len(named), len(flagged), len(plot_flags), len(plot_flags - flagged)) == (23, 164, 42, 8)
age = load(DATA / 'age-rating-r01.json')
allowed = set(age['all_ages_gallery_entries']) - set(age['gallery_entries'])
gallery = links['gallery']
story = links['story']
assert gallery.keys() == links['gallery_scope'].keys()
assert Counter(r['mode'] for r in gallery.values()) == {'motion': 189, 'breath': 89}
assert Counter(r['mode'] for r in story.values()) == {'motion': 367, 'breath': 144}
assert {int(s) for s in re.findall(rb'([0-9]+):true', files['contract.gd'])} == {int(u) for u in story}
grows = []
srows = []
uses_by_slot = {}
seen_uses = set()
modes = {}
for slot, m in mapping.items():
    row = m['row']
    picture = row['id']
    assert picture in allowed
    g = gallery.get(picture)
    modes[slot] = g['mode'] if g else 'static'
    if slot in review:
        r = review[slot]
        assert (r['picture_id'], r['资产'], r['图库显示']) == (picture, row['label'], m['title'])
        assert modes[slot] == {'静态': 'static', '仅呼吸，表情锁定': 'breath'}.get(r['07图库结论'], 'motion')
    if g:
        assert slot in review and g['image'] == row['image']
        assert links['gallery_scope'][picture] == {k: row[k] for k in ('gates', 'label', 'routes', 'sources', 'visits')}
        if g['mode'] == 'motion':
            card = cards[g['id']]
            paths = programs(card, g)
            assert card['iris_slot'] == slot and eyes(card) == int(review[slot]['图库眼数'])
            assert review[slot]['材质'] in paths, (slot, paths, review[slot]['材质'])
            grows.append(dict(slot=slot, card=g['id'], picture_id=picture, eyes=eyes(card), programs=paths))
    uses_by_slot[slot] = []
    for call in m['calls']:
        use = str(call['request']['use_id'])
        if use not in story:
            continue
        assert use not in seen_uses and not call['rated_script'] and call['status'] == 'admitted_rendition'
        seen_uses.add(use)
        b = story[use]
        assert b['request'] == call['request'] and g
        if use != '82595':
            assert b['sha'] == call['part'] and b['size'] == call['raster']
        uses_by_slot[slot].append((int(use), b['mode']))
        if b['mode'] == 'motion':
            card = cards[b['id']]
            assert card['iris_slot'] == slot and eyes(card) > 0
            srows.append(dict(slot=slot, card=b['id'], use_id=int(use), eyes=eyes(card), sha=b['sha'],
                              size=b['size'], programs=programs(card, b)))
assert seen_uses == story.keys()
assert all(modes[s] == 'static' and not uses_by_slot[s] for s in (194, 206, 207))
assert len(grows) == 189 and len(srows) == 367 and sum(v['eyes'] for v in grows) == 416
assert all(modes[s] == 'breath' for s in (493, 494, 551, 553))
active = {r['card'] for r in grows + srows}
assert len(active) == 211 and sum('iris_patch' in cards[k] for k in active) == 194
assert all('paired' in cards[k] for k in active if 'iris_patch' not in cards[k])


def verify_installed():
    """Read-only comparison against the in-place PCK or its immutable backup."""
    sys.path.insert(0, str(D / 'ui-r40/release'))
    from pck40 import parse
    candidates = [GAME / 'Wingless.pck', ROOT / '临时/Wingless-Eyelids-20261221/release/eyelids07/Wingless.pck']
    for path in candidates:
        if not path.is_file():
            continue
        raw = path.read_bytes()
        if sha(raw) != PIN:
            continue
        members = parse(raw)
        assert len(members) == 887
        for name, content in files.items():
            assert members[PREFIX + name] == content
        return
    raise AssertionError('The exact eyelids07 main pack is unavailable')


if __name__ == '__main__':
    verify_installed()
    print('Verified 887 PCK members and 11 eyelids07 payloads.', Counter(modes.values()))
    print('Story', Counter(r['mode'] for r in story.values()), 'active cards', len(active))
    print('Gallery', Counter(tuple(r['programs']) for r in grows))
    print('Story', Counter(tuple(r['programs']) for r in srows))
    for item in grows + srows:
        if item['slot'] in PILOT:
            print(item['slot'], item.get('use_id', 'gallery'), item['card'], item['programs'])
