extends Control
## Original credit services remain at their original source cursor. Only the accepted
## parent return opens the photograph; reaching a late CG is never a return receipt.
signal completed
signal hover_requested
signal down_requested
const FX=preload("res://formal/ui/interface_audio.gd")
const H=preload("res://formal/ui/h12.gd")
const D=preload("res://formal/ui/ending/paper.gd")
const L=preload("res://formal/ui/ending/library.gd")
const Photo=preload("res://formal/ui/ending/photo.gd")
const Film=preload("res://formal/ui/ending/film.gd")
const Entries=preload("res://formal/flow_source_entry.gd")
const Storage=preload("res://formal/player_storage.gd")
var _host
var _page:Control
var _photo:Photo
var _film:Film
var _hero:=""
var _terminal:=""
var _route_page:=""
var _heading:=""
var _grand:=false
var _prior:Array=[]
var _previous_epoch:=""
var _ota_return:={}
var _last_music:=""
var _started:=""
var _stamp:=""
var _return_menu:Dictionary={}
var _message:Label
var _gates_epoch:=""
var _before_gates:Dictionary={}
var _opened:Dictionary={}
var _stamped:=false


func _ready() -> void:
	mouse_filter=MOUSE_FILTER_STOP
	hide()

func bind_player(host) -> void:
	_host=host
	_host._presentation.ending_movie=_play_film

func observe_transition(previous:Dictionary,following:Dictionary) -> void:
	if following.get("source")=="OTA" and previous.get("source")=="OTA" and following.get("scene") in ["title","extra"] \
			and not previous.get("scene") in ["title","main","extra","gallery"]:
		_ota_return={"scene":previous.get("scene",""),"epoch":following.get("epoch",""),"visit":following.get("visit_id","")}

func observe_action(state:Dictionary,action:Dictionary) -> void:
	if _host._replay_projection_active():return
	var epoch:=str(state.get("epoch",""))
	if epoch!="" and epoch!=_gates_epoch:
		_gates_epoch=epoch
		_before_gates=_gates() if Storage.active_mode()=="personal" else {}
	var args:Dictionary=action.get("args",{})
	var key:=str(args.get("service",""))
	var scene:=str(state.get("scene",state.get("reference",{}).get("scene","")))
	if key in ["ot-credits","otr-credits"] or scene=="M09_01" and action.get("command")=="movie.start":
		_end_reading()
		_host._presentation.ending_movie=_play_film
	if _host._current_product=="main" and (key in ["ot-main-reset","otr-23a-close","ot-credits","otr-credits"] \
			or action.get("command")=="system.persist_profile" or scene=="s03_24.tob" and _previous_epoch!=str(state.get("epoch",""))):
		_previous_epoch=str(state.get("epoch",""))
		_prior=L.unlocked(_host._session.profile(),Storage.active_mode())

func observe_receipt(state:Dictionary,reply:Dictionary) -> void:
	if not _host._playing or _host._replay_projection_active():return
	var music:String=_host._presentation._audio_paths.get("bgm","")
	var check_music:bool=not music.is_empty() and music!=_last_music and _host._presentation._audio.has("bgm") \
			and _host._presentation._audio.bgm.playing
	var asset:=str(reply.get("asset_key",""))
	var viewed:bool=reply.get("state")=="ended" and reply.get("did_start")==true and reply.get("released")==true and not asset.is_empty()
	if not viewed and not check_music:return
	if Storage.active_mode()!="personal":return
	var progress:Dictionary=_host._session.profile()
	var changed:=false
	if check_music:
		_last_music=music
		changed=L.mark(progress,L.HEARD,music.get_file().get_basename())
	if viewed:
		for key:String in L.data().get("films",{}):
			var row:=L.film(key)
			if row.key!=asset:continue
			if key in L.PEOPLE and L.match_cue(_host._reference(state),reply)!=key:continue
			changed=L.mark(progress,L.SEEN,key) or changed
	if changed:
		_host._session.load_profile(progress)
		_host._profile_dirty=true

