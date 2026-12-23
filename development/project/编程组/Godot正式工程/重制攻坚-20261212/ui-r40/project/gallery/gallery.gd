extends Control
## Watercolour gallery. The profile-aware subclass supplies vetted rows only.
signal closed
signal hover_requested
signal down_requested
signal replay_requested(id:String)
const Sheet=preload("res://system/sheet.gd")
const H=preload("res://formal/ui/h12.gd")
const D=preload("res://formal/ui/ending/paper.gd")
const L=preload("res://formal/ui/ending/library.gd")
const Photo=preload("res://formal/ui/ending/photo.gd")
const Film=preload("res://formal/ui/ending/film.gd")
const Viewer=preload("res://gallery/viewer.gd")
const Voice=preload("res://formal/ui/log_voice.gd")
const Audio=preload("res://gallery/listen.gd")
const TABS={"cg":"CG 鉴赏","recall":"场景回想","music":"音乐","movies":"影片","voice":"语音收藏","shelf":"结局鉴赏"}
const FILTERS={"all":"全部","background":"背景","cutin":"切入图","other":"共通与其他"}
const PAGE_SIZE=9
const ORDER=["asuka","kyo","misaki","hiyoko","naru","ai","kobato"]
const FAV=Color("#bb7053")
var _host
var _progress:Dictionary
var _domain:String
var _seen:Callable
var _rows:Array=[]
var _resolve:Callable
var _allowed:Callable
var _content:Control
var _status:Label
var _tab:="cg"
var _recall_label:=""

var _cursor:={}
var _shelf:=""
var _viewer:Viewer
var _movie:Film
var _photo:Photo
var _sound:Audio
var _items:Array=[]
var _toast:Label
var _restore_focus:Control
var _voice_lookup:=Voice.new()
var _suffix:=RegEx.new()
var _group_ids:={}
var _group_titles:={}
var _prior_domain:=""
var _queued:={}
var _cache:={}
var _highlights:={}
var _voice_entries:=[]
var _voices_ready:=false
var _resume_history:=false
var _scan:=0
var _recall_return:=false
var _settings:Dictionary={}

func _ready() -> void:
	hide()
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter=MOUSE_FILTER_STOP
	_suffix.compile("^([A-Z]+_?[0-9]+)([A-Z]{1,2})?$")
	_content=D.layer(self,"Archive")
	_sound=Audio.new()
	add_child(_sound)
	_sound.message.connect(_notice)
	_sound.favorite_requested.connect(_toggle)

func bind_player(host) -> void:
	_host=host

func configure_access(profile:Dictionary,mode:String,seen:Callable) -> void:
	_progress=profile
	_domain=mode
	_seen=seen
	if _prior_domain!=_domain:
		_sound.stop()
		_scan+=1
		_voices_ready=false
		_voice_entries.clear()
		_cursor.clear()
		_highlights.clear()
		_shelf=""
		_tab="cg"
		_prior_domain=_domain
	if is_instance_valid(_host):_settings=_host._ui.values

func configure_catalog(rows:Array,texture_for:Callable,unlocked:Callable) -> void:
	_rows=rows
	_index_groups()
	_allowed=unlocked
	_resolve=texture_for
	_cache.clear()
	if visible:_refresh()

func select_entry(tab:String,key:String) -> void:
	if tab in TABS and (key in L.PEOPLE or tab=="shelf" and key==""):_queued={"tab":tab,"key":key}

func is_open() -> bool:return visible

func open_gallery() -> void:
	if not _queued.is_empty():
		_tab=_queued.tab
		_shelf=_queued.key
		if _tab=="cg":
			_cursor.cg={"filter":_shelf,"page":0,"only":false}
		_queued={}
	elif _recall_return:_tab="recall"
	_recall_return=false
	_voices_ready=false
	_voice_entries=[]
	show()
	_refresh()
	H.fade_in(_content)

func return_to_recall() -> void:_recall_return=true

func close() -> void:
	_scan+=1
	hide()
	_stop_view()
	_sound.stop()
	_cache.clear()
	_voice_entries.clear()
	_voices_ready=false
	D.clear(_content)

