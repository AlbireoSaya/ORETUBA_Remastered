"""Recheck the immutable, existing hiy07 capture. No seat, audio, images or saved games."""
from statistics import median
import re
from pathlib import Path
from hiy07 import F, I, WORK, LABEL, PACK, DELTA, output, base, need, read, sha, exact
from timing07 import STEP, VOICE, PIC, MARK, TAGS, curve

ROOT=WORK/'hiy07'
JOB=ROOT/'hiy'
PRE=WORK/'hiy07-proof.json'
STAGE='prelude_stage_chapters_wide.gd'
CASE='p03_01c.sob'
HELD=(333,334)

def evidence():
    need(sha(PRE)=='08f825a8f59c9b3a86919c8d7b891c810939e4033b77dcd62c7d87097f016b56','proof')
    need(sha(ROOT/'run.json')=='fb02e454db98983e45db127405f8247458c9bbcee4c1947b1b2ccc01f7f249a4','run')
    need(sha(JOB/'result.json')=='3db66e6d1f09e59fcf6d1e1d2eca290a3755fee7ba9670ace169fde844169199','trace')
    need(sha(JOB/'seat.json')=='76a4210eac8e78d668e0fe11b9baab5229503be794e625f1d14106304c902f0c','seat')
    base.terminal_ok(read(JOB/'seat.json'))
    done=read(ROOT/'run.json')
    checks=read(PRE)
    need(done['checks']==checks and done['pck']==PACK and done['version']==LABEL and done['mode']=='live','assembly')
    need(done['files']['story_regression.gd']==sha(ROOT/'probe.gd')==checks['given']['probe'] and
         done['files']['Wingless.pck']==PACK,'actual scripts')
    need(sha(Path(__file__).with_name('timing07.py'))==checks['given']['verifier'] and
         sha(Path(__file__).with_name('hiy07.py'))==checks['given']['launcher'],'original code')
    need(read(JOB/'launch.json')['pin']==sha(ROOT/'run.json') and
         read(JOB/'launch.json')['seed']==done['seed']==sha(JOB/'inputs.json'),'launcher')
    need(set(read(JOB/'inputs.json'))=={'content-rating.cfg','formal-save-mode/active.a.dat'},'no preset override')
    log=(JOB/'game.log').read_text('utf8')
    need(log and not re.search(r'SCRIPT ERROR|ERROR:|adaptation|正式剧情停止在|Parse Error',log),'log')
    r=read(JOB/'result.json')
    need(r['ok'] and not r['errors'] and r['case']=='hiy' and r['mode']=='live'
         and r['pin']==PACK and r['all_ages'] and r['profile']=='cleared' and len(r['checks'])==28 and
         all(r['checks'].values()),'story')
    c=r['cards'][-1]
    need(c['tag']=='home' and not c['live_nodes'] and not c['voice'].get('playing') and c['actor_count']==0 and
         all(k['age_ok'] and not k['motion_audio'] for k in r['cards']),'exit or duplicate audio')
    dp=I/'release'/LABEL/'delta.json'
    need(sha(dp)==DELTA,'delta')
    d=read(dp)
    need(d['pck']==PACK and d['diagnostic'] and not d['publishable'],'trial')
    overlay=d['overlay']
    files=['motion/actors.gd','motion/actors/hooks.gd','motion/actors/slot.gd',
           'motion/bridge.gd','motion/voice.gd','motion/voice/curves.bin','candidate_stage_p020304.gd',
           'motion/identity/profile-hiy.json','system/settings.gd']
    pins={name:sha(F/overlay[name]['owner']/'project'/name) for name in files}
    need(all(value==overlay[name]['sha256'] for name,value in pins.items()),'source drift')
    pins[STAGE]=sha(I/'base/project'/STAGE)
    need(d['prelude_parents'][STAGE]==pins[STAGE],'stage drift')
    table=base.DATA/'prelude-image-admission'
    selected=next(x for x in read(table/'index.json')['scenes'] if x['scene']==CASE)
    stage=table/selected['file']
    need(sha(stage)==checks['given']['authoritative_stage']==selected['sha256'],'stage provenance')
    profiles=read(F/'identity/project/motion/identity/profile-hiy.json')
    requests=[]
    calls=read(stage)['calls']
    for pc,call in sorted(calls.items(),key=lambda it:int(it[0])):
        if int(pc)>9308:break
        for item in call['rows']:
            req=item['request']
            if req['role']!='character_image':continue
            digest=item['parts']['main']['sha256']
            matches=[a for a in profiles.values() if a['asset_key']==req['asset_key'] and a['sha256']==digest]
            need(not call['held'] and req['source']=='Prelude' and req['scene']==CASE and len(matches)==1,'source match')
            actor=matches[0]
            need(actor['eligible'] and actor['character_id']==actor['actor_id']=='hiy' and actor['pose_id'] in {'hiy07','hiy07c','hiy07f'},
                 'ambiguous earlier actor')
            requests.append(dict(pc=int(pc),method=call['method'],id=actor['id'],pose=actor['pose_id'],source=req['asset_key'],sha256=digest))
    need(len(requests)==10 and len({a['id'] for a in requests})==6 and requests[-1]['id']==MARK and
         [a['pc'] for a in requests[-3:]]==[8700,8972,9308] and
         [a['pose'] for a in requests[-3:]]==['hiy07','hiy07','hiy07c'],'transition provenance')
    bound={name:sha(exact(JOB/name,JOB)) for name in
           ('inputs.json','seed.json','launch.json','result.json','game.log','seat.json')}
    return r,dict(run=sha(ROOT/'run.json'),proof=sha(PRE),evidence=bound,delta=DELTA,pack=PACK,stage=sha(stage),
                  overlay_and_parent=pins,ordinary_character_requests=requests)

