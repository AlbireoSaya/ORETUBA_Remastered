"""Raw window-level checks for the final voice, eye and body captures."""
from evidence import *
from measure import roi

def actors():
    idx=read(SRC/'motion/catalog/index.json')['portraits']
    assert len(idx)==1667 and all(x['eligible'] for x in idx)
    return {r['id']:r for r in idx}

def mouths(name):
    d=U/name
    now=roi(name)
    base=roi('set05')
    recalibrated=roi('set06b')
    assert len(recalibrated)==28
    old=base|recalibrated
    rows=actors()
    assert list(old)==list(now)==list(rows)
    actual=read(d/'result.json')['after']
    details=read(d/'probe.json')['details']['visibility']
    assert not details['mute_different']
    assert details['speech']==actual['motion/faces/speech.json']==sha(COMBO/'motion/faces/speech.json')
    profile=read(COMBO/'motion/faces/speech.json')
    voices=read(COMBO/'motion/voices/index.json')
    assert len(profile)==1663 and len(voices)==34
    silent,hidden,visible=[],[],[]
    differences={}
    for r in lines(d/'mouth.jsonl'):
        k=r['id']
        ref=rows[k]
        speak=ref['actor_id'] in voices
        assert r['mode']=='panel' and r['actor']==ref['actor_id'] and r['voice']==speak
        assert r['available']==(k in profile)
        audible=speak and r['available']
        assert now[k]['mute']==now[k]['end']
        for phase,q in [('rest',0),('weak',.25),('half',.5),('peak',1)]:
            state=r['states'][phase]
            assert state['speech']==1 and state['q']==q and state['mouth']==(q if audible else 0)
            assert state['voice']==speak and not state['orig']
        if audible:
            assert now[k]['rest']!=now[k]['peak'],k
            visible.append(k)
        else:
            assert len({now[k][q] for q in ['mute','end','rest','weak','half','peak']})==1,k
            (hidden if speak else silent).append(k)
        if old[k]!=now[k]:
            differences[k]=[q for q in now[k] if old[k][q]!=now[k][q]]
    assert len(visible)==1653 and len(silent)==10 and len(hidden)==4
    assert set(details['rest_equal'])==set(hidden+silent) and set(rows)-set(profile)==set(hidden)
    return dict(tag=name,table=details['speech'],images=len(now),frames=len(now)*7,
        subjects=len({q['actor_id']for q in rows.values()}),visible=len(visible),
        no_audio=silent,unseen=hidden,muted_equal=len(now),rest_to_peak_equal=details['rest_equal'],
        original_to_peak_equal=len(details['peak_equal']),source_anchors=details['index'],rgb=details['rgb'],
        comparison=['set05','set06b'],differences=differences)

def eyes(name,blink=False,course=None):
    d=U/name
    p=read(d/'probe.json')['details']['naturaleyes' if blink else 'landmarks']
    selected=read(d/'target.json') if (d/'target.json').exists() else list(actors())
    if blink:
        assert len(selected)==len(set(selected))
        if course is not None:
            roster=U/'selections'
            ticket=read(roster/'all-eyes.inputs.json')['courses'][course]
            assert ticket['count']==len(selected)=={'blinkfinal':16,'blinkextra':169,'blinkcourse01':450,'blinkcourse02':348}[course]
            assert sha(d/'target.json')==ticket['sha256']==sha(roster/(course+'.json'))
            assert ticket['inputs']==sha(roster/(course+'.inputs.json'))
        elif name.startswith(('blinkwide','blinksweep')) or name=='blinkpatch04':
            assert 0<len(selected)<=1667 and sha(d/'target.json')==sha(U/'selections'/(name+'.json'))
        else:assert len(selected)==16
    rows=actors()
    phases=[n/60 for n in range(46,76)] if blink else [.52,.85,.925,1.8,3.7,5.5]
    if name.startswith('blinksweep'):phases=[n/60 for n in (52,64,65,66)]
    assert p['ok'] and not p['failures'] and p['marks']==sha(d/'landmarks.jsonl')
    assert len(phases)==len(p['phases']) and all(abs(a-b)<1.e-8 for a,b in zip(phases,p['phases']))
    assert len(selected)==len(set(selected))==p['count']
    sequence=0
    count=0
    files={}
    status=Counter()
    blinked=[]
    with (d/'landmarks.jsonl').open(encoding='utf8') as log,(d/'eyes.rgb').open('rb') as rgb:
        for k in selected:
            ref=rows[k]
            samples=[]
            for phase in phases:
                r=json.loads(next(log))
                sequence+=1
                z=r['eyes']
                assert k==r['id']==z['id'] and z['ok'] and z['ready'] and r['ready']
                assert abs(phase-r['t'])<1.e-8
                assert r['sha256']==z['sha256']==ref.get('sha256','')
                assert r['recipe_id']==z['recipe_id']==ref.get('recipe_id','')
                assert r['parts']==z['parts']==[a['sha256'] for a in ref.get('parts',[])]
                if not blink:assert r['body']['ok']
                if phase<5 or r.get('png'):
                    assert z['available'] and z['bytes']==z['w']*z['h']*3>0 and rgb.tell()==z['offset']
                    buf=rgb.read(z['bytes'])
                    assert len(buf)==z['bytes']
                    samples.append(z['blink'])
                    count+=1
                else:assert z['offset']==-1 and z['bytes']==0 and z['reason']=='info_only'
                if r.get('png'):
                    f=r['png']
                    assert f not in files and (d/f).resolve().parent==d
                    files[f]=sha(d/f)
            status[r['face'].get('fringe_status','unreported')]+=1
            if min(samples)<.01 and max(samples)>.99:blinked.append(k)
        assert not log.read().strip() and not rgb.read(1)
    assert files==p['saved'] and p['gpu_frames']==count
    actual=read(d/'actual.json')
    if 'coverage' in actual['case'].split(','):
        code=SD/'inspection/body/coverage.gd'
        assert sha(code)==actual['helpers']['inspection/body/coverage.gd']
        text=code.read_text('utf8')
        wants=json.loads(text[text.index('{'):text.index('}')+1])
        assert len(wants)==318 and sum(map(len,wants.values()))==580
        assert set(files)=={'body-'+k.split(':')[1]+'-'+str(t)+'.png'for k,v in wants.items()for t in v if k in selected}
    return dict(tag=name,items=len(selected),gpu=count,phases=p['phases'],records=sequence,subjects=len({rows[k]['actor_id'] for k in selected}),
        selection=sha(d/'target.json') if (d/'target.json').exists() else None,
        saved=len(files),blinking_value_range=len(blinked),fringe_status=dict(status),marks=p['marks'],rgb=sha(d/'eyes.rgb'),
        notes='Blink timing is not a claim about whether the underlying art admits eyelid movement.')
if __name__=='__main__':
    kind,name=sys.argv[1:3]
    assert kind in ('mouths','eyes','blink')
    result=mouths(name) if kind=='mouths' else eyes(name,kind=='blink')
    persist(name+'-matrix',result)
    print({k:v for k,v in result.items() if k not in ['differences','phases']},'changed',len(result.get('differences',{})))
