extends Control
## Native R12 collections. The profile-aware subclass supplies vetted rows only.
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
var _origin_tab:=""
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
	if tab in TABS and key in L.PEOPLE:_queued={"tab":tab,"key":key}

func is_open() -> bool:return visible

func open_gallery() -> void:
	_origin_tab=""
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
		if _movie._failed:_movie._decide(false)
		else:_movie._skip()
	elif _viewer!=null or _photo!=null:_resume()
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
		if tab=="shelf":_origin_tab=_tab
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
	var shelf:=_tab=="shelf"
	var head:=H.heading(_content,"结局鉴赏" if shelf else "鉴赏模式","Endings" if shelf else "Gallery",_help,_back)
	if not shelf:
		for title in head.get_children():
			if title is Label and title.text=="Gallery":H.font(title,18,H.RED,"roman")
		var shortcut:=D.control(_content,"结局",Rect2(425,48,94,47),_tab_click.bind("shelf"),"star",22,H.RED,H.DEEP)
		shortcut.accessibility_name="结局鉴赏"
		shortcut.set_meta("ui_tone","page")
		var x:=538
		for key:String in ["cg","recall","music","movies","voice"]:
			var width:int={"cg":99,"recall":112,"music":68,"movies":68,"voice":112}[key]
			var button:=D.tab(_content,TABS[key],Rect2(x,48,width,46),_tab_click.bind(key),key==_tab)
			if key==_tab:_restore_focus=button
			x+=width+7
	_status=D.title(_content,"",Rect2(79,867,432,68),17,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_LEFT)
	match _tab:
		"cg","recall":_album()
		"shelf":_endings()
		"movies":_films()
		"music","voice":_listen()
	if is_instance_valid(_restore_focus):D.start_focus(_restore_focus)

func _back() -> void:
	if _tab=="shelf" and _origin_tab!="":
		var target:=_origin_tab
		_origin_tab=""
		_tab_click(target)
	else:closed.emit()

func selected_recall_label() -> String:
	return _recall_label

func _hint(symbol:String,text:String) -> void:
	H.pic(_content,H.icon(symbol,20),Rect2(49,891,20,20),H.MUTED)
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
	elif _view().only and not _favorite(key):
		var current:=_viewer._group
		var remaining:Array=_viewer._items.filter(func(item:Dictionary):return item.id!=key)
		if remaining.is_empty():
			_leave_view()
		else:
			_viewer._items=remaining
			_viewer._show(mini(current,remaining.size()-1),0)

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
	var target:=clampi(int(view.page)+delta,0,maxi(0,ceili(_items.size()/float(6 if _tab=="movies" else PAGE_SIZE))-1))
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