func _end_reading() -> void:
	_host._ui.local_read_mode=""
	_host._ui.elapsed=0.0
	_host._force_skip_keys.clear()
	_host._chapter_modifier_keys.clear()
	_host._reading_click=""

func _play_film(key:String,args:Dictionary,decoder) -> Dictionary:
	_end_reading()
	_host._dialogue.hide()
	_host._toolbar.hide()
	_host._choice.hide()
	_host._status.hide()
	show()
	var current:=Film.new()
	_film=current
	add_child(current)
	var progress:Dictionary=_host._session.profile()
	# The old staff-roll seen word must never auto-skip a distinct video.
	var settings:=args.merged({"h12_seen_film":L.marked(progress,L.SEEN,key)},true)
	var receipt:Dictionary=await current.run(key,_host._ui.values,settings,decoder)
	if not is_instance_valid(current) or current!=_film:
		return {"ok":false,"status":"superseded"}
	_film=null
	current.retire()
	hide()
	return receipt

func play(heading:String,state:Dictionary={}) -> void:
	stop()
	if _host==null or _host._replay_projection_active() or state.get("kind")!="end":return
	_end_reading()
	_host._choice.hide()
	_heading=heading
	var ref:Dictionary=_host._reference(state)
	_terminal=_host._node_id(ref)
	_started=str(ref.get("epoch",""))
	_hero=""
	_grand=false

	_route_page="common"
	_return_menu={}
	var photo_key:="normal"
	if _host._current_product=="main":
		var ai:bool=_host._returns_to_otr_title(state)
		var candidate:String="ai" if ai else _host._session.completed_main_route()
		var progress:Dictionary=_host._session.profile()
		var mode:String=Storage.active_mode()
		var prior:=_prior if _previous_epoch==_started else L.unlocked(progress,mode)
		if ai or L.cleared(candidate,progress,mode):
			_hero=candidate
			_route_page=candidate
			photo_key=candidate
			var update:=L.mark_once(progress,mode,candidate,ai,prior)
			if update.write:
				_host._session.load_profile(progress)
				_host._profile_dirty=true
			_grand=update.grand
			_heading=L.NAMES[candidate]
		else:
			_heading=_title_for(_terminal,heading)
	elif _host._current_product=="after-story":
		var entry:=Entries.ota_route(str(state.get("flow_ota_return","")))
		var root:=str(state.get("ota_completion_root",entry.get("scene","")))
		_route_page=str(entry.get("heroine","prelude"))
		if _ota_return.get("epoch")==_started and _ota_return.get("visit")==ref.get("visit_id"):
			_terminal="OTA:"+str(_ota_return.scene)
		elif not root.is_empty():
			_terminal="OTA:"+root
		if _route_page=="prelude" and not root.is_empty():
			for info:Dictionary in Entries.OTA_ENTRIES.values():
				if root==info.scene:_route_page=info.heroine
		photo_key="bad" if _terminal=="OTA:24_5c" else "after"
		_heading=_title_for(_terminal,heading)
		if photo_key=="bad":_return_menu=_previous_choice()
	else:
		photo_key="after"
		_route_page="asuka" if ref.get("source")=="NP" else "prelude"
	_stamped=false
	_stamp=photo_key
	_opened={}
	if _started==_gates_epoch and not _before_gates.is_empty() and Storage.active_mode()=="personal":
		var after:=_gates()
		for id:String in after:
			if _before_gates.get(id)==false and after[id]:_opened[id]=true
		_before_gates=after
	show()
	_show_photo(_stamp)

func _title_for(id:String,fallback:String) -> String:
	var title:String=_host._navigation._history.chapter_title(id)
	return title if not title.is_empty() else fallback

