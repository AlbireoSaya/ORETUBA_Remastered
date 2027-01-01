extends Control
## Watercolour gallery. The profile-aware subclass supplies vetted rows only.
signal closed
signal hover_requested
signal down_requested
signal replay_requested(id:String)
const EventMap=preload("res://motion/events.gd")
const Sheet=preload("res://system/sheet.gd")
const H=preload("res://formal/ui/h12.gd")
const D=preload("res://formal/ui/ending/paper.gd")
const FilmCovers := preload("res://gallery/film_covers.gd")
const L=preload("res://formal/ui/ending/library.gd")
const Photo=preload("res://formal/ui/ending/photo.gd")
const Film=preload("res://formal/ui/ending/film.gd")
const Viewer=preload("res://gallery/viewer.gd")
const Bindings := preload("res://system/bindings.gd")
const Voice=preload("res://formal/ui/log_voice.gd")
const Audio=preload("res://gallery/listen.gd")
const FavoriteCandidates := preload("res://formal/favorite_candidates.gd")
const VOICE_SCAN_USEC := 7500
const TABS={"cg":"CG 鉴赏","recall":"场景回想","music":"音乐","movies":"影片","voice":"语音收藏","shelf":"结局鉴赏"}
const FILTERS={"all":"全部","dynamic":"动态","background":"背景","cutin":"切入图","other":"共通与其他"}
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
var _highlights:={} # group id -> last authorized row id, even across filters
var _albums:={} # per-open, per-tab authorized metadata only
var _locations:={}
var _dynamic_count:=0
var _page_focus:=""
var _page_slot:=-1
var _last_album:={}
var _saved_list:={}
var _selectable:=[]
var _return_index:=-1
var _voice_entries:=[]
var _voices_ready:=false
var _resume_history:=false
var _scan:=0
const COVER_UPLOAD_USEC := 4000
var _cover_slots := {}
var _cover_job: FilmCovers
var _cover_jobs: Dictionary[bool, FilmCovers] = {}
var _film_art := {}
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
	_film_art.clear()
	_albums.clear()
	_saved_list.clear()
	_progress=profile
	_domain=mode
	_seen=seen
	if _prior_domain!=_domain:
		_sound.stop()
		_scan+=1
		_voices_ready=false
		_voice_entries.clear()
		_cursor.clear()
		_last_album.clear()
		_highlights.clear()
		_shelf=""
		_tab="cg"
		_prior_domain=_domain
	if is_instance_valid(_host):_settings=_host._ui.values

func configure_catalog(rows:Array,texture_for:Callable,unlocked:Callable) -> void:
	if is_instance_valid(_viewer):_stop_view()
	_albums.clear()
	_saved_list.clear()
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
	_retire_covers()
	hide()
	_stop_view()
	_albums.clear()
	_saved_list.clear()
	_locations.clear()
	_selectable=[]
	_items=[]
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
	if is_instance_valid(_viewer):_viewer.retire()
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
	if event.is_canceled() or (event is InputEventKey and not Bindings.shortcut_event(event)):
		return false
	if event.is_pressed() and not event.is_echo():
		if event.is_action_pressed("ui_cancel") or event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_RIGHT:
			cancel()
			return true
		if event is InputEventMouseButton and event.button_index in [MOUSE_BUTTON_WHEEL_DOWN,MOUSE_BUTTON_WHEEL_UP]:
			if _tab in ["cg","recall","movies"]:
				_step_page(1 if event.button_index==MOUSE_BUTTON_WHEEL_DOWN else -1)
				return true
		if event is InputEventKey and _tab in ["cg","recall"]:
			match event.keycode:
				KEY_HOME:_step_page(-_items.size())
				KEY_END:_step_page(_items.size())
				KEY_G:_jump()
				KEY_D:
					if _tab!="cg":return false
					_dynamic()
				KEY_F:_only_favorites()
				KEY_U:_unlocked()
				_:
					if event.keycode not in [KEY_PAGEUP,KEY_PAGEDOWN]:return false
					_step_page(-1 if event.keycode==KEY_PAGEUP else 1)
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
	_retire_covers(_tab == "movies")
	if _tab not in ["cg","recall"]:_cache.clear()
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
		_outline(button,8)
		if key==_tab:_restore_focus=button

	_status=D.title(_content,"",Rect2(76,889,610,54),16,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_LEFT)

	match _tab:
		"cg","recall":_album()
		"shelf":_endings()
		"movies":_films()
		"music","voice":_listen()
	if not _page_focus.is_empty():
		var target:=_content.get_node_or_null(NodePath(_page_focus)) as Button
		if is_instance_valid(target) and target.disabled and _page_focus in ["PagePrev","PageNext"]:
			target=_content.get_node_or_null("PageNext" if _page_focus=="PagePrev" else "PagePrev") as Button
		if is_instance_valid(target) and not target.disabled:_restore_focus=target
		_page_focus=""
	_page_slot=-1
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
	_saved_list.clear()
	if _tab=="voice":
		_voice_entries=_voice_entries.filter(func(row:Dictionary):return row.id!=key)
	if _tab in ["music","voice"]:_sound.update_favorites(_restore_focus)
	elif _viewer==null:
		_view().picked=key
		_refresh()
	# Rebuild the filtered list only on return so un-favouriting never
	# changes the displayed original or resets a zoomed/panned viewport.

