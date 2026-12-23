"""Read all 30 natural ticks per portrait and build the 4-tick index by reference, without recaptures."""
from measure import *
from matrix import eyes
from contextlib import ExitStack
from overlay import project_source
import re,hashlib,json

ROSTER=U/'selections'
FROZEN='529be55e2f9911ab78e3455d0208ee27ee2297f8168be0e49489dfda3df73569'
ORIGINAL='0048ce885822bacdfd71ef782cfce34030d4b5678390f94f994881e61ac06814'
KUR_NINE='9b8e3f31bd78b124c74b2d12879ea149d06791ccda7527bda7eed2bb90750668'
CONTROL='portrait:aki01k'
TICKS=[52,64,65,66]

def emit(file,data):
    if not file.exists():dump(file,data)
    assert read(file)==data,file
    return sha(file)
def labels(extended=False):
    roster=ROSTER/'all-eyes.json'
    old=ROSTER/'blinksweep01.json'
    assert sha(roster)==FROZEN and sha(old)==ORIGINAL
    items=read(roster)['labels']
    ids=[]
    for key,spec in items.items():
        path=ROSTER/(key+'.json')
        assert sha(path)==spec['sha256'] and len(read(path))==spec['count']
        ids.extend(read(path))
    assert len(ids)==len(set(ids))==974 and set(ids)==set(read(old))|{CONTROL}
    if extended:
        path=ROSTER/'blinkkur.json'
        assert sha(path)==KUR_NINE and len(read(path))==len(set(read(path)))==9
        assert set(ids).isdisjoint(read(path))
        items['blinkkur']={'count':9,'sha256':KUR_NINE}
    return items
COURSES={'blinkfinal':['blinkfinal'],'blinkextra':['blinkextra'],
         'blinkcourse01':[f'blinkall{i:02d}' for i in range(1,5)],
         'blinkcourse02':['blinkall05','blinkall06','blinkall07','blinkkur']}
def courses(original,pins,stamp):
    assert set(name for group in COURSES.values() for name in group)==set(original)
    results={}
    all_ids=[]
    for label,group in COURSES.items():
        order=[]
        segments=[]
        for name in group:
            ids=read(ROSTER/(name+'.json'))
            segments.append(dict(name=name,id0=len(order),line0=30*len(order),**original[name]))
            order.extend(ids)
        selection=emit(ROSTER/(label+'.json'),order)
        ticket=emit(ROSTER/(label+'.inputs.json'),dict(stamp,selection=selection))
        if label in pins:assert pins[label]==ticket
        results[label]=dict(count=len(order),sha256=selection,inputs=ticket,segments=segments)
        all_ids.extend(order)
    assert [x['count'] for x in results.values()]==[16,169,450,348]
    survey=U.parent/'renderer/eyes/full01-selection.json'
    assert sha(survey)=='8ffcb939be5b45535def894cd1b07453852c7aca6265a0535c66b97a0c1b85bd'
    assert len(set(all_ids))==983 and sorted(all_ids)==sorted(read(survey))
    return results
def lock(extended=False):
    from overlay import COMBO
    actual=project_source(COMBO)
    assert len(actual)==345 and actual['motion/faces/speech.json']=='8b4c52392c06159e787c05443cee7e1b0fdb2f7d1fc6e18ebcc9f881036bdbdd'
    stamp={'viewer':sha(SD/'tests/landmarks.gd'),'eyes':sha(SD/'inspection/eyes/inspector.gd'),'source':actual,'frames':30}
    pins={}
    for key,spec in labels(extended).items():
        pins[key]=emit(ROSTER/(key+'.inputs.json'),dict(stamp,selection=spec['sha256']))
    receipt=dict(frames=30,basis=FROZEN,includes_kur=extended,signed=pins)
    if extended:receipt['courses']=courses(labels(True),pins,stamp)
    return emit(ROSTER/'all-eyes.inputs.json',receipt)
def streams(d):
    with (d/'landmarks.jsonl').open(encoding='utf8') as stream:
        for i,line in enumerate(stream):yield i,json.loads(line)
def confirm(name,label=None):
    label=label or name
    d=U/label
    record=read(ROSTER/(name+'.inputs.json'))
    assert sha(d/'target.json')==record['selection']
    receipt=read(d/'result.json')
    assert receipt['terminal']['returncode']==0 and receipt['terminal']['cleanup_ok'] and not receipt['errors']
    assert receipt['source_unchanged'] and receipt['after']==record['source']
    helpers=read(d/'actual.json')['helpers']
    assert helpers['tests/landmarks.gd']==record['viewer'] and helpers['inspection/eyes/inspector.gd']==record['eyes']
    result=eyes(label,True,course=name if name in COURSES and (ROSTER/'all-eyes.inputs.json').exists() and 'courses' in read(ROSTER/'all-eyes.inputs.json') else None)
    assert result['gpu']==result['items']*30
    persist(label+'-matrix',result)
    return result

def read_frame(f,row):
    v=row['eyes']
    assert v['ok'] and row['ready'] and v['bytes']==3*v['w']*v['h'] and v['bytes']>0
    f.seek(v['offset'])
    data=f.read(v['bytes'])
    assert len(data)==v['bytes']
    return data