func _previous_choice() -> Dictionary:
	var mark:Dictionary=_host._navigation.reached_choices.target(-1)
	var runtime:Dictionary=mark.get("runtime",{})
	var ref:Dictionary=runtime.get("reference",{})
	if runtime.get("epoch")!=_started or runtime.get("product_id")!="after-story" or ref.get("source")!="OTA" \
			or not str(ref.get("scene","")).begins_with("24_") or runtime.get("event",{}).get("kind")!="choice":
		return {}
	return mark if _host._valid_bookmark(mark) else {}

func _show_photo(key:String) -> void:
	_clear()
	_photo=Photo.new()
	add_child(_photo)
	_photo.confirmed.connect(_photo_done.bind(key),CONNECT_ONE_SHOT)
	_photo.present(key,_host._ui.values.get("reduce_motion",false))
	if key=="all":FX.cue("all")
	elif key in L.PEOPLE:FX.cue("finish")

func _photo_done(key:String) -> void:
	if key=="all":
		_rewards()
	elif _grand:
		_grand=false
		_show_photo("all")
	elif _hero.is_empty():_other()
	else:_benefits()

func _clear() -> void:
	for node:Control in [_photo,_page]:
		if is_instance_valid(node):
			node.hide()
			node.queue_free()
	_photo=null
	_page=null
	_message=null

func stop() -> void:
	if is_instance_valid(_film):
		var film:=_film
		_film=null
		film.retire()
	if _page!=null or _photo!=null:_clear()
	hide()

func handle_input(event:InputEvent) -> bool:
	if is_instance_valid(_film):return _film.handle_input(event)
	if is_instance_valid(_photo):return _photo.handle_input(event)
	if event.is_action_pressed("ui_cancel") or (event is InputEventMouseButton and event.is_pressed() and event.button_index==MOUSE_BUTTON_RIGHT):
		if _back.is_valid():_back.call()
		else:completed.emit()
		return true
	return false

const Backdrop=preload("res://formal/ui/ending/results.gdshader")
var _back:Callable

func _paper(key:String,bounds:Rect2) -> Control:
	_clear()
	_back=Callable()
	_page=D.layer(self,"Results",Rect2(0,0,1280,960),true)
	D.box(_page,Rect2(0,0,1280,960),Color("#183550"),Color.TRANSPARENT)
	var source:=L.photo(key)
	if source:
		var image:=D.art(_page,source,Rect2(0,0,1280,960))
		image.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
		var mat:=ShaderMaterial.new()
		mat.shader=Backdrop
		image.material=mat
	var layer:=D.layer(_page,"Card",bounds)
	D.box(layer,Rect2(Vector2.ZERO,bounds.size),H.PAPER,Color.TRANSPARENT,26,0)
	var paper:=ColorRect.new()
	layer.add_child(paper)
	paper.size=bounds.size
	H.sheet(paper,2,H.PAPER,8,19,45)
	_message=D.title(_page,"",Rect2(75,866,1130,58),23,H.PAPER,"sans")
	if _host._profile_dirty:
		_message.text="进度尚未写入，请重试。"
		D.action(_page,"重试",Rect2(854,869,120,48),_retry_write,"red","loop")
	H.fade_in(layer,.24)
	return layer

func _retry_write() -> void:
	var ok:bool=_host._flush_profile()
	_message.text="进度已保存" if ok else "无法保存进度，请检查可用空间后重试。"

func _gates() -> Dictionary:
	var result:={}
	var atlas=_host._navigation._route_atlas
	if atlas==null:return result
	for page:String in atlas._views:
		for section:Dictionary in atlas._views[page].sections:
			if section.get("kind")!="extra":continue
			var entry:Dictionary=_host._navigation.entry_by_id(str(section.get("entry_id","")))
			var target:=str(section.get("entry_node",""))
			if entry.is_empty() or target.is_empty() or _host.age_chapter_locked(target):continue
			result[target]=_host._flow_entry_available(entry)
	for target:String in ["OT:s04_06j2.sob","OT:s03_24.sob"]:
		var slot:Dictionary=_host._navigation._history.route_slot(target)
		if slot.has("locked") and not _host.age_chapter_locked(target):result[target]=not slot.locked
	return result

