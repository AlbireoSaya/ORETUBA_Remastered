"""Read-only aggregate for the real same-input roll01 and roll02 pair.
No timing result is admissible until the nested early-release checks pass.
"""
from __future__ import annotations
import json, re, statistics, sys
from diagnose import I, HERE, sha
from rolling_recheck import compare as release
from phase_costs import inspect, compare
from proof04 import BASE_PIN
from check_rolling04 import MASK


def analyze(before, after):
    verified = release('logic-e04')
    raw = (HERE/'early02.json').read_bytes()
    assert verified == json.loads(raw)
    assert sha(raw) == 'd35fde6963f86b5f8e6537e546b758501699e421f1e809bd69036ef6f829213d'
    data = compare([inspect(before), inspect(after)])
    assert data['same_inputs'],data['input_delta']
    assert [r['pck'] for r in data['runs']] == [BASE_PIN,MASK]
    records=[]
    for run in data['runs']:
        root=I/'metrics'/run['label']
        def read(name):
            source=(root/(name+'.json')).read_bytes()
            assert sha(source)==run['evidence'][name+'.json']
            return json.loads(source)
        summary=read('summary')
        launch=read('launch')
        timing=read('timing')
        assert launch['case']=='trip' and launch['level']=='full' and not launch.get('variant')
        assert launch['sha256']==run['pck'] and not launch.get('warm_from')
        assert not any(e[0]=='diagnostic' for e in timing['events'])
        assert len(timing['lines'])==86
        left=next(x['t'] for x in timing['lines'] if x['at']=='s01_01a.sob/line-115')
        right=next(x['t'] for x in timing['lines'] if x['at']=='s01_02a.sob/line-10')
        gap=max(b[0]-a[0] for a,b in zip(timing['frames'],timing['frames'][1:]) if left<=a[0] and b[0]<=right)
        sample=run['intervals']['first_cross']
        assert gap==sample['elapsed_us']
        assert len(summary['crossing'])==1 and round(summary['crossing'][0]['draw_to_draw_ms']*1000)==right-left
        rec={'label':run['label'],'pck':run['pck'],'low':launch['low'],
             'peak_draw_gap_ms':gap/1000,'all_cross_ms':(right-left)/1000,
             'first_menu_ms':run['headline']['menu_ms'],'ready_ms':run['headline']['ready_ms'],
             'first_line_ms':run['headline']['line_ms'],'max_private_mib':run['headline']['max_private_mib'],
             'max_rss_mib':run['headline']['max_rss_mib'],'peak_draw_cpu_ms':sample['cpu_ms'],
             'peak_draw_private_growth_mib':sample['private_growth']/1048576,
             'peak_draw_rss_growth_mib':sample['rss_growth']/1048576,
             'sample_skew_us':run['max_process_sample_skew_us'],'host_cpu':summary['host_cpu'],
             'fixture':launch.get('seed'),'affinity':summary['affinity'][0]['effective'],
             'processors_reported':timing['config']['body'].get('cpu_count'),
             'warm_ms':{},'warm_mean_ms':{},'raw_hashes':run['evidence']}
        for op in ['api_save','api_load','log_jump','flow_jump']:
            values=[r['direct_us']/1000 for r in timing['runs'] if r['op']==op and r['verified']]
            assert len(values)==(2 if op in ['api_load','api_save'] else 1)
            rec['warm_ms'][op]=values
            rec['warm_mean_ms'][op]=statistics.mean(values)
        records.append(rec)
    a,b=records
    direct={k:round(b['warm_mean_ms'][k]-a['warm_mean_ms'][k],4) for k in a['warm_mean_ms']}
    delta={k:round(b[k]-a[k],4) for k in a if k.endswith(('_ms','_mib')) and isinstance(a[k],(int,float))}
    return {'logical_receipt':sha(raw),'condition_hashes':data['runs'][0]['inputs'],
            'lines':data['runs'][0]['line_count'],'records':records,
            'candidate_minus_baseline':delta,'direct_delta_ms':direct}


if __name__=='__main__':
    label,original,trial=sys.argv[1:]
    assert __debug__ and re.fullmatch('speed[0-9]+',label)
    doc=analyze(original,trial)
    raw=(json.dumps(doc,ensure_ascii=False,indent=2)+'\n').encode('utf8')
    with (HERE/(label+'.json')).open('xb') as out:out.write(raw)
    for record in doc['records']:
        print(record['label'],record['peak_draw_gap_ms'],record['all_cross_ms'],record['ready_ms'],record['max_private_mib'],record['warm_mean_ms'])
    print(label,sha(raw),doc['candidate_minus_baseline'],doc['direct_delta_ms'])