func _filter(key:String) -> void:
	if key=="dynamic":
		_dynamic()
		return
	if _tab=="cg":_last_album={}
	_view().filter=key
	_view().page=0
	_view().erase("picked")
	_refresh()

func _dynamic() -> void:
	# Entering from any route or favourites always reaches the complete
	# authorized set, including backgrounds. A second tap restores that page.
	if _tab!="cg":return
	if _view().filter=="dynamic":
		_cursor.cg=_last_album if not _last_album.is_empty() else {"filter":"all","page":0,"only":false}
		_last_album={}
	else:
		_last_album=_view().duplicate()
		_cursor.cg={"filter":"dynamic","page":0,"only":false}
	_refresh()

func _unlocked() -> void:
	var view:=_view()
	if view.filter=="dynamic" or view.only:return
	view.opened=not view.get("opened",false)
	view.page=0
	_page_focus="UnlockedOnly"
	_refresh()

func _only_favorites() -> void:
	_view().only=not _view().only
	_view().page=0
	if _tab in ["cg","recall"]:_page_focus="FavoritesOnly"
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
		if _tab in ["cg","recall","movies"]:
			var focused:=get_viewport().gui_get_focus_owner()
			# A second wheel event can arrive before the deferred focus.
			if focused==null and is_instance_valid(_restore_focus):focused=_restore_focus
			if is_instance_valid(focused) and _content.is_ancestor_of(focused):
				if focused.has_meta("slot"):_page_slot=int(focused.get_meta("slot"))
				elif str(focused.name) in ["PagePrev","PageNext","PageJump"]:_page_focus=str(focused.name)
		view.page=target
		_refresh()

func _jump() -> void:
	if _tab not in ["cg","recall"]:return
	var count:=ceili(_items.size()/float(PAGE_SIZE))
	if count<2:return
	var sheet:Variant=Sheet.create(self,"前往第几页？","","前往",Callable(),296.,"Page")
	var edit:LineEdit=sheet.editor(str(_view().page+1),str(count).length(),"请输入页码")
	edit.name="PageNumber"
	edit.size.x=405
	edit.select_all()
	var range_text:=D.title(sheet.card,"1 – %d 页"%count,Rect2(458,149,215,54),20,H.MUTED,"sans")
	var check:=func(value:String) -> void:
		sheet.accept.disabled=not value.is_valid_int() or value.to_int()<1 or value.to_int()>count
		range_text.text="请输入 1 – %d"%count if sheet.accept.disabled else "共 %d 页"%count
	edit.text_changed.connect(check)
	check.call(edit.text)
	sheet.on_accept=func() -> void:
		_step_page(edit.text.to_int()-1-int(_view().page))

func _album_pager() -> void:
	var view:=_view()
	var count:=maxi(1,ceili(_items.size()/float(PAGE_SIZE)))
	view.page=clampi(int(view.page),0,count-1)
	if count<2:return
	var prev:=D.tool(_content,Rect2(536,892,46,48),_step_page.bind(-1) if view.page>0 else Callable(),"left","上一页  ·  PgUp")
	var next:=D.tool(_content,Rect2(698,892,46,48),_step_page.bind(1) if view.page+1<count else Callable(),"right","下一页  ·  PgDn")
	prev.name="PagePrev"
	next.name="PageNext"
	var jump:=D.control(_content,"%02d  /  %02d"%[view.page+1,count],Rect2(584,892,112,48),_jump,"",21,H.DEEP,H.RED,Color("#cceaff80"))
	jump.name="PageJump"
	jump.tooltip_text="输入页码  ·  G　　首页 / 末页  ·  Home / End"
	jump.accessibility_name="第 %d 页，共 %d 页，选择页码"%[view.page+1,count]
	H.font(jump,21,H.DEEP,"roman")
	for btn:Button in [prev,next,jump]:
		btn.set_meta("ui_tone","page")
		_outline(btn,9)
		if btn.disabled:btn.focus_mode=FOCUS_NONE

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