func _unlock(row:Dictionary,back:Callable) -> void:
	var route:bool=row.source=="route"
	var post:bool=row.source=="post"
	var mark:String=row.page if route or post else row.source
	var cn:String={"route":"新路线已开放","post":"后记已开放","np":"新短篇已开放","prelude":"前奏诗已开放","ota":"后日谈已开放"}.get(row.source,"新篇目已开放")
	if row.source=="ota" and not L.Progress.ENTRIES.has(row.target):cn="新篇目已开放"
	var section:=str(L.NAMES.get(row.page,"额外剧情"))+"　·　"+str({"np":"NavelPlus","prelude":"前奏诗","post":"本篇"}.get(row.source,"后日谈"))
	if route:section="可在流程图中查看个人线入口"
	var card:=_chapter_paper(cn,"Unlocked",mark,section,row.label,back)
	FX.cue("gain")
	D.action(card,"返回标题",Rect2(394,299,167,47),completed.emit,"normal","home",23)
	D.start_focus(D.action(card,"定位起点" if route else "查看后记" if post else "查看篇章",Rect2(579,299,167,47),_browse.bind(row.page,row.target,false),"red","map",23))

func _available_links() -> Array[Dictionary]:
	# New openings can span several pages after one genuine profile transition.
	var links:Array[Dictionary]=[]
	if _opened.is_empty():return links
	var atlas=_host._navigation._route_atlas
	if atlas==null:return links
	var verified:=_gates()
	for page:String in atlas._views:
		for section:Dictionary in atlas._views[page].sections:
			if section.get("kind")!="extra":continue
			var target:=str(section.get("entry_node",""))
			if not _opened.has(target) or not verified.get(target,false) or target==_terminal:continue
			links.append({"target":target,"page":page,"label":section.label,"source":target.get_slice(":",0).to_lower()})
	return links

func _new_chapters(links:Array[Dictionary],index:int) -> void:
	var row:Dictionary=links[index]
	_unlock(row,_other)
	if links.size()>1:
		var card:=_page.get_node("Card") as Control
		D.tool(card,Rect2(45,300,44,44),_new_chapters.bind(links,wrapi(index-1,0,links.size())),"left","上一篇")
		D.title(card,"%02d / %02d"%[index+1,links.size()],Rect2(89,300,103,44),19,H.RED,"roman")
		D.tool(card,Rect2(192,300,44,44),_new_chapters.bind(links,wrapi(index+1,0,links.size())),"right","下一篇")

func _extras() -> Array[Dictionary]:
	var rows:Array[Dictionary]=[]
	var atlas=_host._navigation._route_atlas
	if atlas==null:return rows
	for section:Dictionary in atlas._views.get(_hero,{}).get("sections",[]):
		if section.get("kind")!="extra":continue
		var entry:Dictionary=_host._navigation.entry_by_id(str(section.get("entry_id","")))
		if entry.is_empty() or not _host._flow_entry_available(entry):continue
		var target:=str(section.get("entry_node",section.id))
		if target.is_empty() or _host.age_chapter_locked(target):continue
		rows.append({"target":target,"source":target.get_slice(":",0).to_lower(),"label":section.label,"page":_hero})
	return rows

