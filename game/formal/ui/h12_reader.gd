extends RefCounted
const H := preload("res://formal/ui/h12.gd")
const Notes := preload("res://formal/ui/h12_notes.gd")
const Bindings := preload("res://system/bindings.gd")
const Pages := preload("res://dialogue/h12_pages.gd")
var host
var ui
var pages := Pages.new()
var paper:ShaderMaterial
var seen := false
var wait_last := false
var _prompt_press := ""
var _seen_ids := {}
var _seen_count := 0
var _seen_owner := ""
var _seen_stamp := ""
var _chapter_title := ""
var _last_node := ""
var _last_recall := false
var boku := false
var reading_note := preload("res://formal/ui/h12_reading_note.gd").new()
var _note_identity := ""
var _note_scene := ""
var _note_boku := false
var _note_pointers := {}

func attach(interface) -> void:
	ui = interface
	host = ui.host
	reading_note.attach(host._story)
	reading_note.detail_requested.connect(_open_note_detail)
	var window:Control = host._dialogue
	H.rect(window,0,709.*8./9.,1280,371.*8./9.)
	window.add_theme_stylebox_override("panel",StyleBoxEmpty.new())
	window.rotation=0.
	window.pivot_offset=window.size*.5
	H.Frame.watch(window, _fit_ink)
	paper=ShaderMaterial.new()
	paper.shader=preload("res://r40/reading/reader.gdshader")
	ui.ink_glass.material=paper
	ui.ink_glass.color=Color.WHITE
	H.rect(host._message,106.*8./9.,130.*8./9.,Pages.AREA.x,Pages.AREA.y)
	pages.attach(host._message,ui.actions._marker)
	var plate:Label=host._speaker
	plate.add_theme_stylebox_override("normal",StyleBoxEmpty.new())
	plate.add_theme_font_override("font",H.tracked(H.hui(),3))
	plate.add_theme_font_size_override("font_size",28)
	plate.vertical_alignment=VERTICAL_ALIGNMENT_CENTER
	plate.horizontal_alignment=HORIZONTAL_ALIGNMENT_LEFT
	plate.rotation=0.
	plate.add_theme_constant_override("outline_size",2)
	plate.add_theme_constant_override("shadow_outline_size",4)
	plate.add_theme_color_override("font_shadow_color",Color("#06142d9f"))
	H.font(host._status_heading,31,H.RED)
	H.font(host._status_note,20,H.INK,"sans")
	H.button(host._return,"dark")
	host._status.add_theme_stylebox_override("panel",H.box(H.PAPER,H.RULE,1,3,16))
	H.font(host.get_node("Story/Choice/Prompt"),26,H.INK)

func _fit_ink() -> void:
	var box := H.Frame.bounds(host._dialogue)
	H.rect(ui.ink_glass, box.position.x, 0, box.size.x, 371.0 * 8.0 / 9.0)


func plate() -> void:
	var label:Label = host._speaker
	if label.text.strip_edges().is_empty():
		label.hide()
	if label.visible:
		label.size = Vector2(0,38)
		label.pivot_offset = label.size*.5
		label.position = Vector2(131.*8./9.,66.*8./9.)
	ui.actions.nameplate(label)

