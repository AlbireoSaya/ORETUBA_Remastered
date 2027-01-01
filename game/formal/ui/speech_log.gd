extends "res://dialogue/speech_log.gd"
## Keep a bounded window of the real archive. Moving the window preserves the
## on-screen position of a shared row, including lines of variable height.
signal jump_requested(id: String)
signal voice_requested(id: String, speaker: String)
const SpeakerDisplay := preload("res://formal/speaker_display.gd")
const FavoriteCandidates := preload("res://formal/favorite_candidates.gd")
const WINDOW := 32
const STEP := 16
const BACKGROUND_ROWS_PER_FRAME := 4
var first := 0
var total := 0
var read_row: Callable
var _brief_row: Callable
var older: Button
var newer: Button
var notice: Label
var _has_voice: Callable
@onready var _voice := AudioStreamPlayer.new()
var _window: Dictionary = {}

var search: LineEdit
var people: OptionButton
var all_tab: Button
var favorites_tab: Button
var _favorites_only := false
var _find_favorites: Callable
var _prelude_prefix := 0
var _candidates: Variant
var _pending_favorites: FavoriteCandidates
var _person := ""
var _query := ""
var _full_count := 0
var _matched := PackedInt32Array()
var _scanning := false
var _scan_index := -1
var _names := {}
var _name_scan := -1
var _filter_timer: Timer
var _playing_label: RichTextLabel
var _empty: Label


func _ready() -> void:
	super()
	all_tab = _button("All","全部台词",Rect2(573,30,98,39),_filter_favorites.bind(false),"tab")
	favorites_tab = _button("Favorites","我的收藏",Rect2(671,30,98,39),_filter_favorites.bind(true),"tab")
	for tab in [all_tab,favorites_tab]:
		tab.toggle_mode = true
		H.button(tab,"tab",18)
		tab.add_theme_stylebox_override("normal",H.box(Color("#e8f1f7"),H.RULE,1,5))
	var close_button := _button("Close","继续阅读",Rect2(1105,895,126,43),dismiss,"flat")
	close_button.icon = H.icon("back",18)
	H.font(close_button,18,H.INK,"sans")
	H.pic(self,H.icon("feather",18),Rect2(49,908,18,18),H.MUTED)
	H.label(self,"每句完整记录。点击右侧的时钟，跳回该句。",Rect2(78,895,486,43),16,H.MUTED,"sans").name="Hint"
	var back: Button = get_node("H12Heading/Back")
	var focus := H.box(Color.TRANSPARENT,H.MUTED,0,0)
	focus.border_width_bottom = 2
	back.add_theme_stylebox_override("focus",focus)
	back.add_theme_color_override("font_focus_color",H.INK)
	back.add_theme_color_override("icon_focus_color",H.INK)
	older = _button("Older","较早",Rect2(663,895,120,43),_turn.bind(-STEP))
	newer = _button("Newer","较新",Rect2(802,895,120,43),_turn.bind(STEP))
	older.icon = H.icon("left")
	newer.icon = H.icon("right")
	newer.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	notice = H.label(self,"",Rect2(726,121,505,43),17,H.RED,"sans")
	notice.horizontal_alignment=HORIZONTAL_ALIGNMENT_RIGHT
	notice.clip_text = true
	notice.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_empty = H.label(self,"",Rect2(100,479,1080,83),28,H.MUTED,"hui",HORIZONTAL_ALIGNMENT_CENTER)
	var book:=H.pic(_empty,H.icon("book",45),Rect2(517,-57,46,46),H.MUTED)
	book.name="EmptyArchive"
	book.visible=false
	people = OptionButton.new()
	people.name = "SpeakerFilter"
	add_child(people)
	UI.style_list(people,19)
	people.fit_to_longest_item = false
	people.clip_text = true
	H.rect(people,465,121,205,43)
	people.item_selected.connect(func(i: int) -> void:
		_person = "" if i==0 else people.get_item_text(i)
		_start_filter())
	search = LineEdit.new()
	search.name = "Search"
	search.placeholder_text = "搜索人物、章节或台词"
	search.clear_button_enabled = true
	search.max_length = 120
	add_child(search)
	Sheet.style_editor(search)
	H.font(search,17,H.INK,"sans")
	for kind in ["normal","focus"]:
		search.get_theme_stylebox(kind).content_margin_left = 45
	H.pic(search,H.icon("find",20),Rect2(13,11,20,20),H.MUTED)
	H.rect(search,49,121,408,43)
	_filter_timer = Timer.new()
	add_child(_filter_timer)
	_filter_timer.one_shot = true
	_filter_timer.timeout.connect(_start_filter)
	search.text_changed.connect(func(_s: String) -> void: _filter_timer.start(0.15))
	search.text_submitted.connect(func(_s: String) -> void: _start_filter())
	_voice.name = "HistoryVoice"
	add_child(_voice)
	_voice.finished.connect(stop_voice)
	visibility_changed.connect(func() -> void:
		if not is_visible_in_tree():
			stop_voice()
			_filter_timer.stop()
			_pending_favorites = null
			set_process(false))
	set_process(false)


