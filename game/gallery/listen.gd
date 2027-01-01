extends Node
signal message(text:String)
signal favorite_requested(key:String)
const D=preload("res://formal/ui/ending/paper.gd")
const H=preload("res://formal/ui/h12.gd")
const LogVoice=preload("res://formal/ui/log_voice.gd")
const ListenWindow := preload("res://gallery/listen_window.gd")
const SeekSlider := preload("res://gallery/seek_slider.gd")
const PER_PAGE=8
const TRACK_HEIGHT=67
const TRACKS_IN_VIEW=10
const LOOP_NAMES := ["顺序播放", "单曲循环", "列表循环"]
var _rows:Array=[]
var _host
@onready var _player := AudioStreamPlayer.new()
var _mode:=""
var _sheet:Control
var _loop:=0
var _index:=-1
var _keep:Callable
var _filter:Callable
var _view:Dictionary
var _resolve:Callable
var _time:Label
var _seek: SeekSlider
var _paused_seek := -1.0
var _last_second := -1
var _play:Button
var _platter:Control
var _song: Label
var _cycle_button: Button

func _ready() -> void:
	add_child(_player)
	_player.finished.connect(_end)
	set_process(false)

func open(parent:Control,host,mode:String,rows:Array,keep:Callable,filter:Callable,view:Dictionary,resolve:Callable) -> void:
	_host=host
	_mode=mode
	_rows=rows
	_sheet=D.layer(parent,"Listen")
	_keep=keep
	_filter=filter
	_view=view
	_resolve=resolve
	_index=-1 if rows.is_empty() else clampi(int(_view.get("selection",0)),0,rows.size()-1)
	_player.bus="FormalVoice" if mode=="voice" else "FormalMusic"
	_draw_list()

func stop() -> void:
	_paused_seek = -1.0
	if is_instance_valid(_seek):
		_seek.cancel_drag()
		_seek.editable = false
	if _player != null:
		_player.stop()
		_player.stream=null
	set_process(false)
	_index=-1
	_rows=[]
	if is_instance_valid(_list):
		_list.retire()
	_list = null

const Tracks=preload("res://gallery/track_names.gd")
var _duration:Label
var _scroll:ScrollContainer
var _angle:=0.
var _list: ListenWindow
var _focus_request := 0


static func _voice_text(row: Dictionary) -> String:
	return str(row.get("text", "")).replace("\n", " ")


static func voice_height(row: Dictionary) -> int:
	return ListenWindow.Row.voice_height(_voice_text(row))

func _track(index:int) -> String:
	if index<0 or index>=_rows.size():return "—"
	var row:Dictionary=_rows[index]
	var info:Array=Tracks.TRACKS.get(row.id,["",0.])
	return str(info[0]) if info[0]!="" else str(row.code)+"　·　"+" / ".join(row.sources)

func _clock(seconds:float) -> String:
	return "%02d:%02d"%[floori(seconds/60.),int(seconds)%60]

func _length(index:int) -> float:
	if index<0 or index>=_rows.size():return 0.
	return float(Tracks.TRACKS.get(_rows[index].id,["",0.])[1])