func cancel() -> void:
	if is_instance_valid(_movie):
		_movie._back_to_list()
	elif _viewer!=null:_leave_view()
	elif _photo!=null:_resume()
	else:_back()

func _stop_view() -> void:
	if is_instance_valid(_movie):
		var old:=_movie
		_movie=null
		old.retire()
	for node:Control in [_viewer,_photo]:
		if is_instance_valid(node):
			node.hide()
			node.queue_free()
	_viewer=null
	_photo=null

func _resume() -> void:
	_stop_view()
	_content.show()
	if is_instance_valid(_restore_focus) and _restore_focus.is_visible_in_tree():D.start_focus(_restore_focus)

func handle_input(event:InputEvent) -> bool:
	if not visible:return false
	if is_instance_valid(_viewer):return _viewer.handle_input(event)
	if is_instance_valid(_movie):return _movie.handle_input(event)
	if is_instance_valid(_photo):return _photo.handle_input(event)
	if event.is_pressed() and not event.is_echo():
		if event.is_action_pressed("ui_cancel") or event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_RIGHT:
			cancel()
			return true
		if event is InputEventMouseButton and event.button_index in [MOUSE_BUTTON_WHEEL_DOWN,MOUSE_BUTTON_WHEEL_UP]:
			if _tab in ["cg","recall","movies"]:
				_step_page(1 if event.button_index==MOUSE_BUTTON_WHEEL_DOWN else -1)
				return true
		if event is InputEventKey and event.keycode in [KEY_PAGEUP,KEY_PAGEDOWN]:
			_step_page(-1 if event.keycode==KEY_PAGEUP else 1)
			return true
	return false

func _view() -> Dictionary:
	if not _cursor.has(_tab):_cursor[_tab]={"filter":"all","page":0,"only":false}
	return _cursor[_tab]

func _tab_click(tab:String) -> void:
	if tab!=_tab:
		_sound.stop()
		_scan+=1
		_tab=tab
		_refresh()

func _help() -> void:
	if is_instance_valid(_host) and "system_hub" in _host._ui and is_instance_valid(_host._ui.system_hub):
		_host._ui.system_hub.help_page("shelf" if _tab=="shelf" else "gallery")
	else:_notice("方向键选择，回车确认，Esc 返回。")

func _refresh() -> void:
	D.clear(_content)
	_content.show()
	_restore_focus=null
	_toast=null
	H.paper(_content)
	H.heading(_content,"鉴赏模式","Gallery",_help,_back)
	var mode:="全通关进度" if _domain=="cleared" else "我的进度"
	var progress:=D.control(_content,mode,Rect2(881,29,151,41),_switch_mode if is_instance_valid(_host) else Callable(),"swap",18)
	H.font(progress,18,H.INK,"sans")
	var x:=[49,267,492,666,840,1066]
	var widths:=[158,165,115,115,165,165]
	for i in TABS.size():
		var key:String=TABS.keys()[i]
		var button:=D.tab(_content,TABS[key],Rect2(x[i],114,widths[i],46),_tab_click.bind(key),key==_tab)
		button.name="Tab_"+key
		if key==_tab:_restore_focus=button

	_status=D.title(_content,"",Rect2(76,889,610,54),16,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_LEFT)

	match _tab:
		"cg","recall":_album()
		"shelf":_endings()
		"movies":_films()
		"music","voice":_listen()
	if is_instance_valid(_restore_focus):D.start_focus(_restore_focus)

func _back() -> void:
	closed.emit()

func selected_recall_label() -> String:
	return _recall_label

func _hint(symbol:String,text:String) -> void:
	H.pic(_content,H.icon(symbol,20),Rect2(49,906,20,20),H.MUTED)
	_status.text=text

func _notice(message:String) -> void:
	if not visible:return
	if is_instance_valid(_toast):_toast.queue_free()
	_toast=D.title(self,message,Rect2(228,786,824,58),23,H.PAPER,"sans")
	_toast.add_theme_stylebox_override("normal",H.box(Color("#182f4cf5"),H.RULE,1,5,6))
	var hint:=_toast
	var timer:=create_tween()
	timer.tween_interval(2.5)
	timer.tween_callback(func():
		if is_instance_valid(hint):hint.queue_free())