func _button(id: String,caption: String,bounds: Rect2,action: Callable,kind := "normal") -> Button:
	var button := Button.new()
	button.name = id
	add_child(button)
	H.button(button,kind,22)
	button.text = caption
	H.rect(button,bounds.position.x,bounds.position.y,bounds.size.x,bounds.size.y)
	button.pressed.connect(action)
	button.mouse_entered.connect(hover_requested.emit)
	button.button_down.connect(down_requested.emit)
	return button


func _turn(delta: int) -> void:
	_fill_window(clampi(first + delta,0,maxi(0,total-WINDOW)),delta<0)


func open_history(count: int, provider: Callable, has_voice := Callable(), find_favorites := Callable(),
		brief := Callable()) -> void:
	if hub != null:
		set_meta("wheel_scale",hub.wheel_scale())
	var album:bool=hub!=null and hub.ui._history_from_gallery
	_full_count = count
	read_row = provider
	_brief_row = brief
	_find_favorites = find_favorites
	_prelude_prefix = 0
	if album:
		# The two archives have independent row indices and age gates. Merge
		# providers only for the title's read-only gallery, never live playback.
		var nav=hub.host._navigation
		var earlier:int=nav._history.prelude_log_size()
		if earlier>0:
			_prelude_prefix = earlier
			_full_count+=earlier
			read_row=func(i:int)->Dictionary:
				return nav._age_log_row(i,true) if i<earlier else provider.call(i-earlier)
			if brief.is_valid():
				_brief_row = func(i: int) -> Dictionary:
					return nav._age_log_row(i, true, true) if i < earlier else brief.call(i - earlier)
	_has_voice = has_voice
	_names.clear()
	_name_scan = _full_count-1
	people.clear()
	people.add_item("全部发言人")
	_person = ""
	search.text = ""
	get_node("Close").text="返回鉴赏" if album else "继续阅读"
	get_node("Hint").text="每句完整记录。可重听语音、收藏本句。" if album else "每句完整记录。点击右侧的时钟，跳回该句。"
	_filter_favorites(album)
	get_node("H12Heading/Back").grab_focus()


func _filter_favorites(only: bool) -> void:
	_favorites_only = only
	all_tab.set_pressed_no_signal(not only)
	favorites_tab.set_pressed_no_signal(only)
	_start_filter()


func _drop_window() -> void:
	stop_voice()
	for item: Dictionary in _window.values():
		_rows.remove_child(item.row)
		item.row.queue_free()
	_window.clear()


func _start_filter() -> void:
	_filter_timer.stop()
	_stop_scroll()
	_drop_window()
	_matched.clear()
	_query = search.text.strip_edges()
	_scanning = _favorites_only or not _person.is_empty() or not _query.is_empty()
	_candidates = null
	_pending_favorites = null
	if _favorites_only and hub != null and _find_favorites.is_valid():
		var marks: Dictionary = hub.ui.favorites
		if FavoriteCandidates.needs_batches(marks):
			_pending_favorites = FavoriteCandidates.new(marks, _find_favorites.bind(_prelude_prefix))
		else:
			_candidates = _find_favorites.call(marks, _prelude_prefix)
	_scan_index = (_full_count if _candidates == null else _candidates.size()) - 1
	total = 0 if _scanning else _full_count
	notice.text = "正在查找…" if _scanning else "%d 句" % total
	_empty.text = "" if _scanning or total > 0 else "还没有已读台词。"
	_empty.get_node("EmptyArchive").visible=not _empty.text.is_empty()
	_fill_window(maxi(0,total-WINDOW))
	set_process(true)


func _speaker(entry: Dictionary) -> String:
	var name_text := SpeakerDisplay.label(str(entry.get("speaker","")))
	return "旁白" if name_text.strip_edges().is_empty() else name_text


