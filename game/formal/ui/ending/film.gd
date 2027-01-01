extends Control
const Edge=preload("res://fast/last_frame.gd")
## PresentationMovie owns native FFmpeg lifetime, including the two-frame stop on skip.
signal decision(retry: bool)
const D=preload("res://formal/ui/ending/paper.gd")
const H=preload("res://formal/ui/h12.gd")
const Library=preload("res://formal/ui/ending/library.gd")
const Movie=preload("res://formal/presentation_movie.gd")
var with_photo:=false
var back_requested:=false
var _top:Control
var _decoder
var _bar:Control
var _play_button:Button
var _mute_button:Button
var _progress:HSlider
var _time:Label
var _wait:Label
var _muted:=false
var _unfocused:=false
var _paused:=false
var _leaving:=false
var _failed:=false
var _serial:=0
var _seconds:=0.0
var _shown:=0
var _started:=0
var _volume:=0.0
var _mute_unfocused:=true
var _automatic:=false
var _own_player:=false
var _key: String
var _story_ending:=false

func run(key:String, options:Dictionary, args:Dictionary={}, external=null) -> Dictionary:
	return await _run(key,options,args,external,false)


# Only the verified story cue enters here. Both gallery views use run().
func run_story_ending(key:String, options:Dictionary, args:Dictionary, external) -> Dictionary:
	return await _run(key,options,args,external,true)


func _run(key:String, options:Dictionary, args:Dictionary, external, story:bool) -> Dictionary:
	_story_ending=key in Library.PEOPLE
	if story and external==null:return {"ok":false,"status":"missing_story_owner"}
	if _story_ending:_edge=Edge.acquire(self,key)
	_key=key
	set_meta("ui_no_hover",true)
	_serial+=1
	var current:=_serial
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter=MOUSE_FILTER_STOP
	_mute_unfocused=options.get("mute_unfocused",true)
	_muted=false
	_unfocused=not get_window().has_focus()
	_own_player=external==null
	if _own_player:
		_decoder=Movie.new()
		add_child(_decoder)
		# The gallery sits in the design canvas, unlike the story decoder
		# which already belongs to the full presentation stage.
		H.Frame.fill(_decoder)
	else:
		_decoder=external
	_automatic=not _story_ending and not _own_player and options.get("skip_seen_movies")==true and args.get("h12_seen_film")==true
	_decoder._video.bus="FormalMovie"
	_volume=float(args.get("volume_db",0.0))
	if AudioServer.get_bus_index("FormalMovie")<0:
		_volume+=linear_to_db(maxf(.00001,float(options.get("movie_volume",1.0))))
	var entry:=Library.film(key)
	_seconds=float(entry.get("seconds",0))
	while current==_serial and is_inside_tree():
		var movie_path:=Library.Paths.root().path_join(str(entry.get("file","")))
		_failed=false
		_paused=false
		_leaving=false
		_seeking=false
		# No transport, timed label, focus target or pointer hot zone, even
		# before the first frame or during a paused or retried story film.
		if not _story_ending:_controls()
		_started=Time.get_ticks_msec()
		_shown=_started
		var reply:Dictionary={"ok":false,"status":"index_unavailable","did_attempt_open":false}
		if not entry.is_empty():
			# Opening the pinned file is part of this single playback attempt.
			var source:=FileAccess.open(movie_path,FileAccess.READ)
			reply={"ok":false,"status":"file_unavailable","did_attempt_open":true}
			if source!=null:
				source.close()
				if FileAccess.get_sha256(movie_path)==entry.sha:
					_decoder.set_paused(false)
					var playback:=args.merged({"volume_db":_gain()},true)
					set_process(true)
					reply=await _decoder.play_file(movie_path,playback,{"raster_size":[1920,1080]})
				else:
					reply["status"]="wrong_movie"
		set_process(false)
		if current!=_serial or not is_inside_tree():
			return {"ok":false,"status":"superseded"}
		_retire_controls()
		if _story_ending:_end_release(reply)
		if reply.get("state")=="ended" and reply.get("did_start")==true and reply.get("released")==true:
			return reply
		if reply.get("state")=="cancelled" and reply.get("released")==true:
			return reply
		if reply.get("state")=="superseded":return reply
		_failed=true
		_bar=D.layer(self,"MovieIssue",Rect2(0,0,1280,960),true)
		H.Frame.fill(D.box(_bar,Rect2(0,0,1280,960),Color("#102138"),Color.TRANSPARENT))
		D.title(_bar,"影片暂时无法播放",Rect2(150,344,980,80),39,H.PAPER)
		var issue:="文件不匹配" if reply.get("status")=="wrong_movie" else "请重试，或跳过这段影片。"
		if _story_ending:
			issue=("片尾文件不匹配。" if reply.get("status")=="wrong_movie" else "")+"请重试，或单击鼠标右键继续。"
		D.title(_bar,issue,Rect2(100,433,1080,48),23,Color("#d1dfeb"),"sans")
		var retry:=D.action(_bar,"重试",Rect2(538,536,204,62),_decide.bind(true),"normal","loop")
		if _own_player and not _story_ending:D.action(_bar,"返回",Rect2(315,536,204,62),_back_to_list,"normal","back")
		if not _story_ending and (with_photo or not _own_player):D.action(_bar,"跳过片尾",Rect2(761,536,204,62),_decide.bind(false),"red","next")
		D.start_focus(retry)
		var again:bool=await decision
		if current!=_serial:return {"ok":false,"status":"superseded"}
		_retire_controls()
		if again and _story_ending:
			_density=0.
			_fade_request=-1
			_edge=Edge.acquire(self,key)
		if not again:
			# Never mark failed or skipped files viewed. Preserve the reason for diagnostics.
			return {"ok":true,"state":"cancelled","status":"cancelled","cancel_input":"player_skip",
				"did_start":false,"did_attempt_open":reply.get("did_attempt_open",false),
				"abandoned_before_start":true,"released":true,"input_released":true,
				"original_cleanup_completed":not _decoder.active(),"failure_before_skip":reply.get("status","")}
	return {"ok":false,"status":"superseded"}