# The official subclass supplies age-filtered rows. Never ask the motion
# catalogue about a locked variant, and never decode originals while indexing.
func _index_album() -> Dictionary:
	if _albums.has(_tab):return _albums[_tab]
	var groups:={}
	var counts:={}
	var moving:={}
	var by_filter:={"all":[],"dynamic":[]}
	if _tab=="cg":_dynamic_count=0
	for row:Dictionary in _rows:
		if (_tab=="recall")!=(row.kind=="recall"):continue
		var id:String=_group_ids[row.id]
		if not groups.has(id):
			var item:={"id":id,"variants":[],"motion":[]}
			groups[id]=item
			by_filter.all.append(item)
			var routes:Array=[]
			if row.kind in ["background","cutin"]:routes.append(row.kind)
			else:
				for route:String in row.routes:
					if route in ORDER and route not in routes:routes.append(route)
				if _fit_filter(row,"other"):routes.append("other")
			for key:String in routes:
				if not by_filter.has(key):by_filter[key]=[]
				by_filter[key].append(item)
		if not _allowed.is_valid() or _allowed.call(row)!=true:continue
		var group:Dictionary=groups[id]
		group.variants.append(row)
		group.title=row.label if row.kind=="recall" else _group_titles[id]
		if _tab=="cg" and EventMap.gallery_capable(row):
			group.motion.append(row.id)
			_dynamic_count+=1
			if not moving.has(id):
				moving[id]={"id":id,"variants":[],"motion":group.motion,"title":group.title}
			moving[id].variants.append(row)
	for item:Dictionary in by_filter.all:
		if moving.has(item.id):by_filter.dynamic.append(moving[item.id])
	for key:String in by_filter:
		var count:=0
		for item:Dictionary in by_filter[key]:
			if not item.variants.is_empty():count+=1
		counts[key]=count
	_albums[_tab]={"lists":by_filter,"counts":counts}
	return _albums[_tab]

func _collection() -> Array:
	var view:=_view()
	var stamp:=[_tab,view.filter,view.only,view.get("opened",false)]
	if _saved_list.get("stamp")==stamp:return _saved_list.items
	var source:Array=_index_album().lists.get(view.filter,[])
	_selectable=[]
	var result:Array=[]
	_locations.clear()
	for i in source.size():
		var item:Dictionary=source[i]
		if (view.only or view.get("opened",false)) and item.variants.is_empty():continue
		if view.only and not _favorite(item.id):continue
		var displayed:=item.duplicate(false)
		displayed.index=i+1
		_locations[item.id]=result.size()
		if not displayed.variants.is_empty():
			displayed.open_index=_selectable.size()
			_selectable.append(displayed)
		result.append(displayed)
	_saved_list={"stamp":stamp,"items":result}
	return result

func _highlight(item:Dictionary) -> int:
	var last:String=_highlights.get(item.id,"")
	if not last.is_empty():
		for i in item.variants.size():
			if item.variants[i].id==last:return i
	# A mixed group opens on a known animated difference when the player has
	# no previous choice. Static differences remain reachable in normal views.
	if not item.motion.is_empty():
		for i in item.variants.size():
			if item.variants[i].id==item.motion[0]:return i
	return 0

func _resource_present(_row:Dictionary) -> bool:
	# The profile-aware subclass checks its own catalog root.
	return true

func _outline(button:Button,radius:int) -> void:
	var ring:=H.box(Color.TRANSPARENT,H.DEEP if H.contrast else Color("#337ea9"),3 if H.contrast else 2,radius)
	ring.draw_center=false
	ring.set_expand_margin_all(2.)
	button.add_theme_stylebox_override("focus",ring)

func _rail(view:Dictionary) -> void:
	var is_cg:=_tab=="cg"
	var filters:Array=(["all","dynamic"] if is_cg else ["all"])+ORDER+(["background","cutin"] if is_cg else [])+["other"]
	var step:=684./filters.size()
	var data:=_index_album()
	D.rule(_content,980,182,666,false,H.RULE,true)
	for i in filters.size():
		var key:String=filters[i]
		var label:String=L.NAMES.get(key,FILTERS.get(key,""))
		var picked:bool=view.filter==key
		var dynamic_entry:=key=="dynamic"
		var btn:=D.control(_content,"",Rect2(991,171+i*step,240,step-2.),_dynamic if dynamic_entry else _filter.bind(key))
		btn.name="DynamicOnly" if dynamic_entry else "Filter_"+key
		D.rail(btn,picked)
		_outline(btn,7)
		var hue:=H.DEEP if picked or dynamic_entry else H.INK
		var center:=(step-2.)*.5
		if key in L.PEOPLE:D.avatar(btn,key,Vector2(32,center),44 if is_cg else 48)
		else:
			var mark:String={"all":"grid","dynamic":"auto","background":"gallery","cutin":"film"}.get(key,"mail")
			H.pic(btn,H.icon(mark,24),Rect2(20,center-12,24,24),H.RED if dynamic_entry else hue)
		D.title(btn,label,Rect2(62,0,121,step-2.),21,hue,"hui",HORIZONTAL_ALIGNMENT_LEFT)
		var count:int=_dynamic_count if dynamic_entry else data.counts.get(key,0)
		D.title(btn,str(count),Rect2(181,0,45,step-2.),17,H.DEEP if picked or H.contrast else H.MUTED,"roman",HORIZONTAL_ALIGNMENT_RIGHT)
		var spoken:="%s，已解锁 %d 组"%[label,count]
		if dynamic_entry:
			spoken="动态，已解锁 %d 张"%_dynamic_count
			btn.tooltip_text=("返回之前的分类" if picked else "查看全部已解锁的动态差分，含背景")+"  ·  D"
		else:
			btn.tooltip_text=spoken
		btn.accessibility_name=spoken
		if picked:_restore_focus=btn