func apply() -> void:
	var v:Dictionary = ui.values
	H.reduced = v.get("reduce_motion",false)
	H.contrast = v.get("high_contrast",false)
	var tone := str(v.get("dialogue_color","夜蓝"))
	var night:=tone in ["夜蓝","雾蓝"]
	var bg:Color={"夜蓝":Color("#071022"),"雾蓝":Color("#113b56"),"月白":Color("#ecf7ff"),"信纸":Color("#fff8e3")}.get(tone,Color("#071022"))
	bg.a=maxf(.79 if H.contrast else 0.,1.-float(v.get("dialogue_transparency",.41)))
	paper.set_shader_parameter("stock",bg)
	host._speaker.add_theme_color_override("font_color",Color("#daf2ff") if night else H.INK)
	host._speaker.add_theme_color_override("font_outline_color",Color("#06142d96" if night else "#ffffff9c"))
	reading_note.configure(v)
	if not v.get("dialogue_notes",true) or v.get("note_mode","")=="关闭":
		clear_reading_note()
	ui.actions._night=night
	ui.actions.configure(v)
	ui.actions.set_selection(ui.favorites.has(ui._favorite_key()),ui.mode)
	ui.sidebar.edge_menu = v.get("edge_menu",true)
	for i in 8:
		var bind: int = [6,12,13,7,8,9,10,11][i]
		var keys: Array = v.get("bindings",Bindings.defaults()).keyboard
		ui.sidebar._rows[i].get_node("Shortcut").text = Bindings.describe("keyboard",keys[bind])
	if host._state.get("kind") in ["line","choice"]:
		_refresh_note(host._state,host._reference(host._state))
		host._speaker.visible = v.get("show_name",true) and not host._raw_speaker.is_empty()
	plate()
	var msg:RichTextLabel = host._message
	var old_base := pages.base_px
	var old_size := msg.get_theme_font_size("normal_font_size")
	var old_count := msg.visible_characters
	var pos := pages.cursor()
	var old_body := pages.full()
	if pages.style(v,seen) and not old_body.is_empty() and host._state.get("kind") in ["line","choice"]:
		if not host._source_dialogue_font_saved.is_empty():
			host._source_dialogue_font_saved.size = pages.base_px
			msg.add_theme_font_size_override("normal_font_size",maxi(1,pages.base_px+old_size-old_base))
		if msg.has_meta("ota_local_body_font"):
			msg.set_meta("ota_local_body_font",pages.base_px)
			msg.add_theme_font_size_override("normal_font_size",roundi(float(old_size)*pages.base_px/old_base))
		pages.begin(old_body,pos+maxi(0,old_count))
		var offset := maxi(0,pos+old_count-pages.cursor())
		if old_count >= 0:
			msg.visible_characters = mini(offset,msg.get_total_character_count())
			host._revealed = float(msg.visible_characters)
		if not host._chapter_line.is_empty():
			host._chapter_text.count = msg.get_total_character_count()
			host._chapter_text.visible_count = host._chapter_text.count if old_count<0 else msg.visible_characters
		if host._state.get("kind") == "choice":
			wait_last = pages.more()
			host._choice.visible = not pending_choice()
			ui.actions._cue.visible=pending_choice()
			if pending_choice(): host._focus_dialogue()
			elif ui.values.get("auto_focus",true): host._focus_first(host._choice_rows)

func prepare_line(state:Dictionary,chapter:Dictionary) -> void:
	seen = chapter.get("was_read",false) == true or state.get("was_read",false) == true
	if not seen and (ui.values.get("show_read",true) or ui.values.get("read_tint",false) or ui.values.get("skip_read_only",false)):
		seen = _already_logged(state)
	pages.style(ui.values,seen)
	pages.begin(host._message.text)
	plate()
	if not can_skip():
		# Read-only skip stops the toggle, not a held fast-forward binding.
		host._chapter_modifier_keys.clear()
		ui.stop_fast_reading()

func _history_id(history,index:int,prelude:bool)->String:
	if prelude:return str(history.prelude_log_entry(index,false).get("id",""))
	return history.log_row_id(index)

func _already_logged(state:Dictionary) -> bool:
	var history = host._navigation._history
	var ref:Dictionary = host._reference(state)
	var prelude:bool=ref.get("source")=="Prelude"
	var total:int = history.prelude_log_size() if prelude else history.history_size()
	var domain := str(history.progress_mode)+("/prelude" if prelude else "/story")
	if _seen_owner!=domain or total<_seen_count or (_seen_count>0 and _history_id(history,_seen_count-1,prelude)!=_seen_stamp):
		_seen_ids.clear()
		_seen_count = 0
	_seen_owner = domain
	while _seen_count < total:
		_seen_stamp = _history_id(history,_seen_count,prelude)
		var parts:Variant = JSON.parse_string(_seen_stamp)
		if parts is Array and parts.size()>=4:
			_seen_ids[JSON.stringify([parts[2],parts[3]])] = true
		_seen_count += 1
	return _seen_ids.has(JSON.stringify([host._node_id(ref),ref.get("step","")]))

func can_skip() -> bool:
	return not ui.values.get("skip_read_only",false) or seen

func rate() -> float:
	var speed := float(ui.values.get("text_speed",.65))
	return 1000000. if speed>=.999 else lerpf(7.,100.,speed*speed)

func skip_interval() -> float:
	return lerpf(.32,.02,float(ui.values.get("skip_speed",.8)))

func delay() -> float:
	var wait := float(ui.values.get("auto_delay",3.5))
	if ui.values.get("auto_length",true):
		wait *= clampf(float(host._message.get_total_character_count())/38.,.5,2.5)
	return wait

