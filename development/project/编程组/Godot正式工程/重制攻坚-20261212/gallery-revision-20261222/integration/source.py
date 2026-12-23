"""Read the verified sweep16 base and original registration, without touching play state."""
import csv
import hashlib
import json
import sys
from pathlib import Path

if not __debug__ or not sys.dont_write_bytecode:
    raise SystemExit('Use python -B -I -X utf8 without optimization')
HERE = Path(__file__).resolve().parent
P = HERE.parent
D = P.parent
OLDER = D / 'eyelids-20261222b/integration'
T = Path('E:/Wingless-Gallery-20261222')
OUT = T / 'integration'
PIN = 'ca497624e87cacccc6d9f3bd972a7adef0de42ac904d2ba9ad6d78acd8270d7b'
SCOPE = P / '用户复查范围.tsv'
SOURCE = '960aa09980382416e636900bcf46e921402207694d0f6e38dc22bf6bd16fa2df'
LAST = 'eddfa12ad76ca0bac2b3eb5d60a0e55c1f5a9a7ad6decd9266b626b4f6d31cdf'
assert hashlib.sha256((OLDER/'baseline.py').read_bytes()).hexdigest() == '995690186da4edd68990f69c41d6db356ed68e7701b41e2081670dbe74227e84'
sys.path.insert(0,str(OLDER))
from baseline import sha, load, save, pack, tsv, GAME, DATA, PREFIX, mapping, eyes, modes, uses_by_slot, programs, verify_atlas
sys.path.pop(0)
sys.path.insert(0,str(D/'ui-r40/release'))
from pck40 import parse
sys.path.pop(0)

def base_files():
    for path in [GAME/'Wingless.pck', OUT/'base/Wingless.pck', Path('E:/Wingless-Eyelids-20261222b/release/sweep16/Wingless.pck')]:
        if path.is_file():
            data = path.read_bytes()
            if sha(data) == PIN:
                result = parse(data)
                assert len(result)==887
                return result
    raise ValueError('Supply the archived sweep16 main pack under integration/base/ on E:')

F = base_files()
assert sha((OLDER/'r16/manifest.json').read_bytes()) == LAST and sha(SCOPE.read_bytes()) == SOURCE
for k, digest in load(OLDER/'r16/manifest.json')['files'].items():
    assert sha(F[k]) == digest
links = json.loads(F[PREFIX+'links.json'])
index = json.loads(F[PREFIX+'index.json'])
lids = json.loads(F[PREFIX+'lids.json'])
cards = index['items'] | lids
assert len(cards)==312 and verify_atlas(F[PREFIX+'iris.bin'],cards)==184
with SCOPE.open(encoding='utf-8-sig') as stream:
    scope = {int(row['槽位']):row for row in csv.DictReader(stream,delimiter='\t')}
static = {s for s,r in scope.items() if r['本轮工作']=='静态'}
missing = {s for s,r in scope.items() if r['本轮工作'].startswith('补眨眼')}
reuse = {652,662,674}
assert len(static)==52 and len({scope[s]['鉴赏标题'] for s in static})==38
assert len(missing)==18 and len({scope[s]['鉴赏标题'] for s in missing})==10
assert reuse < missing and scope[994]['本轮工作']=='保持'
picture = {s:m['row']['id'] for s,m in mapping.items()}
used = {u:s for s,uses in uses_by_slot.items() for u,m in uses}
removed = {u for u,s in used.items() if s in static}
assert len(removed)==128 and set(map(str,used))==links['story'].keys()
assert links['gallery'].keys()==links['gallery_scope'].keys()=={picture[s] for s in picture if modes[s]!='static'}
for s,r in scope.items():
    m = mapping[s]
    g = links['gallery'][picture[s]]
    assert (m['title'],m['row']['label'],modes[s])==(r['鉴赏标题'],r['原标签'],r['上版模式'])
    assert int(r['上版眼数'])==(eyes(cards[g['id']]) if g['mode']=='motion' else 0)
    if s in reuse:
        c = cards[g['id']]
        assert c['iris_slot']==s and eyes(c)>0 and c['iris_patch']['rect']==g['rect']
        assert c['iris_patch']['size']==g['image']['size']
        assert uses_by_slot[s] and all(links['story'][str(u)]['id']==g['id'] and m=='motion' for u,m in uses_by_slot[s])
