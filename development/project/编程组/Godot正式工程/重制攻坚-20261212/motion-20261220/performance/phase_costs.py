"""Read-only operation and process memory timing for an isolated A/B or A/B/A."""
from __future__ import annotations
import json, math, re, statistics, sys
from diagnose import HERE, I, sha

def load(folder,key):
    return json.loads((folder/(key+'.json')).read_bytes())


def inspect(label):
    assert re.fullmatch(r'[a-z0-9][a-z0-9_-]{1,52}',label)
    path=I/'metrics'/label
    assert path.resolve().is_relative_to((I/'metrics').resolve())
    receipt=load(path,'verdict')
    assert receipt['ok'] and not receipt['errors']
    s=load(path,'summary')
    t=load(path,'timing')
    launch=load(path,'launch')
    seat=load(path,'seat')
    assert not seat['faults'] and t['ok'] and launch['case']==t['case'] in ('trip','pair')
    assert all(x.get('focus',True) for x in t['samples']) and all(entry['verified'] for entry in t['runs'])
    assert seat['fields'][:4]==['seconds_since_created','rss_B','private_B','process_cpu_s']
    assert s['sha256']==launch['sha256']
    samples=seat['samples']
    # Project the process samples onto the engine's raw ticks using the
    # same timestamp pair as the metrics owner for the full menu.
    offset=s['startup_ms']['full_menu']*1000-t['marks']['full_menu']
    max_skew=0
    def nearest(tick):
        nonlocal max_skew
        pos=(tick+offset)/1e6
        actual=min(samples,key=lambda p:abs(p[0]-pos))
        error=abs(actual[0]-pos)
        max_skew=max(max_skew,error)
        return actual
    def window(before,after):
        assert after>=before
        a=nearest(before);z=nearest(after)
        subset=[r for r in samples if a[0]<=r[0]<=z[0]]
        return {'elapsed_us':after-before,'cpu_ms':round((z[3]-a[3])*1000,4),
                'rss_start':a[1],'rss_end':z[1],'rss_peak':max(r[1] for r in subset),'rss_growth':max(r[1] for r in subset)-a[1],
                'private_start':a[2],'private_end':z[2],'private_peak':max(r[2] for r in subset),'private_growth':max(r[2] for r in subset)-a[2]}
    def digest(obj):
        return sha(json.dumps(obj,ensure_ascii=False,sort_keys=True).encode('utf8'))
    intervals={}
    for start,end in [('title_work','player_added'),('staged_player','player_added'),('full_menu','first_line'),('continue_input','first_line')]:
        if {start,end}<=t['marks'].keys():
            intervals[start+'..'+end]=window(t['marks'][start],t['marks'][end])
    if t['case']=='trip':
        first=next(v['t'] for v in t['lines'] if v['at']=='s01_01a.sob/line-115')
        last=next(v['t'] for v in t['lines'] if v['at']=='s01_02a.sob/line-10')
        gaps=[(z[0]-a[0],a[0],z[0]) for a,z in zip(t['frames'],t['frames'][1:]) if first<=a[0] and z[0]<=last]
        _,left,right=max(gaps)
        intervals['first_cross']=window(left,right)
    operations=[]
    for row in t['runs']:
        record={k:row[k] for k in ('op','from','to','direct_us','key_us','total_us','post_us','first_us') if k in row}
        if 'begin' in row:
            start=row['begin']
            if row.get('confirm') is True:
                start+=row['total_us']-row['post_us']
            record['direct']=window(start,start+row['direct_us'])
        operations.append(record)
    def stats(op,metric):
        values=[row[metric] for row in operations if row['op']==op and metric in row]
        if not values:
            return None
        return {'n':len(values),'median':statistics.median(values),'mean':statistics.mean(values),'max':max(values)}
    ident={k:launch.get(k) for k in ['case','level','low','seed','runner','seat','probe','loops','hold_ms','pair_api','motion_quality','sync_ui']}
    ident['binary']={k:v for k,v in launch['binaries'].items() if k.endswith(('.exe','.dll','.cfg','.gd'))}
    ident['sequence']=[[x.get('op'),x.get('from'),x.get('to')] for x in operations]
    ident['rows']=[[row.get(k) for k in ('at','history','actors','stage')] for row in t['lines']]
    ident['view']=t['config']
    ident['affinity']=s['affinity'][0]['effective']
    fields={k:digest(v) for k,v in ident.items()}
    return {'label':label,'pck':s['sha256'],'headline':s['headline'],'samples':len(samples),
            'observer':s.get('observer_frame_share_pct'),'intervals':intervals,'operations':operations,
            'totals':{op:{k:stats(op,k) for k in ['direct_us','total_us','post_us','first_us'] if stats(op,k)} for op in sorted({r['op'] for r in operations})},
            'inputs':fields,'line_count':len(t['lines']),'max_process_sample_skew_us':round(max_skew*1e6),
            'evidence':{k:sha((path/k).read_bytes()) for k in ('verdict.json','timing.json','launch.json','seat.json','summary.json')}}


def compare(records):
    assert len(records)>1
    first=records[0]
    diffs={r['label']:[key for key in r['inputs'] if r['inputs'][key]!=first['inputs'][key]] for r in records[1:]}
    return {'same_inputs':not any(diffs.values()),'input_delta':diffs,'runs':records}


def main(name,labels):
    assert __debug__ and re.fullmatch('phases[0-9]+',name)
    report=compare([inspect(label) for label in labels])
    data=(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode('utf8')
    with (HERE/(name+'.json')).open('xb') as out:
        out.write(data)
    for r in report['runs']:
        cross=r['intervals'].get('first_cross',{})
        print(r['label'],'ready',r['headline']['ready_ms'],'cross',cross.get('elapsed_us'),
              'direct_us',{key:value['direct_us']['median'] for key,value in r['totals'].items()},
              'peak_mib',r['headline']['max_private_mib'],'sample_skew',r['max_process_sample_skew_us'])
    print(name,sha(data),'input_delta',report['input_delta'])


if __name__=='__main__':
    main(sys.argv[1],sys.argv[2:])
