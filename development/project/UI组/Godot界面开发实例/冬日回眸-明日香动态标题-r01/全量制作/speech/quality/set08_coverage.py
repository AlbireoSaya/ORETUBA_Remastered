"""Close set08 from its existing signed verdict and targeted coordinate checks only."""
from packed_once import *
from collections import defaultdict
import regions as R
MATRIX='d62e6eddd5a9164040b8b13d3333ace3c68a46d4bb1d8972a87d472aa03c6fa7'
PARTS='fc77e373d1313ec5dc6308471d3571e89f235c2ce790c20860a6ce563abe3943'
SOURCE='743cac06dde6888fda79a694102de567df477dd25179f74954cf002cbc79a672'
OUT=RUN_DIR(LABEL)
SIDE=OUT/('vs_'+TRIALS)
def index(path):return {z['id']:z for z in (json.loads(k)for k in path.read_bytes().splitlines())}
def box(mask,raw):
    y,x=np.nonzero(mask)
    if not len(x):return None
    l,t=raw['roi'][:2]
    return [int(x.min()+l),int(y.min()+t),int(x.max()+l),int(y.max()+t)]
def edge_checks(keys,meta,new,old):
    want=defaultdict(set)
    for uid in keys:
        want[LABEL].add(uid);want[meta[uid]['source']].add(uid)
    found={}
    for name,names in want.items():
        folder=RELEASE/name
        pos=index(folder/'mouth.jsonl')
        info=load(folder/'probe.json')['details']['visibility']
        assert info['index']==sha(folder/'mouth.jsonl')
        with (folder/'mouth.rgb').open('rb')as f:
            for uid in names:
                row=pos[uid];k=new[uid]if name==LABEL else old[uid]
                assert k['batch']==name and k['roi']==row['roi']
                phases={}
                for tag in PHASE:
                    state=row['states'][tag]
                    f.seek(state['offset']);payload=f.read(state['bytes'])
                    assert digest(payload)==k['rgb_sha'][tag]
                    w,h=row['roi'][2:]
                    phases[tag]=np.frombuffer(payload,np.uint8).reshape(h,w,3).astype(np.int16)
                found[name,uid]=(row,phases)
    profiles=F.cache_profiles(P.V7)
    rows=[]
    for uid in sorted(keys):
        b,arr=found[LABEL,uid];a,prior=found[meta[uid]['source'],uid]
        assert b['roi']==a['roi'] and b['scale']==a['scale']
        assert np.array_equal(arr['art'],prior['art'])
        signed=arr['end']-prior['end']
        for t in PHASE:
            if t!='art':assert np.array_equal(signed,arr[t]-prior[t])
        delta=abs(signed).max(2)
        dent=delta>0
        masks,eyes,reach=R.projection(b,profiles.get(uid),'end')
        on=R.activity(arr)|R.activity(prior)
        assert not (dent&(masks['curve']|masks['live']|masks['adjacent']|on)).any()
        rare=dent&~reach
        margin=dent&masks['expanded']
        source=meta[uid]['states']['peak']
        assert int(rare.sum())==source['outside_blink']and int(margin.sum())==source['intersection']['expanded']
        px,py=b['roi'][:2];note=[]
        ay,ax=np.nonzero(on)
        for y,x in np.argwhere(rare):
            closest=float(np.sqrt(np.min((ax-x)**2+(ay-y)**2))) if len(ax)else None
            note.append([int(x+px),int(y+py),int(delta[y,x]),round(closest,3)if closest else None])
        rows.append(dict(id=uid,beyond_eye=note,changed_box=box(dent,b),broad_box=box(margin,b),
                broad=int(margin.sum()),maximum=int(delta[margin].max(initial=0)),
                total=int(dent.sum()),distance=source['above_actual'],independent_of_speech=True))
    return rows

