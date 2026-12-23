"""Audit the combination of the final release, the full gallery pass and previous shader measurements."""
from pathlib import Path
import sys,json,hashlib
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):raise SystemExit('use -I -B -X utf8')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from combined import validate,extract,check,T,decode,sha,OUT,E
from dense_audit import audit
from threshold import series
from receipts import run
def report():
    target=extract('polish02')
    gallery=extract('sample12')
    check(gallery['pin']=='b4dcf65bdf8e364ecae532c78e3e1eab0f2e0ba7810af3332dcd542a0c17acee')
    check(sha((OUT/'sample12/Wingless.pck').read_bytes())==gallery['pin'])
    bound=validate('polish02',[['dense12','sample12'],['dense13','sample13'],['finish02','polish02']])
    check(bound['new_blinking']==bound['new_sampled'] and not bound['not_seen'])
    check(bound['old_sampled']>=10 and len(bound['modes'])==5)
    sample13=extract('sample13')
    check(sample13['pin']=='148a8bfe328acbc3650b93b3ac100baedf261fe0723c720bd12cdc5cbe78dd24')
    report={}
    for name in ['basic.gdshader','custom.gdshader','paper.gdshader']:
        check(target[E+name])
        report[name]=sha(target[E+name])
    points={}
    for label in ['edge01','edge02']:
        d=series(label)
        path=T/'qa'/(label+'-threshold.json')
        check(d==decode(path))
        points[label]={'summary':d['checked'],'max':d['maxabs'],'ge10':d['ge10'],'result':sha(path.read_bytes())}
    check(points['edge02']['summary']['pack']==target['pin'])
    prior=series('edge01')['eyes']
    final=series('edge02')['eyes']
    check(prior.keys()==final.keys() and all(prior[t]['source']==final[t]['source'] and prior[t]['box']==final[t]['box'] for t in prior))
    play=run('play02')
    check(play['pck']==target['pin'] and play['performance']['ot'] and [s[0] for s in play['story']]==[44651,44661])
    stage=decode(OUT/'polish02/delta.json')
    same=(OUT/'sample12/Wingless.pck').read_bytes()==(OUT/'polish02/Wingless.pck').read_bytes()
    check(stage['pck']==target['pin'])
    changed=[k for k in target if k.startswith('motion/') and target[k]!=gallery.get(k)]
    changes={key:{'before':sha(gallery[key]) if key in gallery else None,'after':sha(target[key])} for key in changed}
    check(points['edge02']['ge10']==0 and points['edge02']['max']<10)
    check(sha((OUT/'polish02.plan.json').read_bytes())==stage['plan_sha256'])
    from collections import Counter
    unique=Counter()
    for job in set(x['job'] for x in bound['records'].values()):
        cases=decode(T/'qa'/job/'lids/result.json')['samples']
        for identity,r in bound['records'].items():
            if r['job']!=job:continue
            sample=cases[r['label']]
            check(sample['id']==identity)
            if sample.get('solo'):
                unique['multi_cards']+=1
                unique['individual_eye_hashes']+=sum(len(point['matches']) for point in sample['solo'])
            unique['reopening_hashes']+=2*len(sample['eyes'])
    return {'unique_tests':dict(unique),'pck':stage['pck'],'same_package_as_sample12':same,'same_package_as_sample13':target['pin']==sample13['pin'],'changes':changes,'plan':stage['plan_sha256'],'delta':sha((OUT/'polish02/delta.json').read_bytes()),
        'admitted_gallery':bound,'legacy_shader_matches':report,'threshold':points,'story':play,'navigation':run('finish02')['navigation']}
if __name__=='__main__':
    obj=report()
    raw=(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n').encode()
    path=T/'qa/binding02.json'
    if path.exists():check(raw==path.read_bytes())
    else:
        with path.open('xb') as f:f.write(raw)
    m=obj['admitted_gallery']
    print(sha(raw),m['new_sampled'],m['old_sampled'],m['eye_regions'],m['modes'])