func _quick(name_key:String,caption:String,x:float,width:float,fn:Callable,glyph:String,on:bool,hint:String) -> Button:
	var tone:=FAV if name_key=="FavoritesOnly" else H.DEEP
	var button:=D.control(_content,caption,Rect2(x,894,width,44),fn,glyph,18,tone if on else H.INK,tone)
	button.name=name_key
	button.set_meta("ui_tone","page")
	button.tooltip_text=hint
	button.accessibility_name=caption+("，已选中" if on else "")
	button.begin_bulk_theme_override()
	button.add_theme_constant_override("h_separation",7)
	_outline(button,8)
	for state:String in ["normal","hover","pressed","hover_pressed"]:
		var active:=state!="normal"
		var fill:=Color(tone,.15 if active else .09) if on or active else Color.TRANSPARENT
		button.add_theme_stylebox_override(state,H.box(fill,Color(tone,.32) if on else Color.TRANSPARENT,1,6))
	button.end_bulk_theme_override()
	return button

func _footer(view:Dictionary) -> void:
	if _tab=="recall" and _index_album().lists.all.is_empty():return
	var fav:=_quick("FavoritesOnly","只看收藏",49,129,_only_favorites,"heart_filled" if view.only else "heart",view.only,"切换收藏筛选  ·  F")
	var available:=_quick("UnlockedOnly","仅已解锁",187,129,_unlocked,"unlock",view.get("opened",false),"隐藏或显示未解锁的卡片  ·  U")
	available.visible=not view.only and view.filter!="dynamic"
	var summary:String
	var count:int=_index_album().counts.get(view.filter,0)
	if view.only:summary="已收藏 %d 组"%_items.size()
	elif view.filter=="dynamic":summary="动态 %d 组　共 %d 张"%[_items.size(),_dynamic_count]
	elif view.get("opened",false):summary="共 %d 组"%_items.size()
	else:summary="%d / %d 组"%[count,_items.size()]
	var x:=336. if available.visible else fav.position.x+fav.size.x+21.
	D.title(_content,summary,Rect2(x,893,521.-x,46),16,H.INK if H.contrast else H.MUTED,"sans",HORIZONTAL_ALIGNMENT_LEFT)
	_status.position=Vector2(758,889)
	_status.size=Vector2(473,54)
	_status.horizontal_alignment=HORIZONTAL_ALIGNMENT_RIGHT
	_status.text="滚轮翻页　·　点页码跳转　·　"+("选择场景回想" if _tab=="recall" else "点击查看原图")
	if _tab=="cg" and _dynamic_count>0 and not _motion_enabled():
		_status.text="「减少动态效果」已开启，当前显示原画" if _settings.get("reduce_motion",false) else "可在「重制版功能」开启动效" if not _settings.get("motion_art",true) else "动态效果已设为「原画」"
	elif _items.size()<=PAGE_SIZE:
		_status.text="选择已解锁的场景进入回想" if _tab=="recall" else "点选画面查看原图　·　按心形收藏"
	if _items.is_empty():_status.text=""

func _motion_enabled() -> bool:
	return _settings.get("motion_art",true) and not _settings.get("reduce_motion",false) and _settings.get("motion_quality","auto") in ["auto","low","high"]

func _empty(view:Dictionary) -> void:
	var none:bool=_tab=="recall" and _index_album().lists.all.is_empty()
	var text:="没有符合条件的画面"
	if none:text="当前分级下没有可显示的回想"
	elif view.only:text="这个分类还没有收藏"
	elif view.filter=="dynamic":text="还没有解锁动态图"
	elif view.get("opened",false):text="这个分类还没有解锁的画面"
	D.seal(_content,"bird",Rect2(464,407,83,62))
	D.title(_content,text,Rect2(99,482,813,52),25,H.DEEP)
	if not none:
		var reset:=D.control(_content,"查看全部",Rect2(423,554,165,43),_reset_filters,"grid",18,H.DEEP,H.RED,Color("#d9f2ff99"))
		reset.name="ShowAll"

func _reset_filters() -> void:
	if _tab=="cg":_last_album={}
	_cursor[_tab]={"filter":"all","page":0,"only":false}
	_refresh()