var _duration:Label
var _seeking:=false

func _controls() -> void:
	_bar=D.layer(self,"MovieControls",Rect2(0,831,1280,129))
	var shade:=D.gradient(_bar,Rect2(0,0,1280,129),Color("#00000000"),Color("#000000bb"))
	shade.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_play_button=D.tool(_bar,Rect2(38,67,44,44),_pause,"pause","暂停",Color.WHITE,22,Color("#cceaff"))
	_time=D.title(_bar,"00:00",Rect2(92,67,67,44),17,Color.WHITE,"sans")
	_progress=HSlider.new()
	_bar.add_child(_progress)
	H.rect(_progress,169,73,930,32)
	_progress.max_value=maxf(_seconds,.1)
	_progress.step=.1
	_progress.editable=_own_player
	_progress.focus_mode=Control.FOCUS_ALL if _own_player else Control.FOCUS_NONE
	D.slider(_progress,true)
	_progress.drag_started.connect(func():_seeking=true)
	_progress.drag_ended.connect(func(changed:bool):
		_seeking=false
		if changed:_seek_movie(_progress.value))
	_progress.value_changed.connect(func(value:float):
		if not _seeking:_seek_movie(value))
	_duration=D.title(_bar,_clock(_seconds),Rect2(1110,67,72,44),17,Color.WHITE,"sans")
	_mute_button=D.tool(_bar,Rect2(1195,67,44,44),_mute,"mute" if _muted else "sound","静音",Color.WHITE,22,Color("#cceaff"))
	_top=D.layer(self,"FilmActions",Rect2(965 if _own_player else 1090,25,288 if _own_player else 163,59),true)
	D.box(_top,Rect2(Vector2.ZERO,_top.size),Color("#071b31cc"),Color.TRANSPARENT,0,8)
	if _own_player:D.control(_top,"返回",Rect2(10,7,111,45),_back_to_list,"back",18,Color.WHITE,Color("#e0f7ff"))
	var skip:=D.control(_top,"结束播放" if _own_player and not with_photo else "跳过片尾",Rect2(134 if _own_player else 9,7,144,45),_skip,"next",18,Color.WHITE,Color("#e0f7ff"))
	for b in [skip,_play_button,_mute_button]:b.set_meta("ui_tone","silent")

	_wait=D.title(self,"正在缓冲…",Rect2(527,451,226,58),21,H.PAPER)
	_wait.add_theme_stylebox_override("normal",H.box(Color("#11253dcb"),Color("#ffffff55"),1,0))
	_wait.hide()
	H.Frame.watch(self,_layout_controls)


