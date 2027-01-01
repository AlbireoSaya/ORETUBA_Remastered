extends CanvasLayer
## Run once above both startup owners. The 4:3 main menu is already loading
## behind the native 16:9 film and keeps its original focus on handoff.
const NAME := &"wingless_maker"
const CLIP := "Navel.mp4"
const EXPECTED := "07dcd548dbe0931ae06e3a028ebbf6901b7ea2f913f7b3a2e0be9ddd4353aa89"
const MovieStream := preload("res://ports/movie_stream.gd")
var _plate: ColorRect
var _movie: VideoStreamPlayer
var _se: AudioStreamPlayer
var _shade: ColorRect
var _entered := -1
var _opened := -1
var _leaving := false
var _done := false
var _gain := .7
var _mute_background := true
var _end_at := -1
var _fade := .82
var _raw_gain := 1.
var _stream: VideoStream
var _bars:Array[ColorRect]=[]

static func mount(root:Node,settings:ConfigFile)->void:
	if DisplayServer.get_name()=="headless" or Engine.has_meta(&"wingless_movie_recording") or not Engine.get_write_movie_path().is_empty():return
	var boot:=root.get_node_or_null("/root/WinglessBoot")
	if boot==null or boot.has_meta(NAME):return
	var file:=preload("res://formal/data_paths.gd").content_dir().path_join(CLIP)
	if not FileAccess.file_exists(file) or FileAccess.get_sha256(file)!=EXPECTED:return
	var stream:=MovieStream.open(file)
	if stream==null:return
	boot.set_meta(NAME,true)
	var screen:=new()
	screen.name="Maker"
	screen._stream=stream
	screen._read_settings(settings)
	boot.add_child(screen)
	preload("res://fast/title_buffer.gd").try_start(boot)

func _read_settings(settings: ConfigFile) -> void:
	var gain: Variant = settings.get_value("formal_ui", "movie_volume", .7)
	if gain is String and gain.is_valid_float():
		gain = gain.to_float()
	_gain = clampf(float(gain), 0.0, 1.0) if (gain is int or gain is float) and is_finite(float(gain)) else .7
	_mute_background = not is_same(settings.get_value("formal_ui", "mute_unfocused", true), false)

func _ready()->void:
	layer=123
	get_window().set_meta(NAME,self)
	_plate=ColorRect.new()
	_plate.color=Color.BLACK
	_plate.mouse_filter=Control.MOUSE_FILTER_STOP
	add_child(_plate)
	for i in 2:
		var bar:=ColorRect.new()
		bar.mouse_filter=Control.MOUSE_FILTER_IGNORE
		bar.color=Color.BLACK
		_bars.append(bar)
		_plate.add_child(bar)
	_movie=VideoStreamPlayer.new()
	_movie.expand=true
	_movie.mouse_filter=Control.MOUSE_FILTER_IGNORE
	_plate.add_child(_movie)
	_movie.finished.connect(_natural)
	_se=AudioStreamPlayer.new()
	_plate.add_child(_se)
	# The original credits name a distinct four-second sound. It is not
	# embedded in the delivered MP4. Play the original Vorbis stream once.
	var bytes:=FileAccess.get_file_as_bytes("res://fast/maker.bin")
	if not bytes.is_empty():_se.stream=AudioStreamOggVorbis.load_from_buffer(bytes)
	_shade=ColorRect.new()
	_shade.color=Color.BLACK
	_shade.mouse_filter=Control.MOUSE_FILTER_IGNORE
	_plate.add_child(_shade)
	_shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	get_window().size_changed.connect(_layout)
	_layout()
	_start.call_deferred()

func _layout()->void:
	var extent:=get_window().get_visible_rect().size
	_plate.position=(Vector2(1280,960)-extent)*.5
	_plate.size=extent
	var size_v:=Vector2(16.,9.)*minf(extent.x/16.,extent.y/9.)
	_movie.position=(extent-size_v)*.5
	_movie.size=size_v
	var margin:=_movie.position
	var wide:=margin.x>margin.y
	_bars[0].size=Vector2(margin.x,extent.y) if wide else Vector2(extent.x,margin.y)
	_bars[1].size=_bars[0].size
	_bars[1].position=extent-_bars[1].size

func hold_install()->bool:
	# Only the title hand-off needs to wait. Background file I/O, parsing
	# and profile checks continue. 10.04-11.99s is a still in this master.
	return not _done and (_leaving or _entered<0 or _movie.stream_position<10.04)