func _favorite(key:String) -> bool:
	return is_instance_valid(_host) and _host._ui.favorites.has(key)

func _toggle(key:String) -> void:
	if not is_instance_valid(_host) or not _host._ui._progress_favorites.toggle(key):
		_notice("收藏未能保存，请重试。")
		return
	if _tab=="voice":
		_voice_entries=_voice_entries.filter(func(row:Dictionary):return row.id!=key)
	if _tab in ["music","voice"]:_sound.update_favorites()
	elif _viewer==null:_refresh()
	# Rebuild the filtered list only on return so un-favouriting never
	# changes the displayed original or resets a zoomed/panned viewport.

func _filter(key:String) -> void:
	_view().filter=key
	_view().page=0
	_refresh()

func _only_favorites() -> void:
	_view().only=not _view().only
	_view().page=0
	if _tab=="music":
		_view().scroll=0
		_sound.stop()
	_refresh()

func _step_page(delta:int) -> void:
	if _tab=="shelf":return
	if _tab in ["music","voice"]:
		_sound.step_page(delta)
		return
	var view:=_view()
	var target:=clampi(int(view.page)+delta,0,maxi(0,ceili(_items.size()/float(7 if _tab=="movies" else PAGE_SIZE))-1))
	if target!=view.page:
		view.page=target
		_refresh()

func _pager(per_page:=PAGE_SIZE) -> void:
	var view:=_view()
	var count:=maxi(1,ceili(_items.size()/float(per_page)))
	view.page=clampi(int(view.page),0,count-1)
	D.pagination(_content,view.page,count,_step_page)

func _fit_filter(row:Dictionary,filter:String) -> bool:
	if filter=="all":return true
	if filter in ["background","cutin"]:return row.kind==filter
	if row.kind not in ["cg","recall"]:return false
	if filter=="other":return row.routes.is_empty() or "other" in row.routes or "common" in row.routes
	return filter in row.routes

func _picture_family(row:Dictionary) -> String:
	if row.kind=="background":return "背景"
	if row.kind=="cutin":return "切入图"
	var people:=PackedStringArray()
	for route:String in row.routes:
		if D.SHORT.has(route):people.append(D.SHORT[route])
	if not people.is_empty():return "·".join(people)
	return "共通" if row.routes.is_empty() or "common" in row.routes else "其他"

func _index_groups() -> void:
	# Number once in album order, before profile, route and favourite filters.
	# The rated catalogue puts restricted CG groups after all ordinary CGs.
	_group_ids.clear()
	_group_titles.clear()
	var counts:={}
	for row:Dictionary in _rows:
		var id:String=row.id
		if row.kind in ["cg","background","cutin"]:
			var identity:=_suffix.search(str(row.label).to_upper())
			if identity!=null:
				id="group:"+JSON.stringify([row.kind,identity.get_string(1),row.sources,row.image.size,row.routes])
		_group_ids[row.id]=id
		if row.kind=="recall" or _group_titles.has(id):continue
		var family:=_picture_family(row)
		counts[family]=int(counts.get(family,0))+1
		_group_titles[id]="%s-%d"%[family,counts[family]]

func _collection() -> Array:
	var joined:={}
	var view:=_view()
	for row:Dictionary in _rows:
		if (_tab=="recall")!=(row.kind=="recall") or not _fit_filter(row,view.filter):continue
		var id:String=_group_ids[row.id]
		if not joined.has(id):
			joined[id]={"id":id,"variants":[],"index":joined.size()+1}
		if _allowed.call(row)==true:
			joined[id].variants.append(row)
			joined[id].title=row.label if row.kind=="recall" else _group_titles[id]
	var result:Array=[]
	for item:Dictionary in joined.values():
		if view.only and (item.variants.is_empty() or not _favorite(item.id)):continue
		result.append(item)
	return result

func _resource_present(_row:Dictionary) -> bool:
	# The profile-aware subclass checks its own catalog root.
	return true