func _album() -> void:
	var view:=_view()
	_rail(view)
	_items=_collection()
	# Only a return from the viewer may reposition the list. A favourite
	# removed in the viewer can shift another group across a page boundary.
	if _return_index>=0:
		if not _items.is_empty():
			var index:int=_locations.get(view.get("picked",""),mini(_return_index,_items.size()-1))
			view.picked=_items[index].id
			view.page=floori(index/float(PAGE_SIZE))
		else:view.erase("picked")
		_return_index=-1
	_album_pager()
	_footer(view)
	if _items.is_empty():_empty(view)
	_warm_album(view.page * PAGE_SIZE, 0)
	var next_cache:={}
	var focus_candidates:=[]
	for slot in PAGE_SIZE:
		var index:int=view.page*PAGE_SIZE+slot
		if index>=_items.size():break
		var item:Dictionary=_items[index]
		var opened:bool=not item.variants.is_empty()
		var tile:=_tile(Rect2(49+314*(slot%3),182+228.5*floori(slot/3.0),298,212.5),_select.bind(index) if opened else Callable())
		tile.name="Card%d"%slot
		tile.set_meta("slot",slot)
		var frame:=Rect2(5,5,288,167)
		D.title(tile,"%02d"%item.index,Rect2(11,172,36,40),16,Color("#427190"),"roman",HORIZONTAL_ALIGNMENT_LEFT)
		if not opened:
			tile.focus_mode=FOCUS_NONE
			_sealed(tile,frame)
			D.title(tile,"未解锁",Rect2(49,172,180,40),20,H.MUTED,"hui",HORIZONTAL_ALIGNMENT_LEFT)
			continue
		focus_candidates.append(tile)
		var selected:=_highlight(item)
		var row:Dictionary=item.variants[selected]
		var has_image:=_resource_present(row)
		var texture:Texture2D=_cache.get(row.id) if has_image else null
		if texture==null and has_image:texture=_resolve.call(row)
		_warm_album(view.page * PAGE_SIZE, slot + 1)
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
		var amount:int=item.motion.size()
		var mixed:bool=amount>0 and amount<item.variants.size()
		# The drawing is unobstructed. Keep index, title, one count and
		# favourite in separate columns on the white caption strip.
		var count_x:=187 if mixed else 201
		var label_width:=count_x-52 if multi or amount>0 else 196
		var title_px:=20
		while title_px>16 and H.hui().get_string_size(item.title,HORIZONTAL_ALIGNMENT_LEFT,-1,title_px).x>label_width:
			title_px-=1
		var label:=D.title(tile,item.title,Rect2(49,172,label_width,40),title_px,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT)
		if amount>0:
			var badge:=D.layer(tile,"MotionBadge",Rect2(count_x,172,245-count_x,40))
			var hue:=H.DEEP if H.contrast else H.RED
			H.pic(badge,H.icon("auto",20),Rect2(1,10,20,20),hue)
			var count:="%d/%d"%[amount,item.variants.size()] if mixed else str(amount)
			D.title(badge,count,Rect2(23,0,222-count_x,40),16,hue,"sans")
			var state:="　%d 张差分，其中 %d 张动态"%[item.variants.size(),amount] if mixed else "　%d 张动态画面"%amount
			if row.id not in item.motion:state+="，当前封面为原画"
			tile.accessibility_name+=state
			tile.tooltip_text+=state
		elif multi:
			D.title(tile,"× %d"%item.variants.size(),Rect2(201,172,44,40),16,H.MUTED,"roman")
			tile.tooltip_text+="　%d 张差分"%item.variants.size()
		var favorite:=_favorite(item.id)
		var star:=D.tool(tile,Rect2(248,172,43,40),_toggle.bind(item.id),"heart_filled" if favorite else "heart","取消收藏" if favorite else "收藏",FAV if favorite else H.INK,19,FAV)
		star.name="Favorite"
		star.set_meta("slot",slot)
		tile.mouse_entered.connect(label.add_theme_color_override.bind("font_color",H.RED))
		tile.mouse_exited.connect(label.add_theme_color_override.bind("font_color",H.INK))
		if view.get("picked","")==item.id:
			_restore_focus=tile
			D.box(tile,Rect2(10,205,28,2),H.RED,Color.TRANSPARENT,0,1)
	_restore_page_card(focus_candidates)
	_cache=next_cache

func _restore_page_card(candidates:Array) -> void:
	if _page_slot<0:return
	if candidates.is_empty():
		_page_focus="PageNext"
		return
	_restore_focus=candidates[0]
	for card:Button in candidates:
		if absi(int(card.get_meta("slot"))-_page_slot)<absi(int(_restore_focus.get_meta("slot"))-_page_slot):
			_restore_focus=card

func _tile(bounds:Rect2,fn:Callable) -> Button:
	var tile:=D.control(_content,"",bounds,fn)
	tile.begin_bulk_theme_override()
	_outline(tile,12)
	tile.pivot_offset=bounds.size*.5
	for state:String in ["normal","hover","pressed","hover_pressed","disabled"]:
		var hot:=state in ["hover","pressed","hover_pressed"]
		var style:=H.box(Color.WHITE,H.RED if hot else Color("#bad1e296"),2 if hot else 1,10,5)
		style.shadow_color=Color("#18456717")
		tile.add_theme_stylebox_override(state,style)
	tile.end_bulk_theme_override()
	if fn.is_valid():
		tile.mouse_entered.connect(_lift.bind(tile,bounds.position.y,true))
		tile.mouse_exited.connect(_lift.bind(tile,bounds.position.y,false))
	return tile

