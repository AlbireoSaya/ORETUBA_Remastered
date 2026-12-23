"""Pair one authorized 08 / 08+05c comparison after logical checks.
Logs and timing only. State and timing differences remain visible in the report.
"""
from __future__ import annotations
from bisect import bisect_right
import json,re,sys,statistics
from diagnose import HERE,I,sha
from phase_costs import inspect,compare
from rolling05c import PARENT_PIN, PARENT, PCK, DELTA, RESOURCE, RESOURCE_PIN, encode,fixed
from verify_rolling05c import verify, MASK, SEAT

def inspect_run(label,pack,signature,change):
    current=inspect(label)
    folder=I/'metrics'/label
    def read(name):return json.loads(fixed(folder/name,current['evidence'][name]))
    t=read('timing.json');s=read('summary.json');a=read('launch.json');seat=read('seat.json')
    assert a['delta']==change and a['sha256']==current['pck']==signature
    assert a['probe']=='d56e51c606a6fca4dcdf4ac3a93f3f36c92efe0da734c4e541d1b76ebde8e4cd'
    assert a['runner']=='4d5c2afe7c21608e9d96d086d23d1dc37591b821961398185ea57e66360fc6b1'
    assert a['seat']==SEAT and a['case']=='trip' and a['level']=='full' and a['low']
    assert not any(a.get(k) for k in ['sync_ui','variant','warm_from','motion_quality'])
    assert (folder/'host/Wingless.pck').samefile(pack) and (folder/'host'/RESOURCE.name).samefile(RESOURCE)
    assert a['binaries'][RESOURCE.name]==RESOURCE_PIN
    assert s['affinity'][0]['effective']==[0,6] and seat['terminal']['cleanup_ok']
    assert t['pid']==seat['terminal']['pid'] and seat['terminal']['returncode']==0
    assert not any(e[0]=='diagnostic' for e in t['events']) and not t['failures']
    lines=t['lines'];positions=[r['t'] for r in lines]
    points=[[e[3]['at'],e[3]['history']] for e in t['events'] if e[0]=='point']
    ops=[[r['op'],r.get('from'),r['to'],r['verified']] for r in t['runs']]
    left=next(row['t'] for row in lines if row['at']=='s01_01a.sob/line-115')
    right=next(row['t'] for row in lines if row['at']=='s01_02a.sob/line-10')
    first=positions[0];land=next(e[1] for e in t['events'] if e[0]=='point')
    cad=next(e for e in t['events'] if e[0]=='cadence')
    fixed_end=cad[1];fixed_begin=fixed_end-sum(cad[3]['intervals'])
    offset=round(s['startup_ms']['full_menu']*1000-t['marks']['full_menu'])
    last=round(seat['samples'][-1][0]*1e6)-offset
    peak,current_start,current_end=max((y[0]-x[0],x[0],y[0]) for x,y in zip(t['frames'],t['frames'][1:]) if left<=x[0] and y[0]<=right)
    assert peak==current['intervals']['first_cross']['elapsed_us']
    ticks=[-offset,first,left,current_start,current_end,right,land,fixed_begin,fixed_end,last]
    assert ticks==sorted(ticks)
    section=['to_first','first_to_115','cross_before','peak','cross_after','to_first_point','points_and_api','fixed_draws','exit_tail']
    values={k:(end-start)/1000 for k,start,end in zip(section,ticks,ticks[1:])}
    assert len(cad[3]['intervals'])==48
    over=[]
    for x,y in zip(t['frames'],t['frames'][1:]):
        if x[1]==y[1]=='r10_advance' and y[0]-x[0]>100000:
            idx=bisect_right(positions,x[0])-1
            over.append([lines[idx]['at'] if idx>=0 else None,x[0],(y[0]-x[0])/1000])
    frame=s['frame_ms'];adv=frame['r10_advance']
    return current,{'run':label,'points':points,'ops':ops,'line_count':len(lines),
       'sections_ms':values,'over_100ms_after_preceding_line':over,'body':s['config']['body'],
       'totals':{'ready_ms':s['headline']['ready_ms'],'first_ms':s['headline']['line_ms'],'last_ms':(last+offset)/1000,
           'from_first_ms':(last-first)/1000,'cross_ms':(right-left)/1000,'peak_ms':peak/1000,
           'peak_cpu_ms':current['intervals']['first_cross']['cpu_ms'],'private_mib':s['headline']['max_private_mib'],
           'rss_mib':s['headline']['max_rss_mib'],'boot_p50_ms':frame['boot']['p50'],'post_p50_ms':s['cadence95']['p50'],
           'body_p50_ms':adv['p50'],'body_p95_ms':adv['p95'],'count_over100':adv['over_100ms'],
           **{k+'_mean_ms':v['direct_us']['mean']/1000 for k,v in current['totals'].items() if 'direct_us' in v}},
       'input_digests':current['inputs'],'evidence':current['evidence'],'max_process_sample_skew_us':current['max_process_sample_skew_us']}

def main(name,logic):
    assert re.fullmatch('rollingpair[0-9]+',name)
    proof=verify(logic)
    left,before=inspect_run('roll05-trip',PARENT/'Wingless.pck',PARENT_PIN,DELTA)
    right,after=inspect_run('roll06-trip',PCK,MASK,'dd0ac7a9afb5942b913ec37affce0cb84e96c5d08ed275281aa1ade8b3d85359')
    comparison=compare([left,right])
    same={k:before[k]==after[k] and len(before[k])==length for k,length in [('points',9),('ops',6)]}
    same['line_count']=before['line_count']==after['line_count']==86
    def change(section):
        return {k:round(after[section][k]-v,4) for k,v in before[section].items()}
    delta=change('sections_ms')
    totals=change('totals')
    assert round(sum(delta.values()),3)==totals['last_ms']
    assert round(sum(delta[k] for k in ['cross_before','peak','cross_after']),3)==totals['cross_ms']
    result={'logic':sha(encode(proof)),'input_delta':comparison['input_delta'],'alignment':same,
        'strictly_matched_inputs':comparison['same_inputs'] and all(same.values()),
        'summary_delta':totals,'parts_delta':delta,'runs':[before,after]}
    raw=encode(result)
    with (HERE/(name+'.json')).open('xb') as file:file.write(raw)
    print(name,sha(raw),result['strictly_matched_inputs'],comparison['input_delta'],same)
    print(totals,delta)

if __name__=='__main__':
    main(*sys.argv[1:])