func _album() -> void:
	var view:=_view()
	var filters:Array=["all"]+ORDER+([] if _tab=="recall" else ["background","cutin"])+["other"]
	var step:=688./filters.size()
	for i in filters.size():
		var key:String=filters[i]
		var label:String=L.NAMES.get(key,FILTERS.get(key,""))
		var picked:bool=view.filter==key
		var btn:=D.control(_content,"",Rect2(988,166+i*step,244,step-1.),_filter.bind(key))
		btn.name="Filter_"+key
		btn.accessibility_name=label
		D.rail(btn,picked)
		var hue:=Color("#075d90") if picked else H.INK
		if key in L.PEOPLE:D.avatar(btn,key,Vector2(37.,step*.5),47)
		else:H.pic(btn,H.icon({"all":"grid","background":"gallery","cutin":"film"}.get(key,"mail"),22),Rect2(26,step*.5-11,22,22),hue)
		D.title(btn,label,Rect2(74,0,167,step-1),21,hue,"hui",HORIZONTAL_ALIGNMENT_LEFT)
		if picked:_restore_focus=btn
	_items=_collection()
	_pager()
	var open_total:=0
	for entry:Dictionary in _items:
		if not entry.variants.is_empty():open_total+=1
	var fav:=D.control(_content,"查看全部" if view.only else "只看收藏",Rect2(49,894,131,44),_only_favorites,"heart_filled" if view.only else "heart",18,FAV if view.only else H.INK)
	fav.set_meta("ui_tone","page")
	D.title(_content,"已开放　%d / %d"%[open_total,_items.size()],Rect2(190,892,308,48),16,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_LEFT)
	_status.position=Vector2(918,889)
	_status.size=Vector2(313,54)
	_status.horizontal_alignment=HORIZONTAL_ALIGNMENT_RIGHT
	_status.text="滚轮翻页，点击画面"+("进入回想" if _tab=="recall" else "查看原图")
	H.pic(_content,H.icon("quill",18),Rect2(1205-H.sans().get_string_size(_status.text,HORIZONTAL_ALIGNMENT_LEFT,-1,16).x,907,18,18),H.MUTED)
	if _items.is_empty():
		H.pic(_content,H.icon("heart",25),Rect2(357,503,25,25),H.MUTED)
		var empty:="当前分级下没有可显示的回想" if _tab=="recall" and not _rows.any(func(r:Dictionary):return r.kind=="recall") else "没有符合条件的画面"
		D.title(_content,empty,Rect2(397,486,503,56),22,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_LEFT)
	var next_cache:={}
	for slot in PAGE_SIZE:
		var index:int=view.page*PAGE_SIZE+slot
		if index>=_items.size():break
		var item:Dictionary=_items[index]
		var opened:bool=not item.variants.is_empty()
		var tile:=_tile(Rect2(49+314*(slot%3),182+228.5*floori(slot/3.0),298,212.5),_select.bind(index) if opened else Callable())
		tile.name="Card%d"%slot
		var frame:=Rect2(5,5,288,167)
		D.title(tile,"%02d"%item.index,Rect2(13,172,36,40),16,Color("#427190"),"roman",HORIZONTAL_ALIGNMENT_LEFT)
		if not opened:
			_sealed(tile,frame)
			D.title(tile,"未解锁",Rect2(49,172,180,40),20,H.MUTED,"hui",HORIZONTAL_ALIGNMENT_LEFT)
			continue
		var selected:=clampi(int(_highlights.get(item.id,0)),0,item.variants.size()-1)
		var row:Dictionary=item.variants[selected]
		var has_image:=_resource_present(row)
		var texture:Texture2D=_cache.get(row.id) if has_image else null
		if texture==null and has_image:texture=_resolve.call(row)
		tile.accessibility_name=item.title
		tile.tooltip_text=item.title
		if texture!=null:
			next_cache[row.id]=texture
			if row.kind=="cutin":
				D.box(tile,frame,Color("#e1f0f7"),Color.TRANSPARENT)
				D.art(tile,texture,frame,false)
			else:_crop(tile,texture,frame,true,.12 if str(row.label).to_lower()=="hiy10" else .31)
		else:
			tile.accessibility_name+="，图像暂不可用，点击重试"
			D.title(tile,"图像暂不可用，点击重试",frame,19,H.MUTED,"sans")
		if texture!=null and item.variants.any(func(variant:Dictionary):return not _resource_present(variant)):
			var badge:=D.box(tile,Rect2(9,10,136,31),Color("#143b5cdd"),Color.TRANSPARENT,0,5)
			D.title(badge,"部分差分暂不可用",Rect2(0,0,136,31),15,Color.WHITE,"sans")
			tile.accessibility_name+="，部分差分暂不可用"
		var multi:bool=item.variants.size()>1
		var label:=D.title(tile,item.title,Rect2(49,172,152 if multi else 196,40),20,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT)
		if multi:D.title(tile,"× %d"%item.variants.size(),Rect2(201,172,44,40),16,H.MUTED,"roman")
		var favorite:=_favorite(item.id)
		D.tool(tile,Rect2(248,172,43,40),_toggle.bind(item.id),"heart_filled" if favorite else "heart","取消收藏" if favorite else "收藏",FAV if favorite else H.INK,19,FAV)
		tile.mouse_entered.connect(label.add_theme_color_override.bind("font_color",H.RED))
		tile.mouse_exited.connect(label.add_theme_color_override.bind("font_color",H.INK))
		if view.get("picked","")==item.id:_restore_focus=tile
	_cache=next_cache

