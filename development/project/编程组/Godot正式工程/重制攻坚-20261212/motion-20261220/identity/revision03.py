"""Rebuild the native Vita atlas integer sizes from the archived r02 and observed Godot dimensions."""
from geometry import *
from archive import freeze_r01, digest
from attribute import fallback_sources, legacy_data
from copy import deepcopy

TARGET='motion/identity/source-OTV.json'
OLD='4bc94b7eaf8c9adbf5a9f520476ddf715ce59677eae5bf90f8b7e3cd0463f5ef'
NEW='4ddb5e5d5191e307b3ce5592be50dc25acf71374c92edc1e204e14b5c0cbb4d0'
R02='26cd1f27a3c14bf07c055ceb3eb06d914c918b51dce2eeae31452a59c01e828f'
QA='5f474ec90294b7ee50bdd27a74d5981f981d88700ca844d049cb890d5ffce569'
qa=I/'regression/post07/post/actors-qa.json'
prior=FI/'history/r02'
doc_path=II/'diagnostic-r03.json'
def encode(o):return (small(o)+'\n').encode('utf8')
def before():
    freeze_r01()
    assert sha(prior/'seals/r02.json')==sha(FI/'seals/r02.json')==R02
    files=load(prior/'seals/r02.json')['files']
    assert len(files)==43 and set(files)==set((FI/'production.txt').read_text(encoding='utf8').splitlines())
    for name,f in files.items():
        path=(prior if name==TARGET else FI)/'project'/name
        assert sha(path)==f['sha256'] and path.stat().st_size==f['bytes'],name
    assert sha(prior/'project'/TARGET)==sha(FI/'history/r01/project'/TARGET)==OLD
    assert sha(II/'diagnostic-r02.json')=='6000beff994e6d010e823428716160589e9e289b937cc9451ea86baedd9f2d7a'
    assert sha(II/'dependencies-r02.json')==load(II/'diagnostic-r02.json')['dependencies']
    assert sha(II/'attribution.json')=='8a03a0607c7b52b3e06fcce033751ff8b6db66fa20d9f5ae38bfa7c10fea1ba5'
    assert sha(FI/'geometry.py')=='0fe020f922d5081ded67543b35abf43c1c8c3eb214e230dab78a3430383299f1'
    assert sha(II/'source.json')=='aaf7474b9375ff07969f34bfc58edcb52a8f83fa4030b2dde8e06462ae63c1e9'
    for k,h in load(II/'source.json')['pins'].items():
        if Path(k).name in {'formal-assets.jsonl','fallbacks.jsonl.gz','references.jsonl.gz','otv_shared_portrait_view.gd','unified_picture_store.gd'}:
            assert sha(root/k)==h,k
    assert sha(qa)==QA
def fits(view,size):
    return len(view)==14 and len(size)==2 and min(view[2])>0 and (size==[0,0] or view[2]==size)