def assemble(parent='parts04',extended=False,candidate='blinksweep01',aliases=None):
    aliases=aliases or {}
    master=U/parent
    signed=read(ROSTER/'all-eyes.inputs.json')
    assert signed['basis']==FROZEN and signed['includes_kur']==extended
    final=read(master/'result.json')
    master_args=read(master/'actual.json')
    assert final['source_unchanged'] and not final['errors'] and 'packed' in master_args['case']
    master_pack=read(master/'pack-read.json')['sha256']
    enabled={}
    for _,row in streams(master):
        if abs(row['t']-.85)<1e-8 and row['eyes']['blink_eyes']>0:
            assert row['id'] not in enabled
            enabled[row['id']]=row
    assert len(enabled)==973+9*int(extended)
    expected=labels(extended)
    assert set(expected)==set(signed['signed'])
    if signed.get('courses'):
        for name,pin in signed['signed'].items():
            assert sha(ROSTER/(name+'.inputs.json'))==pin
        stamp=read(ROSTER/'blinkfinal.inputs.json')
        del stamp['selection']
        assert courses(expected,signed['signed'],stamp)==signed['courses']
        expected=signed['courses']
    index=dict(frames=TICKS,source={},items=[],master=parent,reused=list(enabled),same_t0850={})
    items={}
    compared={}
    with (master/'eyes.rgb').open('rb') as mf:
        for name,spec in expected.items():
            pin=spec['inputs'] if 'inputs' in spec else signed['signed'][name]
            assert sha(ROSTER/(name+'.inputs.json'))==pin
            tag=aliases.get(name,name)
            assert re.fullmatch('[a-z0-9_-]+',tag)
            d=U/tag
            result=read(d/'result.json')
            args=read(d/'actual.json')
            assert result['after']==final['after'] and args['assets']==master_args['assets']
            if 'packed' in args['case']:assert read(d/'pack-read.json')['sha256']==master_pack
            check=confirm(name,tag)
            source={k:sha(d/(k+'.json')) for k in ('actual','launch','result')}
            source.update(marks=sha(d/'landmarks.jsonl'),rgb=sha(d/'eyes.rgb'))
            assert tag not in index['source']
            index['source'][tag]=source
            sequence=read(d/'target.json')
            observed=0
            with (d/'eyes.rgb').open('rb') as f:
                for n,row in streams(d):
                    key=row['id']
                    assert key==sequence[n//30]
                    t=n%30+46
                    v=row['eyes']
                    assert abs(row['t']-t/60)<1e-8 and v['ok'] and row['ready']
                    if key==CONTROL:
                        assert v['blink_eyes']==0
                        continue
                    ref=enabled[key]
                    assert v['blink_eyes']>0 and all(row[k]==ref[k] for k in ('parts','recipe_id','sha256','size'))
                    if t==51:
                        assert key not in index['same_t0850']
                        data=read_frame(f,row)
                        assert ref['eyes']['roi']==v['roi'] and data==read_frame(mf,ref)
                        index['same_t0850'][key]=hashlib.sha256(data).hexdigest()
                    if t in TICKS:
                        item=items.setdefault(key,dict(id=key,tag=tag,rows=[]))
                        assert item['tag']==tag
                        item['rows'].append([t,n,v['offset'],v['bytes']])
                        observed+=1
            assert observed==(spec['count']-int(CONTROL in sequence))*4
            compared[tag]=observed

    assert set(items)==set(enabled)==set(index['same_t0850'])
    index['items']=[items[k] for k in enabled]
    assert all([p[0] for p in entry['rows']]==TICKS for entry in index['items'])
    old=U/candidate
    assert sha(old/'target.json')==ORIGINAL
    changes={}
    seen=set()
    with ExitStack() as stack:
        streams_by_tag={tag:stack.enter_context((U/tag/'eyes.rgb').open('rb')) for tag in index['source']}
        with (old/'eyes.rgb').open('rb') as previous:
            for n,row in streams(old):
                k=row['id']
                t=round(60*row['t'])
                assert t in TICKS and (k,t) not in seen
                seen.add((k,t))
                item=items[k]
                sample=streams_by_tag[item['tag']]
                tick,line0,offset,length=item['rows'][TICKS.index(t)]
                sample.seek(offset)
                data=sample.read(length)
                assert len(data)==length
                if data!=read_frame(previous,row):changes.setdefault(k,[]).append(t)
    assert len(seen)==973*4
    link=master/'intermediate'/'index.json'
    link.parent.mkdir(exist_ok=True)
    pin=emit(link,index)
    details=dict(master=parent,index=pin,reused=len(enabled),fresh=0,count=len(enabled)*4,source=candidate,differences=changes,masters=index['source'],comparisons=compared,baseline=len(seen),same_t0850=len(index['same_t0850']))
    persist(parent+'-intermediate',details)
    return details
if __name__=='__main__':
    action,name,*args=sys.argv[1:]
    if action=='lock':
        assert name in ('original','kur')
        print(lock(name=='kur'))
    elif action=='verify':confirm(name,args[0]if args else None)
    elif action=='assemble':
        book=read(ROSTER/'all-eyes.inputs.json')
        print(assemble(name,book['includes_kur'])['index'])
    else:raise ValueError(action)