def verify(job,r):
    need(job==JOB and job.is_relative_to(WORK),'wrong work')
    need(r['anchor']['target']==STEP and r['anchor']['image']==PIC and r['anchor']['voice']==VOICE,'target')
    need(r['entry'][:2]==['Prelude','p03_01c.sob'] and r['visits'][-1]==r['anchor']['lead'],'direct ordinary chapter')
    cards={x['tag']:x for x in r['cards']}
    for name in ['live-hiy','end-hiy','back-hiy']:
        c=cards[name]
        need(c['position']==['Prelude','p03_01c.sob',STEP]and c['body']==r['arrive']['body'] and c['age_ok'] and
             c['motion_audio']==0 and c['active_mesh']>=1,name)
    need(not cards['end-hiy']['voice'].get('playing') and r['after']['location'][2]==r['anchor']['following'],'stale')
    rows=r['trace']
    need(rows and all(k in {x['phase']for x in rows}for k in TAGS),'trace')
    need(all(l['ms']<=rr['ms']for l,rr in zip(rows,rows[1:])),'regressed timer')
    first=next(v for v in rows if v['actor'].get('id')==MARK)
    need(first['frame']==335 and first['phase']=='natural' and first['audio']['seconds']<.20,'first exact target')
    need(cards['live-hiy']['policy']['mode']==cards['live-hiy']['bridge_mode']=='standard','auto mode')
    x=curve()
    unknown=[]
    edge=[]
    probe_samples=0
    interpolated=0
    mute_lags=[]
    actual_mismatch=0.
    need(len(rows)==508 and len({v['frame'] for v in rows})==507,'capture length')
    counts={}
    errors=[]
    for i,v in enumerate(rows):
        actor=v['actor']
        playback=v['audio']
        sm=v['sample']
        need(actor['exact_count']<=1,'duplicate speaker')
        if actor['other_speaking']:
            # Old recorder counted every non-HIY07C speaking image as another person.
            # Keep both unobserved expressions explicit. Never relabel an observation.
            need(v['frame'] in HELD and v['phase']=='natural' and actor=={'exact_count':0,'other_speaking':1}
                 and sm['active'] and sm['character_id']=='hiy' and playback['playing'] and v['frame']<first['frame']
                 and v['ms']-r['arrive']['ms']<150 and v['ms']<r['origin_time']['ms'],'unexplained speaker')
            unknown.append(dict(frame=v['frame'],exact_count=0,old_non_target_count=1,voice=sm['character_id'],
                                clip_time=playback['seconds'],since_entry_ms=v['ms']-r['arrive']['ms']))
        if v['frame']>=first['frame'] and v['phase']!='reference':
            need(actor['exact_count']==1 and actor['id']==actor['target']==MARK and actor['slot']=='0','wrong late actor')
        need(playback and playback['instance'],'missing track')
        need(playback['bus']=='FormalVoice' and abs(playback['duration']-5.1)<.04 and
             playback['page_slot']==playback['resolved']==playback['source']==VOICE,'track provenance')
        if sm.get('active'):
            interpolated+=1
            need(sm['character_id']=='hiy' and abs(x(sm['position'])-sm['mouth'])<.0001,'wrong curve')
            if actor.get('target')==MARK and actor.get('dynamic') and actor['mix']>=.999 and not v['modal']:
                need(actor['can_speak'] and abs(sm['mouth']-actor['mouth'])<.0001,'actor mismatch')
                probe_samples+=1
                actual_mismatch=max(actual_mismatch,abs(sm['mouth']-actor['mouth']))
                if playback['playing']:
                    errors.append(abs(playback['seconds']-sm['position']))
                else:
                    need(not actor['mouth'] and not sm['mouth'] and sm['position']>=5. and
                         not rows[i+1]['sample']['active'] and not rows[i+1]['actor']['mouth'],'tail still speaking')
                    edge.append(v['frame'])
        if v['muted'] and (sm.get('active') or actor.get('mouth')):
            before=rows[i-1]
            after=rows[i+1]
            need(v['phase']=='changing' and not before['muted'] and before['sample']==sm and
                 before['actor']['mouth']==actor['mouth'] and after['muted'] and not after['actor']['mouth']
                 and not after['sample']['active'] and after['frame']==v['frame']+1,'sustained mute lag')
            mute_lags.append(dict(frame=v['frame'],last_level=actor['mouth'],next_sample_ms=after['ms']-v['ms']))
    need(tuple(u['frame']for u in unknown)==HELD,'transition window')
    need(max(errors)<.11 and len(mute_lags)==2 and edge==[456,707],'clock or lifecycle edges')
    pause_rows=[v for v in rows if v['modal']]
    need(len(pause_rows)==11 and all(v['audio']['paused'] and not v['sample']['active'] for v in pause_rows)
         and len({v['actor']['mouth'] for v in pause_rows})==1,'modal freeze')
    need(errors and median(errors)<.085,'clock median')
    for phase in TAGS:
        q=[a for a in rows if a['phase']==phase]
        counts[phase]=len(q)
        if phase in ('actor-muted','track-muted'):
            need(any(a['audio'].get('playing') for a in q) and all(
                a['muted'] and not a['sample'].get('active') and not a['actor'].get('mouth') for a in q),phase)
        if phase in ('natural','low','restored'):
            active=[a for a in q if a['sample'].get('active') and a['actor'].get('dynamic') and
                    a['actor'].get('target')==MARK and a['actor']['mix']>=.999]
            need(active and max(a['actor']['mouth']for a in active)>=.55 and
                 all(a['quality']=={'natural':'standard','low':'low','restored':'high'}[phase] for a in active),phase)
    natural=[row for row in rows if row['phase']=='natural']
    first=next(v for v in natural if v['actor'].get('id')==MARK and v['actor'].get('dynamic') and v['actor']['mix']>=.999)
    need(first['audio'].get('playing') and first['audio']['seconds']<1.2,'late first picture')
    need(len({a['audio']['instance']for a in natural if a['audio']})==1,'replacement')
    need(any(1.25<v['audio'].get('seconds',0)<1.99 and v['actor'].get('mouth')==0.0 and
             v['sample'].get('active') for v in natural),'silent interval')
    need(any(not v['audio'].get('playing') and v['actor'].get('mouth')==0.0 and not v['sample'].get('active')
             and v['ms']>first['ms']+2400 for v in natural),'tail')
    before,a,b,after=r['pause']['audio']
    need(a['paused'] and b['paused'] and not after['paused'] and len({v['stream']for v in (before,a,b,after)})==1 and
         abs(a['seconds']-b['seconds'])<.06 and after['seconds']>b['seconds'],'pause')
    origin=r['origin_time']
    request=origin['request']
    need(request['asset_key']==PIC and request['scene']=='p03_01c.sob' and request['site']['pc']==9308 and
         request['source']=='Prelude' and request['role']=='character_image' and origin['page'] in (0,1),'front source')
    opened=[v for v in natural if 2.2<=v['audio'].get('seconds',0)<4.65 and v['actor'].get('mouth',0)>=.78
            and v['actor'].get('dynamic') and v['sample'].get('active') and v['actor'].get('mix',0)>=.999]
    need(opened,'open phase')
    closed=[v for v in natural if 1.25<v['audio'].get('seconds',0)<1.99 and v['actor'].get('mouth')==0.
            and v['actor'].get('dynamic') and v['sample'].get('active') and v['actor'].get('mix',0)>=.999]
    need(closed,'paused mouth')
    need(any(v['quality']=='static' and v['actor']['exact_count']==0 and not v['sample'].get('active') for v in rows
             if v['phase']=='reference'),'static reference')
    need(set(r['faces'])<={'mismatch'},'unexpected diagnostic')
    for tag in r['faces']:
        rec=r['faces'][tag]
        p=exact(job/(tag+'.rgb'),job)
        need(rec['request']['asset_key']==PIC and rec['request']['scene']=='p03_01c.sob' and rec['request']['site']['pc']==9308,'picture')
        need(rec['sha']==sha(p) and p.stat().st_size==rec['rect'][2]*rec['rect'][3]*3,'crop')
        need(any(v['frame']==rec['frame']and abs(v['ms']-rec['ms'])<.00001 and v['phase']==rec['state']for v in rows),'frame origin')
    need(not r['faces'],'sustained mismatch')
    return dict(anchor=r['anchor'],visits=len(r['visits']),checks=len(r['checks']),
                samples=len(rows),unique_draw_frames=len({v['frame'] for v in rows}),
                arrival_clip_s=r['arrive']['voice']['seconds'],first_full_clip_s=first['audio']['seconds'],
                first_full_ms=first['ms']-r['arrive']['ms'],front_confirmed=origin,entry_transition=unknown,
                post_switch_non_target_openings=sum(v['actor']['other_speaking'] for v in rows if v['frame']>=335),
                duplicate_targets=sum(v['actor']['exact_count']>1 for v in rows),
                active_curve_samples=interpolated,active_actor_samples=probe_samples,max_mouth_error=actual_mismatch,
                live_clock_pairs=len(errors),clock_error_median_s=median(errors),clock_error_max_s=max(errors),
                natural_peak=max(v['actor']['mouth'] for v in opened),opened=len(opened),closed_interval=len(closed),
                muted_edges=mute_lags,muted_stable=counts['actor-muted']+counts['track-muted'],
                end_reset_edges=edge,modal_frozen_samples=len(pause_rows),paused_drift_s=abs(a['seconds']-b['seconds']),
                phase_counts=counts,quality=['standard','static','low','high'],audio_driver='Dummy',
                limitations=['非逐图实听。前两处非目标图号只记录数量，旧图具体差分无直接证据。',
                             '切换静音的当帧仍保留上帧开度，下一帧为零。句末声道回零时有一帧缓存仍活跃，开度已为零。',
                             '第 725 帧保存过程中两次绘后回调，统计按采样和独立帧分列。'])

if __name__=='__main__':
    r,bound=evidence()
    report=dict(version='hiy07-recheck-r01',analysis_only=True,immutable_inputs=bound,
                source=sha(Path(__file__)),summary=verify(JOB,r),
                conclusion='目标图已出现后，声源、完整开口、停顿、暂停、回放、恢复与旁人排查通过。切入前两处由语境与调用链证明同一角色，未记录旧图号。')
    print(output(WORK/'hiy07-recheck.json',report))