func _draw_list(focus_index := -1, favorite := false) -> void:
	if not is_instance_valid(_sheet):return
	if is_instance_valid(_list):
		_list.retire()
	_scroll=null
	_list = null
	D.clear(_sheet)
	_seek = null
	var voice:=_mode=="voice"
	var x:=49 if voice else 607
	var width:=1182 if voice else 624
	var top:=182
	if not voice:
		D.control(_sheet,"全部曲目" if _view.only else "只看收藏",Rect2(49,894,131,44),_filter,"heart_filled" if _view.only else "heart",18)
		D.title(_sheet,"%d 首"%_rows.size(),Rect2(191,894,150,44),16,H.INK,"sans",HORIZONTAL_ALIGNMENT_LEFT)
		_cycle_button = D.control(_sheet, LOOP_NAMES[_loop], Rect2(953,894,136,44), _cycle, "loop", 18)
		if not _rows.is_empty():
			_record()
			D.box(_sheet,Rect2(x,top,width,671),Color("#ffffff8a"),Color("#bad1e28c"),0,11)
	if _rows.is_empty():
		var caption:="还没有收藏带语音的台词" if voice else "收藏列表为空" if _view.only else "暂无可播放的曲目"
		H.pic(_sheet,H.icon("heart" if voice or _view.only else "music",25),Rect2(488,501,25,25),H.MUTED)
		D.title(_sheet,caption,Rect2(528,483,358,62),22,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_LEFT)
		return

	_scroll=ScrollContainer.new()
	_sheet.add_child(_scroll)
	_scroll.name="Songs"
	# Size the music viewport to whole tracks. Preserve the variable-height
	# voice view, scroll restoration and focus-driven scrolling.
	H.rect(_scroll,x,top,width,671 if voice else TRACK_HEIGHT*TRACKS_IN_VIEW)
	_scroll.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.follow_focus=true
	var scroll_bar:=_scroll.get_v_scroll_bar()
	scroll_bar.add_theme_stylebox_override("scroll",H.box(Color.TRANSPARENT,Color.TRANSPARENT,0,0))
	for state in ["grabber","grabber_highlight","grabber_pressed"]:
		var grip:=H.box(Color("#8199ad80"),Color.TRANSPARENT,0,3)
		grip.content_margin_left=3
		grip.content_margin_right=3
		scroll_bar.add_theme_stylebox_override(state,grip)
	var edges := PackedInt32Array([0])
	for row: Dictionary in _rows:
		var height := TRACK_HEIGHT
		if voice:
			height = int(row.get("voice_height", 0))
			if height <= 0:
				height = voice_height(row)
		edges.append(edges[-1] + height)
	_list = ListenWindow.new()
	var selected := focus_index
	if selected < 0 and _player.stream != null:
		selected = _index
	_list.mount(_scroll, width - 14, edges, _build_row, _view, selected)
	if selected >= 0:
		_queue_focus(selected, favorite)


func _build_row(panel: ListenWindow.Row, idx: int) -> void:
	var row: Dictionary = _rows[idx]
	if panel.play == null:
		panel.install(_mode == "voice", _choose, _star)
	panel.bind_entry(idx, _keep.call(row.id))
	if _mode == "voice":
		panel.voice_line(str(row.speaker), _voice_text(row))
	else:
		panel.track(_track(idx), _clock(_length(idx)), " / ".join(row.sources))
	panel.highlight(idx == _index, idx == _index and _active())


func _focus_selection() -> void:
	_list.reveal(_index)
	_queue_focus(_index, false)


func _queue_focus(index: int, favorite: bool) -> void:
	_focus_request += 1
	var owner := get_viewport().gui_get_focus_owner()
	var prior := owner.get_instance_id() if owner != null else 0
	_restore_focus.call_deferred(_focus_request, _list.get_instance_id(), index, favorite, prior)


func _restore_focus(request: int, window_id: int, index: int, favorite: bool, prior: int) -> void:
	if request != _focus_request or not is_instance_valid(_list) or _list.get_instance_id() != window_id:
		return
	# A later input may already have moved to another button in this list.
	var owner := get_viewport().gui_get_focus_owner()
	if owner == null or owner.get_instance_id() == prior:
		_list.focus_row(index, favorite)


