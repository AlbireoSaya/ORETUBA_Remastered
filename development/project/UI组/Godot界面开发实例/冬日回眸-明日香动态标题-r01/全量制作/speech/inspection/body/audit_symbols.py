"""Compare actual two-direction symbol samples to pure endpoints. Reports never include image data."""
import json
import numpy as np
from PIL import Image
from collections import Counter
from measure import HERE,T,ROOT,sha,read,json_value
from audit_expression import differences
from symbol_bounds import OLD,ACTOR,DISPLAY,SPEC,table,tests
TRIAL=T/'speech/inspection/body'
LABELS=('symbols01','symbols02')
REFERENCE='30af4ee867dd877880a39935edc725fd55cd46a182cf3461ac2620212ab8f0b5'
PROBE='2f33f890ef3fe0fed1712e18090f5200e67800078780dac5003b0f513cc29327'


def valid(path,actor,paint):
    result=read(path/'result.json')
    launch=read(path/'launch.json')
    report=read(path/'probe.json')
    plan=read(path/'actual.json')
    term=result['terminal']
    assert term['returncode']==0 and not result['errors'] and term['desktop_mode']=='private'
    assert not term['timed_out'] and term['desktop_closed'] and term['cleanup_ok']
    assert report['window']==[1440,1080] and not report['errors'] and result['source_unchanged']
    assert result['after']==launch['before']
    assert plan['assets']=='71d82b586f758500b7b6f02e4d8e7ba9fc157e43a30020e8b9df0c9e876dcd84'
    assert plan['helpers']['inspection/body/symbols.gd']==sha(HERE/'symbols.gd')==PROBE
    assert result['after']['motion/actors/slot.gd']==actor
    assert result['after']['motion/actors/display.gdshader']==paint
    batch=report['details']['symbols']
    assert batch['ok'] and not batch['errors'] and not batch['failures']
    assert len(batch['tests'])==61 and len(batch['saved'])==len(batch['states'])==854
    return result['after'],batch


def check_files():
    assert sha(TRIAL/'symbol-plan.json')==REFERENCE
    spec=read(TRIAL/'symbol-plan.json')
    assert spec['inputs']['spec']==sha(SPEC)
    path=TRIAL/'face03'
    old=OLD/'slot.gd'
    current=path/'slot.gd'
    orig=OLD/'display.gdshader'
    paint=path/'display.gdshader'
    assert sha(old)==ACTOR and sha(orig)==DISPLAY
    assert sha(current)==spec['outputs']['slot.gd'] and sha(paint)==spec['outputs']['display.gdshader']
    a=old.read_text('utf8');b=current.read_text('utf8')
    # Only the drawing-bound details and their uniforms can differ.
    assert a.split('const DETAIL_BOUNDS')[0]==b.split('const DETAIL_BOUNDS')[0]
    assert a.split('var _prior_at_half')[1].split('\t# Both drawings')[0]==b.split('var _prior_at_half')[1].split('\t# A symbol can')[0]
    assert a.split('_paint.set_shader_parameter(&"prior_at_half"')[1]==b.split('_paint.set_shader_parameter(&"prior_at_half"')[1]
    a=orig.read_text('utf8');b=paint.read_text('utf8')
    assert a.split('uniform vec4 detail_box;')[0]==b.split('uniform vec4 detail_box;')[0]
    assert a.split('uniform bool prior_at_half')[1].split('if (detail_box.z')[0]==b.split('uniform bool prior_at_half')[1].split('if (detail_box.z')[0]
    assert a.split('if (d < 1.0)')[1]==b.split('if (d < 1.0)')[1]
    rows,mapping,cases,affected,groups=table()
    assert len(mapping)==spec['ids'] and len(affected)==spec['affected_pairs'] and max(v for a,b,v in affected)==spec['max_boxes']
    assert json.loads(json.dumps(tests(rows,mapping,cases,affected)))==spec['tests']
    return spec,sha(current),sha(paint)