func _prelude_voice()->AudioStreamPlayer:
	if not host._prelude_active():return null
	var opening=host._prelude_opening
	if not is_instance_valid(opening._audio) or not opening._voice_enabled:return null
	var page:Dictionary=opening._page
	var source:String=page.get("voice",{}).get("source_original_sha256","")
	if source.is_empty() or opening._audio.current_paths.get("5","")!=source:return null
	var channel:AudioStreamPlayer=opening._audio.player("5")
	if not is_instance_valid(channel) or channel.stream==null:return null
	return channel

func prelude_has_voice()->bool:
	return _prelude_voice()!=null

func replay_voice()->void:
	if host._extra_voice!=null and host._extra_voice.replay():return
	if host._prelude_active():
		var channel:=_prelude_voice()
		if channel!=null and not host._prelude_opening._paused:
			channel.play(0.)
	else:
		host._presentation.replay_voice()

func wait_for_voice() -> bool:
	if not ui.values.get("auto_voice",true):return false
	if host._extra_voice!=null and host._extra_voice.busy():return true
	if host._prelude_active():
		var channel:=_prelude_voice()
		return channel!=null and channel.playing
	if host._state.has("np_r10_sha256"):
		# NP plays on its own lane. An already-read page can retire instantly,
		# but Auto still waits for this page's matching voice request.
		var body: Dictionary = host._state.get("line", host._state)
		return not host._presentation.np_r10_can_retire_page(
			host._reference(host._state), body.get("np_line", {}), {"pref_wait": true})
	return host._chapter_voice_busy()

func pending_choice() -> bool:
	return wait_last or pages.more()

func start_prompt(_saved_pending:bool) -> void:
	_prompt_press = ""
	wait_last = pages.more()

func advance_page() -> bool:
	if not pages.turn_readable():
		return false
	wait_last = host._state.get("kind")=="choice" and pages.more()
	ui.elapsed = 0.
	host._revealed = 0.
	if host._state.get("kind")=="choice":
		host._message.visible_characters = -1
		host._choice.visible = not pending_choice()
		ui.actions._cue.visible=pending_choice()
		if host._choice.visible and ui.values.get("auto_focus",true):
			host._focus_first(host._choice_rows)
	else:
		host._message.visible_characters = 0
		if not host._chapter_line.is_empty():
			var book = host._chapter_text
			book.begin(host._message.get_total_character_count(),false,false,book._burst,roundi(book._delay*1000.))
	return true

func state_changed(state:Dictionary) -> void:
	var kind:String = state.get("kind","")
	if kind!="choice":
		wait_last = false
		_prompt_press = ""
	if kind not in ["line","choice","action"]:
		clear_reading_note()
	if kind=="title":
		ui.actions._title_key=""
		_last_node = ""
		_chapter_title = ""
		return
	if kind not in ["line","choice"]:
		return
	var ref:Dictionary = host._reference(state)
	var node:String = host._node_id(ref)
	var recall:bool = host._gallery_recall.active() or host._replay_projection_active()
	if node!=_last_node or recall!=_last_recall or _chapter_title.is_empty():
		_last_node = node
		_last_recall = recall
		var hist = host._navigation._history
		var label:String = hist.chapter_title(node)
		if label.is_empty():
			label = host._product_labels.get(host._current_product,"")
		elif not recall:
			var number := H.chapter_number(host._navigation,node)
			if not number.is_empty():
				label = number+"　／　"+label
		_chapter_title = label
	var title := _chapter_title
	if host._gallery_recall.active() and ui.gallery.has_method("selected_recall_label"):
		var item:String = ui.gallery.selected_recall_label()
		if not item.is_empty():
			title = item
	# Page turns and settings refreshes do not issue a new reading event.
	var note := _refresh_note(state,ref)
	if not _note_scene.is_empty() and not node.is_empty() and _note_scene!=node:
		clear_reading_note()
	_note_scene = node
	if note.is_empty():
		_note_identity = ""
	else:
		var identity := JSON.stringify([Notes.key(ref),ref.get("epoch"),ref.get("visit_id"),note])
		if identity != _note_identity:
			_note_identity = identity
			_note_boku = boku
			reading_note.present(note)
	ui.actions._new_scene=node
	ui.actions._read.visible=seen and ui.values.get("show_read",true) and kind=="line"
	ui.actions._cue.visible=kind=="line" or pending_choice()
	ui.actions.set_context(title,recall,ui.actions._hint,not host._replay.disabled,not recall,kind)
	ui.actions._buttons[5].disabled = host._save_button.disabled
	for pair:Array in [[4,"Log"],[6,"Load"],[7,"Flow"]]:
		ui.actions._buttons[pair[0]].disabled = host.get_node("Story/Toolbar/"+pair[1]).disabled or recall
	if kind=="choice" and pending_choice():
		ui.actions._cue.show()
		host._choice.hide()
		host._focus_dialogue()
	plate()

