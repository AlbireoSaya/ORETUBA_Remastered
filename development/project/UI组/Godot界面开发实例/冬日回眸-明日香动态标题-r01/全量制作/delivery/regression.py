"""Verify the post-sweep startup and prefetch additions independently of the full r1h scan."""
from checks import *
from collections import defaultdict
from delta import FIVE
from daily import analyze
from phases import compare
CANDIDATE='85f81648e0c77cb746a8bc16dabb79515761b5c26d57e23bb5a1bb2c1dfbc152'
DOCUMENT='af5a08610cac7a2eb68bf53f5c05467f82f6cc80bab2a14a69a7f39571af54aa'
INDEX='motion/catalog/index.json'
VOICE='motion/faces/voice.gd'
R1K='a8a3d19901eed7b570e6e3a73eb23cc6588f63b5dca98eacec834595847b1bc0'
R1L='44fdc325bb1fadbccad9b8f256ecd7df8a44dc7b4bc18ae8be149daee61eae33'
ORIGINAL=['scan01','scan02','scan03','scan04','subset02','glass05','cgscan01']

def plan():
    before=read(PHASE/'index.json')
    after=read(P/'catalog/phase03/index.json')
    assert after['portraits']==read(PROJ/INDEX)['portraits']
    people=after['portraits']
    assert before['portraits']==people
    assert [q['id'] for q in before['cg']]==[q['id'] for q in after['cg']]
    changes={b['id'] for a,b in zip(before['cg'],after['cg']) if a!=b}
    assert len(changes)==46
    for a,b in zip(before['cg'],after['cg']):
        assert {k:v for k,v in a.items() if k not in ('actor','aliases')}=={k:v for k,v in b.items() if k not in ('actor','aliases')}
    groups=defaultdict(list)
    ids=set()
    for row in people:groups[row['actor_id']].append(row)
    pairs={}
    def pose(q):return (q['camera'],q['outfit'],q['pose_id'])
    for who,group in groups.items():
        chosen=group[0]
        candidates=[r for r in group[1:] if r.get('file') and r['bytes']<=3*1024**2 and
                    r['size'][0]*r['size'][1]<=2560*1440 and r['id'] not in ('portrait:asu02','portrait:asu02j')]
        last=max(candidates,key=lambda r:(pose(r)!=pose(chosen),r['outfit']==chosen['outfit'],r['camera']==chosen['camera']))
        if who=='hiy':
            last=next(q for q in group if q['id']=='portrait:hiy05l')
        pairs[who]=[chosen['id'],last['id']]
        ids.update(pairs[who])
    ids.update(read(T/'glass05/recheck.json')['ids'])
    ids.update(set().union(*FIVE.values()))
    ids.update(r['id'] for r in people if r['id'].startswith('portrait:asu02'))
    pieces={}
    for r in people:
        if r.get('parts'):
            pieces.setdefault((r['actor_id'],tuple(r['size'])),r['id'])
    ids.update(pieces.values())
    added=set(read(T.parent/'cg/r5/trial.json'))
    originals={r['id'] for r in lines(T/'cgscan01/screen.jsonl') if r['mode']=='static'}
    assert len(added)==8 and len(originals)==6
    return dict(pairs=pairs,portraits=[q['id'] for q in people if q['id'] in ids],
        cg=[q['id'] for q in after['cg'] if q['id'] in changes|added|originals],
        labels=sorted(changes),static=sorted(originals),r5=sorted(added),components=sorted(pieces.values()))