func _record() -> void:
	D.box(_sheet,Rect2(49,182,531,671),Color("#ffffff98"),Color("#bad1e28c"),0,11)
	D.box(_sheet,Rect2(153,233,324,324),Color("#183853"),Color.TRANSPARENT,21,162)
	_platter=D.surface(_sheet,H.twin(),Rect2(153,232,324,324),0)
	_platter.name="Record"
	_platter.pivot_offset=_platter.size*.5
	_platter.rotation=_angle
	_song = D.title(_sheet, "", Rect2(72,577,485,60), 24, H.INK, "sans")
	_song.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_song.max_lines_visible = 2
	_time=D.title(_sheet,"00:00",Rect2(89,676,66,38),16,H.INK,"sans")
	_last_second = -1
	_duration=D.title(_sheet,_clock(_length(_index)),Rect2(475,676,66,38),16,H.INK,"sans")

	_seek=SeekSlider.new()
	_sheet.add_child(_seek)
	H.rect(_seek,161,679,307,32)
	D.slider(_seek)
	_seek.step=.1
	_seek.seek_requested.connect(_seek_to)
	D.tool(_sheet,Rect2(222,753,43,40),_step.bind(-1),"left","上一曲")
	_play = D.tool(_sheet, Rect2(283,741,64,64), func(): _choose(_index), "start", "播放", Color.WHITE, 24, Color.WHITE)
	for state in ["normal","hover","pressed","disabled"]:
		_play.add_theme_stylebox_override(state,H.box(H.DEEP if state in ["hover","pressed"] else Color("#096fa5"),Color.TRANSPARENT,0,32))
	_play.set_meta("ui_tone","silent")
	D.tool(_sheet,Rect2(364,753,43,40),_step.bind(1),"right","下一曲")
	_sync_record()


func _sync_record() -> void:
	_song.text = _track(_index)
	_song.tooltip_text = _song.text
	_play.icon = H.icon("pause" if _active() else "start", 24)
	_play.tooltip_text = "暂停" if _active() else "播放"
	_play.accessibility_name = _play.tooltip_text
	_seek.editable = _player.stream != null
	var duration := _player.stream.get_length() if _seek.editable else _length(_index)
	var position := _player.get_playback_position() if _seek.editable else 0.0
	if _paused_seek >= 0.0:
		position = _paused_seek
	# Clamping an old slider value to a shorter track must not seek it.
	_seek.set_value_no_signal(0.0)
	_seek.max_value = maxf(.1, duration)
	_seek.set_value_no_signal(position)
	_show_time(position)
	_duration.text = _clock(duration)


func _refresh_playback(previous := -1) -> void:
	set_process(_mode == "music" and _active())
	if not is_instance_valid(_list):
		return
	if previous != _index and _list.mounted.has(previous):
		_list.mounted[previous].highlight(false, false)
	if _list.mounted.has(_index):
		_list.mounted[_index].highlight(true, _active())
	if _mode == "music":
		_sync_record()

func _active() -> bool:return _player.playing and not _player.stream_paused
func _cycle() -> void:
	_loop=(_loop+1)%3
	_cycle_button.text = LOOP_NAMES[_loop]


func step_page(delta:int) -> void:
	if is_instance_valid(_list):
		_focus_request += 1
		_list.step_page(delta)

func _choose(index:int) -> void:
	if index==_index and _player.stream!=null and (_player.playing or _player.stream_paused):
		if is_instance_valid(_seek):_seek.cancel_drag()
		if _player.stream_paused and _paused_seek >= 0.0:
			_player.play(_paused_seek)
			_player.stream_paused = false
			_paused_seek = -1.0
		else:
			_player.stream_paused=not _player.stream_paused
		_refresh_playback()
	else:_begin(index)

func _star(index:int) -> void:
	if index>=0 and index<_rows.size():favorite_requested.emit(_rows[index].id)

