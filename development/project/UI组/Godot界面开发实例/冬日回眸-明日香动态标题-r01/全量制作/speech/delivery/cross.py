"""Observe frame-level changes with preserved inputs. No resampling or screenshot edits."""
from evidence import *
from PIL import Image

def read_pair(first,second,kind):
    d0,d1=U/first,U/second
    x0,x1=[read(d/'result.json')['after'] for d in (d0,d1)]
    delta={k:(x0.get(k),x1.get(k)) for k in sorted(set(x0)|set(x1)) if x0.get(k)!=x1.get(k)}
    records=[read(d/'probe.json')['details'][kind] for d in (d0,d1)]
    assert read(d0/'actual.json')['helpers']['inspection/body/'+kind+'.gd']==read(d1/'actual.json')['helpers']['inspection/body/'+kind+'.gd']
    for d,r in zip((d0,d1),records):
        assert r['ok'] and not r['failures'] and not r['errors']
        for f,h in r['saved'].items():
            assert (d/f).resolve().parent==d and sha(d/f)==h
    return records,{'changed_inputs':delta,'before':run(first,{kind}),'after':run(second,{kind})}

def symbols(first,second):
    (a,b),report=read_pair(first,second,'symbols')
    assert set(report['changed_inputs'])<={'motion/actors/slot.gd','motion/actors/display.gdshader'}
    assert a['tests']==b['tests'] and len(b['tests'])==61
    assert len(a['states'])==len(b['states'])==len(a['saved'])==len(b['saved'])==854
    assert all(x[:4]==y[:4] for x,y in zip(a['states'],b['states']))
    stages={r['states'][i][1] for r in (a,b) for i in range(14)}
    assert len(stages)==14
    counts=Counter()
    changed={}
    for group in b['tests']:
        for row in (a,b):
            states={x[1]:x[4] for x in row['states']if x[0]==group}
            assert set(states)==stages
            assert states['a']==states['r230'] and states['b']==states['f230']
        diff=[s for s in sorted(stages)if a['saved']['symbol-'+group+'-'+s+'.png']!=b['saved']['symbol-'+group+'-'+s+'.png']]
        if diff:
            if (first,second)==('symbols02','symbols03') and group in ('ctrl3','ctrl4'):
                assert all(who.startswith('yuu02') for who in b['tests'][group][:2])
                expected={'ctrl3':['b','f000','f114','f115','f116','f230','rback'],
                          'ctrl4':['a','fback','r000','r114','r115','r116','r230']}
                assert diff==expected[group]
            else:assert not set(diff)&{'a','b','f230','r230'}
            changed[group]=diff
            counts.update(diff)
    if (first,second)==('symbols02','symbols03'):
        assert set(changed)=={'36','37','38','43','ctrl3','ctrl4'}
        assert all(len(changed[k])==10 for k in ['36','37','38','43'])
        report['changed_controls']='YUU02 head outline validated separately in arch01'
    report.update(groups=len(b['tests']),samples=len(b['states']),changed=changed,counts=dict(counts))
    return report

def arch(first,second):
    (x,y),report=read_pair(first,second,'arch')
    assert set(report['changed_inputs'])=={'motion/actors/slot.gd'}
    a,b=x['frames'],y['frames']
    assert len(a)==len(b)==320 and a.keys()==b.keys()
    changes=[]
    for k,r in a.items():
        if r==b[k]:continue
        assert {f for f in r if r[f]!=b[k][f]}<={'rgb','top'},k
        assert r['rest']==b[k]['rest'] and r['id'].startswith('yuu02')
        changes.append(k)
    report.update(samples=len(a),changed=changes,outside=0,saved=len(y['saved']))
    return report

def sequences(label,expected=None):
    d=U/label
    ticket=run(label,{'event','filtered'})
    critical='critical-event' in ticket['cases'].split(',')
    p=read(d/'probe.json')['details']['event']
    assert p['ok'] and not p['failures'] and sha(d/'event.jsonl')==p['manifest']
    catalog=read(SRC/'motion/catalog/index.json')['cg']
    stream=lines(d/'event.jsonl')
    assert p['count']==len(stream)==len(p['accepted'])
    files=set()
    accepted=[]
    people={}
    reference=[]
    for entry in stream:
        n=entry['n']
        accepted.append(n)
        assert catalog[n-1]['id']==entry['id'] and not entry['failures'] and entry['exit_rgb']==p['blank']
        if not entry['film']:reference.append(entry['id'])
        for clip in entry['film']:
            samples=clip['samples']
            if critical:
                ticks=tuple(expected or (7,8,17))
                assert tuple(r['tick'] for r in samples)==ticks
                assert len(ticks)==len(set(ticks)) and ticks==tuple(sorted(ticks)) and all(0<=n<30 for n in ticks)
                for r in samples:
                    if r['tick'] in (7,8,17):assert .70<=r['closure']<=.95
                    elif r['tick'] in (6,18):assert .50<=r['closure']<=.78
                    else:assert 0<=r['closure']<=1
            else:
                assert expected is None
                assert len(samples)==30 and max(r['closure']for r in samples)==1 and min(r['closure']for r in samples)==0
            for i,shot in enumerate(samples):
                frame=ticks[i] if critical else i
                assert frame==shot['tick'] and shot['n']==n and shot['person']==clip['person']
                assert abs(shot['t']-samples[0]['t']-(frame-samples[0]['tick'])/60)<1e-7
                name=shot['file']
                assert name not in files and (d/name).resolve().parent==d and sha(d/name)==shot['png']
                files.add(name)
                with Image.open(d/name) as im:
                    assert im.size==tuple(shot['rect'][2:]) and im.mode=='RGB'
                    assert hashlib.sha256(im.tobytes()).hexdigest()==shot['rgb']
            people.setdefault(entry['id'],[]).append(clip['person'])
    assert p['accepted']==accepted and len(files)==p['shots'] and {f.name for f in d.glob('*.png')}==files
    return {'receipt':ticket,'sequences':people,'reference':reference,'windows':len(files),'fps':60}
if __name__=='__main__':
    fn={'arch':arch,'symbols':symbols,'sequences':sequences}[sys.argv[1]]
    result=fn(*sys.argv[2:])
    print({k:(len(v) if isinstance(v,(list,dict)) else v) for k,v in result.items()})
    persist(sys.argv[-1]+'-cross',result)