func _layout_controls() -> void:
	if not is_instance_valid(_bar) or not is_instance_valid(_top):
		return
	var view:=H.Frame.bounds(self)
	var room:=view.size.x-H.Frame.DESIGN.x
	_bar.position.x=view.position.x
	_bar.size.x=view.size.x
	_progress.size.x=930.0+room
	_duration.position.x=1110.0+room
	_mute_button.position.x=1195.0+room
	_top.position.x=view.end.x-_top.size.x-27.0


func _back_to_list() -> void:
	if _leaving:return
	back_requested=true
	if _failed:_decide(false)
	else:_skip()

func _seek_movie(seconds:float) -> void:
	if not _own_player or _failed or _leaving or _decoder==null or not _decoder.active() or not _decoder._started:return
	_decoder._video.stream_position=clampf(seconds,0.,maxf(0.,_seconds-.1))
	_shown=Time.get_ticks_msec()

func _retire_controls() -> void:
	for node:Control in [_bar,_wait,_top]:
		if is_instance_valid(node):
			node.hide()
			node.queue_free()
	_top=null
	_bar=null
	_wait=null

func _process(_delta:float) -> void:
	if _failed or _leaving or not _decoder.active():return
	if _automatic and _decoder._started:
		_skip()
		return
	if _story_ending:
		_end_tick()
		return
	var now:=Time.get_ticks_msec()
	_wait.visible=not _decoder._started and now-_started>=550
	var focus:=get_viewport().gui_get_focus_owner()
	_bar.visible=_paused or _seeking or now-_shown<2100 or (_bar.get_global_rect().has_point(get_global_mouse_position()) and _bar.visible) or (focus!=null and _bar.is_ancestor_of(focus) and not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) and focus==_progress)
	_top.visible=_bar.visible or _top.get_global_rect().has_point(get_global_mouse_position()) or (focus!=null and _top.is_ancestor_of(focus))
	var pos:float=_decoder._video.stream_position
	_time.text=_clock(_progress.value if _seeking else pos)
	if not _seeking:_progress.set_value_no_signal(pos)

static func _clock(seconds:float) -> String:
	return "%02d:%02d"%[floori(seconds/60.0),int(seconds)%60]

func _notification(what:int) -> void:
	if what in [NOTIFICATION_APPLICATION_FOCUS_OUT,NOTIFICATION_APPLICATION_FOCUS_IN]:
		_unfocused=what==NOTIFICATION_APPLICATION_FOCUS_OUT
		_update_gain()

func _gain() -> float:
	return -100.0 if _muted or (_mute_unfocused and _unfocused) else _volume+linear_to_db(maxf(.00001,1.-_density))

func _update_gain() -> void:
	if is_instance_valid(_decoder) and is_instance_valid(_decoder._video) and _decoder.active():
		_decoder._video.volume_db=_gain()

func _mute() -> void:
	_muted=not _muted
	if not _story_ending:
		_mute_button.icon=H.icon("mute" if _muted else "sound",22)
		_mute_button.tooltip_text="打开声音" if _muted else "静音"
	_update_gain()

