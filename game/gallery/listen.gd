extends Node
signal message(text:String)
signal favorite_requested(key:String)
const D=preload("res://formal/ui/ending/paper.gd")
const H=preload("res://formal/ui/h12.gd")
const LogVoice=preload("res://formal/ui/log_voice.gd")
const PER_PAGE=8
const TRACK_HEIGHT=67
const TRACKS_IN_VIEW=10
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
var _seek:HSlider
var _play:Button
var _moving:=false
var _platter:Control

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
	if _player != null:
		_player.stop()
		_player.stream=null
	_moving=false
	set_process(false)
	_index=-1
	_rows=[]

const Tracks=preload("res://gallery/track_names.gd")
const L=preload("res://formal/ui/ending/library.gd")
var _duration:Label
var _scroll:ScrollContainer
var _angle:=0.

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

func _draw_list() -> void:
	if not is_instance_valid(_sheet):return
	if is_instance_valid(_scroll) and _sheet.is_ancestor_of(_scroll):_view.scroll=_scroll.scroll_vertical
	_scroll=null
	D.clear(_sheet)
	var voice:=_mode=="voice"
	var x:=49 if voice else 607
	var width:=1182 if voice else 624
	var top:=182
	if not voice:
		D.control(_sheet,"全部曲目" if _view.only else "只看收藏",Rect2(49,894,131,44),_filter,"heart_filled" if _view.only else "heart",18)
		D.title(_sheet,"%d 首"%_rows.size(),Rect2(191,894,150,44),16,H.INK,"sans",HORIZONTAL_ALIGNMENT_LEFT)
		D.control(_sheet,["顺序播放","单曲循环","列表循环"][_loop],Rect2(953,894,136,44),_cycle,"loop",18)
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
	var list:=Control.new()
	_scroll.add_child(list)
	var stride:=105 if voice else TRACK_HEIGHT
	var span:=width-14
	var offset:=0
	for idx in _rows.size():
		var row:Dictionary=_rows[idx]
		var picked:=_index==idx
		var selected:=picked and not voice
		var active:=picked and _active()
		var ink:=H.INK
		var height:=stride
		var line:=" ".join(str(row.get("text","")).split("\n"))
		if voice:
			var measurement:=H.sans().get_multiline_string_size(line,HORIZONTAL_ALIGNMENT_LEFT,914,18)
			height=maxi(105,ceili(measurement.y*1.3)+72)
		var play:=D.control(list,"",Rect2(0,offset,span-60,height),_choose.bind(idx),"",20,ink,H.RED,Color("#cceaff80"))
		play.set_meta("ui_tone","silent")
		play.name="Listen_%d"%idx
		if selected or active:
			var glow:=D.gradient(play,Rect2(0,0,span,height),Color("#c8e9ff"),Color("#edf9ff"))
			glow.texture.width=600
			glow.texture.height=1
			glow.texture.fill_to=Vector2.RIGHT
			D.box(play,Rect2(0,0,4,height),Color("#1479ae"),Color.TRANSPARENT,0,1)
		if voice:
			var speaker:=str(row.speaker)
			var key:=""
			for cast:String in L.PEOPLE:
				if speaker==L.NAMES[cast] or speaker==D.SHORT[cast]:
					key=cast
					break
			D.avatar(play,key,Vector2(46,height*.5),58)
			D.title(play,speaker,Rect2(90,13,915,32),19,H.INK,"sans",HORIZONTAL_ALIGNMENT_LEFT)
			var words:=D.title(play,line,Rect2(90,49,914,height-61),18,ink,"sans",HORIZONTAL_ALIGNMENT_LEFT)
			words.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
			words.add_theme_constant_override("line_spacing",5)
			H.pic(play,H.icon("pause" if active else "start",22),Rect2(span-110,height*.5-11,22,22),ink)
			play.accessibility_name=speaker+"　"+line
		else:
			D.title(play,"%02d"%(idx+1),Rect2(21,0,37,height),16,Color("#427190"),"roman",HORIZONTAL_ALIGNMENT_LEFT)
			var song:=D.title(play,_track(idx),Rect2(61,3,405,height-6),18,ink,"sans",HORIZONTAL_ALIGNMENT_LEFT)
			song.tooltip_text=song.text
			D.title(play,_clock(_length(idx)),Rect2(476,0,68,height),15,ink,"sans")
			play.accessibility_name=_track(idx)
			play.tooltip_text=_track(idx)+"　·　"+" / ".join(row.sources)
		var favorite:bool=_keep.call(row.id)
		D.tool(list,Rect2(span-56,offset+height*.5-22,44,44),_star.bind(idx),"heart_filled" if favorite else "heart","取消收藏" if favorite else "收藏曲目",Color("#bb7053") if favorite else ink,20,Color("#bb7053"))

		D.rule(list,0,offset+height-1,span,true)
		offset+=height
		if picked and (_player.stream!=null):D.start_focus(play)
	list.custom_minimum_size=Vector2(span,offset)
	_scroll.set_deferred("scroll_vertical",int(_view.get("scroll",0)))
	if _player.stream!=null and _index>=0:
		_scroll.ensure_control_visible.call_deferred(list.get_node("Listen_%d"%_index))