func _benefits() -> void:
	var rows:=_extras()
	if not _stamped and not _opened.is_empty():
		FX.cue("stamp")
		_stamped=true
	if _opened.has("OT:s04_06j2.sob"):
		rows.append({"target":"OT:s04_06j2.sob","source":"route","page":"kobato","label":"羽田小鸠线"})
	if _opened.has("OT:s03_24.sob") and _hero in ["asuka","kyo","naru","hiyoko"]:
		rows.append({"target":"OT:s03_24.sob","source":"post","page":_hero,"label":_title_for("OT:s03_24.sob","后记")})
	var h:=maxf(532.,368.+66.*rows.size())
	var card:=_paper(_hero,Rect2(80,(960-h)*.5,1120,h))
	D.plate(card,_hero,Vector2(52,(h-434.)*.5),true)
	H.pic(card,H.icon("quill",68),Rect2(575,52,34,34),H.RED)
	H.label(card,"个人线通关",Rect2(622,40,215,56),39,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT,2)
	H.label(card,"Route Clear",Rect2(840,48,216,48),21,H.RED,"roman",HORIZONTAL_ALIGNMENT_LEFT,1)
	D.title(card,D.SHORT[_hero]+"的结局已收录至「结局鉴赏」。",Rect2(575,98,493,41),23,H.MUTED,"hui",HORIZONTAL_ALIGNMENT_LEFT)
	var y:=(144.+h-128.-(rows.size()+1)*66.-28.)*.5
	D.ruler(card,"后续剧情" if rows.size() else "鉴赏内容",575,y,493)
	y+=28.
	rows.append({"source":"cg","label":"CG 鉴赏　·　"+_heading})
	for row:Dictionary in rows:
		var cg:bool=row.source=="cg"
		var next:=_gallery.bind("cg",_hero) if cg else _browse.bind(_hero,row.target,false)
		var fresh:=not cg and _opened.has(row.target)
		if fresh:next=_unlock.bind(row,_benefits)
		var item:=D.control(card,"",Rect2(575,y,493,66),next,"",23,H.INK,H.RED,Color("#f4e6d0"))
		if cg:H.pic(item,H.icon("gallery",26),Rect2(38,20,26,26),H.RED)
		else:D.seal(item,row.page if row.source in ["route","post"] else row.source,Rect2(7,5,88,55))
		item.accessibility_name=row.label
		if fresh:
			item.tooltip_text="新开放　·　"+str(row.label)
			item.set_meta("ui_tone","silent")
		var label:=D.title(item,row.label,Rect2(106,0,353,66),23,H.RED if fresh else H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT)
		label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
		label.max_lines_visible=2
		H.pic(item,H.icon("right",19),Rect2(467,23,19,19),H.INK)
		D.rule(item,0,65,493,true,Color("#8497a258"))
		y+=66.
	D.action(card,"返回标题",Rect2(716,h-98,167,47),completed.emit,"normal","home",23)
	D.start_focus(D.action(card,"结局鉴赏",Rect2(901,h-98,167,47),_gallery.bind("shelf",_hero),"red","star",23))

func _rewards() -> void:
	var card:=_paper("all",Rect2(153,222,974,516))
	H.label(card,"All Clear",Rect2(55,49,864,38),21,H.RED,"roman",HORIZONTAL_ALIGNMENT_CENTER,1)
	H.label(card,"七条个人线已全部通关",Rect2(55,82,864,59),41,H.INK,"hui",HORIZONTAL_ALIGNMENT_CENTER,4)
	D.rule(card,55,160,864)
	D.rule(card,55,333,864)
	for i in L.PEOPLE.size():
		var key:String=L.PEOPLE[i]
		var btn:=D.control(card,"",Rect2(55+i*864./7.,178,123,136),_gallery.bind("shelf",key),"",21,H.INK,H.RED,Color("#f4e6d0"))
		btn.accessibility_name=L.NAMES[key]
		D.seal(btn,key,Rect2(12,12,98,78))
		D.title(btn,D.SHORT[key],Rect2(0,98,123,28),21)
	D.title(card,"在「结局鉴赏」中可以重看全通画面。",Rect2(55,355,864,43),23,H.MUTED)
	D.action(card,"返回标题",Rect2(219,426,167,47),completed.emit,"normal","home",23)
	D.action(card,"本线内容",Rect2(404,426,167,47),_benefits,"normal","grid",23)
	D.start_focus(D.action(card,"结局鉴赏",Rect2(589,426,167,47),_gallery.bind("shelf",_hero),"red","star",23))

