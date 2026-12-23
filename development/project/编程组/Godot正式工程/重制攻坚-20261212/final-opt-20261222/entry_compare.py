"""Compare all available chapter restores, including the ordered callbacks where captured."""
from paths import *
from collections import Counter
import argparse, re, statistics

def report_batch(prefix,base,count=4):
    assert re.fullmatch(r'[A-Za-z0-9_-]+',prefix)
    results={}
    catalog=None
    meta={}
    for idx in range(count):
        key=prefix+f'{idx+1:02}'
        out=QA/'windows'/key/'entries'
        r=json.loads((out/'result.json').read_bytes())
        m=json.loads((out/'monitor.json').read_bytes())
        assert r['ok'] and r['all_ages'] and r['baseline']==base and not r['errors'] and not r['reject']
        assert not m['errors'] and m['pck']==r['pin']
        if base:assert m['base']==PIN
        if catalog is not None:assert catalog==r['catalog']
        catalog=r['catalog']
        meta[key]={'pck':m.get('base',m['pck']),'probe':m['probe'],'peak':m['peak'],
                   'sha256':digest(out/'result.json'),'count':len(r['entries'])}
        for item in r['entries']:
            assert item['entered'] and item['id'] not in results
            results[item['id']]=item
    assert len({v['pck'] for v in meta.values()})==1
    assert set(results)=={k for k,v in catalog.items() if v['allowed']}
    return catalog,results,meta

def normalized(i):
    return {k:v for k,v in i.items() if k not in ['began','us','after','static_mem','procedures','completions']}

def events(i,k):
    return [e[1:] for e in i[k]]

def stats(items):
    def summary(k):
        values=sorted(i[k] for i in items)
        return {'sum_s':round(sum(values)/1e6,6),'median_ms':statistics.median(values)/1e3,
                'p95_ms':values[int((len(values)-1)*.95)]/1e3,'max_ms':max(values)/1e3}
    return {'count':len(items),'states':dict(Counter(i['state'] for i in items)),
            'request':summary('us'),'through_two_draws':summary('after')}

def compare(old,new,label):
    catalog,a,base=report_batch(old,True)
    cat,b,current=report_batch(new,False)
    assert catalog==cat and list(a)==list(b)
    deltas={}
    totals=Counter()
    for key,r in a.items():
        s=b[key]
        x,y=map(normalized,(r,s))
        diffs=sorted(k for k in x.keys()|y.keys() if k not in x or k not in y or x[k]!=y[k])
        for prop in ('procedures','completions'):
            if prop in r:
                if events(r,prop)!=events(s,prop):diffs.append(prop)
                else:totals[prop]+=len(r[prop])
        if diffs:deltas[key]=diffs
    for key,v in catalog.items():
        assert v['available'] and all(v.get(k,True) for k in ('resolved','valid','stage_safe'))
    report={'base':base,'new':current,'catalog':len(catalog),'allowed':len(a),'callbacks_matched':dict(totals),
            'differences':deltas,'by_title':{},'ok':not deltas}
    for title in ['ALL']+sorted({k.partition(':')[0] for k in a}):
        ids=[k for k in a if title=='ALL' or k.startswith(title+':')]
        x,y=(stats([rows[k] for k in ids]) for rows in [a,b])
        report['by_title'][title]={'baseline':x,'candidate':y}
        print(title,len(ids),x['request'],y['request'])
    print('Remaining differences',len(deltas),list(deltas.items())[:12],'events',dict(totals))
    assert re.fullmatch(r'[A-Za-z0-9_-]+',label)
    save_json(QA/'entries'/f'{label}.json',report)
    return not deltas

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for field in ['old','new','label']:parser.add_argument(field)
    if not compare(**vars(parser.parse_args())):raise SystemExit(1)
