"""Audit the assembled inputs, log state, archive edges, pixel evidence and independent baseline captures."""
from compose import *
from collections import Counter
from PIL import Image
import numpy as np
from seat import guard

def receipt(tag,exact=True):
    assert re.fullmatch(r'[a-z0-9_-]{1,49}',tag)
    d=T/tag
    launch=read(d/'launch.json')
    actual=read(d/'actual.json')
    result=read(d/'result.json')
    terminal=result['terminal']
    assert terminal['desktop_mode']=='private' and terminal['desktop_owned'] and terminal['desktop_closed']
    assert terminal['desktop_handle_closed'] and terminal['cleanup_ok'] and not terminal['observer_errors']
    assert not terminal['launch_error'] and not terminal['timed_out'] and terminal['returncode']==0
    assert 'Dummy' in actual['cmd'] and result['source_unchanged'] and result['after']==launch['before']
    assert not result['errors'] and actual['guard']==sha(S/'工具/十四景运行.py')
    log=(d/'godot.log').read_text('utf8',errors='replace')
    assert all(s not in log for s in ['ERROR','Parse Error:','Compilation failed','SHADER ERROR','ObjectDB instances leaked','still in use at exit']),log[-800:]
    if exact and launch['mode']!='native':
        assert actual['composition']==sha(T/'composition.json')
        assert read(d/'combined.json')==read(T/'composition.json')
        assert result['after']==guard.source()
    doc=read(d/'probe.json') if (d/'probe.json').exists() else {}
    if doc:
        assert not doc['errors']
        assert Path(doc['details']['profile']).is_relative_to(d/'roaming')
    return dict(label=tag,mode=launch['mode'],log=sha(d/'godot.log'),terminal=terminal,metrics=result['metrics'],
        events=result['events'],launch=actual,snapshot=sha(d/'result.json'),inputs=hashlib.sha256(obj(result['after'])).hexdigest(),
        details=doc.get('details',{}),records=doc.get('records',{}))

def control(phase=False):
    current=read(T/'composition.json')
    assert current.get('provisional') is False
    base=verify_base()
    src=guard.source()
    assert current['inputs'].items()<=src.items()
    assert all(k.startswith('motion/') or k in ('main.tscn','export_presets.cfg') or base.get(k)==v for k,v in src.items())
    assert base.keys()<=src.keys()
    assert {k for k in base if base[k]!=src[k]}=={'main.tscn','export_presets.cfg'}
    m=PROJ/'motion'
    doc=read(m/'catalog/index.json')
    people={r['id']:r for r in doc['portraits']}
    cg={r['id']:r for r in doc['cg']}
    root=P/'catalog'
    lib=LIBRARY
    if phase:
        import compose
        compose.enable_phase('phase03')
        root=compose.PHASE
        lib=compose.EARLY
        assert sha(root/'index.json')==sha(m/'catalog/index.json')
    table,paths=art_index(doc,lines(root/'pack.jsonl'),phase=phase)
    assert lib.is_file() and read(root/'assembly.json').get('sample') is phase
    assert table==read(m/'asset_map.json') and paths==read(T/'dev-inputs.json')
    assert current['portraits']==len(people) and current['cg']==len(cg)
    configs={r['id']:r for r in read(m/'portraits/index.json')['portraits']}
    frames=read(m/'cg/index.json')['items']
    assert people.keys()==configs.keys() and cg.keys()==frames.keys()
    for k,q in people.items():
        other=configs[k]
        assert q['actor_id']==q['character_id']==other['character_id']
        assert other['eligible'] is True and q['quality']==other['quality']
    for k,q in cg.items():
        other=frames[k]
        assert q['sha256']==other['sha256'] and q['mode']==other['mode'] and q['size']==other['size']
        assert (other['mode']=='static' and other.get('reason')) or (other['mode']=='motion' and other['people'])
    for alias,rows,active in [('portraits',doc['portraits'],people),('cg',doc['cg'],cg)]:
        old=[x for q in rows for x in q.get('alias_ids',[])]
        assert not set(old)&active.keys() and len(set(old))==len(old)
    lids=read(m/'faces/lids.json')
    for k,v in lids.items():
        assert k in people and v[0] in people and people[k]['actor_id']==people[v[0]]['actor_id'],(k,v)
    voices=read(m/'voices/index.json')
    for actor,q in voices.items():
        audio=q['audio'].removeprefix('res://')
        curve=q['curve'].removeprefix('res://')
        assert audio in src and curve in src
        levels=read(PROJ/curve)
        assert q['hz']==100 and abs(len(levels)-1-100*q['duration'])<2
        assert max(levels)>.05 and min(levels)>=0.0 and max(levels)<=1
    actors=Counter(q['actor_id'] for q in people.values())
    assert actors.keys()-voices.keys()=={'y0301'} and not voices.keys()-actors.keys()
    sources=lambda rows:dict(Counter(s for q in rows for s in q.get('sources',[q['source']])))
    summary=dict(label=current['archive'],source_hash=hashlib.sha256(obj(src)).hexdigest(),source_count=len(src),
        portraits=len(people),portrait_aliases=sum(len(q.get('alias_ids',[])) for q in people.values()),cg=len(cg),
        cg_aliases=sum(len(q.get('alias_ids',[])) for q in cg.values()),cg_groups=len({q['group'] for q in cg.values()}),
        actors=actors,outfits=len({(q['actor_id'],q['outfit']) for q in people.values()}),
        poses=len({(q['actor_id'],q['outfit'],q['camera'],q['pose_id']) for q in people.values()}),
        cg_sources=sources(cg.values()),portrait_sources=sources(people.values()),quality=Counter(q['quality'] for q in people.values()),
        static={k:q['reason'] for k,q in frames.items() if q['mode']=='static'},layers=sum('parts' in q for q in people.values()),
        parts=len({p['id'] for q in people.values() for p in q.get('parts',[])}),voices=len(voices),
        silent=actors['y0301'],audio_bound=sum(actors[a] for a in voices),lid_sources=len(lids),
        people_per_cg=Counter(len(q.get('people',[])) for q in frames.values()),raw_unique=len(table['items']),
        stored=len(paths['paths']),bytes=table['bytes'],art_sha=sha(m/'asset_map.json'),
        evidence={p.relative_to(P).as_posix():sha(p) for p in (P/'cg_review/decisions.jsonl',P/'cg/approved_visual.json',
            P/'cg/coverage.jsonl',root/'pack.jsonl',root/'assembly.json',root/'aliases.jsonl',P/'catalog/phase03-r6.json',FIXES)},
        provisional_library=phase,
        admission={p.relative_to(R).as_posix():sha(p) for p in (lib,Q/'visual/visual.jsonl',Q/'library/cg-admission.jsonl',Q/'links/supplement.jsonl',Q/'links/gallery-gaps.jsonl') if p.is_file()})
    return summary

