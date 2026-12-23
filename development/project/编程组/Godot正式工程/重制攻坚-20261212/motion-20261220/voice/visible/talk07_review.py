"""Read-only talk07 identity recheck. Rendering is a separate gate."""
import math
import json
from pathlib import Path
from hiy07 import F,I,WORK,PACK,DELTA,read,sha,need,base,output
from bok07 import OLD
from speaking import KEYS
JOB=OLD/'talk'
VOICE=I/'voice/r03'
TALK='9f388a66d9589900fda153d0bb442b029dcc196ebce5b7feb57e32fea02ea1de'
ARGS='6365e423b92b388656ee1d85a6ce13c09dea8685be8da67d8dc670f6eb6deba9'

def records():
    need(sha(OLD/'complete.json')==ARGS and sha(JOB/'verified.json')==TALK,'signed job')
    old=read(JOB/'verified.json')
    need(sha(OLD/'run.json')==old['run'] and all(sha(JOB/f)==pin for f,pin in old['evidence'].items()),'detached result')
    hint=read(OLD/'run.json')
    result=read(JOB/'result.json')
    need(result['all_ages'] and result['ok'] and all(result['checks'].values()) and
         result['pin']==hint['pck']==PACK and hint['version']=='combined07','base')
    need(sha(OLD/'probe.gd')==hint['checks']['trial']['generated'],'probe')
    vid=I/'release/combined07/delta.json'
    need(sha(vid)==DELTA,'release')
    delta=read(vid)
    need(sha(F/'voice/project/motion/voice/curves.bin')==delta['overlay']['motion/voice/curves.bin']['sha256'],'pack curves')
    out={}
    for case in ('bok','ban'):
        src=JOB/(case+'.json')
        digest=sha(src)
        need(digest==result['frozen'][case]==old['summary'][case]['sha256'],'recording')
        out[case]=assess(case,read(src),old['summary'][case]['analysis'],hint['checks']['speakers'][case],delta)
        out[case]['capture']=digest
    return dict(version='talk07-by-character-r01',code=sha(Path(__file__)),verified=TALK,complete=ARGS,
                old_result=sha(JOB/'result.json'),probe=sha(OLD/'probe.gd'),analysis=out,
                scope='Only audio, speaker, expression and channel state. Face visibility is a separate question.',
                limitations='BOK 14 clipped PNGs have identical bytes. They show a ceiling, not an animated mouth.')