def scan(label,stage,case,spec):
    a,b,x,y,w,h=stage['tests'][case]
    assert [a,b]==spec['tests'][case][:2]
    lookup=[r for r in stage['states']if r[0]==case]
    hash_rgb={r[1]:r[4] for r in lookup}
    assert len(hash_rgb)==14 and hash_rgb['a']==hash_rgb['r230'] and hash_rgb['b']==hash_rgb['f230']
    def image(step):
        name=f'symbol-{case}-{step}.png'
        path=ROOT/label/name
        assert sha(path)==stage['saved'][name]
        with Image.open(path)as v:
            assert v.size==(w,h)
            return np.asarray(v,dtype='i2')[:,:,:3]
    left=image('a');right=image('b')
    def delta(u,v):
        return np.abs(u-v).max(2)
    def metrics(old,dest):
        return [int(((delta(old,dest)>=48)&area).sum())]
    diff=delta(left,right)
    px,py=np.meshgrid((x+np.arange(w)+.5-380)*1440/1032,(y+np.arange(h)+.5-116)*1440/1032)
    area=np.zeros((h,w),dtype=bool)
    for l,t,r,d in spec['tests'][case][3]:
        # Trim the authored 9% feather of each half-extent. A narrow margin
        # around that rectangle is retained and reported independently.
        dx=(r-l)*.05;dy=(d-t)*.05
        area|=(px>=l+dx)&(px<r-dx)&(py>=t+dy)&(py<d-dy)
    strong=area&(diff>=48)
    records={}
    for direction,before,after in [('f',left,right),('r',right,left)]:
        for tag in ('000','114','115','back','116','230'):
            step=direction+tag
            current=image(step)
            if tag=='230':assert np.array_equal(current,after)
            previous=tag in ('000','114')
            goal=before if previous else after
            alt=after if previous else before
            a1=delta(current,goal);a2=delta(current,alt)
            wrong=strong&(a1>a2)
            mixed=strong&(np.minimum(a1,a2)*5>=diff)
            fringe=(~area)&(diff>=48)&(a1>a2)
            records[step]=[int(wrong.sum()),int(mixed.sum()),int(fringe.sum())]
    return dict(ids=[a,b],strong=int(strong.sum()),events=records)


def audit():
    spec,actor,paint=check_files()
    old,new=LABELS
    first,before=valid(ROOT/old,ACTOR,DISPLAY)
    second,after=valid(ROOT/new,actor,paint)
    changed=differences(first,second)
    assert changed==['motion/actors/display.gdshader','motion/actors/slot.gd'],changed
    assert before['tests']==after['tests'] and spec['tests'].keys()==before['tests'].keys()
    assert [r[:4] for r in before['states']]==[r[:4] for r in after['states']]
    counter=Counter()
    for a,b in zip(before['states'],after['states'],strict=True):
        same=a==b
        if a[1] in ('a','b','f230','r230'):
            assert same,(a,b)
            counter['equal_endpoints']+=1
        if a[0].startswith('ctrl'):
            assert same,(a,b)
            counter['untouched_controls']+=1
    stats={}
    for label,stage in [(old,before),(new,after)]:
        data={k:scan(label,stage,k,spec) for k in stage['tests']}
        steps={step:np.sum([v['events'][step]for k,v in data.items()if not k.startswith('ctrl')],axis=0)for step in data['01']['events']}
        stats[label]=dict(result=sha(ROOT/label/'result.json'),probe=sha(ROOT/label/'probe.json'),
                           measurements=data,steps=steps,
                           all_strong=sum(v['strong']for k,v in data.items()if not k.startswith('ctrl')))
    improved=[];other=[]
    for k in stage['tests']:
        a=stats[old]['measurements'][k];b=stats[new]['measurements'][k]
        assert a['strong']==b['strong']
        totals=lambda p:sum(v[0]for v in p['events'].values())
        if totals(a)>totals(b):improved.append(k)
        elif totals(a)<totals(b):other.append(k)
    return dict(versions=changed,controls=counter,entries=len(stage['tests']),clipping_checks=1708,
                affected_lookup=spec['ids'],eligible_pairs=spec['affected_pairs'],improved=sorted(improved),increased=sorted(other),
                metric='RGB max spread >=48 between pure references. [nearer unrequested endpoint, equally mixed within 20..80%, exterior nearer unrequested]. Exclude four controls from totals.',
                stats=stats)


if __name__=='__main__':
    if not __debug__:raise ValueError('Assertions required')
    print(json.dumps(audit(),ensure_ascii=False,default=json_value))