func _album() -> void:
	var view:=_view()
	var filters:Array=["all","asuka","kyo","misaki","hiyoko","naru","ai","kobato"]+([] if _tab=="recall" else ["background","cutin"])+["other"]
	D.rule(_content,1006,152,680,true,Color("#8ea7b78f"),true)
	D.ruler(_content,"筛选",1028,150,203)
	var step:float=642./filters.size()
	for i in filters.size():
		var key:String=filters[i]
		var y:=191.+i*step
		var label:String=L.NAMES.get(key,FILTERS.get(key,""))
		var picked:bool=view.filter==key
		var btn:=D.control(_content,"",Rect2(1028,y,203,step-2.),_filter.bind(key))
		btn.name="Filter_"+key
		btn.accessibility_name=label
		btn.set_meta("ui_tone","page")
		D.rail(btn,picked)
		var hue:=Color.WHITE if picked else H.INK
		if key in L.PEOPLE:D.avatar(btn,key,Vector2(37.,step*.5-1.),37)
		else:H.pic(btn,H.icon({"all":"grid","background":"gallery","cutin":"film"}.get(key,"mail"),22),Rect2(26,step*.5-12,22,22),hue)
		D.title(btn,label,Rect2(70,0,133,step-2),22,hue,"hui",HORIZONTAL_ALIGNMENT_LEFT)
		if picked:_restore_focus=btn
	_items=_collection()
	_pager()
	var open_total:=0
	for entry:Dictionary in _items:
		if not entry.variants.is_empty():open_total+=1
	var fav:=D.control(_content,"只看收藏",Rect2(46,879,133,46),_only_favorites,"heart_filled" if view.only else "heart",23,H.RED if view.only else H.INK)
	fav.set_meta("ui_tone","page")
	D.title(_content,"%d / %d"%[open_total,_items.size()],Rect2(197,878,237,48),19,H.MUTED,"roman",HORIZONTAL_ALIGNMENT_LEFT)
	_status.position=Vector2(969,867)
	_status.size=Vector2(262,68)
	_status.horizontal_alignment=HORIZONTAL_ALIGNMENT_RIGHT
	_status.text="选择场景开始回想" if _tab=="recall" else "滚轮翻页　·　点击查看原图"
	var text_width:=H.sans().get_string_size(_status.text,HORIZONTAL_ALIGNMENT_LEFT,-1,17).x
	H.pic(_content,H.icon("gallery",20),Rect2(1201-text_width,891,20,20),H.MUTED)
	if _items.is_empty():
		H.pic(_content,H.icon("heart" if view.only else "gallery",24),Rect2(395,479,24,24),H.MUTED)
		D.title(_content,"还没有收藏的图片" if view.only else "暂无可显示的内容",Rect2(430,463,326,56),25,H.MUTED,"hui",HORIZONTAL_ALIGNMENT_LEFT)
	var next_cache:={}
	for slot in PAGE_SIZE:
		var index:int=view.page*PAGE_SIZE+slot
		if index>=_items.size():break
		var item:Dictionary=_items[index]
		var opened:bool=not item.variants.is_empty()
		var tile:=_tile(Rect2(52+315*(slot%3),155+230*floori(slot/3.0),296,213),_select.bind(index) if opened else Callable())
		tile.name="Card%d"%slot
		tile.rotation_degrees=(slot%3-1)*.5
		if not opened:
			_sealed(tile,Rect2(8,8,280,197))
			continue
		var selected:=clampi(int(_highlights.get(item.id,0)),0,item.variants.size()-1)
		var row:Dictionary=item.variants[selected]
		var texture:Texture2D=_cache.get(row.id)
		if texture==null:texture=_resolve.call(row)
		tile.accessibility_name=item.title
		if texture!=null:
			next_cache[row.id]=texture
			_crop(tile,texture,Rect2(8,8,280,164),true)
		else:D.title(tile,"图像不可用",Rect2(6,11,284,158),25,H.MUTED)
		if _tab=="recall":
			var dot:=D.box(tile,Rect2(120,62,56,56),Color("#10283a90"),Color("#ffffffcc"),0,28)
			H.pic(dot,H.icon("start",28),Rect2(14,14,28,28))
		D.title(tile,"%02d"%item.index,Rect2(12,172,44,41),17,H.RED,"roman",HORIZONTAL_ALIGNMENT_LEFT)
		var px:=20
		if row.kind=="cg" and row.routes.size()>1:
			while px>15 and H.hui().get_string_size(item.title,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x>139.:
				px-=1
		var label:=D.title(tile,item.title,Rect2(55,172,143,41),px,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT)
		if item.variants.size()>1:D.title(tile,"× %d"%item.variants.size(),Rect2(237,172,47,41),16,H.MUTED,"georgia",HORIZONTAL_ALIGNMENT_RIGHT)
		var favorite:=_favorite(item.id)
		var heart:=D.tool(tile,Rect2(198,173,37,38),_toggle.bind(item.id),"heart_filled" if favorite else "heart","取消收藏" if favorite else "收藏",H.RED,20)
		if not favorite:
			heart.modulate.a=0.
			tile.mouse_entered.connect(_heart.bind(heart,true))
			tile.mouse_exited.connect(_heart.bind(heart,false))
			heart.focus_entered.connect(_heart.bind(heart,true))
			heart.focus_exited.connect(_heart.bind(heart,false))
		tile.mouse_entered.connect(label.add_theme_color_override.bind("font_color",H.RED))
		tile.mouse_exited.connect(label.add_theme_color_override.bind("font_color",H.INK))
		if view.get("picked","")==item.id:_restore_focus=tile
	_cache=next_cache

func _heart(node:Button,hot:bool) -> void:
	if is_instance_valid(node):node.modulate.a=1. if hot or node.has_focus() else 0.

func _tile(bounds:Rect2,fn:Callable) -> Button:
	var tile:=D.control(_content,"",bounds,fn)
	tile.pivot_offset=bounds.size*.5
	for state:String in ["normal","hover","pressed","hover_pressed","disabled"]:
		var hot:=state in ["hover","pressed","hover_pressed"]
		var style:=H.box(Color.WHITE,H.RED if hot else Color("#cdbfa479"),2 if hot else 1,0,5)
		style.shadow_color=Color("#2f3b4730")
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

func _crop(tile:Control,tex:Texture2D,bounds:Rect2,zoom:=false) -> void:
	if tex==null:return
	var crop:=D.layer(tile,"Crop",bounds)
	crop.clip_contents=true
	var size:=tex.get_size()*maxf(bounds.size.x/tex.get_width(),bounds.size.y/tex.get_height())
	var image:=H.pic(crop,tex,Rect2((bounds.size-size)*Vector2(.5,.41),size))
	image.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	image.pivot_offset=size*.5
	if zoom:image.name="Image"

func _sealed(tile:Control,bounds:Rect2) -> void:
	tile.accessibility_name="未解锁"
	var locked:=D.surface(tile,null,bounds,1)
	H.pic(locked,H.icon("lock",42),Rect2(bounds.size.x*.5-21,bounds.size.y*.5-38,42,42),Color("#708797"))
	H.label(locked,"未解锁",Rect2(0,bounds.size.y*.5+14,bounds.size.x,31),20,Color("#708797"),"hui",HORIZONTAL_ALIGNMENT_CENTER,3)

func _select(index:int) -> void:
	var item:Dictionary=_items[index]
	if item.variants.is_empty():return
	_view().picked=item.id
	_restore_focus=get_viewport().gui_get_focus_owner()
	if _tab=="recall":
		var row:Dictionary=item.variants[0]
		Sheet.create(self,"开始场景回想？",str(row.label)+"\n回想结束后返回本页。","开始回想",_replay.bind(row))
		return
	var open:Array=_items.filter(func(e:Dictionary):return not e.variants.is_empty())
	var selected:=open.find(item)
	_viewer=Viewer.new()
	add_child(_viewer)
	_content.hide()
	_viewer.returned.connect(_leave_view)
	_viewer.missing_changed.connect(_content.set_visible)
	_viewer.favorite_requested.connect(_toggle)
	_viewer.selected.connect(_on_picture)
	_viewer.start(open,selected,int(_highlights.get(item.id,0)),_resolve,_favorite)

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

func _endings() -> void:
	var opened:=L.unlocked(_progress,_domain)
	if _shelf not in opened:_shelf=opened[0] if not opened.is_empty() else ""
	D.plate(_content,_shelf,Vector2(61,159))
	for i in 7:
		var key:String=L.PEOPLE[i]
		var active:=key in opened
		var picked:=_shelf==key
		var b:=D.control(_content,"",Rect2(887,157+i*84.5,332,78.5),_pick_ending.bind(key) if active else Callable())
		b.name="Ending_"+key
		b.accessibility_name=L.NAMES[key] if active else "尚未解锁"
		D.rail(b,picked,true)
		var color:=Color.WHITE if picked else H.INK
		D.title(b,"%02d"%(i+1),Rect2(11,0,24,78),18,Color.WHITE if picked else H.MUTED,"roman")
		if active:D.seal(b,key,Rect2(44,10,74,59))
		else:H.pic(b,H.icon("lock",29),Rect2(66,25,29,29),H.MUTED)
		H.label(b,b.accessibility_name,Rect2(127,0,164,78),26,color,"hui",HORIZONTAL_ALIGNMENT_LEFT,1)
		if picked:
			H.pic(b,H.icon("right",23),Rect2(298,28,23,23))
			_restore_focus=b
		if not active:b.modulate.a=.57
	var all_open:=opened.size()==7
	var all_btn:=D.control(_content,"",Rect2(887,757,332,70),_show_photo.bind("all") if all_open else Callable(),"",25,Color("#8e5e28"),H.RED,Color("#f4e6d0"))
	all_btn.accessibility_name="七线全通"
	H.pic(all_btn,H.icon("star" if all_open else "lock",24),Rect2(93,23,24,24),Color("#8e5e28"))
	H.label(all_btn,"七线全通",Rect2(127,0,123,70),25,Color("#8e5e28"),"hui",HORIZONTAL_ALIGNMENT_LEFT,2)
	for state in ["normal","disabled"]:all_btn.add_theme_stylebox_override(state,H.box(Color.TRANSPARENT,Color("#ae9e80"),1,0))
	if not all_open:all_btn.modulate.a=.7
	H.pic(_content,H.icon("star",20),Rect2(49,891,20,20),H.RED)
	_status.text="个人线　%02d / 07"%opened.size()+("　·　日和子为日文版片尾" if _shelf=="hiyoko" else "")
	_status.size.x=650
	H.font(_status,23,H.INK)
	D.action(_content,"从片尾曲播放",Rect2(798,878,214,47),_play_movie.bind(_shelf,true) if not _shelf.is_empty() else Callable(),"normal","film",23)
	D.action(_content,"重看结尾 CG",Rect2(1024,878,207,47),_show_photo.bind(_shelf) if not _shelf.is_empty() else Callable(),"red","gallery",23)
	if _shelf.is_empty():_restore_focus=_content.get_node_or_null("H12Heading/Back")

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
	# The first six slots keep the reference order. The full catalog also has
	# extra openings and five more EDs, browsable with the same page controls.
	_items=["op1","op2","op03","ota","asuka","naru","op00","np","kyo","hiyoko","ai","kobato","misaki"]
	_pager(6)
	var view:=_view()
	_hint("film","通关相应剧情后解锁影片")
	var mode:="全通关进度" if _domain=="cleared" else "我的进度"
	var access:=D.control(_content,mode,Rect2(1042,879,189,47),_switch_mode if is_instance_valid(_host) else Callable(),"swap",19)
	access.icon_alignment=HORIZONTAL_ALIGNMENT_RIGHT
	var covers:={"op1":"ef10","op2":"bg13b","op03":"bg41","ota":"bg47","asuka":"asu06","naru":"nar10a","op00":"bg41","np":"bg13b"}
	for slot in 6:
		var index:int=view.page*6+slot
		if index>=_items.size():break
		var key:String=_items[index]
		var row:=L.film(key)
		var unlocked:=L.feature_allowed(key,_progress,_domain)
		var card:=_tile(Rect2(49+(slot%2)*601,152+233.3*floori(slot/2.0),581,213),_play_movie.bind(key,false) if unlocked else Callable())
		card.name="Movie_"+key
		if not unlocked:
			_sealed(card,Rect2(7,7,567,199))
			continue
		var art:=D.cover(covers[key]) if key in covers else L.photo(key)
		_crop(card,art,Rect2(7,7,567,199))
		D.gradient(card,Rect2(7,122,567,84),Color("#12233900"),Color("#122339dd"))
		H.pic(card,H.icon("start",23),Rect2(25,169,23,23))
		var label:="片尾曲 · "+str(D.SHORT[key]) if key in L.PEOPLE else str(row.get("title","影片资料暂不可用"))
		if key=="op1":label="本篇 · Opening"
		if key=="op2":label="本篇 · 第二片头"
		if key=="op03":label="前奏诗 · Opening"
		if key=="ota":label="后日谈 · Opening"
		if key=="hiyoko":label+="（日文）"
		card.accessibility_name=label
		card.tooltip_text=label+"　"+Film._clock(float(row.get("seconds",0.)))
		D.title(card,label,Rect2(61,157,491,47),23,Color.WHITE,"hui",HORIZONTAL_ALIGNMENT_LEFT)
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
	add_child(current)
	var result:=await current.run(key,_settings)
	if not is_instance_valid(current) or current!=_movie:return
	_movie=null
	current.retire()
	if with_photo and result.get("state") in ["ended","cancelled"]:_show_photo(key)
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
	_hint("heart" if _tab=="voice" else "music","从台词日志或正文收藏喜欢的声音。" if _tab=="voice" else "选择曲目　·　再次点击可切换播放状态")
	if list.is_empty():_status.text="从台词日志或正文收藏喜欢的声音。" if _tab=="voice" else "暂无可播放的曲目。"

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