func _lift(tile:Button,base:float,hot:bool) -> void:
	if H.reduced or _settings.get("reduce_motion",false) or not is_instance_valid(tile):return
	if tile.has_meta("motion"):
		var previous:Tween=tile.get_meta("motion")
		if previous.is_valid():previous.kill()
	var motion:=tile.create_tween().set_parallel().set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_SINE)
	tile.set_meta("motion",motion)
	motion.tween_property(tile,"position:y",base-3 if hot else base,.17)
	var image:=tile.get_node_or_null("Crop/Image")
	if image:motion.tween_property(image,"scale",Vector2.ONE*(1.047 if hot else 1.),.5)

func _crop(tile:Control,tex:Texture2D,bounds:Rect2,zoom:=false,anchor:=.36) -> void:
	if tex==null:return
	var crop:=D.layer(tile,"Crop",bounds)
	_fill_crop(crop, tex, zoom, anchor)


func _fill_crop(crop: Control, tex: Texture2D, zoom := false, anchor := .36) -> void:
	crop.clip_contents=true
	var size:=tex.get_size()*maxf(crop.size.x/tex.get_width(),crop.size.y/tex.get_height())
	var image:=H.pic(crop,tex,Rect2((crop.size-size)*Vector2(.5,anchor),size))
	image.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	image.pivot_offset=size*.5
	if zoom:image.name="Image"

func _sealed(tile:Control,bounds:Rect2) -> void:
	tile.accessibility_name="未解锁"
	var locked:=D.surface(tile,null,bounds,1)
	H.pic(locked,H.icon("lock",42),Rect2(bounds.size.x*.5-21,bounds.size.y*.5-21,42,42),Color("#718fa4"))

func _select(index:int) -> void:
	if not visible or _tab not in ["cg","recall"] or is_instance_valid(_viewer) or index<0 or index>=_items.size():return
	var item:Dictionary=_items[index]
	if item.variants.is_empty():return
	if not _allowed.is_valid() or not item.variants.all(func(row:Dictionary):return _allowed.call(row)==true):
		_revoke()
		return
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
	var selected:int=item.open_index
	_viewer=Viewer.new()
	_viewer.name="PictureViewer"
	_viewer.access=_allowed
	_viewer.motion_enabled=_motion_enabled
	_viewer.locate=_highlight
	_viewer.fullscreen_requested=_fullscreen
	add_child(_viewer)
	_content.hide()
	_viewer.returned.connect(_leave_view)
	_viewer.missing_changed.connect(_content.set_visible)
	_viewer.favorite_requested.connect(_toggle)
	_viewer.selected.connect(_on_picture)
	_viewer.revoked.connect(_revoke)
	_viewer.start(_selectable,selected,_highlight(item),_resolve,_favorite)

func _revoke() -> void:
	_stop_view()
	_cache.clear()
	_highlights.clear()
	_albums.clear()
	_saved_list.clear()
	if visible:_refresh()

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
	var variant_id:String=row.variants[variant].id
	_highlights[row.id]=variant_id
	_warm_nearby(group,variant)
	_view().picked=row.id
	_view().page=floori(int(_locations[row.id])/float(PAGE_SIZE))

func _leave_view() -> void:
	if not is_instance_valid(_viewer):return
	# Reuse the verified texture for the newly selected card. Do not retain
	# every difference visited during a session or change the source pixels.
	var key:String=_view().get("picked","")
	_return_index=int(_locations.get(key,-1))
	if _highlights.has(key) and is_instance_valid(_viewer._picture) and _viewer._picture.texture!=null:
		_cache[_highlights[key]]=_viewer._picture.texture
	_stop_view()
	# A different group or an unselected difference may have lost access
	# while this picture was open. Rebuild entitlements before making the
	# page visible. _album only reuses cached textures for authorized rows.
	_albums.clear()
	_saved_list.clear()
	_refresh()
	if not H.reduced and not _settings.get("reduce_flash",false):H.fade_in(_content,.13)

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
	_host._ui.preferences.bind_range_drag(slider, key)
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
		var b:=D.control(_content,"",Rect2(882,182+i*96.,349,95),_pick_ending.bind(key) if active else Callable())
		b.name="Ending_"+key
		b.accessibility_name=L.NAMES[key]+("" if active else "，未解锁")
		D.rail(b,picked,true)
		D.avatar(b,key,Vector2(37,47.5),60)
		D.title(b,L.NAMES[key],Rect2(82,0,220,95),23,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT)
		H.pic(b,H.icon("right" if active else "lock",21),Rect2(305,37,21,21),H.INK)
		if picked:_restore_focus=b
		if not active:b.modulate.a=.52
	_hint("quill","播放 ED 后显示结尾定格。")
	D.action(_content,"重温结局",Rect2(1061,892,170,49),_play_movie.bind(_shelf,true) if _shelf!="" else Callable(),"red","start",21)