def boundary(tag):
    checked=receipt(tag)['details']['boundary']
    assert checked['uses_external'] is True
    m=read(PROJ/'motion/asset_map.json')
    paths=read(T/'dev-inputs.json')['paths']
    assert checked['identity']==m['identity'] and checked['bytes']==m['bytes']
    checks=checked['checks']
    ordered=sorted((v[0],k,v) for k,v in m['items'].items() if not v[4])
    high=[i for i,(off,_,_) in enumerate(ordered) if off>=2**31]
    cross=[i for i,(off,_,v) in enumerate(ordered) if off<2**31<off+v[1]]
    assert checked['seek_above']==len(high) and checked['crosses']==cross
    assert {'0',str(len(ordered)-1)}|{str(n) for n in cross+high[:2]}<=checks.keys()
    for i,q in checks.items():
        pos,k,v=ordered[int(i)]
        assert q['key']==k and q['start']==pos and q['end']==pos+v[1]
        raw=Path(paths[k])
        assert permitted(raw,q['sha256']) and sha(raw)==q['sha256']==Path(k).stem
        with Image.open(raw) as img:
            assert list(img.size)==q['size']==v[2:4]
            assert hashlib.sha256(img.convert('RGBA').tobytes()).hexdigest()==q['rgba'],k
    assert checks[str(len(ordered)-1)]['end']==m['bytes']
    return checked

def original(titles='titles01',classic='scale04'):
    reference=S/'证据/明日香直切/运行/编码前画面.sha256'
    old={int(n):h for h,n in (s.split() for s in reference.read_text('ascii').splitlines())}
    result=receipt(classic,False)
    selected=result['details']['classic']
    assert len(selected)==14 and all(old[int(k)]==value for k,value in selected.items())
    title=receipt(titles,False)
    ref=S/'证据/明日香分层/标题同相位.json'
    scenes=read(ref)['scenes']
    assert len(scenes)==15 and len(title['records'])==30
    for key,actions in scenes.items():
        assert actions.keys()=={'title','at-207'}
        for kind,h in actions.items():assert sha(T/titles/(key+'-'+kind+'.png'))==h
    before=read(T/titles/'result.json')['after']
    now=guard.source()
    for tag in [titles,classic]:
        baseline=read(T/tag/'result.json')['after']
        assert all(baseline.get(k)==v for k,v in now.items() if not k.startswith('motion/') or k=='motion/gateway/director.gd')
    return dict(title=titles,time=2.07,prior=sha(ref),scenes=scenes,classic=classic,old=sha(reference),selected=selected)