func _pause() -> void:
	if _leaving or _failed or not _decoder.active():return
	_paused=not _paused
	if not _story_ending:
		_play_button.icon=H.icon("start" if _paused else "pause",22)
		_play_button.tooltip_text="播放" if _paused else "暂停"
	_decoder.set_paused(_paused)
	_shown=Time.get_ticks_msec()

func _skip() -> void:
	if _leaving or _failed or not _decoder.active():return
	_leaving=_decoder.skip("player_skip")
	if _leaving and not _story_ending:
		_bar.hide()
		_top.hide()

func _decide(retry:bool) -> void:
	if not _failed:return
	_failed=false
	decision.emit(retry)

func handle_input(event:InputEvent) -> bool:
	if _leaving:return true
	if _failed:
		if _story_ending:
			if event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_RIGHT:
				if event.pressed and not event.is_canceled() and not event.is_echo():_decide(false)
				return true
			return event.is_action_pressed("ui_cancel")
		if event.is_action_pressed("ui_cancel"):
			if _own_player:_back_to_list()
			else:_decide(false)
			return true
		return false
	if _story_ending:
		if event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_RIGHT and event.pressed and not event.is_canceled() and not event.is_echo():
			_end_skip()
		return true
	if event is InputEventMouseMotion:
		_shown=Time.get_ticks_msec()
		return false
	if not event.is_pressed() or event.is_echo():return false
	if event is InputEventMouseButton:
		if (_bar.visible and _bar.get_global_rect().has_point(get_global_mouse_position())) or (_top.visible and _top.get_global_rect().has_point(get_global_mouse_position())):return false
		if event.button_index==MOUSE_BUTTON_RIGHT:
			if _own_player:_back_to_list()
			else:_skip()
		elif event.button_index==MOUSE_BUTTON_LEFT:_pause()
		return true
	if event.is_action_pressed("ui_cancel") and _own_player:_back_to_list()
	elif event.is_action_pressed("ui_cancel") or event is InputEventKey and event.keycode==KEY_S:
		_skip()
	elif event is InputEventKey and event.keycode==KEY_M:_mute()
	elif event is InputEventKey and event.keycode==KEY_SPACE:_pause()
	elif event.is_action_pressed("ui_accept") and get_viewport().gui_get_focus_owner()==null:_pause()
	else:
		_shown=Time.get_ticks_msec()
		return false
	return true

func retire() -> void:
	if is_instance_valid(_edge):
		_edge.release()
		_edge=null
	_serial+=1
	set_process(false)
	if _failed:_decide(false)
	if is_instance_valid(_decoder):
		if _decoder.active():_decoder.cancel()
		if not _own_player and _paused:_decoder.set_paused(false)
	_decoder=null
	hide()
	queue_free()

# Only the seven endings use the frameless player. For manual skip
# fade the image and music first, then let the decoder retire normally.
var _edge
var _fade_request:=-1
var _density:=0.0
var _skip_density:=0.0

func _end_tick()->void:
	if _edge==null or not _decoder.active():return
	var pos:float=_decoder._video.stream_position
	var end_mask:=smoothstep(maxf(0.,_seconds-.73),maxf(.01,_seconds-.10),pos) if _seconds>1. else 0.
	var mask:=end_mask
	if _fade_request>=0:
		var ramp:=smoothstep(0.,.30,float(Time.get_ticks_msec()-_fade_request)*.001)
		mask=maxf(mask,lerpf(_skip_density,1.,ramp))
	_density=maxf(_density,mask)
	_edge.cover(_density)
	_update_gain()
	if _fade_request>=0 and _density>=.9999 and not _leaving:
		_leaving=_decoder.skip("player_skip")

func _end_skip()->void:
	if _fade_request>=0 or _leaving or _failed or not _decoder.active():return
	_fade_request=Time.get_ticks_msec()
	_skip_density=_density

func _end_release(reply:Dictionary)->void:
	if not is_instance_valid(_edge):return
	if reply.get("state") in ["ended","cancelled"] and reply.get("released")==true:
		_edge.leave_film(with_photo or not _own_player)
	else:
		_edge.release()
	_edge=null
