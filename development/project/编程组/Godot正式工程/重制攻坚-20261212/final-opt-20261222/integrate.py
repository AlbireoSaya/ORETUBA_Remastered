"""One Windows build, one set of media. Keep J1's derived clocks and BGM routes capture-only."""
from paths import *
from overlay import block,edit,read
import re

MANAGED='Engine.has_meta(&"wingless_movie_recording")'
def native():
    path=QA/'native/WinglessRaster.dll'
    pins=json.loads((path.parent/'build.json').read_bytes())
    assert pins[path.name]==digest(path) and pins['raster.c']==digest(HERE/'native/raster.c')
    assert pins['movie.inc']==digest(HERE/'native/movie.inc')
    assert pins['checksum.inc']==digest(HERE/'native/checksum.inc')
    assert pins['wave.inc']==digest(HERE/'native/wave.inc')
    assert pins['pose.inc']==digest(HERE/'native/pose.inc')
    assert pins['blend.inc']==digest(HERE/'native/blend.inc')
    for inc in sorted((HERE/'native').glob('*.inc')):
        assert pins[inc.name]==digest(inc),inc.name
    return path
def include(src,new):
    blob=native()
    import pck40
    adapted=pck40.parse((SRC/'wingless_display_1440.pck').read_bytes())
    k='window_settings.gd'
    side='formal/ui/h12_sides.gdshader'
    assert set(adapted)=={k,side}
    assert digest(SRC/'wingless_display_1440.pck')==json.loads((QA/'unchanged.json').read_bytes())['wingless_display_1440.pck']
    new[side]=adapted[side]
    t=adapted[k].decode('utf8')
    t=edit(t,'\tif window.min_size != MINIMUM_SIZE:', '''	if %s:
		window.mode = Window.MODE_WINDOWED
		window.borderless = true
		window.content_scale_size = DEFAULT_SIZE
		window.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
		window.size = PREFERRED_SIZE
		return PREFERRED_SIZE
	if window.min_size != MINIMUM_SIZE:''' % MANAGED)
    new[k]=t.encode()
    k='system/hub.gd'
    new[k]=edit(src[k].decode(),'var saved: Variant = cfg.get_value("formal_ui","window_position",null)',
      'var saved: Variant = cfg.get_value("formal_ui","window_position") if cfg.has_section_key("formal_ui","window_position") else null').encode()
    # The UI reapplies display preferences after parsing command-line flags.
    # Leave the player's settings alone. Offline time is already fixed at 60.
    t=edit(new[k].decode(),'Engine.max_fps = ui.values.frame_cap','Engine.max_fps = 0 if '+MANAGED+' else ui.values.frame_cap')
    t=edit(t,'DisplayServer.VSYNC_ENABLED if ui.values.vsync else DisplayServer.VSYNC_DISABLED',
           'DisplayServer.VSYNC_ENABLED if ui.values.vsync and not '+MANAGED+' else DisplayServer.VSYNC_DISABLED')
    t=edit(t,'var mute: bool = ui.values.mute_unfocused and not _was_focused',
           'var mute: bool = ui.values.mute_unfocused and not _was_focused and not '+MANAGED)
    # Retain the normal 90ms gain sampling cadence. At offline speed a
    # wall-clock poll would hold the 45% voice duck for a random number of
    # movie frames. Reset the poll phase on entering and leaving the story.
    t=edit(t,'var _voice_check := 0','var _voice_check := 0\nvar _movie_playing := false')
    t=edit(t,'\tif now >= _voice_check:\n\t\t_voice_check = now+90', '''	var gain_clock := now
	if %s:
		gain_clock = floori(float(Engine.get_frames_drawn())*(1000.0/60.0))
		if _movie_playing != host._playing:
			_movie_playing = host._playing
			_voice_check = 0
	if gain_clock >= _voice_check:
		_voice_check = gain_clock+90'''%MANAGED)
    new[k]=t.encode()
    new['fast/raster.gdextension']=(HERE/'fast/raster.gdextension').read_bytes()
    new['.godot/extension_list.cfg']=src['.godot/extension_list.cfg']+b'res://fast/raster.gdextension\n'
    k='formal/ui/player_ui.gd'
    new[k]=edit(src[k].decode(),'func autosave_complete(key:String) -> void:\n',
      'func autosave_complete(key:String) -> void:\n\tif '+MANAGED+':\n\t\treturn\n').encode()
    new[k]=edit(new[k].decode(),'func _show_feedback(message:String,persistent:bool,card:PackedStringArray=[]) -> void:\n',
     'func _show_feedback(message:String,persistent:bool,card:PackedStringArray=[]) -> void:\n\tif '+MANAGED+' and (message in ["已切换到全通进度。","已切换到个人进度。","已自动存档。"] or (card.size()==3 and card[2] in ["save","load"] and not persistent)):\n\t\treturn\n').encode()
    new['fast/boot.gd']=edit(read('fast/boot.gd'),'@RASTER@',digest(blob)).encode()
    new['fast/prepare.gd']=(read('fast/prepare.gd')+'\n\n'+read('triangle.gdpart')).encode()
    k='formal/title_startup.gd'
    t=src[k].decode()
    new[k]=edit(t,'\t_startup_windowed_size = WindowSettings.apply_startup_window(get_window(), settings)','''	_startup_windowed_size = WindowSettings.apply_startup_window(get_window(), settings)
	var boot:Node=get_node_or_null("/root/WinglessBoot")
	if boot!=null and not boot.has_node("WarmPortrait") and DisplayServer.get_name()=="Windows" \\
			and settings.get_value("formal_ui","motion_quality","auto")!="off" and settings.get_value("formal_ui","reduce_motion",false)!=true:
		var warm:=preload("res://fast/prepare.gd").new()
		warm.name="WarmPortrait"
		boot.add_child(warm)''').encode()
    k='formal/presentation_movie.gd'
    t=new.get(k,src[k]).decode()
    t=edit(t,'\t_video.paused = _paused\n\t_watch_video.call_deferred(_operation)', '''	_video.paused = _paused
	if %s and not _paused:
		_prime_capture(path)
	_watch_video.call_deferred(_operation)'''%MANAGED)
    t=edit(t,'\t\t_observe_video_texture(true)','\t\tif _capture_film and not _paused:_pace_capture()\n\t\t_observe_video_texture(true)')
    t=edit(t,'\t_frame_submissions += 1','\t_frame_submissions += 1\n\tif _capture_film:_mark_capture_frame()')
    t=edit(t,'\tfinished.emit(_last_receipt)','\tif _capture_film:_last_receipt["capture_film"]=_capture_report()\n\tfinished.emit(_last_receipt)')
    new[k]=(t+'\n\n'+read('film.gdpart')).encode()
    prior=ATTACK/'capture-20261213/story/recording.gd'
    assert digest(prior)=='99f3c38cf61e803d92711793f96e1cb0492acbb544920758f5298c6ac7db95c6'
    rec=prior.read_text(encoding='utf8')
    rec=edit(rec,'_log("movie_return", {"status": status, ',
      '_log("movie_return", {"status": status, "submitted":receipt.get("capture_film",{}), ')
    rec=edit(rec,'_log("movie_begin", {"movie_id": identity, "reference": reference, "op": op,',
      '_log("movie_begin", {"movie_id": identity, "reference": reference, "op": op, "first_draw":movie.get("_film_drawn"),')
    rec=edit(rec,'Vector2i(1280, 960)','Vector2i(1440, 1080)',2)
    # Title boot finishes whenever disk/compilation catches up. Whole mixer
    # pages (512 at 48kHz) only coincide with 800-sample frames every 16
    # draws. Begin in the same process phase, before any bookmarked audio
    # or the earliest kept card. Never add frames inside an armed segment.
    rec=edit(rec,'\tif entry["kind"] == "slot":\n\t\tvar key: String', '''	var before_sync := _frame()
	await get_tree().process_frame
	while not ended and _frame() % 16 != 0:
		await get_tree().process_frame
	if ended or not is_instance_valid(player):
		return
	_log("mixer_boundary", {"kind": entry["kind"], "waited": _frame()-before_sync, "phase": _frame()%16})
	if entry["kind"] == "slot":
		var key: String''')
    rec=edit(rec,'\t_log("title_ready", {"client":', '''	if Engine.max_fps != 0 or DisplayServer.window_get_vsync_mode() != DisplayServer.VSYNC_DISABLED:
		_finish("offline output throttled by display preferences", 3)
		return
	_log("title_ready", {"vsync":DisplayServer.window_get_vsync_mode(),"cap":Engine.max_fps,"client":''')
    # The recorder can keep a retrospective title/card lead. Arm before
    # its earliest possible kept frame and retain the engine's frame numbers.
    rec=edit(rec,'\ttitle_frame = _frame()', '''	title_frame = _frame()
	if entry.kind=="menu" or (entry.kind=="title" and capture_start.is_empty()):
		_arm_movie()''')
    rec=edit(rec,'\tchapter_id = player._node_id(ref)','''	chapter_id = player._node_id(ref)
	if capture_start.is_empty() or capture_start==[ref.get("source",""),ref.get("scene","")]:
		_arm_movie()''')
    rec=edit(rec,'\t\tif first_kept:\n','\t\tif first_kept:\n\t\t\t_arm_movie()\n')
    rec,n=re.subn(r'(?m)^(\t+)alternate_lead = _frame\(\)$',r'\1alternate_lead = _frame()\n\1_arm_movie()',rec)
    assert n==3
    rec=edit(rec,'\tmovie_live = video.stream_position\n','''	movie_live = video.stream_position
	if not _armed_once and movie_live>0 and video.get_stream_length()>65.0 and video.get_stream_length()-movie_live<=1.5 \\
			and Engine.get_write_movie_path().ends_with(".wfr") and ClassDB.class_exists(&"WinglessRaster"):
		ClassDB.class_call_static(&"WinglessRaster",&"arm_movie",true)
''')
    rec=edit(rec,'\t\t\tmovie_previous = ""','''			movie_previous = ""
			if not _armed_once and Engine.get_write_movie_path().ends_with(".wfr") and ClassDB.class_exists(&"WinglessRaster"):
				ClassDB.class_call_static(&"WinglessRaster",&"arm_movie",false,false)''')
    rec+='''

var _armed_once:=false

func _arm_movie() -> void:
	if _armed_once:return
	_armed_once=true
	if Engine.get_write_movie_path().ends_with(".wfr") and ClassDB.class_exists(&"WinglessRaster"):
		ClassDB.class_call_static(&"WinglessRaster",&"arm_movie")
		_log("movie_armed", {})
'''
    rec=edit(rec,'\tif Engine.get_process_frames() % 15 == 0 and FileAccess.file_exists(stop_path):',
        '\tif Engine.get_process_frames() % 15 == 0 and (FileAccess.file_exists(stop_path) or FileAccess.file_exists(output.get_base_dir().path_join("STOP"))):')
    rec=edit(rec,'\tvar result := {"reason": reason, "code": code, "op_first": op_first, "start_frame": start_frame,',
        '''	var result := {"reason": reason, "code": code, "op_first": op_first, "start_frame": start_frame,
			"accelerated":ClassDB.class_exists(&"WinglessRaster"),"decode":load("res://fast/art.gd")._stats.duplicate(),''')
    new['fast/recording.gd']=rec.encode()
    # In a movie there is no sound-card clock to interpolate, and host
    # microseconds are unrelated to the time heard in the resulting file.
    k='motion/events/beat.gd'
    t=edit(new.get(k,src[k]).decode(),'Time.get_ticks_usec()','_clock_usec()',2)
    t=edit(t,'\tif _output_latency < 0. or _last_stage != stage.get_instance_id():',
      '\tif '+MANAGED+':\n\t\t_output_latency = 0.\n\telif _output_latency < 0. or _last_stage != stage.get_instance_id():')
    t=edit(t,'\tif not player.stream_paused:', '\tif not player.stream_paused and not '+MANAGED+':')
    t+='''\nstatic func _clock_usec() -> int:
	if %s:
		return floori(float(Engine.get_frames_drawn()) * (1000000.0/60.0))
	return Time.get_ticks_usec()
'''%MANAGED
    new[k]=t.encode()
    k='formal/presentation.gd'
    t=new[k].decode('utf8')
    t=edit(t,'\t\tplayer.bus = "FormalMusic"\n\telif channel.begins_with("se:"):',
            '''		player.bus = "FormalMusic"
		if %s:
			player.set_meta("j1_story_music", channel)
	elif channel in ["otr:bgm", "otr:bgm:out"] and %s:
		player.set_meta("j1_story_music", channel)
	elif channel.begins_with("se:"):'''%(MANAGED,MANAGED))
    new[k]=t.encode()
    k='formal/np_r10_audio.gd'
    t=src[k].decode()
    new[k]=edit(t,'\tplayer.name = "NPR10Audio_', '\telif '+MANAGED+' and key in ["0", "1"] and slot["stage"] in PAIR_STAGES:\n\t\tplayer.set_meta("j1_story_music", "np:bgm:" + key)\n\tplayer.name = "NPR10Audio_').encode()
    k='formal/age_intermission.gd'
    t=src[k].decode()
    new[k]=edit(t,'Time.get_ticks_usec()', '(floori(float(Engine.get_process_frames()) * 1000000.0 / 60.0) if '+MANAGED+' else Time.get_ticks_usec())',2).encode()
    k='formal/ui/h12_reading_note.gd'
    t=src[k].decode()
    # The current note uses frame delta, including multipage banners, instead of
    # the old absolute clock. Private Windows desktops do not have stable focus.
    t=edit(t,'shown_at=Time.get_ticks_msec()', 'shown_at=floori(float(Engine.get_process_frames()) * 1000.0 / 60.0) if '+MANAGED+' else Time.get_ticks_msec()')
    t=edit(t,'if not (_prefs.get("note_hover_pause",false) and _question.is_hovered()) and (DisplayServer.get_name()=="headless" or _focus_window==null or _focus_window.has_focus()):',
       'if '+MANAGED+' or (not (_prefs.get("note_hover_pause",false) and _question.is_hovered()) and (DisplayServer.get_name()=="headless" or _focus_window==null or _focus_window.has_focus())):')
    new[k]=t.encode()
    script=HERE/'j1_clock_r02.gd.in'
    assert digest(script)=='c967faf186ae3d9bad44c52c7f56055e9f3ece7a2dca6f88e0b3ddc074d93ee5'
    hooks={k:{'original_sha256':sha(src[k]),'patched_sha256':sha(new[k])} for k in (
        'formal/presentation.gd','formal/age_intermission.gd','formal/ui/h12_reading_note.gd','formal/np_r10_audio.gd')}
    pin=sha(json.dumps(hooks,sort_keys=True).encode())
    t=script.read_text(encoding='utf8')
    t=edit(t,'j1-frame60-bgm70-r02','j1-frame60-bgm70-1440-r03')
    t=block(t,'\tvar host := out.path_join("host")','\tevents = FileAccess.open(','''	manifest = {"id":TAG,"fps":60,"scripts":%s,"overlay_sha256":"%s"}
	if not %s or Engine.get_write_movie_path().is_empty():
		_fail("recording mode required")
		return
	for key: String in manifest.scripts:
		if FileAccess.get_sha256("res://" + key) != manifest.scripts[key].patched_sha256:
			_fail("integrated clock mismatch " + key)
			return'''%(json.dumps(hooks,separators=(',',':')),pin,MANAGED))
    new['fast/clock.gd']=t.encode()

def override():
    base=(SRC/'override.cfg').read_bytes()
    assert base==b'[autoload]\n\nWinglessDisplay1440="*res://wingless_display_1440.gd"\n'
    return b'''[autoload]
WinglessBoot="*res://fast/boot.gd"

[display]
window/size/viewport_width=1440
window/size/viewport_height=1080
window/size/window_width_override=1440
window/size/window_height_override=1080

[editor]
movie_writer/mix_rate=48000
movie_writer/video_quality=0.95
movie_writer/ogv/audio_quality=0.90
movie_writer/ogv/encoding_speed=4
movie_writer/ogv/keyframe_interval=64
'''