func update_favorites(empty_focus: Control = null) -> void:
	if _mode=="voice" or _view.only:
		var kept := []
		var selected := -1
		var next := 0
		var focused := _list.focused_row() if is_instance_valid(_list) else null
		var favorite := focused != null and focused.star.has_focus()
		var focus_index := focused.index if focused != null else -1
		var target := -1
		for i in _rows.size():
			if i == _index:
				next = kept.size()
			if i == focus_index:
				target = kept.size()
			if _keep.call(_rows[i].id):
				if i == _index:
					selected = kept.size()
				kept.append(_rows[i])
		if kept.size()!=_rows.size():
			# Removing another favorite can shift the current row. Keep the
			# existing stream and its playback position, including a pause.
			if selected < 0:
				stop()
				selected = mini(next, kept.size() - 1)
			_rows = kept
			_index = selected
			_view.selection = maxi(0, selected)
			_view.page = floori(_view.selection / float(PER_PAGE))
			_draw_list(mini(target, kept.size() - 1), favorite)
			if target >= 0 and kept.is_empty() and is_instance_valid(empty_focus):
				D.start_focus(empty_focus)
			return
	if is_instance_valid(_list):
		for i: int in _list.mounted:
			_list.mounted[i].set_favorite(_keep.call(_rows[i].id))

func _step(direction:int) -> void:
	if not _rows.is_empty():_begin(wrapi(_index+direction,0,_rows.size()))

func _end() -> void:
	if _player.stream == null or _index < 0:
		return
	_paused_seek = -1.0
	if is_instance_valid(_seek):_seek.cancel_drag()
	var next := _mode == "music" and is_instance_valid(_sheet) and _sheet.is_visible_in_tree()
	if next and _loop == 1:
		_begin(_index)
	elif next and (_index + 1 < _rows.size() or _loop == 2):
		_step(1)
	else:
		_player.stream = null
		_refresh_playback()

func _begin(index:int) -> void:
	if index<0 or index>=_rows.size():return
	_paused_seek = -1.0
	if is_instance_valid(_seek):_seek.cancel_drag()
	_player.stop()
	_player.stream=null
	_player.stream_paused=false
	set_process(false)
	var clip:AudioStream
	var row:Dictionary=_rows[index]
	var volume:=0.0
	if not is_instance_valid(_host) or not _host._ensure_full_presentation():
		_refresh_playback()
		message.emit("音频资源暂不可用。")
		return
	if _mode=="voice":
		var voice:Dictionary=_resolve.call(row)
		var nav=_host._navigation
		clip=LogVoice.load_clip(voice,_host._presentation,nav._log_prelude_player())
		var gain:float=nav._log_voice_gain.call(row.speaker) if nav._log_voice_gain.is_valid() else 1.0
		volume=float(voice.get("volume_db",0))+linear_to_db(maxf(.00001,gain))
	else:
		clip=_host._presentation._catalog.audio(row.path)

	if clip==null:
		message.emit("这段声音暂不可用，请重试。")
		_refresh_playback()
		return
	if clip is AudioStreamOggVorbis or clip is AudioStreamWAV:clip=clip.duplicate()
	if clip is AudioStreamOggVorbis:clip.loop=false
	elif clip is AudioStreamWAV:clip.loop_mode=AudioStreamWAV.LOOP_DISABLED
	_player.stream=clip
	_player.volume_db=volume
	_player.play()
	var previous := _index
	_index=index
	_view.selection=index
	_view.page=floori(index/float(PER_PAGE))
	_refresh_playback(previous)
	_focus_selection()

func _seek_to(seconds: float) -> void:
	if _player.stream == null:
		return
	# AudioStreamPlayer.seek() ignores a paused stream. Keep this selection
	# through list rebuilds and start from it on the next explicit resume.
	if _player.stream_paused:
		_paused_seek = seconds
	else:
		_player.seek(seconds)
	_show_time(seconds)

func _show_time(seconds: float) -> void:
	var whole := int(seconds)
	if _last_second != whole:
		_last_second = whole
		_time.text = _clock(seconds)

func _process(delta:float) -> void:
	if _mode!="music" or not is_instance_valid(_seek) or _player.stream==null:return
	var pos:=_player.get_playback_position()
	if not _seek.dragging:_seek.set_value_no_signal(pos)
	_show_time(_seek.value if _seek.dragging else pos)
	if _active() and not H.reduced:
		_angle=fmod(_angle+delta*TAU/16.,TAU)
		_platter.rotation=_angle