func _tile(bounds:Rect2,fn:Callable) -> Button:
	var tile:=D.control(_content,"",bounds,fn)
	tile.pivot_offset=bounds.size*.5
	for state:String in ["normal","hover","pressed","hover_pressed","disabled"]:
		var hot:=state in ["hover","pressed","hover_pressed"]
		var style:=H.box(Color.WHITE,H.RED if hot else Color("#bad1e296"),2 if hot else 1,10,5)
		style.shadow_color=Color("#18456717")
		tile.add_theme_stylebox_override(state,style)
	if fn.is_valid():
		tile.mouse_entered.connect(_lift.bind(tile,bounds.position.y,true))
		tile.mouse_exited.connect(_lift.bind(tile,bounds.position.y,false))
	return tile

func _lift(tile:Button,base:float,hot:bool) -> void:
	if H.reduced or not is_instance_valid(tile):return
	if tile.has_meta("motion"):
		var previous:Tween=tile.get_meta("motion")
		if previous.is_valid():previous.kill()
	var motion:=tile.create_tween().set_parallel().set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_SINE)
	tile.set_meta("motion",motion)
	motion.tween_property(tile,"position:y",base-4 if hot else base,.17)
	var image:=tile.get_node_or_null("Crop/Image")
	if image:motion.tween_property(image,"scale",Vector2.ONE*(1.047 if hot else 1.),.5)

func _crop(tile:Control,tex:Texture2D,bounds:Rect2,zoom:=false,anchor:=.36) -> void:
	if tex==null:return
	var crop:=D.layer(tile,"Crop",bounds)
	crop.clip_contents=true
	var size:=tex.get_size()*maxf(bounds.size.x/tex.get_width(),bounds.size.y/tex.get_height())
	var image:=H.pic(crop,tex,Rect2((bounds.size-size)*Vector2(.5,anchor),size))
	image.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	image.pivot_offset=size*.5
	if zoom:image.name="Image"

func _sealed(tile:Control,bounds:Rect2) -> void:
	tile.accessibility_name="未解锁"
	var locked:=D.surface(tile,null,bounds,1)
	H.pic(locked,H.icon("lock",42),Rect2(bounds.size.x*.5-21,bounds.size.y*.5-21,42,42),Color("#718fa4"))