def run(mode):
    assert __debug__ and mode in ('--apply','--verify','--plan')
    before()
    source=load(prior/'project'/TARGET)
    result=deepcopy(source)
    qa_turns=load(qa)['test']['turns']
    stats=qa_turns['sizes']
    observed={s:[w,h]for s,w,h in stats['observed']}
    assert len(observed)==len(stats['observed'])==stats['truncate_first']==182
    assert set(observed)=={s for s,v in enumerate(source['views']) if v[6]=='vita_atlas'}
    assert stats['sum_first']==77 and stats['vs_identity']==105
    proofs=load(II/'attribution.json')
    profiles={k:v for p in (FI/'project/motion/identity').glob('profile-*.json') for k,v in load(p).items()}
    slots={}
    for scene,entries in source['scenes'].items():
        for site,use,role,s in entries:
            v=source['views'][s]
            key=small(dict(source='OTV',scene=scene,site=site,use_id=use,role=role,asset_key=v[1]))
            assert key not in slots
            slots[key]=s
    assert len(slots)==963
    marked={}
    changes={}
    by_kind=Counter()
    count=Counter()
    live={}
    for rid,r in pict.items():
        if r['source']!='OTV':continue
        proof=proofs[rid]
        pos=proof['slot']
        prior_view=source['views'][pos]
        v=result['views'][pos]
        assert prior_view[0]==proof['id'] and prior_view[1]==r['asset_key'] and pos not in marked
        kind,size,rect,tf=projection(r)
        assert (kind,size,rect)==(v[6],v[2],v[8]) and list(combine(v[9],tf))==v[3]
        marked[pos]=rid
        if kind=='vita_atlas':
            spec=r['composition']['otv_native_view']
            assert not any(p['role'].startswith('otv_native_original_') for p in r['parts'])
            region=list(map(f32,spec['raster_region_xywh']))
            margin=list(map(f32,spec['raster_margin_xywh']))
            assert min(region[2:])>0 and min(margin)>=0
            measured=[int(a)+int(b) for a,b in zip(region[2:],margin[2:])]
            assert measured==observed[pos] and size==[int(f32(a+b)) for a,b in zip(region[2:],margin[2:])]
            if size!=measured:
                v[2]=measured
                v[8]=[rect[0],rect[1],*measured]
                assert [j for j in range(len(v))if prior_view[j]!=v[j]]==[2,8]
                assert list(combine(v[9],mapping(v[8],v[2])))==prior_view[3]
                assert not fits(v,size)
                delta=tuple(a-b for a,b in zip(size,measured))
                assert delta in {(0,1),(1,0),(1,1)}
                changes[pos]=dict(id=v[0],asset_key=v[1],before=size,reported=measured,region=region,margin=margin,
                    delta=list(delta),views=len(refs[rid]))
            else:assert prior_view==v
        elif kind=='vita_fragments':
            assert any(p['role'].startswith('otv_native_original_') for p in r['parts'])
            assert v==prior_view and v[2]==[2*n for n in r['composition']['otv_native_view']['native_size']]
        else:assert kind=='direct' and v==prior_view
        assert profiles[v[0]]['character_id']==r['character_id'] and 'body' in profiles[v[0]]
        for link in refs[rid]:
            q=link['request']
            assert slots.pop(small(q))==pos
            by_kind[kind]+=1
            if kind!='vita_atlas':continue
            real=observed[pos]
            assert fits(v,real)
            for axis in (0,1):
                for diff in (-1,1):
                    wrong=real.copy()
                    wrong[axis]+=diff
                    assert not fits(v,wrong)
                    count['one_pixel_rejected']+=1
            live[q['scene'],q['use_id']]=(v[0],v[2])
            if pos in changes:
                count[q['role']]+=1
                count['changed']+=1
                assert not fits(prior_view,real)
            else:
                count['unchanged']+=1
                assert fits(prior_view,real)
    assert len(marked)==len(source['views'])==225 and len(changes)==105 and not slots
    assert count==dict(changed=479,unchanged=371,one_pixel_rejected=3400,character_pose=455,character_staged_pose=24)
    assert by_kind==dict(vita_atlas=850,vita_fragments=94,direct=19)
    assert {k for k in source if source[k]!=result[k]}=={'views'}
    assert [s for s,v in enumerate(source['views']) if v!=result['views'][s]]==sorted(changes)
    real_pairs=[]
    for r in qa_turns['adoption']:
        a=r['new_page']
        entries=[]
        for side,index in [('left','old_size'),('right','new_size')]:
            ident,size=live[r['scene'],a[side]]
            assert size==a[index]
            entries.append([a[side],ident,size])
        real_pairs.append(entries)
    assert len(real_pairs)==2 and {entry[1] for pair in real_pairs for entry in pair}=={'portrait:hiy01d','portrait:hiy01e','portrait:hiy01i'}
    legacy=fallback_sources()
    legacy_n=0
    for rec in legacy_data:
        ref=rec['reference']
        if ref['source']!='OTV' or rec.get('withheld'):continue
        i,k=legacy[rec['record']]
        assert not k and i in result['media'][ref['scene']] and profiles[i]['size']==rec['geometry']['raster_size']
        legacy_n+=1
    assert legacy_n==1115
    raw=encode(result)
    assert digest(raw)==NEW
    report=encode(dict(scope='offline table comparison to post07 observed dimensions, not playback of r03',schema=3,
        previous=R02,production_file=TARGET,before=OLD,after=NEW,source=QA,qa_pairs=real_pairs,unmodified_files=42,
        key_counts=by_kind,legacy=legacy_n,identity_counts=count,observed=len(observed),same_view=77,
        changed_view=len(changes),views=changes,script=sha(Path(__file__))))
    if mode=='--apply':
        path=FI/'project'/TARGET
        assert sha(path)==OLD and not (FI/'seals/r03.json').exists() and not doc_path.exists()
        assert path.resolve().is_relative_to(FI/'project/motion/identity')
        tmp=II/'pending-otv-r03.json'
        with tmp.open('xb') as f:f.write(raw)
        assert sha(tmp)==NEW
        os.replace(tmp,path)
        with doc_path.open('xb')as f:f.write(report)
    if mode!='--plan':
        assert sha(FI/'project'/TARGET)==NEW and doc_path.read_bytes()==report
        before()
    print(digest(report),dict(by_kind),dict(count),real_pairs)
if __name__=='__main__':run(sys.argv[1])