def assess(case,r,observed,anchor,delta):
    scene,first,prev,line,stage,site,uid,voice,length,peak,silent,sp,ip,pix,vp=KEYS[case]
    step='line-'+str(line)
    asset='portrait:'+case+'01'
    old_id='portrait:bok01b'
    path='res://media/'+vp[:2]+'/'+vp+'.ogg'
    need(anchor['voice']==vp and anchor['recording']==voice and r['request']['step']==step and
         r['all_ages'] and r['ok'] and r['profile']=='cleared','anchor')
    folder=base.DATA/'执行稿/r07'
    entry=next(a for a in read(folder/'manifest.json')['scenes'] if a['scene']==scene and a['source']=='OT')
    chapter=folder/entry['file']
    need(sha(chapter)==entry['sha256']==sp==anchor['chapter'],'chapter')
    story=read(chapter)['steps']
    pos=next(i for i,e in enumerate(story)if e['id']==step)
    need(story[pos-2]['id']==f'line-{prev}' and story[pos-1]['id']==f'g08:ot_{scene[:-4]}:stage[{stage}]'
         and story[pos]['voice_request']==voice,'script order')
    desc='motion/identity/profile-'+case+'.json'
    profile=F/'identity/project'/desc
    need(sha(profile)==delta['overlay'][desc]['sha256']==anchor['identity'],'source identity')
    people=read(profile)
    for key in ([asset,old_id] if case=='bok' else [asset]):
        need(people[key]['character_id']==case and people[key]['eligible'],'character')
    cards={c['tag']:c for c in r['cards']}
    previous=cards['anchor']['audio_keys']['voice']
    need(previous==cards['restore']['audio_keys']['voice'] and previous!=path,'old audio')
    if case=='bok':
        need(people[asset]['pose_id']==people[old_id]['pose_id']=='bok01','same pose')
        need(previous.endswith('1cc2c839c4a2e1605def6c97249d3ae0d91d653a57c60014c677812669e7b707.ogg') and
             any(v['id']=='line-146' and v.get('voice_request')=='BOK1053' for v in story[:pos]) and
             not story[pos-2].get('voice_request'),'old line')
    with (VOICE/'measurements.jsonl').open(encoding='utf8') as f:
        item=next(json.loads(l) for l in f if vp in l)
    with (F/'voice/project/motion/voice/curves.bin').open('rb') as f:
        f.seek(item['offset'])
        levels=[n/15 for v in f.read(item['bytes'])for n in (v&15,v>>4)]
    modes={}
    for mode,v in r['takes'].items():
        need(v['reached'] and v['settled'] and v['pause_checked'] and v['played']==len(v['emissions'])==1
             and v['emissions'][0]['step']==step and not v['discarded'],'handover')
        logs=v['samples']
        who=[x for x in logs if x['line'] and x['track'].get('playing') and not x['track'].get('paused')]
        need(who and {(x['voice_key'],x['track']['stream'],x['track']['start'])for x in who}==
             {(path,v['emissions'][0]['audio']['stream'],v['emissions'][0]['audio']['start'])},'track identity')
        need(all(x['track']['bus']=='FormalVoice' and abs(x['track']['duration']-length)<.01 for x in who),'bus')
        first_match=next(i for i,x in enumerate(logs) if x['own'])
        need(all(x['own']==1 for x in logs[first_match:]),'stable destination')
        flagged=[]
        currents=[]
        for i,x in enumerate(logs):
            moving=[a for a in x['actors'] if a[3]>.0001]
            need(len(moving)<=1 and all(a[2]==case for a in moving),'wrong actor or simultaneous speech')
            if case=='bok':
                need(len(x['actors'])==1 and x['actors'][0][:3]==['0',old_id if i<first_match else asset,'bok'],'visible row')
            else:
                need({a[2] for a in x['actors']}==({'ai','kaz'} if i<first_match else {'ai','kaz','ban'}),'companions')
            track=x['track']
            sm=x['driver']
            if sm.get('active'):
                need(sm['character_id']==case and x['voice_key']==path,'clock identity')
                q=sm['position']*50
                j=math.floor(q)
                y=levels[j]+(levels[j+1]-levels[j])*(q-j)
                need(abs(sm['level']-y)<.0001,'curve')
                currents.append(x)
            if any(a[1]!=asset and a[3]>.01 for a in x['actors']):
                need(case=='bok' and i<first_match and x['line'] and x['voice_key']==path and
                     sm['active'] and track['playing'] and not track['paused'] and moving[0][1]==old_id,'not a handover')
                flagged.append(x['frame'])
        raw=observed['tests'][mode]
        need(raw['wrong']==flagged and all(raw['verdict'][k] for k in raw['verdict'] if k!='other_actors_quiet'),
             'original coverage')
        need(all(x['mouth']==0 for x in who if not x['driver']['active'] and x['track']['seconds']>=length-.01),'tail')
        aligned=[x for x in currents if x['own']]
        need(max(x['mouth'] for x in aligned)>.75 and min(x['mouth'] for x in aligned)==0,'peak or silence')
        modes[mode]=dict(samples=len(logs),native=len(who),active=len(currents),on_target=len(aligned),
                         previous_visual_records=first_match,target_frame=logs[first_match]['frame'],
                         voice_s_when_target_appeared=logs[first_match]['track']['seconds'],old_false_positives=flagged,
                         mouth_peak=max(x['mouth']for x in aligned),target_closed=sum(x['mouth']==0 for x in aligned),
                         different_actor_speaking=0,simultaneous_speaking=0,
                         # Draw and live driver are read at different points in a frame.
                         asynchronous_differences=sum(abs(x['driver']['level']-x['mouth'])>.001 for x in aligned))
    images=observed['pictures']
    need(len(images)==14 and all(sha(JOB/n)==h for n,h in images.items()),'crop hashes')
    return dict(scene=scene,stage=stage,chapter_sha=sp,new_step=step,old_step=f'line-{prev}',former_track=previous,
                new_track=path,new_voice=voice,prior_was_same_actor=(case=='bok'),modes=modes,
                cuts_distinct=len(set(images.values())),old_all_observed=observed['all_observed'])

if __name__=='__main__':print(output(WORK/'talk07-recheck.json',records()))