func _select(index:int) -> void:
	var item:Dictionary=_items[index]
	if item.variants.is_empty():return
	_view().picked=item.id
	_restore_focus=get_viewport().gui_get_focus_owner()
	if _tab=="recall":
		var row:Dictionary=item.variants[0]
		if not _allowed.call(row):return
		if not _resource_present(row) or (not _cache.has(row.id) and _resolve.call(row)==null):
			Sheet.issue(self,"鉴赏资料暂不可用","未能载入回想画面。","可以重试，或返回鉴赏选择其他场景。","gallery","重新载入",_retry_recall.bind(item.id))
			return
		Sheet.create(self,"开始场景回想？",str(row.label)+"\n回想结束后返回本页。","开始回想",_replay.bind(row))
		return
	var open:Array=_items.filter(func(e:Dictionary):return not e.variants.is_empty())
	var selected:=open.find(item)
	_viewer=Viewer.new()
	_viewer.fullscreen_requested=_fullscreen
	add_child(_viewer)
	_content.hide()
	_viewer.returned.connect(_leave_view)
	_viewer.missing_changed.connect(_content.set_visible)
	_viewer.favorite_requested.connect(_toggle)
	_viewer.selected.connect(_on_picture)
	_viewer.start(open,selected,int(_highlights.get(item.id,0)),_resolve,_favorite)

func _retry_recall(id:String) -> void:
	if not visible or _tab!="recall":return
	_refresh()
	for index in _items.size():
		if _items[index].id==id and not _items[index].variants.is_empty():
			_select(index)
			return

func _replay(row:Dictionary) -> void:
	if not visible or _tab!="recall" or not _allowed.call(row):return
	_recall_label=str(row.label)
	replay_requested.emit(row.id)
	if visible:_notice("暂时无法进入回想，请检查资料或稍后重试。")

func _on_picture(group:int,variant:int) -> void:
	var row:Dictionary=_viewer._items[group]
	_highlights[row.id]=variant
	_view().picked=row.id
	_view().page=floori(_items.find(row)/float(PAGE_SIZE))

func _leave_view() -> void:
	_resume()
	_refresh()

func _fullscreen() -> void:
	if is_instance_valid(_host):
		_host._ui.preferences._change("window_mode","窗口" if _host._settings._is_fullscreen() else "全屏")

func _volume(key:String) -> void:
	if not is_instance_valid(_host):return
	var sheet=Sheet.create(self,"背景音乐" if key=="music_volume" else "影片音量","","",Callable(),304.,"Volume")
	var slider:=HSlider.new()
	sheet.card.add_child(slider)
	H.rect(slider,54,124,496,50)
	slider.max_value=100.
	slider.value=roundf(float(_host._ui.values.get(key,1.))*100.)
	D.slider(slider)
	var value:=D.title(sheet.card,"%d%%"%int(slider.value),Rect2(565,124,105,50),23,H.INK,"sans")
	slider.value_changed.connect(func(v:float):
		_host._ui.preferences._change(key,v/100.)
		value.text="%d%%"%int(v))
	slider.grab_focus()

func _endings() -> void:
	var opened:=L.unlocked(_progress,_domain)
	if _shelf not in opened:_shelf=opened[0] if not opened.is_empty() else ""
	var plate:=D.box(_content,Rect2(49,182,800,671),Color.WHITE,Color.TRANSPARENT,9,9)
	var picture:=L.photo(_shelf) if _shelf!="" else null
	if picture!=null:
		D.art(plate,picture,Rect2(9,9,782,587))
		D.title(plate,L.NAMES[_shelf]+"　·　Good End",Rect2(9,596,782,67),26)
	else:
		D.title(plate,"通关个人线后，可在这里重看结局。" if _shelf=="" else "结尾画面暂不可用",Rect2(9,9,782,650),25,H.MUTED)
	for i in ORDER.size():
		var key:String=ORDER[i]
		var active:=key in opened
		var picked:=_shelf==key
		var b:=D.control(_content,"",Rect2(882,182+i*86.,349,82),_pick_ending.bind(key) if active else Callable())
		b.name="Ending_"+key
		b.accessibility_name=L.NAMES[key]+("" if active else "，未解锁")
		D.rail(b,picked,true)
		D.avatar(b,key,Vector2(37,41),56)
		D.title(b,L.NAMES[key],Rect2(82,0,220,82),23,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT)
		H.pic(b,H.icon("right" if active else "lock",21),Rect2(305,30,21,21),H.INK)
		if picked:_restore_focus=b
		if not active:b.modulate.a=.52
	var all_open:=opened.size()==L.PEOPLE.size()
	var all_btn:=D.control(_content,"",Rect2(882,784,349,69),_show_photo.bind("all") if all_open else Callable())
	all_btn.name="AllClear"
	all_btn.accessibility_name="七线全通"
	H.pic(all_btn,H.icon("quill" if all_open else "lock",25),Rect2(203,22,25,25),H.INK)
	D.title(all_btn,"七线全通",Rect2(239,0,106,69),23,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT)
	if not all_open:all_btn.modulate.a=.52
	_hint("quill","播放 ED 后显示结尾定格。")
	D.action(_content,"重温结局",Rect2(1061,892,170,49),_play_movie.bind(_shelf,true) if _shelf!="" else Callable(),"red","start",21)

