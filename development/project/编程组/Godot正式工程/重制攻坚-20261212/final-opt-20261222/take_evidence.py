"""J1 source boundaries, explicit dialogue order, mix buses and private checkpoints."""
from paths import *
import re

PROFILE=Path('roaming/Wingless/Candidate-20261212-RC02')
QUICK=r'quick(?:-0[2-9]|-1[0-2])?'
NAMES={'J1Music70':'FormalMusic','J1MusicRaw70':'Master'}
INPUTS=('formal/age_intermission.gd','formal/np_r10_audio.gd','formal/presentation.gd','formal/ui/h12_reading_note.gd')
ISSUED=LAB/'录制辅助/发行身份'

def publish_identity(proof,owned):
    pack=proof['pack']
    assert proof['base']==PIN and pack==owned[PCK] and re.fullmatch('[0-9a-f]{64}',pack)
    files={name:owned[name] for name in (PCK,'WinglessRaster.dll','override.cfg')}
    files['Wingless.exe']=digest(regular(GAME/'Wingless.exe',GAME))
    edition={'mix_period':16} if 'motion/events/beat.gd' in proof['inputs'] else {}
    save_json(ISSUED/(pack+'.json'),{'format':'J1-20261222','base':PIN,'pack':pack,'files':files,**edition,
                                  'inputs':{k:proof['inputs'][k] for k in INPUTS}})

def issued(identity):
    pack=identity[PCK]
    assert re.fullmatch('[0-9a-f]{64}',pack)
    path=regular(ISSUED/(pack+'.json'),ISSUED)
    assert path.stat().st_size<4096
    pkg=load(path)
    assert pkg['format']=='J1-20261222' and pkg['base']==PIN and pkg['pack']==pack and pkg['files']==identity
    assert set(pkg['inputs'])==set(INPUTS)
    return pkg

# These UI deltas have matching source data, checkpoints and timing.
# Validate the original receipt under its own identity, then allow only the
# specific forward transitions below. No other clock or package inherits it.
MAP_TRANSITION=('3a568769bef97c915180fd80615c9ee6ae8633fd75ff5680ba999e0ea458757a',
                '613fff78d5d32174b8939b40dc02256e9bf24dd84effcea95520779a51c9862f')
BRANCH_EDITION='ef03eb1105d71d5d954d54fa22837084b42817f4575b177edc1d3b678bbc9ef3'
ICON_EDITION='91eaf8933ffdf48d10877240588bbe8c91e789697fbddcde42bb377ee253e28c'
FORWARD=(MAP_TRANSITION,(MAP_TRANSITION[0],BRANCH_EDITION),(MAP_TRANSITION[1],BRANCH_EDITION))
# Only the prior job's checkpoint is resumed. Existing films retain their
# own original package, UI and checksums.
FORWARD+=tuple((prior,ICON_EDITION) for prior in (*MAP_TRANSITION,BRANCH_EDITION))
CURTAIN_EDITION='caca413de37b11c1599b23593c2488f78eebde75948b2dea30c5566bcf9da99a'
FORWARD+=tuple((prior,CURTAIN_EDITION) for prior in (*MAP_TRANSITION,BRANCH_EDITION,ICON_EDITION))
REMAKE_EDITION='dd4f882e3f1b14f219bc33f5a3f0c0672ca0e0b188c78f85412ab0772c178609'
FORWARD+=tuple((prior,REMAKE_EDITION) for prior in (*MAP_TRANSITION,BRANCH_EDITION,ICON_EDITION,CURTAIN_EDITION))
def can_continue(prior,current):
    if prior==current:return True
    if not isinstance(prior,dict) or not isinstance(current,dict):return False
    if (prior.get(PCK),current.get(PCK)) not in FORWARD or prior|{PCK:current[PCK]}!=current:return False
    a,b=issued(prior),issued(current)
    return a['inputs']==b['inputs'] and a.get('mix_period')==b.get('mix_period')==16

def load(path):
    return json.loads(path.read_bytes())
def rows(path):
    return [json.loads(l) for l in path.read_bytes().splitlines() if l.strip()]
def regular(p,root):
    assert p.is_absolute() and '..' not in p.parts and p.resolve(strict=True)==p and p.is_relative_to(root)
    assert p.is_file() and p.stat().st_nlink==1
    return p