func _start()->void:
	# Wait for initial shader compilation, without serializing the whole
	# 15-second film behind the much larger game scene.
	var before:=Time.get_ticks_msec()
	var limit:=before+3500
	var ready_frames:=0
	while before<limit and (ready_frames<10 or before<limit-3250):
		await RenderingServer.frame_post_draw
		if not is_inside_tree() or _done or _leaving:return
		var now:=Time.get_ticks_msec()
		if now-before<42:
			ready_frames+=1
		else:ready_frames=0
		before=now
	if _leaving or _done:return
	_movie.stream=_stream
	_stream=null
	_opened=Time.get_ticks_msec()
	_movie.play()
	if not _movie.is_playing():_leave(.3)

func _natural()->void:
	if _done:return
	if _movie.stream!=null and _movie.stream.get_meta(&"wingless_decode_failed",false):
		_leave(.3)
		return
	# The stock movie ends on paper white. Hold the same backing while
	# Godot retires the last decoder texture.
	if _entered>=0:
		var last:=ColorRect.new()
		last.color=Color("#fdfdfd")
		last.mouse_filter=Control.MOUSE_FILTER_IGNORE
		last.position=_movie.position
		last.size=_movie.size
		_plate.add_child(last)
		_plate.move_child(last,_shade.get_index())
		_movie.hide()
	_leave(.82)

func _leave(seconds:float)->void:
	if _leaving or _done:return
	_leaving=true
	_end_at=Time.get_ticks_msec()
	_raw_gain=_plate.modulate.a
	_fade=seconds

func take(event:InputEvent)->bool:
	if _done:return false
	if event.is_pressed() and not event.is_echo() and not event.is_canceled():
		if (event is InputEventMouseButton and event.button_index in [MOUSE_BUTTON_LEFT,MOUSE_BUTTON_RIGHT]) \
				or (event is InputEventKey and event.keycode in [KEY_ESCAPE,KEY_SPACE,KEY_ENTER,KEY_KP_ENTER]) \
				or event.is_action_pressed("ui_accept") or event.is_action_pressed("ui_cancel"):
			_leave(.38)
	get_viewport().set_input_as_handled()
	return true

func _input(event:InputEvent)->void:
	take(event)

func _process(_dt:float)->void:
	if _done:return
	var now:=Time.get_ticks_msec()
	if _entered<0 and _opened>=0 and not _leaving:
		var texture:=_movie.get_video_texture()
		if texture!=null and texture.get_width()>1 and _movie.stream_position>0.:
			_entered=now
			_plate.color=Color.TRANSPARENT
			_volume()
			if _se.stream!=null:_se.play()
		elif now-_opened>2800:_leave(.34)
	if _entered>=0:
		var t:=float(now-_entered)*.001
		_shade.color.a=1.-smoothstep(0.,.45,t)
		if _movie.stream_position>=13.88:
			# Use the genuine white tail to reveal the prepared title.
			_leave(.94)
		if t>22.:_leave(.45)
	if _leaving:
		_plate.modulate.a=_raw_gain*(1.-smoothstep(0.,_fade,float(now-_end_at)*.001))
		_volume()
		if _plate.modulate.a<=.00001:_close()

func _notification(what:int)->void:
	if what in [NOTIFICATION_APPLICATION_FOCUS_IN,NOTIFICATION_APPLICATION_FOCUS_OUT]:_volume()

func _volume()->void:
	if is_instance_valid(_se):
		var quiet:=_mute_background and not get_window().has_focus()
		_se.volume_db=-100. if quiet else linear_to_db(maxf(.00001,_gain*_plate.modulate.a))

func _close()->void:
	if _done:return
	_done=true
	set_process(false)
	set_process_input(false)
	hide()
	_plate.mouse_filter=Control.MOUSE_FILTER_IGNORE
	get_window().remove_meta(NAME)
	_se.stop()
	if _movie.stream!=null:
		_movie.paused=true
		_movie.hide()
		await get_tree().process_frame
		if not is_inside_tree():return
		RenderingServer.force_sync()
		_movie.stop()
		await get_tree().process_frame
		if not is_inside_tree():return
		_movie.stream=null
	queue_free()

func _exit_tree()->void:
	if get_window()!=null and get_window().has_meta(NAME) and get_window().get_meta(NAME)==self:get_window().remove_meta(NAME)