func _pick_ending(key:String) -> void:
	if not L.cleared(key,_progress,_domain):return
	_shelf=key
	_refresh()

func _show_photo(key:String) -> void:
	if key not in L.PEOPLE or not L.cleared(key,_progress,_domain):return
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
	var films: Dictionary = L.data().get("films", {})
	var keys := _items.slice(view.page * 7, (view.page + 1) * 7)
	var allowed := {}
	var needed: Array[String] = []
	for key: String in keys:
		allowed[key] = films.has(key) and L.feature_allowed(key, _progress, _domain)
		if allowed[key]:
			needed.append(key)
		else:
			_film_art.erase(key)
	if needed.is_empty():
		_film_art.clear()
	_start_covers(needed)
	var focus_candidates: Array[Button] = []
	for slot in keys.size():
		var key: String = keys[slot]
		var row: Dictionary = films.get(key, {})
		var unlocked: bool = allowed[key]
		var card:=_tile(Rect2(49+(slot%3)*400,182+226.67*floori(slot/3.0),382,209),_play_movie.bind(key,false) if unlocked else Callable())
		card.name="Movie_"+key
		if not unlocked:
			card.focus_mode=FOCUS_NONE
			_sealed(card,Rect2(1,1,380,207))
			continue
		card.set_meta("slot",slot)
		focus_candidates.append(card)
		_cover_slots[key] = D.layer(card, "Crop", Rect2(1,1,380,207))
		D.gradient(card,Rect2(1,116,380,92),Color("#091d3800"),Color("#091d38e6"))
		H.pic(card,H.icon("start",23),Rect2(22,166,23,23))
		var label:String=L.NAMES[key]+"　ED" if key in L.PEOPLE else str(row.get("title","影片资料暂不可用"))
		card.accessibility_name=label
		card.tooltip_text=label+"　"+Film._clock(float(row.get("seconds",0.)))
		D.title(card,label,Rect2(58,155,315,44),22,Color.WHITE,"hui",HORIZONTAL_ALIGNMENT_LEFT)
		if view.get("picked","")==key:_restore_focus=card
	_restore_page_card(focus_candidates)
	_watch_covers()


func _retire_covers(keep_art := false) -> void:
	if not keep_art:
		_film_art.clear()
	if _cover_job != null:
		_cover_job.cancel()
	_cover_job = null
	_cover_slots.clear()
	if is_inside_tree() and get_viewport().size_changed.is_connected(_upgrade_covers):
		get_viewport().size_changed.disconnect(_upgrade_covers)


func _small_covers() -> bool:
	# A 380 × 207 crop never needs the top level of a 1600 × 1200
	# picture up to 2× display scale. Keep full resolution above that.
	var scale := (get_viewport().get_final_transform() * get_global_transform()).get_scale().abs()
	return scale.x <= 2.0 and scale.y <= 2.0


func _upgrade_covers() -> void:
	if _small_covers():
		return
	_retire_covers()
	# Keep the active controls, focus and existing art until replacements
	# are ready. A playing film may currently be hiding the page.
	for key: String in ORDER:
		var crop := _content.get_node_or_null("Movie_" + key + "/Crop")
		if is_instance_valid(crop):
			_cover_slots[key] = crop
	_resume_covers()


func _start_covers(keys: Array[String]) -> void:
	if keys.is_empty() or _cover_job != null:
		return
	# The packaged opening art and the external ending JPEGs have disjoint
	# resources. Start either without waiting for the other page to drain.
	var endings := keys[0] in L.PEOPLE
	if _cover_jobs.has(endings):
		return
	var small := endings and _small_covers()
	if small:
		get_viewport().size_changed.connect(_upgrade_covers)
	_cover_job = FilmCovers.new(keys, small)
	_cover_jobs[endings] = _cover_job


func _watch_covers() -> void:
	if _cover_job == null:
		return
	if _cover_job.deferred():
		if not get_tree().process_frame.is_connected(_collect_covers):
			get_tree().process_frame.connect(_collect_covers)
	else:
		_collect_covers()


func _collect_covers() -> void:
	for endings: bool in _cover_jobs.keys():
		var job := _cover_jobs[endings]
		if job == _cover_job:
			_publish_covers(job)
			if not job.finished():
				continue
			_cover_job = null
		else:
			if job.waiting():
				continue
			job.join()
		_cover_jobs.erase(endings)
	if _cover_jobs.is_empty() and get_tree().process_frame.is_connected(_collect_covers):
		get_tree().process_frame.disconnect(_collect_covers)
	if _cover_job == null:
		_resume_covers()