def search_only(tags):
    prior=P/'catalog/phase03/index.json'
    patch=P/'catalog/phase03-search/index.json'
    assert sha(prior)=='d7243b1581bf62ad5e6eb79499fedada890eec0aea83d0ffba485bfa9bc9043a'
    assert sha(patch)=='8fa832d5cbce9fcd248abfebc0a2a3826dd838d93dbc951a5eb9285ec300c355'
    assert sha(PROJ/INDEX)==sha(patch)
    change={'cg:ai_37':['LR2001','巴尼D'],'cg:ai_39':['巴尼D'],'cg:asu62':['巴尼D']}
    original=read(prior)
    for row in original['cg']:row['aliases'].extend(change.get(row['id'],[]))
    assert original==read(patch)
    assert sha(P/'catalog/phase03-r6.json')=='74094e9712ef126a5e60349b5da862268e2e0245ccfb65269e677322bee655a1'
    current=guard.source()
    intermediate=read(T/'verify02/result.json')['after']
    assert intermediate[VOICE]==sha(P/'faces/history/r1k/voice.gd')==R1K
    assert current==intermediate|{VOICE:R1L}
    assert all(read(T/k/'result.json')['after']==current for k in ('clock01','clock02','verify03','export02'))
    versions={}
    for label in tags:
        raw=read(T/label/'result.json')['after']
        assert raw[INDEX]==sha(prior)
        assert raw|{INDEX:sha(patch)}==intermediate
        versions[label]=dict(inputs=hashlib.sha256(obj(raw)).hexdigest(),manifest=sha(T/label/'combined.json'))
    return dict(prior=sha(prior),latest=sha(patch),added=change,tests=versions,identical_files=len(current)-2,
        search_stage=sha(T/'verify02/combined.json'),playback_change={VOICE:[R1K,R1L]},
        final_source=hashlib.sha256(obj(current)).hexdigest(),artist=sha(P/'catalog/phase03-r6.json'))

def direct():
    # This receipt was sealed after the full run, including all replacement rows,
    # while its four actor sources and the last direct-CG capture were still live.
    source=T/'direct-r1h.json'
    assert sha(source)==DOCUMENT
    doc=read(source)
    assert set(doc['groups'])==set(ORIGINAL)
    raw={}
    for k in ORIGINAL:
        report=receipt(k,False)
        sample=report['details']['screen']
        group=doc['groups'][k]
        f=T/k/'screen.jsonl'
        assert all(group[a]==v for a,v in sample.items())
        assert sample['screen_sha256']==sha(f) and not sample['failures'] and sample['freed']
        assert read(T/k/'helpers.json')['tests/coverage.gd']==sha(P/'tests/coverage.gd')
        assert 'archive' in report['launch']['case'].split(',')
        if sample['kind']=='portraits':
            assert read(T/k/'portrait-lock.json')['rows']==doc['corrections']['rows']
            assert read(T/k/'portrait-lock.json')['body']==read(T/'active-assets.json')['prefix']
        else:assert read(T/k/'combined.json')['archive']==read(T/'active-assets.json')['identity']
        for q in lines(f):
            if q['id'] in group.get('replaced_by_later',[]):continue
            assert q['id'] not in raw and not q['error'] and not q['failure']
            assert (q['first']!=q['second'])==(q['mode']=='dynamic')
            raw[q['id']]=q
    assert set(raw)=={q['id'] for key in ['portraits','cg'] for q in read(PROJ/INDEX)[key]}
    return doc,raw

def rollback_delta():
    sys.path.insert(0,str(P/'actors'))
    from verify_prefetch import check_same,check_frames
    checked=check_same()
    source=read(T/'cgscan01/result.json')['after']
    now=guard.source()
    expected=read(T.parent/'actors/prefetch/r03/manifest.json')
    assert sha(T.parent/'actors/prefetch/r03/manifest.json')==CANDIDATE
    for k,r in expected.items():
        assert source.get(k)==checked['before'][k]==r['before'] and now[k]==checked['after'][k]==r['after']
    assert checked['dormant']=='motion/actors/forecast.gd'
    assert all(checked['projected'][k]==expected[k]['before'] for k in expected if expected[k]['before'])
    other={k for k in source.keys()|now.keys() if now.get(k)!=source.get(k) and k not in expected}
    assert other<={INDEX,VOICE,'motion/actors/forecast.gd.uid','motion/gateway/sheet.gd','motion/cg/index.json'},other
    assert source[VOICE]==R1K and now[VOICE]==R1L
    # Screen and geometry sampling creates only a stage and drives it with explicit values.
    probe=(P/'tests/coverage.gd').read_text('utf8')
    assert all(s in probe for s in ('res://motion/actors/stage.gd','res://motion/cg/stage.gd'))
    assert not any('motion/faces/voice.gd' in f.read_text('utf8') or 'motion/gateway/' in f.read_text('utf8')
                   for folder in ('actors','cg') for f in (PROJ/'motion'/folder).glob('*.gd'))
    assert all(s not in probe for s in ('motion/faces/voice.gd','motion/gateway/'))
    faces={}
    if 'motion/cg/index.json' in other:
        old=read(T/'segments'/(source['motion/cg/index.json']+'.json'))['items']
        latest=read(PROJ/'motion/cg/index.json')['items']
        assert old.keys()==latest.keys() and {k for k in old if old[k]!=latest[k]}=={'cg:mis72'}
        for i,obj0 in enumerate(old['cg:mis72']['people']):
            obj0['eyes']=latest['cg:mis72']['people'][i]['eyes']
        assert old==latest
        faces={'cg:mis72':'eyes'}
    return dict(exact_projection=checked,frames=check_frames(),other={k:[source.get(k),now.get(k)] for k in sorted(other)},faces=faces)

