extends Node
signal message(text:String)
signal favorite_requested(key:String)
const D=preload("res://formal/ui/ending/paper.gd")
const H=preload("res://formal/ui/h12.gd")
const LogVoice=preload("res://formal/ui/log_voice.gd")
const PER_PAGE=8
var _rows:Array=[]
var _host
var _player:=AudioStreamPlayer.new()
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
var _continuous:=false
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
	_player.stop()
	_player.stream=null
	_continuous=false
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
	var x:=49 if voice else 665
	var width:=1182 if voice else 566
	var top:=152 if voice else 220
	if not voice:
		_record()
		D.rule(_sheet,638,152,680,true,H.RULE,true)
		D.tab(_sheet,"全部曲目",Rect2(665,155,127,48),_filter if _view.only else _noop,not _view.only)
		D.tab(_sheet,"我的收藏",Rect2(799,155,127,48),_filter if not _view.only else _noop,_view.only)
		D.title(_sheet,"%d Tracks"%_rows.size(),Rect2(993,155,238,48),16,H.INK,"sans",HORIZONTAL_ALIGNMENT_RIGHT)
		D.control(_sheet,["顺序播放","单曲循环","列表循环"][_loop],Rect2(1085,877,146,47),_cycle,"loop",21)
	else:
		D.action(_sheet,"停止播放" if _continuous else "连续播放",Rect2(1064,878,167,47),_playlist if _index>=0 else Callable(),"normal","pause" if _continuous else "start",23)
	if _rows.is_empty():
		var caption:="还没有收藏的语音" if voice else "还没有收藏的曲目" if _view.only else "暂无可播放的曲目"
		H.pic(_sheet,H.icon("heart" if voice or _view.only else "music",25),Rect2(x+width*.5-125,332,25,25),H.MUTED)
		D.title(_sheet,caption,Rect2(x+width*.5-84,313,300,62),25,H.MUTED,"hui",HORIZONTAL_ALIGNMENT_LEFT)
		return
	_scroll=ScrollContainer.new()
	_sheet.add_child(_scroll)
	_scroll.name="Songs"
	H.rect(_scroll,x,top,width,832-top)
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
	var stride:=98 if voice else 65
	var span:=width-14
	var offset:=0
	for idx in _rows.size():
		var row:Dictionary=_rows[idx]
		var picked:=_index==idx
		var selected:=picked and not voice
		var active:=picked and _active()
		var ink:=H.RED if selected or active else H.INK
		var height:=stride
		var line:=" ".join(str(row.get("text","")).split("\n"))
		if voice:
			var measurement:=H.hui().get_multiline_string_size(line,HORIZONTAL_ALIGNMENT_LEFT,784,24)
			height=maxi(98,ceili(measurement.y*1.3)+34)
		var play:=D.control(list,"",Rect2(0,offset,span-(64 if voice else 0),height),_choose.bind(idx),"",22,ink,H.RED,Color("#fff4d8"))
		play.set_meta("ui_tone","silent")
		play.name="Listen_%d"%idx
		if selected:
			play.add_theme_stylebox_override("normal",H.box(Color("#fff4d8"),Color.TRANSPARENT,0,0))
		if voice:
			var speaker:=str(row.speaker)
			var key:=""
			for cast:String in L.PEOPLE:
				if speaker==L.NAMES[cast] or speaker==D.SHORT[cast]:
					key=cast
					break
			D.avatar(play,key,Vector2(39,height*.5),50)
			var who:=D.title(play,speaker,Rect2(76,0,164,height),24,H.RED,"hui",HORIZONTAL_ALIGNMENT_LEFT)
			who.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
			var words:=D.title(play,line,Rect2(252,12,784,height-24),24,ink,"hui",HORIZONTAL_ALIGNMENT_LEFT)
			words.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
			words.add_theme_constant_override("line_spacing",6)
			H.pic(play,H.icon("pause" if active else "sound",23),Rect2(span-96,height*.5-12,23,23),ink)
			D.tool(list,Rect2(span-62,offset+height*.5-22,44,44),_star.bind(idx),"heart_filled","取消收藏",H.RED)
			play.accessibility_name=speaker+"　"+line
		else:
			D.title(play,"%02d"%(idx+1),Rect2(10,0,37,height),18,H.RED,"roman",HORIZONTAL_ALIGNMENT_LEFT)
			var song:=D.title(play,_track(idx),Rect2(48,3,392,height-6),19,ink,"hui",HORIZONTAL_ALIGNMENT_LEFT)
			song.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
			song.max_lines_visible=2
			D.title(play,_clock(_length(idx)),Rect2(443,0,64,height),16,ink,"georgia")
			H.pic(play,H.icon("pause" if active else "start",20),Rect2(span-32,22,20,20),ink)
			play.accessibility_name=_track(idx)
			play.tooltip_text=str(row.code)+"　·　"+" / ".join(row.sources)
		D.rule(list,0,offset+height-1,span,true)
		offset+=height
		if picked and (_player.stream!=null or _continuous):D.start_focus(play)
	list.custom_minimum_size=Vector2(span,offset)
	_scroll.set_deferred("scroll_vertical",int(_view.get("scroll",0)))
	if _player.stream!=null and _index>=0:
		_scroll.ensure_control_visible.call_deferred(list.get_node("Listen_%d"%_index))