func _is_favorite(entry: Dictionary) -> bool:
	return hub != null and hub.ui.favorites.has(entry.get("favorite_key",""))


func _scan_rows() -> void:
	# Query only through the age-filtered provider. Avoid loading the complete archive
	# or building its UI in one frame, including when searching older saves.
	if not _filter_timer.is_stopped():
		return
	# Only text searches and rendered rows need dialogue formatting and
	# chapter titles. Both providers verify the current age mode and script.
	var provider := _brief_row if _brief_row.is_valid() and (not _scanning or _query.is_empty()) else read_row
	var deadline := Time.get_ticks_usec()+3500
	if _pending_favorites != null:
		if not _pending_favorites.advance(deadline):
			return
		_candidates = _pending_favorites.rows
		_pending_favorites = null
		if _candidates != null:
			_scan_index = _candidates.size() - 1
	while Time.get_ticks_usec() < deadline and (_scanning or _name_scan >= 0):
		var index := _scan_index if _scanning else _name_scan
		if index < 0:
			break
		if _scanning and _candidates != null:
			index = _candidates[index]
		var entry: Dictionary = provider.call(index)
		var who := _speaker(entry)
		if not _names.has(who) and entry.has("id"):
			_names[who] = true
			people.add_item(who)
		if _name_scan == index:
			_name_scan -= 1
		if _scanning:
			if entry.has("id") and (not _favorites_only or _is_favorite(entry)) \
					and (_person.is_empty() or who == _person) \
					and (_query.is_empty() or who.findn(_query) >= 0 or str(entry.get("title","")).findn(_query) >= 0 \
						or str(entry.get("text","")).findn(_query) >= 0):
				_matched.append(index)
			_scan_index -= 1
	if _scanning and _scan_index < 0:
		_scanning = false
		_matched.reverse()
		total = _matched.size()
		notice.text = "%d 条台词" % total if total else ""
		_empty.text = ("还没有收藏的台词。" if _favorites_only and _query.is_empty() and _person.is_empty() else "没有符合条件的台词。") if total == 0 else ""
		_empty.get_node("EmptyArchive").visible=total==0
		_fill_window(maxi(0,total-WINDOW))


func _read(index: int) -> Dictionary:
	var actual := _matched[index] if not _matched.is_empty() else index
	var entry: Dictionary = read_row.call(actual)
	if not entry.has("text"):
		return {"text":"此句暂不可用。","speaker":"","can_jump":false}
	return entry


func _fill_window(start: int, from_top := false, anchor := -1, anchor_y := 0.0) -> void:
	_stop_scroll()
	var end := mini(start + WINDOW, total)
	for index: int in _window.keys():
		if index < start or index >= end:
			var row: Control = _window[index].row
			_rows.remove_child(row)
			row.queue_free()
			_window.erase(index)
	first = start
	_entries.clear()
	var y := 0.0
	for index in range(first, end):
		if not _window.has(index):
			var entry := _read(index)
			_window[index] = {"entry": entry, "height": _row_height(entry.text,_speaker(entry)),
				"row": _row_shell("Line%d" % index)}
		var item: Dictionary = _window[index]
		var row: Control = item.row
		var height: float = item.height
		_entries.append(item.entry)
		if row.get_index() != index - first:
			_rows.move_child(row, index - first)
		row.position = Vector2(0.0, y)
		row.size = Vector2(_scroll.size.x, height)
		y += height + ROW_GAP
	var total_height := maxf(0.0, y - ROW_GAP)
	_rows.size = Vector2(_scroll.size.x, total_height)
	_max_offset = _latest_offset(total_height)
	var offset := 0.0 if from_top else _max_offset
	if _window.has(anchor):
		offset = _window[anchor].row.position.y - anchor_y
	_set_offset(offset)
	older.visible = total>WINDOW
	newer.visible = total>WINDOW
	older.disabled = first <= 0
	newer.disabled = end >= total
	_mount_visible_rows()
	show()
	set_process(true)

func _mount_visible_rows() -> void:
	var top := -_rows.position.y
	var bottom := top + _scroll.size.y
	for index in range(first, first + _entries.size()):
		var item: Dictionary = _window[index]
		var row: Control = item.row
		if row.position.y + row.size.y > top and row.position.y < bottom and row.get_child_count() == 0:
			_populate_row(item.entry, row)