func _record() -> void:
	D.box(_sheet,Rect2(49,182,531,671),Color("#ffffff98"),Color("#bad1e28c"),0,11)
	D.box(_sheet,Rect2(153,233,324,324),Color("#183853"),Color.TRANSPARENT,21,162)
	_platter=D.surface(_sheet,H.twin(),Rect2(153,232,324,324),0)
	_platter.name="Record"
	_platter.pivot_offset=_platter.size*.5
	_platter.rotation=_angle
	var song:=D.title(_sheet,_track(_index),Rect2(72,577,485,60),24,H.INK,"sans")
	song.tooltip_text=song.text
	song.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	song.max_lines_visible=2
	_time=D.title(_sheet,"00:00",Rect2(89,676,66,38),16,H.INK,"sans")
	_duration=D.title(_sheet,_clock(_length(_index)),Rect2(475,676,66,38),16,H.INK,"sans")

	_seek=HSlider.new()
	_sheet.add_child(_seek)
	H.rect(_seek,161,679,307,32)
	D.slider(_seek)
	_seek.editable=_player.stream!=null
	_seek.max_value=maxf(.1,_length(_index))
	_seek.step=.1
	_seek.drag_started.connect(func():_moving=true)
	_seek.drag_ended.connect(_seek_to)
	_seek.value_changed.connect(func(v:float):
		if not _moving and _player.stream!=null:_player.seek(v))
	D.tool(_sheet,Rect2(222,753,43,40),_step.bind(-1),"left","上一曲")
	_play=D.tool(_sheet,Rect2(283,741,64,64),_choose.bind(_index),"pause" if _active() else "start","暂停" if _active() else "播放",Color.WHITE,24,Color.WHITE)
	for state in ["normal","hover","pressed","disabled"]:
		_play.add_theme_stylebox_override(state,H.box(H.DEEP if state in ["hover","pressed"] else Color("#096fa5"),Color.TRANSPARENT,0,32))
	_play.set_meta("ui_tone","silent")
	D.tool(_sheet,Rect2(364,753,43,40),_step.bind(1),"right","下一曲")

func _active() -> bool:return _player.playing and not _player.stream_paused
func _cycle() -> void:
	_loop=(_loop+1)%3
	_draw_list()


func step_page(delta:int) -> void:
	if is_instance_valid(_scroll):
		_scroll.scroll_vertical+=roundi(_scroll.size.y*delta)

func _choose(index:int) -> void:
	if index==_index and _player.stream!=null and (_player.playing or _player.stream_paused):
		_player.stream_paused=not _player.stream_paused
		_draw_list()
	else:_begin(index)

func _star(index:int) -> void:
	if index>=0 and index<_rows.size():favorite_requested.emit(_rows[index].id)

func update_favorites() -> void:
	if _mode=="voice" or _view.only:
		var kept := []
		var selected := -1
		var next := 0
		for i in _rows.size():
			if i == _index:
				next = kept.size()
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
	_draw_list()

func _step(direction:int) -> void:
	if not _rows.is_empty():_begin(wrapi(_index+direction,0,_rows.size()))

func _end() -> void:
	if _player.stream==null or _index<0 or not is_instance_valid(_sheet) or not _sheet.is_visible_in_tree():return
	if _mode=="voice":
		_player.stream=null
		set_process(false)
		_draw_list()
		return
	if _mode=="music" and _loop==1:_begin(_index)
	elif _index+1<_rows.size() or _mode=="music" and _loop==2:_step(1)
	else:
		_player.stream=null
		set_process(false)
		_draw_list()

func _begin(index:int) -> void:
	if index<0 or index>=_rows.size():return
	_player.stop()
	_player.stream=null
	_player.stream_paused=false
	_moving=false
	set_process(false)
	var clip:AudioStream
	var row:Dictionary=_rows[index]
	var volume:=0.0
	if not is_instance_valid(_host) or not _host._ensure_full_presentation():
		_draw_list()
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
		_draw_list()
		return
	if clip is AudioStreamOggVorbis or clip is AudioStreamWAV:clip=clip.duplicate()
	if clip is AudioStreamOggVorbis:clip.loop=false
	elif clip is AudioStreamWAV:clip.loop_mode=AudioStreamWAV.LOOP_DISABLED
	_player.stream=clip
	_player.volume_db=volume
	_player.play()
	_index=index
	_view.selection=index
	_view.page=floori(index/float(PER_PAGE))
	_draw_list()
	set_process(_mode=="music")

func _seek_to(changed:bool) -> void:
	_moving=false
	if changed and _player.stream!=null:_player.seek(_seek.value)

func _process(delta:float) -> void:
	if _mode!="music" or not is_instance_valid(_seek) or _player.stream==null:return
	var duration:=_player.stream.get_length()
	var pos:=_player.get_playback_position()
	_seek.max_value=duration
	if not _moving:_seek.set_value_no_signal(pos)
	_time.text=_clock(pos)
	_duration.text=_clock(duration)
	if _active() and not H.reduced:
		_angle=fmod(_angle+delta*TAU/16.,TAU)
		_platter.rotation=_angle