def files(profile,key):
    assert re.fullmatch(QUICK,key)
    assert profile.resolve(strict=True)==profile and (profile.is_relative_to(LAB) or profile.is_relative_to(ROOT/'临时/翼重制攻坚-20261212/J1'))
    assert not profile.is_relative_to(GAME) and not profile.is_relative_to(SRC)
    active='personal'
    revision=0
    selectors=[]
    for side in ['a','b']:
        file=profile/'formal-save-mode'/('active.'+side+'.dat')
        if not file.is_file():continue
        selectors.append(regular(file,profile))
        schema,name,seq,signature=file.read_text('utf8').splitlines()
        assert schema=='formal-save-mode/1' and name in ('cleared','personal')
        assert str(int(seq))==seq and 1<=int(seq)<=2147483647
        assert sha('\n'.join((schema,name,seq)).encode())==signature
        if int(seq)>revision:active,revision=name,int(seq)
    root=profile/('formal-saves-cleared' if active=='cleared' else 'formal-saves')
    saves=[root/(key+'.'+side+'.save') for side in ('a','b')]
    saves=[regular(p,profile) for p in saves if p.is_file()]
    assert saves and all(0<p.stat().st_size<64*2**20 for p in saves)
    return [{'path':str(p),'relative':p.relative_to(profile).as_posix(),'sha256':digest(p)} for p in saves+selectors]

def predecessor(parent,entry,identity):
    # Only an effective quicksave listed in a closed, all-ages recording
    # receipt is eligible. Prepared personal saves are never enumerated.
    assert parent.resolve(strict=True)==parent and (parent.is_relative_to(LAB) or parent.is_relative_to(ROOT/'临时/翼重制攻坚-20261212/J1'))
    assert not parent.is_relative_to(GAME)
    old=load(regular(parent/'receipt.json',parent))
    assert old['status']=='recorded_review_pending' and old['closed'] and can_continue(old['package'],identity)
    assert old['terminal']==load(regular(parent/'terminal.json',parent))
    assert old['terminal']['all_ages'] and old['terminal']['code']==0 and old['terminal']['checkpoint_written']
    key=old['terminal']['checkpoint_key']
    assert entry.get('key','latest_quick') in ('latest_quick',key)
    seeds=files(parent/PROFILE,key)
    assert seeds==old['checkpoint_files'] and entry.get('seed_files',seeds)==seeds
    return seeds

def seed(profile,records):
    for spec in records:
        src=Path(spec['path'])
        dst=profile/spec['relative']
        assert dst.is_relative_to(profile) and dst.resolve()==dst and '..' not in dst.parts and not dst.exists()
        raw=src.read_bytes()
        assert sha(raw)==spec['sha256']
        safe_write(dst,raw)
        assert digest(dst)==spec['sha256']

def edge(events,selector):
    # Physical boundaries can precede the source callbacks that report them.
    matched=[e for e in events if e['event']==selector['event']
           and all(e.get(k)==v for k,v in selector.get('fields',{}).items())
           and all(e.get('reference',{}).get(k)==v for k,v in selector.get('reference',{}).items())]
    assert len(matched)==1,('Ambiguous timeline boundary',selector['event'],len(matched))
    e=matched[0]
    if e['event']=='movie_begin' and e.get('resource','').lower().endswith('.mp4'):
        # The observer can be one process pass behind the first displayed
        # picture. Keep its observation timestamp intact in the log.
        assert e.get('first_draw') in (e['frame']-1,e['frame'])
        return e['first_draw']+int(selector.get('offset',0))
    key={'scene_boundary':'start_frame','boundary':'end_frame_exclusive'}.get(e['event'],'frame')
    return e.get(key,e['frame'])+int(selector.get('offset',0))

def segments(job,t,events,folder=None,stream=None,proof=None):
    parts=[]
    specs=job.get('output_segments',[])
    if not specs:
        return [{'id':job['job_id'],'start_frame':0,'end_frame_exclusive':t['end']-t['start'],'kind':'take'}]
    ids=[s['id'] for s in specs]
    assert len(ids)==len(set(ids)) and sorted(ids)==sorted(job.get('delivers',ids))
    for spec in specs:
        found=[s for s in t['segments'] if s['id']==spec.get('scene_key')]
        def select(which,field):
            if which in spec:return edge(events,spec[which])
            assert len(found)==1,('Missing scene boundary',spec['id'])
            return found[0][field]
        start,end=select('start','start_frame'),select('end','end_frame_exclusive')
        assert t['start']<=start<end<=t['end']
        assert spec['kind'] in ('story','op','ed','menu')
        if spec['kind']=='story':
            for film in t.get('native_credits_observed',[])+t.get('movies',[]):
                if film.get('kind')=='movie' and film.get('stream_seconds',0)<=65:continue
                if film['start_frame']>=end or film['end_frame_exclusive']<=start:continue
                assert film['kind']=='movie' and film['start_frame']<start and film['end_frame_exclusive']==start+1,'Separate OP/ED boundary required'
                assert folder and stream and proof is not None
                from handoff import confirm
                proof.append(confirm(folder,stream,job,spec,t,events,film,start,end))
        parts.append({'id':spec['id'],'kind':spec['kind'],'start_frame':start-t['start'],'end_frame_exclusive':end-t['start']})
    parts.sort(key=lambda x:x['start_frame'])
    assert all(a['end_frame_exclusive']<=b['start_frame'] for a,b in zip(parts,parts[1:]))
    return parts

