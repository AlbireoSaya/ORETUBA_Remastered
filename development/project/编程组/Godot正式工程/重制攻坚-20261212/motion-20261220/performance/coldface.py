"""Offline only. Inspect the approved regression copies, statuses and timestamps.
No saved text, sound bytes, images or shader cache bytes are copied out.
"""
from __future__ import annotations
import sys,struct,re,json,hashlib,bisect,os
from pathlib import Path
from compression import zstd
from diagnose import F,HERE,I,sha
assert __debug__ and sys.dont_write_bytecode and F.drive.upper()=='X:'
tmp={k:os.environ[k] for k in ('TEMP','TMP','TMPDIR')}
assert all(Path(s).resolve().is_relative_to(HERE) for s in tmp.values())
sys.path.insert(0,str(F.parent/'release'))
import motion_pack as pack
os.environ.update(tmp)
REG=I/'regression'
USR=Path('roaming/Wingless/Candidate-20261212-RC02')
FINAL='142da67f2513d3abb977c7b3ea6c2cde4b1efdc64fb32b97072e34ed3547086d'
OLD='20ba6bc8f34294987f291fc57b6e70a42f79a160c421a2b8ec8135da3abe9ba5'
SEED='9a22632c1dd15f4f53250cc760609e5c305d0fd98766b88418fcb54a6e4bc9b0'
LIVE='f7e9f8e9e396c3c51cbbb48c1112e0bc7ab86fa1ad823cbb070122cbcce39ede'
FILES={'face':'motion/faces/portrait.gdshader','display':'motion/actors/display.gdshader'}
UNIFORMS={'face':['motion_arch','speech_weight','motion_blink'],'display':['detail_box_d','prior_at_half','moving_face']}
CACHE={'face':'977017871ce4ce2cb95c59e3bc5e690e103e57fd.cache',
       'old_face':'d216569dc10aa61520fde3619f6696fccc2be55c.cache',
       'display':'b686f8340eb5641a21ae1d7e0a87dea17b57def9.cache'}

def digest(path):
    with path.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()

def read_pack(label,pin):
    root=I/'release'/label
    meta=json.loads((root/'delta.json').read_bytes())
    content=(root/'Wingless.pck').read_bytes()
    assert sha(content)==meta['pck']==pin
    table=pack.pk.parse(content)
    shaders={}
    for role,path in FILES.items():
        found=[k for k,x in table.items() if k.endswith('.gdshader') and all(name.encode() in x for name in UNIFORMS[role])]
        assert found==[path]
        raw=table[path]
        shaders[role]={'key':path,'sha256':sha(raw),'bytes':len(raw),'unique_group':UNIFORMS[role]}
    paths=['formal/player.gd','formal/presentation.gd','motion/bridge.gd','motion/actors/slot.gd',
           'motion/actors/drawing.gd','motion/faces/face.gd','formal/player_storage.gd']
    return table,{'pck':pin,'delta':digest(root/'delta.json'),'modules':meta['modules'],'shaders':shaders,'source_pins':{k:sha(table[k]) for k in paths}}

def caches(folder):
    base=folder/USR/'shader_cache/CanvasShaderGLES3'
    assert base.is_dir() and base.resolve()==base
    seat=json.loads((folder/'seat.json').read_bytes())
    born=(seat['terminal']['creation_time']-116444736000000000)*100
    result={}
    for file in base.glob('*/*.cache'):
        assert file.resolve()==file
        raw=file.read_bytes()
        for role,names in UNIFORMS.items():
            if not all(k.encode() in raw for k in names):continue
            assert file.name in (CACHE[role],CACHE['old_face'] if role=='face' else CACHE[role])
            assert role not in result and raw[:4]==b'GLSC'
            t=file.stat()
            result[role]={'name':file.name,'sha256':sha(raw),'bytes':len(raw),
                'creation_us':round((t.st_birthtime_ns-born)/1000),'last_write_us':round((t.st_mtime_ns-born)/1000),
                'uniforms_all_present':names}
    return result,seat,born

def word(text):
    msg=text.encode('utf8')
    return struct.pack('<II',4,len(msg))+msg.ljust((len(msg)+3)&~3,b'\0')