func _process(_delta: float) -> void:
	if _scanning or _name_scan >= 0:
		_scan_rows()
	_mount_visible_rows()
	var budget := BACKGROUND_ROWS_PER_FRAME
	for index in range(first, first + _entries.size()):
		var item: Dictionary = _window[index]
		if item.row.get_child_count() == 0:
			_populate_row(item.entry, item.row)
			budget -= 1
			if budget == 0:
				return
	set_process(_scanning or _name_scan >= 0)

func _populate_row(entry: Dictionary, row: Control) -> void:
	var source_speaker: Variant = entry.get("speaker", "")
	var speaker: String = source_speaker if source_speaker is String else ""
	var name_text := SpeakerDisplay.label(speaker)
	var base_row := entry.duplicate()
	base_row["speaker"] = name_text
	super(base_row,row)
	var ix:=int(str(row.name).trim_prefix("Line"))
	var original:=_matched[ix] if not _matched.is_empty() else ix
	H.label(row,"%03d"%(original+1),Rect2(12,0,71,row.size.y),19,H.MUTED,"roman",HORIZONTAL_ALIGNMENT_CENTER)
	row.get_node("Speaker").tooltip_text=str(entry.get("title",""))
	var favorite_key: String = entry.get("favorite_key","")
	if not favorite_key.is_empty() and hub != null:
		var star := Button.new()
		star.name = "Favorite"
		row.add_child(star)
		row.get_node("NoFavorite").hide()
		H.button(star,"flat",20)
		H.rect(star,1052,(row.size.y-46)/2,46,46)
		star.set_meta("ui_tone","silent")
		_set_favorite_icon(star, _is_favorite(entry))
		star.focus_entered.connect(_focus_row.bind(star, row), CONNECT_DEFERRED)
		star.pressed.connect(_toggle_favorite.bind(favorite_key))
	var id: Variant = entry.get("id")
	var has_id: bool = id is String and not id.is_empty()
	var jump = row.get_node("Jump")
	if entry.get("can_jump", true) and has_id and not (hub!=null and hub.ui._history_from_gallery):
		var select := jump_requested.emit.bind(id)
		jump.activated.connect(select)
		jump.tooltip_text = "跳转到此句"
		_key_target(jump, select, row)
	else:
		jump.modulate.a = 0.35
		jump.tooltip_text = "此位置无法跳转"
		jump.mouse_filter = MOUSE_FILTER_PASS
	if has_id and _has_voice.is_valid() and _has_voice.call(id):
		_add_voice_target(row, id, speaker)
	else:
		var icon:=row.get_node("Sound") as TextureRect
		icon.tooltip_text="这句没有语音" if has_id else "这句暂不可用"
		if has_id:
			var missing:=_pointer(Rect2(991,(row.size.y-46.)/2.,46,46),row)
			missing.name="NoVoice"
			missing.tooltip_text=icon.tooltip_text
			missing.accessibility_name=icon.tooltip_text
			var explain:=_voice_issue.bind("没有找到这句台词的音频。")
			missing.activated.connect(explain)
			_key_target(missing,explain,row)
		else:
			icon.mouse_filter=MOUSE_FILTER_PASS

func _set_favorite_icon(star: Button, on: bool) -> void:
	star.icon = H.icon("heart_filled" if on else "heart", 23)
	star.add_theme_color_override("icon_normal_color", Color("#bc694a") if on else H.INK)
	star.tooltip_text = "取消收藏" if on else "收藏台词"
	star.accessibility_name = star.tooltip_text


func _toggle_favorite(key: String) -> void:
	if not hub.ui._progress_favorites.toggle(key):
		hub.ui.favorite_failure(key, _favorite_changed.bind(key))
		return
	if hub.ui.favorites.has(key):
		hub.ui._show_feedback("已加入收藏",false,["已加入收藏","请在台词日志中查看","heart"])
	else:
		hub.ui.storage_feedback("已取消收藏")
	_favorite_changed(key)


func _favorite_changed(key: String) -> void:
	hub.ui.actions.set_selection(hub.ui.favorites.has(hub.ui._favorite_key()), hub.ui.mode)
	if not is_visible_in_tree():
		return
	var on: bool = hub.ui.favorites.has(key)
	if _favorites_only and not on:
		_start_filter()
		return
	# A single script line may have several visits, even within one
	# window. Resolve buttons again in case the write was retried later.
	for item: Dictionary in _window.values():
		if item.entry.get("favorite_key") == key:
			var star := item.row.get_node_or_null("Favorite") as Button
			if star != null:
				_set_favorite_icon(star, on)