func _pick_ending(key:String) -> void:
	if not L.cleared(key,_progress,_domain):return
	_shelf=key
	_refresh()

func _show_photo(key:String) -> void:
	if (key=="all" and L.unlocked(_progress,_domain).size()!=7) or (key!="all" and not L.cleared(key,_progress,_domain)):return
	if _content.visible:_restore_focus=get_viewport().gui_get_focus_owner()
	_content.hide()
	_photo=Photo.new()
	add_child(_photo)
	_photo.confirmed.connect(_resume)
	_photo.present(key,_settings.get("reduce_motion",false))

func _films() -> void:
	# Keep all six original openings on their own page after the seven EDs.
	_items=ORDER+L.FEATURES
	_pager(7)
	var view:=_view()
	_hint("film","选择片尾曲播放。日和子使用 PSV 版片尾。" if view.page==0 else "通关相应剧情后解锁影片。")
	D.control(_content,"影片音量",Rect2(1095,894,136,44),_volume.bind("movie_volume"),"sound",18)
	var covers:={"op1":"ef10","op2":"bg13b","op03":"bg41","ota":"bg47","op00":"bg41","np":"bg13b"}
	for slot in 7:
		var index:int=view.page*7+slot
		if index>=_items.size():break
		var key:String=_items[index]
		var row:=L.film(key)
		var unlocked:=L.feature_allowed(key,_progress,_domain)
		var card:=_tile(Rect2(49+(slot%3)*400,182+226.67*floori(slot/3.0),382,209),_play_movie.bind(key,false) if unlocked else Callable())
		card.name="Movie_"+key
		if not unlocked:
			_sealed(card,Rect2(1,1,380,207))
			continue
		var art:=D.cover(covers[key]) if key in covers else L.photo(key)
		if art!=null:_crop(card,art,Rect2(1,1,380,207))
		else:D.title(card,"封面暂不可用",Rect2(10,10,362,159),21,H.MUTED)
		D.gradient(card,Rect2(1,116,380,92),Color("#091d3800"),Color("#091d38e6"))
		H.pic(card,H.icon("start",23),Rect2(22,166,23,23))
		var label:String=L.NAMES[key]+"　ED" if key in L.PEOPLE else str(row.get("title","影片资料暂不可用"))
		card.accessibility_name=label
		card.tooltip_text=label+"　"+Film._clock(float(row.get("seconds",0.)))
		D.title(card,label,Rect2(58,155,315,44),22,Color.WHITE,"hui",HORIZONTAL_ALIGNMENT_LEFT)
		if view.get("picked","")==key:_restore_focus=card

func _switch_mode() -> void:
	if not is_instance_valid(_host):return
	var target:="personal" if _domain=="cleared" else "cleared"
	var text:="阅读记录、收藏与存档分别保留。切换后回到标题。"
	if target=="cleared":text+="\n全通关进度会显示未读剧情的标题。"
	Sheet.create(self,"切换阅读进度？",text,"切换",func():
		_host._close_overlay()
		var state:Dictionary=_host.request_progress_mode(target)
		if not state.get("busy",false) and state.get("active")!=target:
			_host._open_overlay(self)
			_notice(str(state.get("message","无法切换进度。"))))