def clock_from_save(file,sound):
    # Known, signed QA fixture only. Match the typed channel record and
    # position field. Do not deserialize, display, or retain other data.
    raw=file.read_bytes()
    magic,m,n=struct.unpack_from('<III',raw)
    assert magic==0x57534602 and len(raw)==12+m+n and n<2000000
    data=zstd.decompress(raw[12+m:])
    assert len(data)<2000000
    marker=word('sounds')+struct.pack('<II',27,2)
    a=data.index(marker)
    assert data.index(word('presentation'))<a
    w=word('voice')+struct.pack('<II',27,4)+word('path')+word(sound)+word('position')
    at=data.index(w,a)
    assert 0<at-a<1024
    code,saved=struct.unpack_from('<If',data,at+len(w))
    assert code==3 and 0<=saved<6.452
    blank=word('voice')+word('')+word('armed_voice')+struct.pack('<II',27,0)
    end=data.index(blank,at+len(w))
    assert end-at<1024
    chapter=data.index(word('ot_chapter_voice')+struct.pack('<II',27,0),end)
    assert chapter-end<256
    return {'offset_seconds':saved,'matches_formal_voice':True,'voice_empty':True,
        'armed_voice_empty':True,'ot_chapter_voice_empty':True,'sha256':sha(raw)}

def summary_window(timeline,step):
    stamp=next(x for x in timeline['states'] if x[2:] == ['line',step])
    draw=next(x for x in timeline['draws'] if x[0]>=stamp[0] and x[2]==step)
    return {'line':step,'phase':timeline['op'],'line_frame':stamp[1],'draw_frame':draw[1],
        'line_to_draw_us':draw[0]-stamp[0],'first_target_draw_us':draw[0]-timeline['start'],
        'accepted_from_request_us':timeline['accepted']-timeline['start'] if 'accepted' in timeline else None,
        'request':timeline['start'],'line_state':stamp[0],'draw':draw[0],'end':timeline['end']}

def inspect(name):
    root=REG/name
    folder=root/'candidate'
    assert digest(root/'host/Wingless.pck')==FINAL
    clocks,seat,born=caches(folder)
    h={k:digest(folder/k) for k in ['result.json','inputs.json','game.log','seat.json','launch.json']}
    data=json.loads((folder/'result.json').read_bytes())
    live=name=='storyprod01'
    assert (h['result.json']==LIVE)==live
    assert not seat['faults'] and seat['terminal']['cleanup_ok']
    assert data['errors']==(['hiy-window'] if live else [])
    assert all(data['checks'][k] for k in ('read-old','read-new','manual','live-voice'))
    assert '--audio-driver","Dummy"' in (F.parent/'regression/isolate.py').read_text('utf8')
    assert json.loads((folder/'inputs.json').read_bytes())['formal-saves-cleared/slot-02.a.save']==SEED
    cards={v['tag']:v for v in data['cards']}
    timing={v['op']:v for v in data['timeline']}
    frames=[summary_window(timing[op],step) for op,step in [('anchor','line-415'),('advance-ban','line-424'),('readback','line-415')]]
    c=cards['anchor'];voice=c['voice'];a=timing['anchor']; t=frames[0]
    assert c['position']==['OT','s03_03e.sob','line-415'] and voice['bus']=='FormalVoice'
    assert a['frame']==voice['start']==t['draw_frame']==t['line_frame']
    assert voice['playing'] and not voice['paused'] and not c['motion_audio']
    if live:
        assert all(cards[key]['actor_count']==cards[key]['live_nodes']==0 for key in ('intro','page-1','page-2'))
        assert [c['actor_count'],cards['spoken']['actor_count']]==[2,3]
        assert set(clocks)=={'face','display'} and clocks['face']['name']==CACHE['face']
    else:
        assert not clocks and c['actor_count']==0
    saves=folder/USR/'formal-saves-cleared'
    original=clock_from_save(saves/'slot-02.a.save',c['audio_keys']['voice'])
    recent=clock_from_save(saves/'slot-31.a.save',c['audio_keys']['voice'])
    assert original['sha256']==SEED and abs(recent['offset_seconds']-voice['seconds'])<1e-6
    # Slot 31 is a freshly written file between the anchor card and next action.
    # Bound clock translation using only this verified interval.
    filetime=round(((saves/'slot-31.a.save').stat().st_mtime_ns-born)/1000)
    earliest=a['end'];latest=timing['advance-ban']['start']
    assert t['draw']<earliest<latest
    offsets=[filetime-latest,filetime-earliest]
    accepted=[a['accepted']+x for x in offsets]
    drawn=[t['draw']+x for x in offsets]
    measured=[]
    for delta in [offsets[0],round(sum(offsets)/2),offsets[1]]:
        q=seat['samples']
        def nearest(tick):return min(q,key=lambda z:abs(z[0]*1000000-tick-delta))
        lo=nearest(a['accepted']);hi=nearest(t['draw'])
        measured.append({'offset_us':delta,'primary_process_cpu_ms':round((hi[3]-lo[3])*1000,4),
               'private_peak_rise_mib':round((max(v[2] for v in q if lo[0]<=v[0]<=hi[0])-lo[2])/1048576,3)})
    for shader in clocks.values():
        assert accepted[-1]<shader['creation_us']<=shader['last_write_us']<drawn[0]
    transport=[round(voice['seconds']-(z-t['draw'])/1e6,6) for z in (latest,earliest)]
    return {'purpose':'Successful anchor and readback subset only. Later failures are retained.',
        'raw_pins':h,'full_run_pass':data['ok'],'errors':data['errors'],'code':seat['terminal']['returncode'],
        'actor_counts':{key:v['actor_count'] for key,v in cards.items()},
        'mesh_on_canvas':{key:v['mesh'] for key,v in c['on_canvas'].items()},
        'probe':digest(root/'host/story_regression.gd'),'scene':frames,
        'voice':{'frame':voice['start'],'duration_seconds':voice['duration'],'sample':voice['seconds'],
                 'original':original,'next':recent,'sample_after_draw_us':[earliest-t['draw'],latest-t['draw']],
                 'first_draw_position_approx_seconds':transport,
                 'advance_since_cue_approx_seconds':[round(x-original['offset_seconds'],6) for x in transport],
                 'audio_driver':'Dummy','estimate':'Playback rate 1, not a sampled first-frame position. Audio buffer uncertainty is additional.'},
        'accept_to_draw_us':t['draw']-a['accepted'],'slot31_last_write_process_us':filetime,'clock_offset_us':offsets,
        'accepted_window_process_us':accepted,'draw_window_process_us':drawn,'shader_caches':clocks,'cpu_approximations':measured}

