"""Independent readback of the already recorded BAN scene. This does not issue a high-mode pass."""
import sys
import numpy as np
from pathlib import Path
from measure_bok07 import raster, numeric, bracket, inside
from hiy07 import PACK, WORK, I, base, need, read, sha, output
from bok07 import OLD
from speaking import KEYS

PROOFS={'bok':'4d5af2ae507f1100861bbeff4bcdf3810ebbbb15c94b5056fb4f8829011316e0',
        'ban':'23512870a20a8e3dff1161789d0e7712cb2a7b070de072c9fb50fec76ee2907d'}

def final_rect(view,local):
    a,b,c,d,tx,ty=numeric(view['final'])
    need(a>0 and d>0 and b==c==0,'non-axis-aligned viewport')
    x,y,w,h=numeric(local)
    return [int(a*x+tx),int(d*y+ty),int(a*w),int(d*h)]

def report(case,label):
    stem=WORK/label
    job=stem/(case+'view')
    previous=read(OLD/'talk'/(case+'.json'))
    proof=WORK/(label+'-proof.json')
    need(sha(proof)==PROOFS[case],'proof')
    stamp=read(proof)
    run=read(stem/'run.json')
    need(sha(stem/'probe.gd')==run['probe']==stamp['given']['probe']==run['files']['story_regression.gd']
         and run['pck']==PACK and run['version']=='combined07' and run['checks']==stamp,'release')
    need(sha(stem/'run.json')==read(job/'launch.json')['pin'] and
         read(job/'inputs.json')['formal-saves-cleared/slot-0'+('1' if case=='bok' else '2')+'.a.save']==stamp['given']['slot'],'same save')
    base.terminal_ok(read(job/'seat.json'))
    need('ERROR:' not in (job/'game.log').read_text('utf8'),'engine')
    r=read(job/'result.json')
    need(r['ok'] and not r['errors'] and r['all_ages'] and r['profile']=='cleared' and
         all(r['checks'].values()) and r['pin']==PACK and r['case']==case+'view','capture')
    need(case=='ban' and label=='banview07' and sha(job/'result.json')=='43521ac0097a32b65e20feb6ddabf3a4be2ea5d7356c4fcc31fbb0fc90fdf2c8','captured BAN')
    need(sha(job/'seat.json')=='8211095a6716eb14bb40dce93ddcc68a99fa834653a66dda7144e0c7a1c50e84' and
         sha(stem/'run.json')=='add1d02dc6ddef398a67f5d37050322b2e2dc9ab5b616dbedeeda94913c440ba','actual run')
    need(sha(Path(__file__).with_name('frame_review07.py'))=='b280cec3b49cf7d702f834c591707991f55d2c8267728a5308fb3bec4096e2d0','original verifier')
    scene,first,prev,line,stage,site,uid,voice,length,peak,silent,sp,ip,pix,vp=KEYS[case]
    page=['OT',scene,'line-'+str(line)]
    location=['OT',scene,'line-'+str(prev)]
    cards={v['tag']:v for v in r['cards']}
    need(cards['anchor']['position']==location and cards['live']['position']==cards['static-control']['position']==page
         and cards['live']['body']==cards['static-control']['body'] and all(c['age_ok'] and not c['motion_audio'] for c in r['cards'])
         and not cards['home']['live_nodes'] and not cards['home']['voice'].get('playing'),'same displayed line')
    # A same-value _change does not emit the setting_changed signal. Verify actual
    # recorded mode, also pin the earlier high/low tests separately in the summary.
    expected='standard'
    layers={'0':'OT:CHR.LPK/ai_05a.elg','1':'OT:CHR.LPK/kaz02i.elg','2':'OT:CHR.LPK/ban01.elg'}
    for tag in ('live','static-control'):
        need({v['slot']: v['key'] for v in cards[tag]['layers'] if v['alpha']==1.0}==layers,'actor composition')
        need(cards[tag]['background']=='OT:PIC.LPK/bg10b.elg','background')
    need(cards['live']['live_nodes']==3 and cards['static-control']['live_nodes']==0,'visible nodes')
    need(cards['anchor']['bridge_mode']==cards['live']['bridge_mode']==expected,'actual live mode')
    items=r['shots']
    need(set(items)=={'open','rest','static'},'missing controls')
    record={}
    images={}
    expected_slot='0' if case=='bok' else '2'
    ids=['bok'] if case=='bok' else ['ai','ban','kaz']
    old=next(v for v in previous['takes']['high']['samples'] if v.get('frame_file')==case+'_high_peak.png')
    old_png=OLD/'talk'/old['frame_file']
    old_sha=read(OLD/'talk/verified.json')['summary'][case]['analysis']['pictures'][old['frame_file']]
    need(sha(old_png)==old_sha,'old image')
    actor='portrait:'+case+'01'
    signed_voice='res://media/'+vp[:2]+'/'+vp+'.ogg'
    for name in ('open','rest','static'):
        shot=items[name]
        capture=job/(name+'.png')
        need(shot['rect']==[1251,141,238,238],'actual face window')
        need(shot['location']==page and sha(capture)==shot['sha256'] and shot['texture_size']==[1920,1080]
             and shot['file_voice']==signed_voice and shot['audio']['bus']=='FormalVoice' and
             shot['audio']['playing'] and not shot['audio']['paused'],'captured page, picture or track')
        image=raster(capture)
        sample=dict(frame=shot['frame'],audio_s=shot['audio']['seconds'],mode=shot['policy']['mode'],sha256=shot['sha256'])
        if name!='static':
            actors=shot['pose']['actors']
            need(sample['mode']==expected and sorted(v['character_id'] for v in actors)==ids and
                 all(v['mouth']==0 for v in actors if v['character_id']!=case),'visible actors')
            subj=next(v for v in actors if v['id']==actor and v['target']==actor and v['key']==expected_slot)
            need(subj['face']['can_speak'] and (subj['mouth']>.77 if name=='open' else subj['mouth']<.02),'actual mouth')
            node=next(v for v in shot['tree']['branch'] if 'face_canvas'in v)
            need(node['tree_vis'] and node['actor']['id']==actor,'actor path')
            face=final_rect(shot,node['face_canvas'])
            mouth=final_rect(shot,node['mouth_canvas'])
            loose=[int(k) for k in numeric(node['face_stretch'])]
            need(loose==old['region'] and face[0]-loose[0] in (239,240) and face[1:]==loose[1:],'origin correction')
            sample.update(actor=actor,mouth=subj['mouth'],face=face,mouth_rect=mouth,layer=node['path'],
                          all_mouths={v['character_id']:v['mouth'] for v in actors})
        else:
            need(sample['mode']=='static' and not shot['pose']['live_nodes'],'static reference')
        need(shot['rect']==face and list(image.shape[:2])==face[2:][::-1],'BAN ROI')
        images[name]=image
        record[name]=sample
    need(record['open']['mouth_rect']==record['rest']['mouth_rect'] and record['open']['face']==record['rest']['face'],'co-registration')
    need(len({s['audio']['stream'] for s in items.values()})==1,'stream replaced')
    roi=[mouth[0]-face[0],mouth[1]-face[1],mouth[2],mouth[3]]
    difference={}
    for a,b in [('open','rest'),('open','static'),('rest','static')]:
        delta=np.max(np.abs(images[a]-images[b]),axis=2)
        difference[a+'-'+b]=bracket(delta,roi)
    need(difference['open-rest']['over32']>0 and difference['open-static']['over32']>0,'insufficient separation')
    pins={f:sha(job/f) for f in ['result.json','game.log','seat.json','inputs.json','launch.json']}
    return dict(case=case,version='final-window-transform-r02',reviewer=sha(Path(__file__)),pack=PACK,
                run=sha(stem/'run.json'),proof=sha(proof),files=pins,seed=stamp['given']['slot'],
                scene=scene,step=page[-1],voice=voice,animation='Live layer only',source_sha256=vp,shots=record,
                resolution=items['open']['texture_size'],final=items['open']['final'],stretch=items['open']['stretch'],
                viewport_rule='window.get_final_transform() * layer.get_global_transform_with_canvas()',
                old_face_rect=old['region'],corrected_face_rect=face,corrected_mouth_rect=mouth,
                local_mouth_roi=roi,delta_max_channel_8bit=difference,old_images_rejected=True,
                notes='BAN actual standard and static. Retained face ROI only, full scene composition by layer records.',
                requested_high_postcheck=False,initial_failure_preserved=True,high_visibility_verified=False,
                audio_driver='Dummy',manual_hearing=False)

if __name__=='__main__':
    who=sys.argv[1]
    need(who=="ban",'subject')
    print(output(WORK/(who+'-frame-review.json'),report(who,who+'view07')))
