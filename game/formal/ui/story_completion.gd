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
var _ota_return:={}
var _music_path := ""
var _music_id := ""
var _started:=""
var _stamp:=""
var _return_menu:Dictionary={}
var _message:Label
var _gates_epoch:=""
var _before_gates:Dictionary={}
var _opened:Dictionary={}
var _rewards_open:Array[Dictionary]=[]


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



static func _viewed_film(state: Dictionary, reply: Dictionary) -> String:
	if not is_same(reply.get("state"), "ended") or not is_same(reply.get("did_start"), true) \
			or not is_same(reply.get("released"), true):
		return ""
	# Match the request that supplied Presentation._identity. A released
	# decoder alone cannot establish which film the player just saw.
	var action: Dictionary = state.get("action", state)
	var media: Variant
	match action.get("command"):
		"video.play", "movie.play", "movie.start":
			media = action.get("media")
		"control.service":
			media = action.get("args", {}).get("adapter_media")
	if not media is Dictionary or not media.get("asset_key") is String \
			or not is_same(media.asset_key, reply.get("asset_key")) \
			or not is_same(media.get("use_id"), reply.get("use_id")):
		return ""
	return media.asset_key


func observe_receipt(state:Dictionary,reply:Dictionary) -> void:
	if not _host._playing or not is_same(reply.get("ok"), true):return
	var music:String=_host._presentation._audio_paths.get("bgm","")
	# Only the filename is stable across a profile load. Consult the
	# current progress even when the same recording is still playing.
	if music != _music_path:
		_music_path = music
		_music_id = music.get_file().get_basename()
	var check_music:bool=not _music_id.is_empty() and not _host._session.heard_music(_music_id) \
			and _host._presentation._audio.has("bgm") \
			and _host._presentation._audio.bgm.playing
	var asset := _viewed_film(state, reply) if reply.has("asset_key") else ""
	var viewed := not asset.is_empty()
	if not viewed and not check_music:return
	if _host._replay_projection_active() or Storage.active_mode()!="personal":return
	var changed:=false
	if check_music:
		changed = _host._session.record_gallery_media(L.HEARD, _music_id)
	if viewed:
		for key:String in L.data().get("films",{}):
			var row:=L.film(key)
			if row.key!=asset:continue
			if key in L.PEOPLE and L.match_cue(_host._reference(state),reply)!=key:continue
			changed = _host._session.record_gallery_media(L.SEEN, key) or changed
	if changed:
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
	var receipt:Dictionary=await current.run_story_ending(key,_host._ui.values,settings,decoder)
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

	_route_page="common"
	_return_menu={}
	var photo_key:="normal"
	if _host._current_product=="main":
		var ai:bool=_host._returns_to_otr_title(state)
		var candidate:String="ai" if ai else _host._session.completed_main_route()
		var progress:Dictionary=_host._session.profile()
		var mode:String=Storage.active_mode()
		if ai or L.cleared(candidate,progress,mode):
			_hero=candidate
			_route_page=candidate
			photo_key=candidate
			if L.mark_once(progress,mode,candidate,ai):
				_host._session.load_profile(progress)
				_host._profile_dirty=true
				_host._flush_profile()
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
	_rewards_open.clear()
	_stamp=photo_key
	_opened={}
	if _started==_gates_epoch and not _before_gates.is_empty() and Storage.active_mode()=="personal":
		_update_openings(_gates())
	show()
	_show_photo(_stamp)

func _update_openings(after:Dictionary) -> void:
	_opened.clear()
	for id:String in after:
		if _before_gates.get(id)==false and after[id]:_opened[id]=true
	_before_gates=after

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
	_photo.confirmed.connect(_photo_done,CONNECT_ONE_SHOT)
	_photo.present(key,_host._ui.values.get("reduce_motion",false))
	if key in L.PEOPLE:FX.cue("finish")

func _photo_done() -> void:
	if _hero.is_empty():_other()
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

var _back:Callable

func _paper() -> void:
	_clear()
	_back=Callable()
	_page=D.layer(self,"Results",Rect2(0,0,1280,960),true)
	H.paper(_page,false)
	_message=D.title(_page,"",Rect2(170,865,940,56),20,H.INK,"sans")
	if _host._profile_dirty:
		_message.text="进度尚未写入，请重试。"
		D.action(_page,"重试",Rect2(984,870,127,45),_retry_write,"red","loop",20)
	H.fade_in(_page,.24)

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
	if atlas._entry_nodes.get("kobato")==KOBATO_ENTRY and not _host.age_chapter_locked(KOBATO_ENTRY):
		result[KOBATO_ENTRY]=_kobato_reachable(_host._session.profile())
	var coda:="OT:s03_24.sob"
	var slot:Dictionary=_host._navigation._history.route_slot(coda)
	if slot.has("locked") and not _host.age_chapter_locked(coda):result[coda]=not slot.locked
	return result

const KOBATO_ENTRY:="OT:s04_06j2.sob"