def verify(out,job,identity):
    t=load(out/'terminal.json')
    host=load(out/'private.json')
    run=load(out/'run.json')
    stream=load(out/'stream.json')
    clock=load(out/'clock.json')
    events=rows(out/'timeline.jsonl')
    music=rows(out/'clock-events.jsonl')
    assert t['code']==0 and t['all_ages'] and t['accelerated'] and t['fps']==clock['fps']==60
    assert t['start']==t['start_frame'] and t['end']==t['end_frame_exclusive'] and t['start']<t['end']<=t['closed_frame']
    assert host['desktop_closed'] and host['cleanup_ok'] and host['desktop_owned'] and host['desktop_mode']=='private'
    assert host['returncode']==0 and not host['observer_errors'] and not host['timed_out'] and run['success']
    assert len({host['pid'],run['pid'],stream['pid'],clock['pid'],events[0]['process_id']})==1
    assert stream['complete'] and stream['header'][1] in (2,3,4) and stream['frames']+stream['first_index']==stream['end_index']
    if stream['header'][1]>=3:
        assert stream['direct_pid']==run['pid'] and stream['pixel_format']==4
        assert stream['encoder_pid'] and stream['encoder_pid']!=run['pid']
    assert stream['end_index']==t['closed_frame']+1
    assert 0<=stream['first_index']==edge(events,{'event':'movie_armed'})<=t['start']
    assert events[0]['event']=='start' and events[0]['audio_driver']=='Dummy'
    assert Path(events[0]['user']).resolve()==out/PROFILE
    assert events[-1]==t
    title=[e for e in events if e['event']=='title_ready']
    assert len(title)==1 and title[0]['all_ages'] and title[0]['mix_rate']==48000
    assert title[0]['client']==title[0]['viewport']==[1440,1080]
    assert clock['id']=='j1-frame60-bgm70-1440-r03'
    package=issued(identity)
    assert clock['loaded']==package['inputs']
    if 'mix_period'in package and job['entry']['kind'] in ('chapter','slot'):
        aligned,=[r for r in events if r['event']=='mixer_boundary']
        bookmark,=[r for r in events if r['event']=='bookmark_open']
        assert package['mix_period']==16 and aligned['phase']==aligned['frame']%16==0
        assert 0<=aligned['waited']<=16 and aligned['kind']==bookmark['kind']==job['entry']['kind']
        assert title[0]['frame']<=aligned['frame']==bookmark['frame']<=stream['first_index']
    for ev in ('bgm_ready','bgm_closed'):
        bus=[e for e in music if e['event']==ev]
        assert len(bus)==1 and bus[0]['pid']==run['pid'] and bus[0]['formal_send']=='Master'
        for k,target in NAMES.items():
            b=bus[0]['buses'][k]
            assert b['send']==target and abs(b['linear']-.7)<.00001
    assert not any('fail' in e['event'] for e in music)
    assert all(e['bus'] in NAMES for e in music if e['event']=='bgm_route')
    assert all(x.get('lane') not in NAMES for x in t['tracks'] if x.get('channel','').startswith(('voice','se:')))
    assert t['scenes']==job.get('expected_scenes',t['scenes'])
    lines={}
    kept=[e for e in events if e['event']=='line_complete' and e['kept']]
    for e in kept:
        ref=e['reference']
        lines.setdefault(ref['source']+':'+ref['scene'],[]).append(ref['step'])
    assert len(kept)==t['captured_lines'] and len(kept)>=job.get('min_dialogue',0)
    if 'required_line_steps' in job:
        assert t['line_order_verified']
        assert all(lines.get(k)==steps for k,steps in job['required_line_steps'].items())
    assert all(len(lines.get(k,[]))==n for k,n in job.get('required_completed_lines',{}).items())
    assert all(lines.get(k) and lines[k][-1]==step for k,step in job.get('required_last_lines',{}).items())
    for step,choice in job.get('choices',{}).items():
        matches=[e for e in events if e['event']=='choice_confirm' and e['reference']['step']==step]
        assert len(matches)==1 and matches[0]['option_id']==choice['option_id'] and matches[0]['reference']['scene']==choice['scene']
    if job.get('checkpoint_at'):assert t['checkpoint_written']
    seeds=files(out/PROFILE,t['checkpoint_key']) if t['checkpoint_written'] else []
    handoffs=[]
    info={'package':identity,'pid':run['pid'],'desktop':host['desktop_name'],'terminal':t,
          'clock':clock,'lines':len(kept),'elapsed':run['end']-run['start'],'working_set':run['working_set'],
          'checkpoint_files':seeds,'timeline_sha256':digest(out/'timeline.jsonl'),'job_sha256':digest(out/'job.json'),
          'segments':segments(job,t,events,out,stream,handoffs),'video_interval':[stream['first_frame'],stream['last_frame']]}
    if handoffs:info['observed_film_handoffs']=handoffs
    if t.get('movies') or job.get('required_movie'):
        import film_clock
        info['film_cadence']=film_clock.verify(out,job,t,events)
    return info