def close(save):
    f=RELEASE/'reports/set08-matrix.json';i=RELEASE/'parts04/intermediate/index.json'
    assert sha(f)==MATRIX and sha(i)==PARTS
    matrix=load(f);intermediate=load(i)
    assert intermediate['master']=='parts04' and len(intermediate['items'])==982
    assert sha(OUT/'package.json')==SOURCE
    outcome=load(OUT/'package.json')
    region=load(SIDE/'region_summary.json')
    assert outcome['source']==sha(SIDE/'region_summary.json')
    assert region['receipt']==admission(LABEL) and region['admitted']==sha(TMP/'package-build01/plan.json')
    assert region['usage']==sha(SIDE/'reuse.jsonl')and region['detail']==sha(SIDE/'regions.jsonl')
    assert region['legacy_sha']==sha(SIDE/'old-geometry.jsonl')
    assert sha(SIDE/'summary.json')==region['changes']and sha(SIDE/'control_summary.json')==region['controls']
    docs,new=V.read(OUT);old_doc,old=V.read(RUN_DIR(TRIALS));initial_doc,initial=V.read(RUN_DIR(OLD))
    assert docs['tools']==old_doc['tools']==initial_doc['tools']
    assert sha(RUN_DIR(TRIALS)/'manifest.json')==TRIAL and sha(RUN_DIR(OLD)/'manifest.json')==FIRST
    vis=docs['inputs']['visibility']
    assert matrix['frames']==11669 and matrix['images']==vis['count']==1667
    assert vis['rgb']==matrix['rgb']==sha(RELEASE/LABEL/'mouth.rgb')and vis['index']==sha(RELEASE/LABEL/'mouth.jsonl')
    assert matrix['table']==vis['speech']==P.V7
    meta=index(SIDE/'regions.jsonl');usage=index(SIDE/'reuse.jsonl')
    assert set(meta)==set(usage)==set(old)==set(initial)==set(new) and len(new)==1667
    rows=index(RELEASE/LABEL/'mouth.jsonl')
    memo=load(TMP/'package-build01/plan.json')
    later=F.cache_profiles(P.V7)
    earlier=F.cache_profiles(old_doc['inputs']['parts'][0]['geometry'])
    count=Counter();touch=Counter();cohort=defaultdict(Counter);fringe=set();tail=[]
    for uid,v in new.items():
        z=meta[uid];proof=usage[uid];b=old[uid];r0=rows[uid]
        assert z['stable']and z['speech_invariant'] and z['source']==proof['source']==b['batch']
        assert v['profile_sha']==b['profile_sha']and v['roi']==b['roi']and v['center']==b['center']
        assert v['rgb_sha']['art']==b['rgb_sha']['art']
        assert not v['critical']and not v['control'] and not v['mute_exact']
        assert v['flags']==b['flags']
        assert all(z['states'][s]['intersection'][k]==0 for s in PHASE for k in ('activity','curve','live','adjacent'))
        assert proof['same_pixels']==(v['rgb_sha']==b['rgb_sha'])
        if proof['reused']:assert proof['same_pixels']
        case='carried'
        if uid in memo['prior_checks']:case='prior_control'
        elif b['profile_sha']!=initial[uid]['profile_sha']:
            case=next(k for k in set(later[uid])|set(earlier[uid])if later[uid].get(k)!=earlier[uid].get(k))
        group=cohort[case]
        group['ids']+=1;group['pixel_equal']+=proof['same_pixels'];group['reused']+=proof['reused']
        count['pixel_equal']+=proof['same_pixels'];count['reused']+=proof['reused']
        if proof['same_pixels']and not proof['reused']:
            count['same_pixel_occlusion'if uid in memo['region']['occlusion']else 'same_pixel_state']+=1
        if z['states']['peak']['outside_blink']or z['states']['peak']['intersection']['expanded']:fringe.add(uid)
        if uid not in later:count['held']+=1
        elif not r0['voice']:count['no_track']+=1
        else:
            assert v['changed_exact']>0
            count['voiced']+=1
            if v['end_peak']==0:count['native_peak']+=1
        if not v['changed_exact']:tail.append(uid)
        if z['states']['art']['changed']:count['art_changes']+=1
        if uid in later:
            port=later[uid]
            ref=uid if port['kind']=='cavity' else port.get('donor','')
            for tag in PHASE:
                if tag=='art':continue
                face=r0['states'][tag]['face']
                assert face.get('can_speak')and face['speech_kind']==port['kind']and face.get('speech_source','')==ref
            touch['native'if uid==ref else 'donor'if ref else 'local']+=1
    assert sorted(tail)==sorted(matrix['rest_to_peak_equal'])==sorted(matrix['unseen']+matrix['no_audio'])
    assert count['voiced']==matrix['visible']==1653 and matrix['muted_equal']==1667
    assert touch=={'native':595,'donor':1053,'local':15}
    assert {k:m['ids']for k,m in cohort.items()}=={'prior_control':44,'lower':23,'carry':27,'carried':1573}
    rare=edge_checks(fringe,meta,new,old)
    outsider=[(u['id'],p)for u in rare for p in u['beyond_eye']]
    before=load(OUT/'highlights/summary.json')
    assert sha(OUT/'highlights/measure.jsonl')==before['rows']
    report=dict(script=sha(Path(__file__)),matrix=MATRIX,parts04=PARTS,package=SOURCE,manifest=sha(OUT/'manifest.json'),
       signed=region['receipt'],report=outcome['source'],all_flags_same=True,cohort=cohort,count=count,binding=touch,
       held_or_unvoiced=sorted(tail),low_signal=before['light_skin'],highlights=before['check'],
       outlying_points=len(outsider),max_channel=max(q[1][2]for q in outsider),
       nearest_active=min(q[1][3]for q in outsider),edges=rare,
       expanded_points=sum(z['broad']for z in rare),expanded_max=max(z['maximum']for z in rare))
    data=serial(report)
    persist(OUT,{'boundaries.json':data},not save)
    print(digest(data),count,dict(cohort),len(outsider),report['nearest_active'])
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('--save',action='store_true')
    close(cli.parse_args().save)

