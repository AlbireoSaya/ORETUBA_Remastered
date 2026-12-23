"""Compare every displayed group and favorite key with the unmodified r05 grouping rule."""
from pathlib import Path
from collections import Counter
import sys, re, hashlib, json

here = Path(__file__).resolve().parent
root = next(p for p in here.parents if (p/'Galgame.md').is_file())
output = root/'临时/翼重制攻坚-20261212/E5/cg'
test = output/'light'/sys.argv[1]
data = Path('E:/Wingless-20261213-HF2/formal_data')
read = lambda p: json.loads(p.read_text('utf-8'))
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
index = data/'gallery-catalog/index.json'
rating = read(data/'age-rating-r01.json')
assert sha(index)==rating['gallery_catalog_sha256']=='77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'
rows = read(index)['pictures']
locked = set(rating['gallery_entries'])
safe = set(rating['all_ages_gallery_entries'])
assert locked.isdisjoint(safe) and safe|locked=={r['id'] for r in rows}
names = dict(asuka='明日香',kyo='京',hiyoko='日和子',naru='鸣',misaki='美咲',ai='亚衣',kobato='小鸠',other='其他')
def groups(items):
    ordinary = [r for r in items if r['kind']=='cg' and r['id'] not in locked]
    protected = [r for r in items if r['kind']=='cg' and r['id'] in locked]
    ordered = iter(ordinary+protected)
    result = {}
    counts = Counter()
    by_id = {}
    for item in items:
        r = next(ordered) if item['kind']=='cg' else item
        m = re.fullmatch(r'([A-Z]+_?[0-9]+)([A-Z]{1,2})?',r['label'].upper())
        key = 'group:'+json.dumps([r['kind'],m[1],r['sources'],list(map(float,r['image']['size'])),r['routes']],separators=(',',':')) if m else r['id']
        family = {'cutin':'切入图','background':'背景'}.get(r['kind'],'·'.join(names[k] for k in r['routes']))
        if key not in result:
            counts[family]+=1
            result[key]=[key,f'{family}-{counts[family]}',[],[]]
        result[key][2].append(r['label'])
        result[key][3].append(r['id'])
        by_id[r['id']]=result[key][1]
    return list(result.values()),by_id,counts

expected,by_id,counts=groups(rows)
ordinary,visible,_=groups([r for r in rows if r['id'] in safe])
assert all(by_id[k]==v for k,v in visible.items())
assert len(expected)==750 and len(ordinary)==688
assert all(len({id in locked for id in ids})==1 for _,_,_,ids in expected)
actual=read(test/'groups.json')
assert len(expected)==len(actual)
for a,b in zip(actual,expected):
    assert a==b,(a[:3],b[:3])
files=read(test/'inputs.json')['project']
for name in ('gallery/gallery.gd','gallery/viewer.gd'):
    assert files[name]==sha(here.parent/'project'/name)
log=(test/'test.log').read_text('utf-8')
assert 'ERROR:' not in log
result,=[json.loads(line[len('CG_LABELS '):]) for line in log.splitlines() if line.startswith('CG_LABELS ')]
assert not result['errors'] and result['viewer_variants']==len(rows)
base=root/'临时/翼重制攻坚-20261212/E5/pack/r05/project'
proof={'test':test.name,'catalog':sha(index),'groups':len(actual),'variants':len(by_id),'all_ages_groups':len(ordinary),'all_ages_variants':len(visible),'group_counts':dict(counts),'controls':result,'sources':{k:files[k] for k in ('gallery/gallery.gd','gallery/viewer.gd')},'diff_from_r05':[k for k,h in files.items() if not (base/k).is_file() or sha(base/k)!=h],'binding':{p.name:sha(p) for p in (test/'groups.json',test/'inputs.json',test/'test.log',here/'verify.gd',here/'audit.py')}}
target=output/(test.name+'-summary.json')
if target.exists():
    assert read(target)==proof
else:
    with target.open('x',encoding='utf-8') as f:json.dump(proof,f,ensure_ascii=False,indent=2)
print(proof)