func _record() -> void:
	D.box(_sheet,Rect2(119,174,425,425),Color("#fffaf0"),Color.TRANSPARENT,19,213)
	_platter=D.surface(_sheet,D.cover("bg13b"),Rect2(125,180,413,413),0)
	_platter.name="Record"
	_platter.pivot_offset=_platter.size*.5
	_platter.rotation=_angle
	H.label(_sheet,"Oretachi ni Tsubasa wa Nai",Rect2(74,614,515,37),21,H.RED,"roman",HORIZONTAL_ALIGNMENT_CENTER,2)
	var song:=D.title(_sheet,_track(_index),Rect2(92,651,479,50),23,H.INK)
	if _index>=0 and _track(_index).to_utf8_buffer().size()==_track(_index).length():H.font(song,23,H.INK,"roman")
	song.tooltip_text=song.text
	_time=D.title(_sheet,"00:00",Rect2(89,697,71,36),18,H.INK,"georgia")
	_duration=D.title(_sheet,_clock(_length(_index)),Rect2(501,697,71,36),18,H.INK,"georgia")
	_seek=HSlider.new()
	_sheet.add_child(_seek)
	H.rect(_seek,165,699,332,31)
	D.slider(_seek)
	_seek.editable=_player.stream!=null
	_seek.max_value=maxf(.1,_length(_index))
	_seek.step=.1
	_seek.drag_started.connect(func():_moving=true)
	_seek.drag_ended.connect(_seek_to)
	_seek.value_changed.connect(func(v:float):
		if not _moving and _player.stream!=null:_player.seek(v))
	D.tool(_sheet,Rect2(159,756,44,44),_cycle,"loop",["顺序播放","单曲循环","列表循环"][_loop],H.RED if _loop else H.INK)
	D.tool(_sheet,Rect2(230,756,44,44),_step.bind(-1) if _index>=0 else Callable(),"prev","上一曲")
	_play=D.tool(_sheet,Rect2(301,748,60,60),_choose.bind(_index) if _index>=0 else Callable(),"pause" if _active() else "start","暂停" if _active() else "播放",Color.WHITE,26,Color.WHITE)
	for state in ["normal","hover","pressed","disabled"]:
		_play.add_theme_stylebox_override(state,H.box(H.RED if state in ["hover","pressed"] else H.DEEP,Color.TRANSPARENT,0,30))
	_play.set_meta("ui_tone","silent")
	D.tool(_sheet,Rect2(388,756,44,44),_step.bind(1) if _index>=0 else Callable(),"next","下一曲")
	var star:bool=_index>=0 and _keep.call(_rows[_index].id)
	D.tool(_sheet,Rect2(459,756,44,44),_star.bind(_index) if _index>=0 else Callable(),"heart_filled" if star else "heart","取消收藏" if star else "收藏曲目",H.RED if star else H.INK)

func _noop() -> void:pass
func _active() -> bool:return _player.playing and not _player.stream_paused
func _cycle() -> void:
	_loop=(_loop+1)%3
	_draw_list()

func _playlist() -> void:
	if _continuous:
		_continuous=false
		_player.stop()
		_player.stream=null
		_draw_list()
	else:
		_continuous=true
		_begin(_index)

func step_page(delta:int) -> void:
	if is_instance_valid(_scroll):
		_scroll.scroll_vertical+=roundi(_scroll.size.y*delta)

func _choose(index:int) -> void:
	_continuous=false
	if index==_index and _player.stream!=null and (_player.playing or _player.stream_paused):
		_player.stream_paused=not _player.stream_paused
		_draw_list()
	else:_begin(index)

func _star(index:int) -> void:
	if index>=0 and index<_rows.size():favorite_requested.emit(_rows[index].id)

func update_favorites() -> void:
	if _mode=="voice" or _view.only:
		var kept:=_rows.filter(func(row:Dictionary):return _keep.call(row.id))
		if kept.size()!=_rows.size():
			var prior:=_index
			stop()
			_rows=kept
			_index=mini(prior,_rows.size()-1)
	_draw_list()

func _step(direction:int) -> void:
	if not _rows.is_empty():_begin(wrapi(_index+direction,0,_rows.size()))

func _end() -> void:
	if _mode=="voice" and not _continuous:
		_player.stream=null
		set_process(false)
		_draw_list()
		return
	if _mode=="music" and _loop==1:_begin(_index)
	elif _index+1<_rows.size() or _mode=="music" and _loop==2:_step(1)
	else:
		_continuous=false
		_player.stream=null
		set_process(false)
		_draw_list()

func _begin(index:int) -> void:
	if index<0 or index>=_rows.size():return
	_player.stop()
	_player.stream=null
	_player.stream_paused=false
	var clip:AudioStream
	var row:Dictionary=_rows[index]
	var volume:=0.0
	if not is_instance_valid(_host) or not _host._ensure_full_presentation():
		_continuous=false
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
		_continuous=false
		message.emit("这段声音暂不可用，请重试。")
		_draw_list()
		return
	if clip is AudioStreamOggVorbis:clip.loop=false
	elif clip is AudioStreamWAV:clip.loop_mode=AudioStreamWAV.LOOP_DISABLED
	_player.stream=clip
	_player.volume_db=volume
	_player.play()
	_index=index
	_view.selection=index
	_view.page=floori(index/float(PER_PAGE))
	_draw_list()
	set_process(true)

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
