"""Queue a single known OTV cue. Only source commands can bind it to a lane."""
from overlay import edit,read

def presentation(t):
    t=edit(t,'var _otv_candidate_view\n','''var _otv_candidate_view
var _next_song:=preload("res://fast/cue.gd").new()

func _schedule_otv_song(plan,scene:String,done:Dictionary)->void:
	if not _muted and is_inside_tree():_next_song.schedule(_catalog,plan,scene,done)

func _take_otv_song(path:String,row:Array)->AudioStreamWAV:
	return _next_song.take(path,row)

''')
    t=edit(t,'func _process(delta: float) -> void:\n','func _process(delta: float) -> void:\n\t_next_song.poll()\n')
    t=edit(t,'func _exit_tree() -> void:\n','func _exit_tree() -> void:\n\t_next_song.close()\n')
    t=edit(t,'func clear_presentation(preserve_generation:=false) -> void:\n','func clear_presentation(preserve_generation:=false,keep_song:=false) -> void:\n\tif not keep_song:_next_song.discard()\n')
    # The normal restore clears outgoing players after the next scene has
    # already requested its track. Keep only that unbound read alive.
    t=edit(t,'\tclear_presentation()\n\totv_source_restore_ok = not value.has("otv_source_stage")',
              '\tclear_presentation(false,restore_otv and not saved_active.is_empty())\n\totv_source_restore_ok = not value.has("otv_source_stage")')
    t=edit(t,'\tif restore_otv:set_meta(AudioOTV.LOGICAL_META, value.get("otv_source_audio", {}).get("bgm", -1))',
              '''	if restore_otv:
		set_meta(AudioOTV.LOGICAL_META, value.get("otv_source_audio", {}).get("bgm", -1))
		_schedule_otv_song(otv_view.bgm_plan,saved_active.scene,saved_actual)''')
    return t

def view(t):
    # The plan is only a hint. A failed stage admission must never trigger
    # audio, commit marks, affect saved state or suppress a real play action.
    t=edit(t,' var checks:=preload("res://fast/sound_checks.gd").new()',''' if saved.is_empty() and host.has_method("_schedule_otv_song"):host._schedule_otv_song(bgm_plan,sn,{})
 var checks:=preload("res://fast/sound_checks.gd").new()''')
    t=edit(t,'  for id:String in prior:actual[id]=true','''  for id:String in prior:actual[id]=true
  if host.has_method("_schedule_otv_song"):host._schedule_otv_song(bgm_plan,sn,actual)''')
    return edit(t,' actual[action.id]=true\n return true',''' actual[action.id]=true
 if action.command=="audio.otv_source_bgm" and host.has_method("_schedule_otv_song"):
  host._schedule_otv_song(bgm_plan,active.scene,actual)
 return true''')

def audio(t,bgm):
    key='file' if bgm else 'path'
    frames='frames' if bgm else 'effective_frames'
    use='host._take_otv_song(path,record) if host.has_method("_take_otv_song") else FastData.wave(path)' if bgm else 'FastData.wave(path)'
    t=edit(t,f''' var stream:AudioStream=host._catalog.audio(t.{key})
 if not stream is AudioStreamWAV:return null
 var wave:AudioStreamWAV=stream.duplicate()''',f''' var wave:AudioStreamWAV
 if record.is_empty():
  # A legacy resource may be shared and needs a private loop descriptor.
  var stream:AudioStream=host._catalog.audio(t.{key})
  if not stream is AudioStreamWAV:return null
  wave=stream.duplicate()
 else:
  # Each enrolled packet is authenticated and creates a one-use stream.
  wave={use}
 if wave==null:return null''')
    t=edit(t,f' or wave.data.size()!=int(t.{frames})*int(t.channels)*2:return null',f''':return null
 if record.is_empty():
  if wave.data.size()!=int(t.{frames})*int(t.channels)*2:return null
 elif int(record[6])!=int(t.{frames}) or roundi(wave.get_length()*wave.mix_rate)!=int(t.{frames}):return null''')
    return t

def install(src,new):
    new['fast/cue.gd']=read('fast/cue.gd').encode()
    for key,fn in [('presentation',presentation),('otv_full_scene_view',view),('presentation_audio_otv',lambda t:audio(t,True)),('presentation_se_otv',lambda t:audio(t,False))]:
        path='formal/'+key+'.gd'
        new[path]=fn(new.get(path,src[path]).decode()).encode()