func route_note_button(event: InputEvent) -> bool:
	if not (event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_LEFT or event is InputEventScreenTouch):
		return false
	var pointer := "touch-%d" % event.index if event is InputEventScreenTouch else "mouse"
	if not event.is_pressed() or event.is_canceled():
		return _note_pointers.erase(pointer)
	_note_pointers.erase(pointer)
	if host._overlay != null or host._story_ui_hidden or not host._playing or host._cinema_owns_input() \
			or host._progress_modes.busy or host._quick_load_owner != 0 or ui.pending_quick_load != null \
			or not reading_note.hits_question(event.position):
		return false
	_note_pointers[pointer] = true
	return true

func _open_note_detail(note: String) -> void:
	if not host._playing or host._overlay != null or host._confirm.visible or host._story_ui_hidden \
			or host._cinema_owns_input() or not ui.values.get("dialogue_notes",true) or host.has_node("SystemSheet"):
		return
	ui._show_note(note,_note_boku)

func clear_reading_note() -> void:
	_note_identity = ""
	_note_scene = ""
	reading_note.retire()

func _refresh_note(state:Dictionary,ref:Dictionary) -> String:
	var details:Dictionary = state.get("line",state)
	var source:Variant = details.get("annotation",state.get("annotation",""))
	var note := Notes.lookup(ref,source) if ui.values.get("dialogue_notes",true) and ui.values.get("note_mode","")!="关闭" else ""
	boku = Notes.key(ref)==Notes.BOKU and note==Notes.NOTES[Notes.BOKU]
	ui.actions.set_note(note)
	return note

func toggle_page(event:InputEvent) -> bool:
	if not host._playing or host._overlay!=null or host._confirm.visible or ui.sidebar._target_open or host._state.get("kind")!="choice" or not pending_choice():
		return false
	var key:=event.is_action("ui_accept")
	var focus:Control=host.get_viewport().gui_get_focus_owner()
	if key and focus!=null and (ui.actions.is_ancestor_of(focus) or ui.actions.owns_choice_jump_focus(focus)):
		return false
	if event is InputEventKey or event is InputEventJoypadButton:
		var bindings:Dictionary=ui.values.bindings
		var mapped:bool
		if event is InputEventKey:
			mapped=event.keycode==bindings.keyboard[0] and not (event.alt_pressed or event.meta_pressed or (event.ctrl_pressed and event.keycode!=KEY_CTRL))
		else:
			mapped=event.button_index==bindings.gamepad[0]
		# A removed accept binding must not fall through to the source or GUI.
		if not mapped:return key
		key=true
	var click:bool = event is InputEventMouseButton and event.button_index in [MOUSE_BUTTON_LEFT,MOUSE_BUTTON_WHEEL_DOWN]
	if not (key or click or event is InputEventScreenTouch):
		return false
	var hover:Control = host.get_viewport().gui_get_hovered_control()
	if click and hover!=null and (ui.feedback.is_ancestor_of(hover) or ui.actions.is_ancestor_of(hover) or ui.sidebar.is_ancestor_of(hover) or ui.actions.owns_choice_jump_focus(hover)):
		return false
	var button:String=host._physical_gesture(event)
	if event is InputEventMouseButton and event.button_index==MOUSE_BUTTON_WHEEL_DOWN:
		if not ui.values.get("wheel_down_advance",true):return true
		if event.is_pressed() and not event.is_canceled() and ui.system_hub._wheel_ready(event):advance_page()
	elif event.is_pressed() and not event.is_canceled():
		if not event.is_echo():_prompt_press=button
	else:
		var fresh:bool = not button.is_empty() and _prompt_press==button and not event.is_canceled()
		_prompt_press=""
		host._held_gestures.erase(button)
		if fresh:advance_page()
	return true


func chapter_caption() -> String:
	return _chapter_title if not _chapter_title.is_empty() else "当前阅读位置"
