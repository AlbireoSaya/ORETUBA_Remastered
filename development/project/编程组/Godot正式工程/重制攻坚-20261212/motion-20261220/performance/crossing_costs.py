"""Phase-local counters for profile-base05 and profile-test05 only.

Absolute ticks come from the matched guarded --variant crossing game probe.
The leaf table is nonoverlapping. The full dynamic call tree is retained
separately and must not be summed.
"""
from __future__ import annotations
from collections import Counter
import json, re, sys
from diagnose import I, HERE, sha
from phase_costs import compare, inspect
from validator_chains import audit

SOURCES = {
    '515796d5c6d1ba0953d1ca1b2e443f03c496cd68d96ed08ea22a42d65b91c91d':'profile-base05',
    '90262a5e1ce8397bbf9fade919ab94a41f8566660221e4f5b320beff0eb590c1':'profile-test05'
}
# A joined batch includes any main-thread and worker execution, so no
# individual worker times are added. Recreate is a subset of texture_*.
LEAVES = (
    'first_open_hash', 'preflight_hash', 'source_first', 'source_repeat',
    'base_readback', 'compose_pixels', 'texture_single', 'texture_composed',
    'strong_erase', 'group_join', 'group_failed', 'hint_order', 'hint_check',
)
PAIRS = {'first':'start','cross_before':'before_first_cross','cross_after':'first_cross',
         'api_save':'save','api_load':'load','flow':'flow','log':'log'}


def diff(before, after):
    delta = {}
    for module, values in after.items():
        for key, item in values.items():
            prior = before.get(module,{}).get(key,{})
            row = {k:item[k]-prior.get(k,0) for k in ('count','us','units')}
            assert row['count'] >= 0 and row['us'] >= 0
            if row['count']:
                delta[module + '.' + key] = row
    return delta


def evaluate(base):
    root = I/'metrics'/base['label']
    def read(name):
        raw=(root/(name+'.json')).read_bytes()
        assert sha(raw)==base['evidence'][name+'.json']
        return json.loads(raw)
    launch=read('launch')
    ticks=read('timing')
    assert launch['variant']=='crossing' and ticks['level']=='trace' and ticks['case']=='trip'
    src=SOURCES[base['pck']]
    trial=HERE/src
    report=(trial/'diagnostic.json').read_bytes()
    manifest=json.loads(report)
    bundle=json.loads((trial/'diagnostic/delta.json').read_bytes())
    assert bundle['pck']==base['pck'] and bundle['diagnostic'] and not bundle['publishable']
    # Recheck the actual instrumented scripts, then all pinned source witnesses.
    files={key:sha((trial/'project'/key).read_bytes()) for key in manifest}
    assert files==bundle['overlay']=={key:row['diagnostic'] for key,row in manifest.items()}
    chains=audit({src:files})
    assert all(v['experiments'][src]['match'] for v in chains.values())
    events=[(e[3]['tag'],e[1],e[2],e[3]) for e in ticks['events'] if e[0]=='diagnostic']
    claim=Counter(event[0] for event in events)
    assert all(claim[name]==1 for name in ['first','cross_before','cross_after'])
    assert claim['api_load']==2 and claim['api_save']==2
    phases=[]
    prev={}
    last_t=last_f=0
    prior='start'
    for tag,t,frame,event in events:
        assert 'pictures' in event['peek']
        if tag=='cross_before':
            assert event['at']=='s01_01a.sob/line-115'
        if tag=='cross_after':
            assert prior=='cross_before' and event['at']=='s01_02a.sob/line-10'
        if tag in ['api_load','api_save','flow','log']:
            assert prior=='before_'+tag
        delta=diff(prev,event['peek'])
        leaves={k:delta['pictures.'+k]['us'] for k in LEAVES if 'pictures.'+k in delta}
        rec={'tag':tag,'phase':PAIRS.get(tag,'interval'),'at':event['at'],'from_tick':last_t,
             'to_tick':t,'from_frame':last_f,'to_frame':frame,'elapsed_us':t-last_t,
             'leaf_us':leaves,'nested':delta}
        if prev:
            rec['other_us']=t-last_t-sum(leaves.values())
            assert rec['other_us']>=0, rec
        phases.append(rec)
        prev=event['peek']
        prior=tag
        last_t=t
        last_f=frame
    hot=next(x for x in phases if x['tag']=='cross_after')
    assert hot['nested']['pictures.preflight_ot_selection']['count']==107
    entries=Counter()
    for row in phases:
        for key,counts in row['nested'].items():
            if key.startswith('pictures.'):
                entries[key[9:]]+=counts['count']
    return {
        'label':base['label'],'source':src,'pck':base['pck'],'probe':launch['probe'],
        'probe_manifest':sha(report),'total_entries':dict(entries),
        'raw_chain_members':{k:v['chain_size'] for k,v in chains.items()},
        'marks':base['line_count'],'inputs':base['inputs'],'evidence':base['evidence'],
        'headline':base['headline'],'intervals':base['intervals'],'phases':phases
    }


def summary(record):
    print(record['label'],record['source'],record['marks'],'lines')
    for row in record['phases']:
        if row['tag'] not in ['cross_after','api_load','log','flow']:
            continue
        counts={k[9:]:(v['count'],round(v['us']/1000,3),v['units']) for k,v in row['nested'].items() if k.startswith('pictures.')}
        print(row['tag'],round(row['elapsed_us']/1000,3),'ms','other',round(row['other_us']/1000,3))
        print({k:v for k,v in counts.items() if row['tag']=='cross_after' or k in ('preflight_ot_selection','first_open_hash','preflight_hash','texture_recreate','source_repeat','group_join','worker_scope')})
    print('longest draw gap',record['intervals']['first_cross']['elapsed_us']/1000)


def main(name, labels):
    assert __debug__ and re.fullmatch('raster[0-9]+',name)
    assert 1<=len(labels)<=2 and len(labels)==len(set(labels))
    summaries=[inspect(label) for label in labels]
    if len(summaries)==2:
        assert {v['pck'] for v in summaries}==set(SOURCES)
        result=compare(summaries)
        assert result['same_inputs'],result['input_delta']
    records=[evaluate(row) for row in summaries]
    for row in records:
        summary(row)
    raw=(json.dumps({'comparable':len(records)==2,'trials':records},ensure_ascii=False,indent=2)+'\n').encode('utf8')
    with (HERE/(name+'.json')).open('xb') as out:
        out.write(raw)
    print(name,sha(raw))


if __name__=='__main__':
    main(sys.argv[1],sys.argv[2:])
