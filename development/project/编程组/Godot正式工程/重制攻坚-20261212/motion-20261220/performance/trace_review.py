"""Extract aggregate, phase-local costs only. Overlapping clocks are never added."""
import hashlib, json, re, sys
from diagnose import HERE, I


def inspect(label):
    assert re.fullmatch('[a-z0-9][a-z0-9-]*',label)
    root = I/'metrics'/label
    receipt = json.loads((root/'verdict.json').read_bytes())
    assert receipt['ok'] and receipt['errors']==0
    digest = hashlib.sha256((root/'timing.json').read_bytes()).hexdigest()
    data = json.loads((root/'timing.json').read_bytes())
    launch = json.loads((root/'launch.json').read_bytes())
    assert data['ok'] and data['case'] == 'trip'
    assert all(r['verified'] for r in data['runs'])
    report = {'label':label,'sha256':launch['sha256'],'proof_sha256':digest,'probe':launch['probe'],
              'low':launch['low'],'level':data['level'],'nested_us':[]}
    prev = {}
    for name, t, frame, item in data['events']:
        if name != 'diagnostic':
            continue
        outputs = {}
        for sub, packet in item.get('peek',{}).items():
            for fn, meter in packet.items():
                key = f'{sub}.{fn}'
                old = prev.get(key,{})
                change = {k: meter[k]-old.get(k,0) for k in ('count','us','units')}
                if change['count'] or change['us']:
                    outputs[key] = change
                prev[key]=meter
        report['nested_us'].append({'tag':item['tag'],'frame':frame,'at':item['at'],'delta':outputs})
    report['operations'] = [{k:item.get(k) for k in ('op','direct_us','from','to')} for item in data['runs']]
    frame_pairs = list(zip(data['frames'],data['frames'][1:]))
    assert any(row['at']=='s01_01a.sob/line-115' for row in data['lines'])
    start = next(row['t'] for row in data['lines'] if row['at']=='s01_01a.sob/line-115')
    end = next(row['t'] for row in data['lines'] if row['at']=='s01_02a.sob/line-10')
    gap,a,b = max((b[0]-a[0],a,b) for a,b in frame_pairs if start <= a[0] and b[0] <= end)
    report['cross']={'elapsed_us':end-start,'max_draw_gap_us':gap,'from_frame':a[3],'to_frame':b[3],
                     'observer_us':[a[2],b[2]],'before_us':a[0],'after_us':b[0]}
    sem = [[row.get(k) for k in ('at','history','actors','stage')] for row in data['lines']]
    report['line_mark_sha256'] = hashlib.sha256(json.dumps(sem,ensure_ascii=False).encode()).hexdigest()
    report['line_count']=len(sem)
    report['line_identity_sha256'] = hashlib.sha256(json.dumps([v[0] for v in sem]).encode()).hexdigest()
    report['peak_texture_bytes'] = max(row.get('textures_B',0) for row in data['samples'])
    samples = json.loads((root/'seat.json').read_bytes())['samples']
    report['peak_private_bytes'] = max(row[2] for row in samples)
    print(label,'cross',gap,'runs',[x['direct_us'] for x in report['operations']],'lines',len(sem),report['line_mark_sha256'][:12])
    for sample in report['nested_us']:
        print(sample['tag'], ', '.join('%s %d/%.1f'%(k.split('.')[-1],v['count'],v['us']/1000)
            for k,v in sample['delta'].items() if v['us']>=3000 or k.endswith(('step_at','next_reference','exact_requests_at','_image'))))
    return report


if __name__=='__main__':
    out, *runs = sys.argv[1:]
    assert re.fullmatch('traces[0-9]+',out) and runs
    docs = [inspect(label) for label in runs]
    raw = (json.dumps(docs,ensure_ascii=False,indent=2)+'\n').encode('utf8')
    with (HERE/(out+'.json')).open('xb') as f:
        f.write(raw)
    print('proof',hashlib.sha256(raw).hexdigest())