def compare_live(actor,cg):
    summary,raw=direct()
    rec=rollback_delta()
    args=plan()
    records={}
    for tag,kind in [(actor,'portraits'),(cg,'cg')]:
        path=T/tag
        x=receipt(tag,False)
        src=read(path/'result.json')['after']
        now=guard.source()
        rest={k for k in now.keys()|src.keys() if now.get(k)!=src.get(k)}
        assert src[VOICE]==R1K and now[VOICE]==R1L
        assert rest<=({INDEX,VOICE,'motion/cg/index.json','motion/gateway/sheet.gd'} if kind=='portraits' else {INDEX,VOICE,'motion/gateway/sheet.gd'}),rest
        if INDEX in rest:
            assert src[INDEX]==sha(P/'catalog/phase03/index.json') and now[INDEX]==sha(P/'catalog/phase03-search/index.json')
        assert read(path/'regression.json')==args
        assert x['details']['regression']==sha(path/'regression.json')
        assert read(path/'helpers.json')['tests/coverage.gd']==sha(P/'tests/coverage.gd')
        assert read(path/'combined.json')['archive']==read(T/'active-assets.json')['identity']
        f=path/'screen.jsonl'
        marks=lines(f)
        report=x['details']['screen']
        assert report['freed'] and not report['failures'] and sha(f)==report['screen_sha256']
        assert report['kind']==kind and [q['id'] for q in marks]==args[kind]
        omit={'load_us','elapsed_us'}
        if kind=='portraits':
            pairs=x['details']['compare']
            assert pairs.keys()==args['pairs'].keys() and len(pairs)==35
            for who,q in pairs.items():
                assert [q['source'],q['target']]==args['pairs'][who]
                a=q['plain'];b=q['prepared']
                assert b['consumed'] and not a['consumed']
                assert len(a['rgb'])==3 and all(a[k]==b[k] for k in ['ids','rgb','states','delayed'])
            rec['pairs']=dict(total=len(pairs),delayed=sum(v['plain']['delayed'] for v in pairs.values()),
                verdict='equal RGB and geometry, steps 8, 9 and 15',dispatch_us={k:[float(x) for x in np.percentile(
                    [q[k]['immediate_us'] for q in pairs.values()],[50,95,100])] for k in ['plain','prepared']})
        checked={}
        for q in marks:
            k=q['id']
            diff=sorted(a for a in raw[k].keys()|q.keys() if a not in omit and q.get(a)!=raw[k].get(a))
            if diff:
                assert k in rec['faces'] and set(diff)<={'first','second'},(k,diff)
                assert q['first']!=q['second'] and q['mode']=='dynamic'
            checked[k]=diff
        records[kind]=dict(tag=tag,sha256=sha(f),count=len(checked),outside_this_stage=sorted(rest),differences=checked)
    rec.update(keysets=args,records=records,direct_sha=DOCUMENT)
    return summary,rec

if __name__=='__main__':
    paths=plan()
    dump(T/'regression.json',paths)
    print({k:len(v) for k,v in paths.items()})