# This is a notification only. The existing chapter history still owns jump
# permission. The formal graph reaches the entrance from 1110 and 1111 only.
static func _kobato_reachable(profile:Dictionary) -> bool:
	var flags:Variant=profile.get("ot_flags",{})
	if not flags is Dictionary:return false
	for key:String in ["1","2","3","681"]:
		var flag:Variant=flags.get(key,0)
		if not (flag is int or flag is float):return false
		if flag!=1 and not (key=="681" and flag==0):return false
	return true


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

func _results_actions(gift:bool,go:Callable,person:String) -> void:
	var x:=411 if gift else 422
	var y:=642 if gift else 783
	D.control(_page,"标题画面",Rect2(x,y,126,49),completed.emit,"home",18)
	D.control(_page,"结局鉴赏",Rect2(x+143,y,126,49),_gallery.bind("shelf",person),"gallery",18)
	var action:=D.action(_page,"查看篇章" if gift else "流程图",Rect2(x+287,y,170 if gift else 149,49),go,"red","map",21)
	D.start_focus(action)

func _award(label:String,caption:String,gift:=false) -> void:
	var y:=497 if gift else 638
	var text:=D.title(_page,label,Rect2(65,y-6,1150,66),44,H.INK,"hui")
	text.add_theme_font_override("font",H.tracked(H.hui(),4))
	var description:=D.title(_page,caption,Rect2(110,y+68,1060,57),21,H.MUTED,"sans")
	description.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	description.max_lines_visible=2
	description.tooltip_text=caption

func _gift(index:int) -> void:
	var row:Dictionary=_rewards_open[index]
	_paper()
	_back=_results
	var title:String={"route":"新路线已开放","post":"后记已开放","np":"特别短篇已开放","prelude":"前奏诗已开放","ota":"后日谈已开放"}.get(row.source,"新篇目已开放")
	if row.source=="ota" and not L.Progress.ENTRIES.has(row.target):title="新篇目已开放"
	var who:String=L.NAMES.get(row.page,"额外剧情")
	if row.source=="np":who="NavelPlus"
	if title=="新篇目已开放":who+="　·　"+str(row.label)
	D.avatar(_page,row.page,Vector2(640,373),205)
	_award(title,who,true)
	_results_actions(true,_browse.bind(row.page,row.target,false),row.page if row.page in L.PEOPLE else _hero)
	D.control(_page,"返回",Rect2(1092,31,126,48),_results,"back",19)
	if _rewards_open.size()>1:
		var total:=_rewards_open.size()
		D.tool(_page,Rect2(527,732,44,44),_gift.bind(wrapi(index-1,0,total)),"left","上一篇")
		D.title(_page,"%02d / %02d"%[index+1,total],Rect2(571,732,138,44),19,H.RED,"roman")
		D.tool(_page,Rect2(709,732,44,44),_gift.bind(wrapi(index+1,0,total)),"right","下一篇")
	FX.cue("gain")

func _benefits() -> void:
	_rewards_open=_available_links()
	if _opened.has(KOBATO_ENTRY):
		_rewards_open.push_front({"target":KOBATO_ENTRY,"source":"route","page":"kobato","label":"羽田小鸠线"})
	if _opened.has("OT:s03_24.sob") and _hero in ["asuka","kyo","naru","hiyoko"]:
		_rewards_open.append({"target":"OT:s03_24.sob","source":"post","page":_hero,"label":_title_for("OT:s03_24.sob","后记")})
	if not _rewards_open.is_empty():FX.cue("stamp")
	_results()

func _other() -> void:
	_rewards_open=_available_links()
	_results()

func _results() -> void:
	_paper()
	var thumb:=D.box(_page,Rect2(333,126,614,460),Color.WHITE,Color.TRANSPARENT,15,0)
	var picture:=L.photo(_stamp)
	if picture!=null:D.art(thumb,picture,Rect2(8,8,598,444))
	else:D.title(thumb,"结尾画面暂不可用",Rect2(8,8,598,444),25,H.MUTED)
	if _hero!="":_award(_heading+"线通关","已加入结局鉴赏")
	else:_award(Photo.END_LABELS.get(_stamp,"After Story"),_heading)
	_results_actions(false,_browse.bind(_route_page,_terminal,false),_hero)
	if not _rewards_open.is_empty():
		var unlocked:=D.control(_page,"新篇目　%d"%_rewards_open.size(),Rect2(1006,35,210,48),_gift.bind(0),"star",20,H.RED)
		unlocked.set_meta("ui_tone","silent")
	if _stamp=="bad":
		var target:String=_host._node_id(_return_menu.get("runtime",{}).get("reference",{}))
		D.control(_page,"读档",Rect2(474,844,119,47),_load_slots,"load",19)
		D.control(_page,"上一个选择",Rect2(611,844,191,47),_browse.bind(_route_page,target,true) if target!="" else Callable(),"back",19)
		_message.position.y=895
		if target=="" and _message.text.is_empty():_message.text="这次游玩没有可恢复的选择记录。"

func _load_slots() -> void:
	_host._open_slots("load")
	if _host._overlay==null:_message.text="当前暂时无法读档。"

func _gallery(tab:String,key:String) -> void:
	var gallery=_host._ui.gallery
	if gallery==null:
		_host._show_status("结局鉴赏","鉴赏资料暂不可用。")
		return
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