def main(label):
    assert re.fullmatch('coldface[0-9]+',label)
    current,latest=read_pack('tools03-motion06',FINAL)
    older,first=read_pack('combined08',OLD)
    assert older[FILES['display']]==current[FILES['display']] and older[FILES['face']]!=current[FILES['face']]
    for path,sections in {
        'formal/presentation.gd':[b'_start_sound(channel, sound.path, sound.loop, sound.position',b'player.play(offset)',b'player.set_meta("start_frame",'],
        'formal/player.gd':[b'_restore_bookmark(bookmark, false,',b'_set_story_paused(false)',b'_present(restored, was_line)'],
        'motion/actors/drawing.gd':[b'_sprite = Sprite2D.new()',b'face.bind(_sprite, features, native)'],
        'motion/actors/slot.gd':[b'canvas_item_add_triangle_array',b'_paint.shader = Display']
    }.items():assert all(bit in current[path] for bit in sections)
    actual={tag:inspect(tag) for tag in ['storyprod01','storynone01','storybad01']}
    comparison={}
    for tag,run in [('cross08','full'),('restores08','restores'),('journey08','journey'),('handoff08','handoff')]:
        folder=REG/tag/run
        assert digest(REG/tag/'host/Wingless.pck')==OLD
        cache,_,_=caches(folder)
        assert cache['face']['name']==CACHE['old_face'] and cache['display']['name']==CACHE['display']
        comparison[tag]={'cache':cache,'result_sha256':digest(folder/'result.json')}
    # Previously recorded trips never drew a story portrait. Do not treat
    # those fast starts as evidence that the portrait program was ready.
    zero={}
    for tag in ['roll05-trip','roll06-trip','prod01-trip','prod02-trip','prod03-intro']:
        folder=I/'metrics'/tag
        data=json.loads((folder/'timing.json').read_bytes())
        pin=json.loads((folder/'launch.json').read_bytes())['sha256']
        n=len(data['lines'])
        assert n and max(k['actors'] for k in data['lines'])==0 and not caches(folder)[0]
        zero[tag]={'pck':pin,'timing':digest(folder/'timing.json'),'rows':n,'actors_max':0,'face_or_display_cache':False}
    result={'tool':digest(Path(__file__)),'current':latest,'older':first,'story':actual,
        'earlier_08_shader_identity_only':comparison,'no_actor_profiles':zero,
        'limits':['Slot31 mtime anchors wall to game ticks within the interval before the next action.',
                  'Cache creation or write is not a compile timer. CPU interval includes drivers and all other threads.',
                  'Missing/bad sidecar tests did not take the opening path, and 08 tested other material.',
                  'Voice progression measures transport only. Hardware output was not captured.']}
    raw=(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode('utf8')
    with (HERE/(label+'.json')).open('xb') as out:out.write(raw)
    for tag,v in actual.items():
        print(tag,'postaccept',v['accept_to_draw_us'],'est',v['voice']['advance_since_cue_approx_seconds'],
              'offset',v['clock_offset_us'],'caches',[(k,e['creation_us'],e['last_write_us']) for k,e in v['shader_caches'].items()])
    print(label,sha(raw),result['tool'])

if __name__=='__main__':main(sys.argv[1])
