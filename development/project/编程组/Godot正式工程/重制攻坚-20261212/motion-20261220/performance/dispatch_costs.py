"""Extract nested dispatch measurements, keeping parent and child timers separate."""
from __future__ import annotations
import json, re, statistics, sys
from collections import defaultdict
from diagnose import HERE, I, sha

CASES=['diag01-pair','diag02-pair']+['stream%02d-pair'%n for n in range(1,6)]
NAMES={
    'advance': ['session._pump','session._seek','session.advance','store.next_reference','store.step_at',
                'approx.apply','approx.resolve','dispatch.emit','action.complete','action.present_next','execute.ot.stage_approx',
                'ot_approx_transition_adapter._compose','host.115772.transition','dispatch.line','texture_for','line.layout','line.voice'],
    'load': ['history.prepare_history','history._live_bookmark','store._read_object','store._validate_scene','store.load_scene',
             'session._load_target_scene','session.validate_snapshot','session.restore','session._slot_copy','session._project_for_slot',
             'session.with_slot_projection','preflight_ot_selection','_verified','exact_requests_at','selection','texture_for'],
    'preflight': ['group_join','group_failed','hint_order','raster_reservation','worker_upload','preflight_ot_selection','_verified',
                  '_image','texture_for','_composed','exact_requests_at','session._seek'],
}


def packets(data):
    old={}
    for name,t,frame,event in data['events']:
        if name!='diagnostic':
            continue
        delta={}
        for group,report in event['peek'].items():
            for fn,meter in report.items():
                key=group+'.'+fn
                before=old.get(key,{})
                row={k:meter[k]-before.get(k,0) for k in ('count','us','units')}
                old[key]=meter
                if row['count']:
                    assert row['count']>0 and row['us']>=0
                    key=key.removeprefix('pictures.').removeprefix('unified_picture_store.')
                    assert key not in delta
                    delta[key]=row
        yield event['tag'],event['at'],delta


def inspect(label):
    assert re.fullmatch('[a-z0-9][a-z0-9-]{1,50}',label)
    folder=I/'metrics'/label
    raw=(folder/'timing.json').read_bytes()
    data=json.loads(raw)
    receipt=json.loads((folder/'verdict.json').read_bytes())
    launch=json.loads((folder/'launch.json').read_bytes())
    assert data['level']=='trace' and data['ok'] and receipt['ok'] and receipt['errors']==0
    assert data['case'] in ('pair','trip') and all(r['verified'] for r in data['runs'])
    grouped={k:defaultdict(list) for k in NAMES}
    seen=defaultdict(int)
    for tag,line,readings in packets(data):
        if tag.startswith('line:') and line=='s01_02a.sob/line-942':
            window='advance'
        elif tag in ('load','api_load'):
            window='load'
        elif tag in ('first','before_api_save') and readings.get('preflight_ot_selection',{}).get('count',0)>=100:
            window='preflight'
        else:
            continue
        seen[window]+=1
        for key in NAMES[window]:
            if key in readings:
                grouped[window][key].append(readings[key])
    if data['case']=='pair':
        assert seen['advance']==seen['load']==launch['loops']
    result={'pck':launch['sha256'],'probe':launch['probe'],'timing':sha(raw),'windows':dict(seen)}
    for key,labels in grouped.items():
        result[key]={fn:{'n':len(rows),'count':[r['count'] for r in rows],'us':[r['us'] for r in rows],
                              'units':[r['units'] for r in rows],'median_us':statistics.median(r['us'] for r in rows)}
                      for fn,rows in labels.items()}
    return result


if __name__=='__main__':
    name,*labels=sys.argv[1:]
    assert __debug__ and re.fullmatch(r'dispatch[0-9]+',name)
    results={label:inspect(label) for label in labels or CASES}
    data=(json.dumps(results,indent=2,ensure_ascii=False)+'\n').encode('utf8')
    with (HERE/(name+'.json')).open('xb') as dst:
        dst.write(data)
    for label,row in results.items():
        print(label,row['windows'])
    print(name,sha(data))