func _publish_covers(job: FilmCovers) -> void:
	var textures := job.collect(COVER_UPLOAD_USEC if job.deferred() else 0)
	for key: String in textures:
		var crop: Control = _cover_slots[key]
		if textures[key] != null and is_instance_valid(crop) and L.feature_allowed(key, _progress, _domain):
			# Keep only compact cards or packaged art during a page flip.
			# Reuse still goes through the loader's content checks.
			if key in L.FEATURES or job.small:
				_film_art[key] = textures[key]
			D.clear(crop)
			_fill_crop(crop, textures[key])
			_cover_slots.erase(key)
	if not job.finished():
		return
	var page: Array = ORDER if _view().page == 0 else L.FEATURES
	for key: String in _film_art.keys():
		if key not in page or _cover_slots.has(key):
			_film_art.erase(key)
	for crop: Control in _cover_slots.values():
		if is_instance_valid(crop):
			D.clear(crop)
			D.title(crop, "封面暂不可用", Rect2(9,9,362,159), 21, H.MUTED)
	_cover_slots.clear()


func _resume_covers() -> void:
	if not _cover_slots.is_empty():
		# Keep only the newest page request for each source.
		var keys: Array[String] = []
		keys.assign(_cover_slots.keys())
		_start_covers(keys)
		_watch_covers()


func _exit_tree() -> void:
	_retire_covers()
	if get_tree().process_frame.is_connected(_collect_covers):
		get_tree().process_frame.disconnect(_collect_covers)
	for job: FilmCovers in _cover_jobs.values():
		job.join()
	_cover_jobs.clear()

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
	var from_history := _resume_history
	_resume_history = false
	if _tab=="voice" and not _voices_ready:
		_status.text="正在读取收藏语音…"
		# Finish this tab in place. Rebuilding the whole page would also
		# steal focus from anyone who moved it during a long scan.
		if not await _build_voice_list():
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
		history.name = "FavoriteHistory"
		var current := get_viewport().gui_get_focus_owner()
		if from_history and (current == null or current == _restore_focus or not _content.is_ancestor_of(current)):
			_restore_focus=history
			D.start_focus(history)

func _favorite_history() -> void:
	if is_instance_valid(_host):
		_host._ui.show_favorite_history()
		# The host can refuse navigation while a profile switch is busy.
		if not visible:
			_sound.stop()
			visibility_changed.connect(_history_returned,CONNECT_ONE_SHOT)

func _history_returned() -> void:
	if _tab!="voice" or not visible:return
	_voices_ready=false
	_voice_entries=[]
	_scan += 1
	_reopen_history.call_deferred(_scan)


func _reopen_history(epoch: int) -> void:
	if epoch != _scan or _tab != "voice" or not visible:
		return
	_resume_history = true
	_refresh()

func _build_voice_list() -> bool:
	_scan+=1
	var epoch:=_scan
	var results:=[]
	var keys:={}
	if is_instance_valid(_host) and not _host._ui.favorites.is_empty():
		var nav=_host._navigation
		var deadline := Time.get_ticks_usec() + VOICE_SCAN_USEC
		for prelude:bool in [false,true]:
			var marks: Dictionary = _host._ui.favorites
			var positions: Variant
			if FavoriteCandidates.needs_batches(marks):
				var query := FavoriteCandidates.new(marks, nav._history.favorite_positions.bind(prelude))
				while not query.advance(deadline):
					await get_tree().process_frame
					if _scan!=epoch or _tab!="voice" or not visible:return false
					deadline = Time.get_ticks_usec() + VOICE_SCAN_USEC
				positions = query.rows
			else:
				positions = nav._history.favorite_positions(marks, prelude)
			var length:int=nav._history.prelude_log_size() if prelude else nav.history_size()
			if positions!=null:length=positions.size()
			for cursor in range(length-1,-1,-1):
				var i:int=positions[cursor] if positions!=null else cursor
				if Time.get_ticks_usec() >= deadline:
					await get_tree().process_frame
					if _scan!=epoch or _tab!="voice" or not visible:return false
					deadline = Time.get_ticks_usec() + VOICE_SCAN_USEC
				var row:Dictionary=nav._age_log_row(i,prelude)
				var key:=str(row.get("favorite_key",""))
				if key.is_empty() or not _favorite(key) or keys.has(key) or not row.has("id"):continue
				var item:Dictionary={"id":key,"row_id":row.id,"speaker":row.get("speaker",""),"text":row.get("text",""),"prelude":prelude}
				if _resolve_voice(item).is_empty():continue
				# Charge line breaking to the same frame budget as the scan.
				# This is private display data, discarded on history changes.
				item["voice_height"] = Audio.voice_height(item)
				results.append(item)
				keys[key]=true
	_voice_entries=results
	_voices_ready=true
	return true

func _resolve_voice(row:Dictionary) -> Dictionary:
	var nav=_host._navigation
	if nav._age_log_blocked(row.row_id,row.prelude):return {}
	if row.prelude:
		return Voice.from_prelude(nav._history.prelude_stored_line(row.row_id,true),nav._log_prelude_player())
	return _voice_lookup.read_bookmark(nav._history.read_confirmed_line_bookmark(row.row_id,true),nav._log_voice_np_graph)


func _warm_album(_start: int, _slot: int) -> void:
	pass

func _warm_nearby(_index:int,_variant:int) -> void:
	pass
