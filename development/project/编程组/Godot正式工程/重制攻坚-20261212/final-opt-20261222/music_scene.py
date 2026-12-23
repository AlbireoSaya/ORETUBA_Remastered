"""Observe queue admission and retirements through actual OTV bookmark loads."""
from chapters import *
from overlay import edit

def probe(label,series=''):
    keys=[row['scene']for row in load(GAME/'formal_data/presentation-otv-bgm-program-v1.json')['scenes']]
    if series:keys=series.split(',')
    t=script(False)
    t=edit(t,'\t\titem.static_mem=OS.get_static_memory_usage()', '''		item.static_mem=OS.get_static_memory_usage()
		var q=game._presentation._next_song
		item.player=[q.started,q.served,q.retired,q.late,q.rejected,q.standby_bytes,q.peak_bytes]
		item.channels={}
		for lane in ["otv:bgm:4","otv:bgm:5"]:
			var p:AudioStreamPlayer=game._presentation._audio.get(lane)
			if is_instance_valid(p):
				item.channels[lane]=[p.get_meta("otv_bgm_descriptor",{}).get("cue",-1),p.get_playback_position(),p.playing]
''')
    params={'STORY_MODE':'live','STORY_FIRST':'0','STORY_LIMIT':str(len(keys)),'STORY_OPTIONS':','.join('OTV:'+s for s in keys),'STORY_SETTLE':'18000'}
    r=run_case(label,'entries',t.encode(),818,extra=params)
    assert not r['baseline'] and r['all_ages'] and r['ok'] and not r['reject']
    summary(r)
    prior=load(QA/'windows/vita07/entries/result.json')
    by={e['id']:e for e in prior['entries']}
    detail=[]
    for e in r['entries']:
        original=by[e['id']]
        assert all(e[k]==original[k]for k in ('visible','body','bg','layers','line','state','cursor','overlay','movie'))
        detail.append([e['id'],*e['player'],len(e['channels']),e['after'],original['after']])
    print(detail[-1],sum(a[-2]for a in detail),sum(a[-1]for a in detail),sum(a[-3]for a in detail))
    assert len(detail)==len(keys)
    save_json(QA/'windows'/label/'music.json',detail)
if __name__=='__main__':probe(*sys.argv[1:])