func _play_movie(key:String,with_photo:bool) -> void:
	if not L.feature_allowed(key,_progress,_domain) or _movie!=null:return
	if not with_photo:_view().picked=key
	_restore_focus=get_viewport().gui_get_focus_owner()
	_content.hide()
	var current:=Film.new()
	_movie=current
	current.with_photo=with_photo
	add_child(current)
	var result:=await current.run(key,_settings)
	if not is_instance_valid(current) or current!=_movie:return
	_movie=null
	current.retire()
	if with_photo and not current.back_requested and result.get("state") in ["ended","cancelled"]:_show_photo(key)
	else:_resume()

func _listen() -> void:
	if _tab=="voice" and not _voices_ready:
		_status.text="正在读取收藏语音…"
		_build_voice_list()
		return
	var list:Array=[]
	if _tab=="music":
		var added:={}
		# The distribution has an exact-byte alias for BGM01A in another chapter.
		for row:Dictionary in L.data().get("music",[]):
			if _view().only and not _favorite(row.id):continue
			var enabled:=_domain=="cleared" or L.marked(_progress,L.HEARD,str(row.id).trim_prefix("music:"))
			if not enabled and _seen.is_valid():
				for visit:String in row.visits:
					if is_instance_valid(_host) and _host.has_method("age_chapter_locked") and _host.age_chapter_locked(visit):continue
					if _seen.call(visit)==true:
						enabled=true
						break
			if enabled and not added.has(row.id):
				list.append(row)
				added[row.id]=true
	else:list=_voice_entries
	_sound.open(_content,_host,_tab,list,_favorite,_only_favorites,_view(),_resolve_voice)
	if _tab=="music":
		D.control(_content,"播放音量",Rect2(1095,894,136,44),_volume.bind("music_volume"),"sound",18)
	else:
		_hint("quill","这里只显示带有语音的收藏。")
		var history:=D.control(_content,"查看收藏台词",Rect2(1052,894,179,44),_favorite_history,"mail",18)
		if _resume_history:
			_restore_focus=history
			_resume_history=false

func _favorite_history() -> void:
	if is_instance_valid(_host):
		_sound.stop()
		_host._ui.show_favorite_history()
		if not visible:visibility_changed.connect(_history_returned,CONNECT_ONE_SHOT)

func _history_returned() -> void:
	if _tab!="voice" or not visible:return
	_resume_history=true
	_voices_ready=false
	_voice_entries=[]
	_refresh.call_deferred()

func _build_voice_list() -> void:
	_scan+=1
	var epoch:=_scan
	var results:=[]
	var keys:={}
	if is_instance_valid(_host) and not _host._ui.favorites.is_empty():
		var nav=_host._navigation
		for prelude:bool in [false,true]:
			var length:int=nav._history.prelude_log_size() if prelude else nav.history_size()
			var budget:=Time.get_ticks_msec()
			for i in range(length-1,-1,-1):
				if Time.get_ticks_msec()-budget>7:
					await get_tree().process_frame
					if _scan!=epoch or _tab!="voice" or not visible:return
					budget=Time.get_ticks_msec()
				var row:Dictionary=nav._age_log_row(i,prelude)
				var key:=str(row.get("favorite_key",""))
				if key.is_empty() or not _favorite(key) or keys.has(key) or not row.has("id"):continue
				var item:Dictionary={"id":key,"row_id":row.id,"speaker":row.get("speaker",""),"text":row.get("text",""),"prelude":prelude}
				if _resolve_voice(item).is_empty():continue
				results.append(item)
				keys[key]=true
	_voice_entries=results
	_voices_ready=true
	if visible and _tab=="voice":_refresh()

func _resolve_voice(row:Dictionary) -> Dictionary:
	var nav=_host._navigation
	if nav._age_log_blocked(row.row_id):return {}
	if row.prelude:
		return Voice.from_prelude(nav._history.prelude_stored_line(row.row_id,true),nav._log_prelude_player())
	return _voice_lookup.read_bookmark(nav._history.read_confirmed_line_bookmark(row.row_id,true),nav._log_voice_np_graph)