func _voice_issue(detail:String) -> void:
	if not is_visible_in_tree():return
	stop_voice()
	if hub==null:
		notice.text=detail
		return
	if hub.host.has_node("SystemSheet"):return
	var msg=Sheet.create(self,"语音不可用",detail,"返回历史",func() -> void: pass,278,"")
	msg.accept.icon=H.icon("back",20)

func _add_voice_target(row: Control, id: String, speaker: String) -> void:
	var quote := row.get_node("Line") as RichTextLabel
	var target := _pointer(Rect2(90,0,950,row.size.y),row)
	target.name = "Voice"
	var icon := row.get_node("Sound") as TextureRect
	icon.self_modulate = H.INK
	target.tooltip_text = "重听此句"
	target.accessibility_name = "重听此句"
	target.visual_state_changed.connect(func(state: int) -> void:
		var lit: bool = _playing_label == quote and (hub == null or hub.ui.values.highlight_voice)
		quote.add_theme_color_override("default_color",H.RED if lit else [CREAM,GOLD,BLUE][state])
		icon.self_modulate = [H.INK,H.RED,H.DEEP][state])
	var play := func() -> void:
		if _playing_label == quote and _voice.playing:
			stop_voice()
			return
		voice_requested.emit(id,speaker)
		if _voice.playing:
			_playing_label = quote
			if hub == null or hub.ui.values.highlight_voice:
				quote.add_theme_color_override("default_color",H.RED)
		else:
			_voice_issue("语音已静音或暂不可用。")
	target.activated.connect(play)
	_key_target(target, play, row)

func play_voice(stream: AudioStream, volume_db: float) -> void:
	stop_voice()
	if stream == null or _voice == null:
		return
	# An audition has its own player and copy of the stream's loop settings.
	var clip := stream.duplicate() as AudioStream
	if clip is AudioStreamOggVorbis:
		clip.loop = false
	elif clip is AudioStreamWAV:
		clip.loop_mode = AudioStreamWAV.LOOP_DISABLED
	_voice.stream = clip
	_voice.volume_db = volume_db
	_voice.play()

func stop_voice() -> void:
	if is_instance_valid(_playing_label):
		_playing_label.add_theme_color_override("default_color",H.INK)
	_playing_label = null
	if _voice != null:
		_voice.stop()
		_voice.stream = null

func _key_target(target: Control, select: Callable, row: Control = null) -> void:
	target.focus_mode = FOCUS_ALL
	target.gui_input.connect(func(event: InputEvent) -> void:
		if event.is_action_pressed("ui_accept") and not event.is_echo():
			target.accept_event()
			select.call())
	target.focus_entered.connect(target._enter)
	target.focus_exited.connect(target._leave)
	if row != null:
		target.focus_entered.connect(_focus_row.bind(target, row), CONNECT_DEFERRED)

func _focus_row(target: Control, row: Control) -> void:
	# The viewport can give focus before forwarding the left press to the target.
	# After that dispatch, an armed target must stay put until the mouse releases.
	if not is_instance_valid(target) or not target.is_visible_in_tree() or not target.has_focus():
		return
	var pressed: bool = target.button_pressed if target is BaseButton else target._armed
	if pressed:
		return
	show_row(row)

func show_row(row: Control) -> void:
	var position_y := -_rows.position.y
	if row.position.y < position_y:
		_set_offset(row.position.y)
	elif row.position.y + row.size.y > position_y + _scroll.size.y:
		_set_offset(row.position.y + row.size.y - _scroll.size.y)

func _set_offset(offset: float) -> void:
	_stop_scroll()
	_target_offset = clampf(offset, 0, _max_offset)
	_rows.position.y = -_target_offset

func _scroll_by(delta: float) -> void:
	if _scanning or total == 0:
		return
	if (delta > 0 and first + _entries.size() >= total and is_equal_approx(_target_offset, _max_offset)
			and is_equal_approx(-_rows.position.y, _max_offset)):
		dismiss()
		return
	var next_first := first
	if delta < 0 and _target_offset + delta < 0:
		next_first = maxi(0, first - STEP)
	elif delta > 0 and _target_offset + delta > _max_offset:
		next_first = mini(maxi(0, total - WINDOW), first + STEP)
	if next_first != first:
		var anchor_index := maxi(first, next_first)
		var path := "Line%d" % anchor_index
		var old_y: float = _rows.get_node(path).position.y + _rows.position.y
		_fill_window(next_first, false, anchor_index, old_y)
	super(delta)