func _chapter_paper(cn:String,en:String,source:String,section:String,chapter:String,back:Callable) -> Control:
	var card:=_paper(_stamp,Rect2(245,290,790,380))
	_back=back
	H.pic(card,H.icon("quill",60),Rect2(44,42,30,30),H.RED)
	var title:=H.label(card,cn,Rect2(86,27,0,60),35,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT,2)
	D.title(card,en,Rect2(98+title.get_combined_minimum_size().x,34,234,54),19,H.RED,"roman",HORIZONTAL_ALIGNMENT_LEFT)
	D.tool(card,Rect2(702,35,44,44),back,"back","返回")
	D.rule(card,44,101,702)
	D.seal(card,source,Rect2(48,135,154,107))
	D.title(card,section,Rect2(236,139,504,38),18,H.MUTED,"sans",HORIZONTAL_ALIGNMENT_LEFT)
	var title2:=D.title(card,chapter,Rect2(236,177,504,84),33,H.INK,"hui",HORIZONTAL_ALIGNMENT_LEFT)
	title2.vertical_alignment=VERTICAL_ALIGNMENT_TOP
	title2.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	title2.max_lines_visible=2
	D.rule(card,44,277,702)
	return card

func _other() -> void:
	var bad:=_stamp=="bad"
	var source:=_terminal.get_slice(":",0).to_lower()
	var chapter:String={"ot":"共通线","otr":"本篇","otv":"本篇","ota":"后日谈","np":"NavelPlus","prelude":"前奏诗"}.get(source,"额外剧情")
	var episode:=_terminal.get_slice(":",1).get_slice("_",0)
	if source=="ota" and episode.is_valid_int():chapter+="　·　第 %d 篇"%int(episode)
	var card:=_chapter_paper("重新选择" if bad else "章节结束",Photo.END_LABELS.get(_stamp,"After Story"),source,chapter,_heading,_show_photo.bind(_stamp))
	var links:=_available_links()
	if not links.is_empty():
		var btn:=D.control(card,"新篇目　%d"%links.size(),Rect2(493,34,186,46),_new_chapters.bind(links,0),"star",20,H.RED)
		btn.set_meta("ui_tone","silent")
	var x:=117 if bad else 327
	D.action(card,"标题",Rect2(x,299,119,47),completed.emit,"normal","home",23)
	D.action(card,"读档",Rect2(x+138,299,119,47),_load_slots,"normal","load",23)
	var go:=D.action(card,"流程图",Rect2(x+276,299,143,47),_browse.bind(_route_page,_terminal,false),"normal" if bad else "red","map",23)
	if bad:
		var target:=_host._node_id(_return_menu.get("runtime",{}).get("reference",{})) as String
		var fn:=_browse.bind(_route_page,target,true) if not target.is_empty() else Callable()
		var back:=D.action(card,"上一个选择",Rect2(x+438,299,191,47),fn,"red","back",23)
		if fn.is_valid():go=back
		else:_message.text="这次游玩没有可恢复的选择记录。"
	D.start_focus(go)

func _load_slots() -> void:
	_host._open_slots("load")
	if _host._overlay==null:_message.text="当前暂时无法读档。"

func _gallery(tab:String,key:String) -> void:
	var gallery=_host._ui.gallery
	_host._flow_route_page=""
	_host._show_title()
	gallery.select_entry(tab,key)
	_host._open_overlay(gallery)

func _browse(page:String, node:String,choices:bool) -> void:
	if node.is_empty():return
	_host._flow_route_page=""
	_host._show_title()
	_host._open_title_flow(page)
	var screen=_host._navigation._flow_screen
	if _host._overlay==_host._navigation and screen.has_method("browse_chapter"):
		screen.call_deferred("browse_chapter",page,node,choices)