def screens(tags):
    from delta import needed,changes
    plan=needed()
    corrected=set()
    groups={}
    ids={}
    sets={}
    doc=read(PROJ/'motion/catalog/index.json')
    live_items=read(PROJ/'motion/asset_map.json')['items']
    for key in ['portraits','cg']:
        sets[key]={q['id'] for q in doc[key]}
    for tag in tags:
        early=read(T/tag/'combined.json').get('cg')==0
        result=receipt(tag,False)
        screen=result['details']['screen']
        if not early:
            now=guard.source()
            prior=read(T/tag/'result.json')['after']
            # A portrait-only measurement can precede the last CG eye edit.
            # The other stage is never instantiated by this test.
            ignored={'motion/cg/index.json'} if screen['kind']=='portraits' else {'motion/portraits/index.json'}
            assert set(prior)==set(now)
            skipped={k for k in now if now[k]!=prior[k]}
            assert skipped<=ignored,skipped
            assert read(T/tag/'combined.json')['archive']==read(T/'active-assets.json')['identity']
            screen=dict(screen,other_stage={k:dict(before=prior[k],after=now[k]) for k in skipped})
            if 'delta' in result['details']:
                assert screen['kind']=='portraits'
                screened={q['id'] for q in lines(T/tag/'screen.jsonl')}
                assert screened<=set(plan['ids']) and not corrected&screened
                assert read(T/tag/'recheck.json')['ids']==sorted(screened)
                assert sha(T/tag/'recheck.json')==result['details']['delta']['digest']
                corrected.update(screened)
                stamp=read(T/tag/'portrait-lock.json')
                assert stamp['rows']==hashlib.sha256(obj(doc['portraits'])).hexdigest()
                assert stamp['trace']==sha(P/'tests/coverage.gd') and stamp['geometry']==sha(P/'actors/geometry.gd')
                assert stamp['body']==read(T/'active-assets.json')['prefix']
        if early:
            assert screen['kind']=='portraits'
            prior=read(T/tag/'result.json')['after']
            now=guard.source()
            controls=changes(prior,now)
            screened={q['id'] for q in lines(T/tag/'screen.jsonl')}
            changed=screened&{k for v in controls.values() for k in v['ids']}
            if 'delta' in result['details']:
                assert not changed and screened<=set(plan['ids']) and not corrected&screened
                assert read(T/tag/'recheck.json')['ids']==sorted(screened)
                assert sha(T/tag/'recheck.json')==result['details']['delta']['digest']
                corrected.update(screened)
            else:
                assert sorted(changed)==plan['changes'][tag]['recheck']
            screen=dict(screen,source_comparison=controls,replaced_by_later=sorted(changed))
            stamp=read(T/tag/'portrait-lock.json')
            assert stamp['rows']==hashlib.sha256(obj(doc['portraits'])).hexdigest()
            archive=read(T/'active-assets.json')
            assert stamp['body']==(archive['prefix'] if sets['cg'] else archive['body'])
            assert stamp['trace']==sha(P/'tests/coverage.gd') and stamp['geometry']==sha(P/'actors/geometry.gd')
            assert read(T/tag/'combined.json')['archive']==(archive['previous_identity'] if sets['cg'] else archive['identity'])
            prefix=read(T/'portrait-map.json')
            assert all(live_items[k]==v for k,v in prefix['items'].items())
            screen=dict(screen,verified_prefix=stamp)
        f=T/tag/'screen.jsonl'
        assert screen['freed'] and not screen['failures'] and sha(f)==screen['screen_sha256']
        assert 'archive' in result['launch']['case'].split(',')
        rows=lines(f)
        extra='delta' in result['details']
        assert len(rows)==screen['count'] and screen['total']==(len(rows) if extra else len(sets[screen['kind']]))
        for q in rows:
            k=q['id']
            if k in screen.get('replaced_by_later',[]):continue
            assert k in sets[screen['kind']] and k not in ids and not q['failure'] and not q['error'],k
            assert (q['first']!=q['second'])==(q['mode']=='dynamic')
            ids[k]=q
        groups[tag]=screen
    assert set(ids)==sets['portraits']|sets['cg'] and sorted(corrected)==plan['ids']
    summary={}
    for kind,keys in sets.items():
        if not keys:continue
        seq=[ids[k] for k in sorted(keys)]
        cost=[x['load_us'] for x in seq]
        summary[kind]=dict(count=len(seq),mode=Counter(r['mode'] for r in seq),people=Counter(r['people'] for r in seq),
            eyes=Counter(r['eyes'] for r in seq),mouth=sum(bool(r['voice_face']) for r in seq),
            assembled=sum(q.get('assembled',False) for q in seq),blink=sum(q.get('blink_eyes',0)>0 for q in seq),
            gaze=sum(q.get('gaze_eyes',0)>0 for q in seq),closed_art=sum(bool(q.get('lid')) for q in seq),
            load_us=[round(float(x),1) for x in np.percentile(cost,[50,95,100])])
        if kind=='portraits':
            geo=[q['geometry'] for q in seq if q['mode']=='dynamic']
            summary[kind].update(min_area=min(q['area_min'] for q in geo),max_area=max(q['area_max'] for q in geo),
                max_anchor=max(q['anchor_delta_px'] for q in geo),max_shift=max(q['shift_px'] for q in geo))
    return dict(groups=groups,summary=summary,corrections=plan)

if __name__=='__main__':
    mode=sys.argv[1]
    value={'control':control,'boundary':lambda:boundary(sys.argv[2]),'original':original,'screens':lambda:screens(sys.argv[2:])}[mode]()
    print(str(value)[:1200])

