"""Describe timing and row-state differences explicitly without treating them
as an exact paired result. Only read validated, uninstrumented trip receipts.
"""
from collections import Counter
import difflib, json, math, re, statistics, sys
from diagnose import I, HERE, sha
from rolling_recheck import compare as release
from phase_costs import inspect, compare
from proof04 import BASE_PIN
from check_rolling04 import MASK


def describe(label):
    q=inspect(label)
    root=I/'metrics'/label
    def read(name):
        raw=(root/(name+'.json')).read_bytes()
        assert sha(raw)==q['evidence'][name+'.json']
        return json.loads(raw)
    t=read('timing');s=read('summary');launch=read('launch');seat=read('seat')
    assert q['pck'] in (BASE_PIN,MASK) and t['case']=='trip' and t['level']=='full'
    assert not any(e[0]=='diagnostic' for e in t['events'])
    assert not launch.get('variant') and not launch['warm_from']
    offset=round(s['startup_ms']['full_menu']*1000-t['marks']['full_menu'])
    external_end=round(seat['samples'][-1][0]*1e6)-offset
    rows=t['lines']
    first=rows[0]['t']
    a=next(k['t'] for k in rows if k['at']=='s01_01a.sob/line-115')
    b=next(k['t'] for k in rows if k['at']=='s01_02a.sob/line-10')
    point=next(e[1] for e in t['events'] if e[0]=='point')
    cad=next(e for e in t['events'] if e[0]=='cadence')
    assert len(cad[3]['intervals'])==48
    c_end=cad[1]
    c_start=c_end-sum(cad[3]['intervals'])
    distance=max([(r[0]-l[0],l[0],r[0]) for l,r in zip(t['frames'],t['frames'][1:]) if a<=l[0] and r[0]<=b])
    assert distance[0]==q['intervals']['first_cross']['elapsed_us']
    bounds=[-offset,first,a,distance[1],distance[2],b,point,c_start,c_end,external_end]
    labels=['launch_to_first','first_to_115','before_peak','peak','after_peak','10_to_point','point_to_cadence','48_sampled_draws','exit_tail']
    assert bounds==sorted(bounds)
    wall={k:(end-start)/1000 for k,start,end in zip(labels,bounds,bounds[1:])}
    assert round(sum(wall.values())*1000)==external_end+offset
    ranges=[('boot',-offset,t['marks']['full_menu']),('first_to_115',first,a),('cross',a,b),
            ('point_to_cadence',point,c_start),('tail',c_end,external_end)]
    frame={}
    for key,start,end in ranges:
        ds=[r[0]-l[0] for l,r in zip(t['frames'],t['frames'][1:]) if start<=l[0] and r[0]<=end]
        if not ds:
            continue
        frame[key]={'n':len(ds),'p50_us':statistics.median(ds),'p95_us':sorted(ds)[math.ceil(len(ds)*.95)-1],
                    'over100ms':sum(d>100000 for d in ds),'sum_over100ms':sum(d for d in ds if d>100000)/1000,
                    'max_us':max(ds)}
    frame['boot_phase_us']=statistics.median(r[0]-l[0] for l,r in zip(t['frames'],t['frames'][1:]) if l[1]==r[1]=='boot')
    order=[(v['at'],v['history'],v['actors'],v['stage']) for v in rows]
    state=sha(json.dumps(order,ensure_ascii=False).encode('utf8'))
    record={'label':label,'pck':q['pck'],'low':launch['low'],'probe':launch['probe'],'runner':launch['runner'],
        'settings':s['config'],'affinity':s['affinity'][0]['effective'],'host_cpu':s['host_cpu'],'time_ms':wall,
        'process_last_sample_ms':(external_end+offset)/1000,'launch_ready_ms':q['headline']['ready_ms'],
        'line_count':len(order),'row_sha256':state,'cross_ms':(b-a)/1000,'frame':frame,'cadence95':s['cadence95'],
        'max_private_mib':q['headline']['max_private_mib'],'max_rss_mib':q['headline']['max_rss_mib'],
        'peak_process_window':q['intervals']['first_cross'],'sample_skew_us':q['max_process_sample_skew_us'],
        'api_mean_ms':{k:v['direct_us']['mean']/1000 for k,v in q['totals'].items()},'evidence':q['evidence']}
    return q,order,record


def match(left,right):
    a,old,x=left
    b,new,y=right
    assert x['pck']==BASE_PIN and y['pck']==MASK
    assert x['low']==y['low']
    checks=compare([a,b])
    fields=checks['input_delta'][y['label']]
    old_seq=[row[0] for row in old]
    new_seq=[row[0] for row in new]
    diff=[op for op in difflib.SequenceMatcher(None,old_seq,new_seq,autojunk=False).get_opcodes() if op[0]!='equal']
    line_aligned=not diff
    history=[]
    changed=[]
    if line_aligned:
        for idx,(lhs,rhs) in enumerate(zip(old,new)):
            if lhs[1]!=rhs[1]:
                history.append({'idx':idx,'at':lhs[0],'old':lhs[1],'new':rhs[1]})
            if lhs[2:]!=rhs[2:]:
                changed.append({'idx':idx,'at':lhs[0]})
    dt={key:round(y['time_ms'][key]-x['time_ms'][key],3) for key in x['time_ms']}
    process=round(y['process_last_sample_ms']-x['process_last_sample_ms'],3)
    assert round(sum(dt.values()),3)==process
    return {'baseline':x['label'],'trial':y['label'],'field_mismatch':fields,'rows_equal':old==new,
            'line_sequence_mismatch':diff,'history_changes':history if line_aligned else None,
            'actors_or_stage_changes':changed if line_aligned else None,
            'trial_minus_baseline_ms':dt,'total_delta_ms':process,
            'cross_delta_ms':round(y['cross_ms']-x['cross_ms'],3),
            'peak_delta_pct':round(dt['peak']/x['time_ms']['peak']*100,3),
            'body_vsync': [k['settings']['body']['vsync'] for k in (x,y)]}


def main(name,trial,controls):
    assert __debug__ and re.fullmatch('cadence[0-9]+',name) and controls
    gates=release('logic-e04')
    sealed=(HERE/'early02.json').read_bytes()
    assert gates==json.loads(sealed) and sha(sealed)=='d35fde6963f86b5f8e6537e546b758501699e421f1e809bd69036ef6f829213d'
    candidate=describe(trial)
    others=[describe(k) for k in controls]
    results=[match(control,candidate) for control in others]
    records=[v[2] for v in others+[candidate]]
    raw=(json.dumps({'eligibility':sha(sealed),'records':records,'comparisons':results},
                     indent=2,ensure_ascii=False)+'\n').encode('utf8')
    with (HERE/(name+'.json')).open('xb') as fp:fp.write(raw)
    print(name,sha(raw))
    for row in records:
        print(row['label'],row['time_ms'],row['frame']['boot_phase_us'],row['frame']['first_to_115'])
    for pair in results:
        print(pair['baseline'],pair['field_mismatch'],len(pair['history_changes'] or []),
              len(pair['actors_or_stage_changes'] or []),pair['trial_minus_baseline_ms'],
              pair['cross_delta_ms'],pair['total_delta_ms'])


if __name__=='__main__':
    main(sys.argv[1],sys.argv[2],sys.argv[3:])
