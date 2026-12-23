"""Verify recorded samples against the signed voice data, never create or play a clip."""
from pathlib import Path
from statistics import median
import math
import hashlib
import json
from regress import need,sha,read,exact

F=Path(__file__).resolve().parents[2]
ROOT=next(p for p in F.parents if (p/'Galgame.md').is_file())
V=ROOT/'临时/Wingless-FullMotion-20261219/formal/voice'
STEP='prelude:p03_01c.sob:text:9348:0'
VOICE='6ebe31f0a99000ccceb729b0ddec57770ca8a91873c3c82d9dfc8722937d4862'
PIC='Prelude:CHR.LPK/hiy07c.elg'
MARK='portrait:hiy07c'
TAGS=('natural','reference','low','modal','actor-muted','track-muted','restored')

def curve():
    p=F/'voice/project/motion/voice/curves.bin'
    need(sha(p)==read(V/'r03/audit-final.json')['data'],'wrong voice bytes')
    with (V/'r03/measurements.jsonl').open(encoding='utf8')as h:
        item=next(json.loads(l)for l in h if VOICE in l)
    with p.open('rb')as h:
        h.seek(item['offset'])
        levels=[v/15 for n in h.read(item['bytes'])for v in (n&15,n>>4)]
    def sample(t):
        need(0<=t<5.101 and math.isfinite(t),t)
        i=math.floor(t*50)
        return levels[i]+(levels[i+1]-levels[i])*(t*50-i)
    return sample

def verify(job,r):
    need(job.is_relative_to(V/'visible') and job.name=='hiy','wrong work')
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
    x=curve()
    counts={}
    errors=[]
    for v in rows:
        actor=v['actor']
        playback=v['audio']
        sm=v['sample']
        need(actor['other_speaking']==0 and actor['exact_count']<=1,'wrong or duplicate speaker')
        if v['phase'] in ['loading','save','after-save','changing','low-ready']:
            continue
        if not playback:continue
        need(playback['bus']=='FormalVoice' and abs(playback['duration']-5.1)<.04 and
             playback['page_slot']==playback['resolved']==playback['source']==VOICE,'track provenance')
        if sm.get('active'):
            need(sm['character_id']=='hiy' and abs(x(sm['position'])-sm['mouth'])<.0001,'wrong curve')
            if actor.get('target')==MARK and actor.get('dynamic') and actor['mix']>=.999 and not v['modal']:
                need(actor['can_speak'] and abs(sm['mouth']-actor['mouth'])<.0001,'actor mismatch')
                errors.append(abs(playback['seconds']-sm['position']))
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
                 all(a['quality']==('low'if phase=='low'else'high') for a in active),phase)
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
    return dict(scene=r['anchor'],initial_step=r['entry'],visited=len(r['visits']),first_audio=natural[0]['audio'],
               first_full=first['audio'],first_visible_ms=first['ms']-r['depart']['ms'],
               first_state_ms=r['enter'][0]['ms']-r['depart']['ms'],first_draw_ms=natural[0]['ms']-r['depart']['ms'],
               body=r['arrive']['body'],clock_error_median_s=median(errors),clock_error_max_s=max(errors),
               checked_active=len(errors),counts=counts,paused_drift=abs(a['seconds']-b['seconds']),
               origin=origin,peak=max(v['actor']['mouth'] for v in opened),
               open_samples=len(opened),pause_samples=len(closed),other_speaking=max(v['actor']['other_speaking'] for v in rows),
               faces=r['faces'],manual_visual_review='only on mismatch',audio_driver='Dummy')
