extends Control

signal leave(index: int)

const Library := preload("res://motion/gateway/catalogue.gd")
const Unlock := preload("res://motion/gateway/title_unlock.gd")
const Sheet := preload("res://motion/gateway/sheet.gd")
const Voice := preload("res://motion/faces/voice.gd")
const STAGES := {
	"portraits": "res://motion/actors/stage.gd",
	"cg": "res://motion/cg/stage.gd"
}
const FRAME := Vector2(1440, 1080)
const VIEW := Rect2(380, 116, 1032, 774)
const INTERVAL := 4.0
const VOICE_GAP := 0.8

var book := Library.new()
var trial: Dictionary
var tab := ""
var paused := false
var original := false
var automatic := false
var repeat_voice := false
var _voice_gap := 0.0
var full := false
var wire := false
var mark := 0
var stage_info := {}
var audio_info := {}
var _voice := Voice.new()
var _sheet: Sheet
var _surface: Control
var _room: TextureRect
var _stage: Control
var _read := false
var _t := 0.0
var _held := 0.0
var _blink := false
var _first := false
var _actor_key := ""
var _forecast_key := ""
var _forecast_id := ""
var _settled := 0.0


func setup(session: Dictionary, start: String) -> void:
	trial = session
	mouse_filter = MOUSE_FILTER_STOP
	clip_contents = true
	var paper := ColorRect.new()
	paper.name = "Paper"
	paper.size = FRAME
	paper.mouse_filter = MOUSE_FILTER_IGNORE
	var ink := ShaderMaterial.new()
	ink.shader = load("res://motion/gateway/paper.gdshader")
	paper.material = ink
	add_child(paper)
	_surface = Control.new()
	_surface.name = "Illustration"
	_surface.size = FRAME
	_surface.clip_contents = true
	add_child(_surface)
	_sheet = Sheet.new()
	_sheet.name = "Selection"
	_sheet.size = FRAME
	add_child(_sheet)
	_sheet.setup(self)
	visibility_changed.connect(_visibility_changed)
	switch_tab(start)


func _visibility_changed() -> void:
	if not is_visible_in_tree():
		_voice.stop()


func _ensure_room() -> void:
	if _room == null:
		_room = TextureRect.new()
		_room.name = "Classroom"
		_room.size = FRAME
		_room.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		_room.texture = load("res://art/actor/background/bg41.png")
		_room.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
		var light := ShaderMaterial.new()
		light.shader = load("res://actor/classroom.gdshader")
		_room.material = light
		_surface.add_child(_room)
	_room.show()


func _read_book() -> void:
	if not _read:
		book.load_index()
		_read = true


func switch_tab(mode: String, destination := "") -> void:
	if mode == tab or not mode in ["portraits", "cg", "unlocks"]:
		return
	end_search()
	_voice.stop()
	if _stage != null:
		_stage.hide()
		_stage.queue_free()
		_stage = null
	if _room != null:
		_room.hide()
	tab = mode
	repeat_voice = false
	_voice_gap = 0.0
	_actor_key = ""
	stage_info = {}
	audio_info = {}
	automatic = false
	original = false
	paused = false
	wire = false
	_blink = false
	_t = 0.0
	_held = 0.0
	_sheet.search.text = ""
	_view(false)
	if tab == "unlocks":
		return
	trial.last = tab
	_read_book()
	book.open(tab, trial.bookmarks.get(tab, "") if destination.is_empty() else destination)
	if tab == "portraits":
		_ensure_room()
		_voice.setup(self)
	var path: String = STAGES[tab]
	if ResourceLoader.exists(path):
		var script := load(path) as GDScript
		if script != null and script.can_instantiate():
			_stage = script.new()
			_stage.name = "Portrait" if tab == "portraits" else "Event"
			_stage.size = FRAME
			_surface.add_child(_stage)
	if not book.current.is_empty():
		_present(book.current, true)
	_sheet.queue_redraw()


func _view(always_full: bool) -> void:
	full = always_full and tab != "unlocks" and not book.current.is_empty() and _stage != null
	_surface.visible = tab != "unlocks"
	_surface.position = Vector2.ZERO if full else VIEW.position
	_surface.scale = Vector2.ONE if full else VIEW.size / FRAME
	_sheet.search.visible = not full and tab != "unlocks"
	_sheet.sync_voice()
	_sheet.queue_redraw()


func _present(id: String, first := false) -> void:
	if id.is_empty() or book.modes.get(id) != tab:
		return
	var row: Dictionary = book.items[id]
	var actor := str(row.get("actor_id", ""))
	var swap: bool = first or (tab == "portraits" and actor != _actor_key)
	_forecast_key = ""
	_forecast_id = ""
	book.select(id)
	trial.bookmarks[tab] = id
	_held = 0.0
	if swap:
		_t = 0.0
		_blink = false
		_actor_key = actor
		_voice.stop()
	_first = swap
	if _stage != null:
		_stage.call("select", row, swap)
		if tab == "portraits" and swap:
			_arm_voice()
		_sample(0.0)
	_sheet.queue_redraw()


func _arm_voice() -> void:
	_voice_gap = 0.0
	# If a new drawing cannot be loaded the previous image may be retained.
	# Only the character actually on screen can acquire the new voice.
	if _stage == null or book.current.is_empty() or _actor_key.is_empty():
		_voice.stop()
		return
	var shown: Dictionary = _stage.call("snapshot")
	var row: Dictionary = book.items.get(shown.get("id", ""), {})
	if row.get("actor_id", "") == _actor_key:
		_voice.select(row, trial.voice)
	else:
		_voice.stop()
		_actor_key = ""


func choose(id: String) -> bool:
	_read_book()
	id = book.resolve(id)
	if not book.modes.has(id):
		return false
	automatic = false
	if book.modes[id] != tab:
		switch_tab(book.modes[id], id)
		return true
	if not id in book.matches:
		_sheet.search.text = ""
		book.filter("")
	_present(id)
	return true


func can_listen() -> bool:
	return tab == "portraits" and trial.voice and audio_info.get("available", false) \
		and audio_info.get("enabled", false) and audio_info.get("character_id") == _actor_key


func line_finished() -> bool:
	return can_listen() and not audio_info.get("active", false)


func _repeat_due(dt: float) -> bool:
	if not repeat_voice or paused or not line_finished():
		return false
	_voice_gap = minf(VOICE_GAP, _voice_gap + dt)
	if _voice_gap + 0.000001 < VOICE_GAP:
		return false
	# An upcoming actor change must never wait for a freshly started loop.
	if automatic and not book.matches.is_empty():
		var next := book.shift(-1, 1)
		if book.items[next].get("actor_id", "") != _actor_key:
			return false
	return true


func _speech(mouth: float) -> float:
	# A paused line can be active with a stopped player. Use the same cursor as
	# the sampled mouth, including silent intervals and paused single steps.
	if _actor_key.is_empty() or audio_info.get("character_id") != _actor_key:
		return 0.0
	if not audio_info.get("enabled", false) or not audio_info.get("active", false):
		return 0.0
	var elapsed := float(audio_info.elapsed)
	var duration := float(audio_info.duration)
	var lead := smoothstep(0.0, 0.115, elapsed)
	var tail := 1.0 - smoothstep(maxf(0.0, duration - 0.14), duration, elapsed)
	return maxf(mouth, lead * tail)


func _sample(dt: float) -> void:
	if _stage == null or tab == "unlocks" or book.current.is_empty():
		return
	var previous: Dictionary = stage_info
	_t += dt
	var mouth := 0.0
	if tab == "portraits":
		var restart := _repeat_due(dt)
		if restart:
			_arm_voice()
		mouth = _voice.tick(0.0 if restart else dt, paused)
		audio_info = _voice.snapshot()
		_sheet.sync_voice()
	var frame := {
		"t": _t, "paused": paused, "original": original, "wire": wire,
		"mouth": mouth, "blink": _blink, "voice": trial.voice
	}
	if tab == "portraits":
		frame.speech = _speech(mouth)
	_stage.call("tick", dt, frame)
	_blink = false
	stage_info = _stage.call("snapshot")
	for field: String in ["mode", "ready", "error", "pose_pending", "loading", "id"]:
		if previous.get(field) != stage_info.get(field):
			_sheet.queue_redraw()
			break


func _predict(delta: float) -> void:
	if tab != "portraits" or _stage == null:
		return
	var key := book.current + ("\nA" if automatic else "\nT") + book.query
	if key != _forecast_key:
		_forecast_key = key
		var id := book.shift(-1 if automatic else Library.FIELDS[tab].size() - 2, 1)
		if id == book.current or book.items.get(id, {}).get("actor_id", "") != _actor_key:
			id = ""
		# A change in search or playback mode can still point at the same row.
		if _forecast_id != id:
			_stage.call("prepare_pose", {})
			_forecast_id = id
			_settled = 0.0
	if _forecast_id.is_empty() or _settled < 0.0 or not stage_info.get("ready", false) or stage_info.get("pose_pending", false):
		return
	# Ignore a fast browse. This delay never feeds the motion or voice clock.
	_settled += minf(delta, 0.033)
	if _settled >= 0.12 and _stage.call("prepare_pose", book.items[_forecast_id]):
		_settled = -1.0


func tick(delta: float) -> void:
	if tab == "unlocks" or not is_visible_in_tree():
		return
	var dt := 0.0 if paused or _first else minf(delta, 0.1)
	_first = false
	_sample(dt)
	_predict(delta)
	if not automatic or paused or book.matches.is_empty():
		return
	if stage_info.get("loading", false) or stage_info.get("pose_pending", false):
		return
	_held += dt
	if _held < INTERVAL:
		return
	var next := book.shift(-1, 1)
	if tab == "portraits" and audio_info.get("active", false) and book.items[next].get("actor_id", "") != _actor_key:
		return
	_present(next)


func is_typing() -> bool:
	return _sheet != null and _sheet.search.has_focus()


func end_search() -> void:
	if is_typing():
		_sheet.search.release_focus()


func search_for(text: String) -> void:
	if tab == "unlocks":
		return
	book.filter(text)
	automatic = false
	_sheet.queue_redraw()


func submit_search(_text: String) -> void:
	end_search()
	if not book.matches.is_empty():
		choose(book.matches.front())


func _shift(depth: int, step: int) -> void:
	automatic = false
	var id := book.shift(depth, step)
	if not id.is_empty():
		_present(id)


func _sim(command_id: String) -> void:
	if command_id.begins_with("ending:"):
		var key := command_id.trim_prefix("ending:")
		if key in Unlock.HEROES:
			mark = Unlock.HEROES.find(key)
			trial.endings[key] = not trial.endings.get(key, false)
	elif command_id.begins_with("title:"):
		var id := command_id.trim_prefix("title:")
		if id in Unlock.unlocked(trial.endings):
			leave.emit(Unlock.SCENES.find(id))
	elif command_id == "all":
		for key: String in Unlock.HEROES:
			trial.endings[key] = true
	elif command_id == "none":
		trial.endings.clear()
	_sheet.queue_redraw()


func command(cmd: String) -> void:
	end_search()
	if cmd in ["portraits", "cg", "unlocks"]:
		switch_tab(cmd)
		return
	if cmd == "back":
		if full:
			_view(false)
		else:
			leave.emit(-1)
		return
	if tab == "unlocks":
		_sim(cmd)
		return
	if cmd.begins_with("pick:"):
		choose(cmd.trim_prefix("pick:"))
		return
	if cmd.begins_with("field:"):
		var depth := int(cmd.get_slice(":", 1))
		if depth >= 0 and depth < Library.FIELDS[tab].size():
			if cmd.get_slice_count(":") == 3:
				_shift(depth, int(cmd.get_slice(":", 2)))
			else:
				book.list_level(-1 if book.level == depth else depth)
	elif cmd.begins_with("page:"):
		book.page(int(cmd.get_slice(":", 1)))
	else:
		match cmd:
			"previous", "next":
				_shift(-1, -1 if cmd == "previous" else 1)
			"face_prev", "face_next":
				_shift(Library.FIELDS[tab].size() - 1, -1 if cmd == "face_prev" else 1)
			"pose":
				_shift(Library.FIELDS[tab].size() - 2, 1)
			"list":
				book.list_level(-1)
			"pause":
				paused = not paused
			"step":
				paused = true
				_sample(1.0 / 60.0)
				_sheet.queue_redraw()
				return
			"full":
				_view(not full)
			"original":
				original = not original
			"wire":
				wire = not wire
			"blink":
				_blink = true
			"repeat":
				if repeat_voice or can_listen():
					repeat_voice = not repeat_voice
					_voice_gap = VOICE_GAP if repeat_voice and line_finished() else 0.0
			"voice":
				if tab == "portraits" and _stage != null and audio_info.get("available", false):
					trial.voice = not trial.voice
					_arm_voice()
			"replay":
				paused = false
				original = false
				_t = 0.0
				_held = 0.0
				_blink = false
				_first = true
				# Re-arm the voice without bypassing a pending 150 ms cut.
				if tab == "portraits" and _stage != null:
					_arm_voice()
			"auto":
				automatic = not automatic and not book.matches.is_empty()
				_held = 0.0
				if automatic:
					paused = false
					if not book.current in book.matches:
						_present(book.matches.front())
			"search":
				_view(false)
				_sheet.search.grab_focus()
				_sheet.search.select_all()
	_sample(0.0)
	_sheet.queue_redraw()


func handle_key(key: int) -> void:
	match key:
		KEY_ESCAPE:
			command("back")
			return
		KEY_L:
			command(trial.last if tab == "unlocks" else "portraits" if tab == "cg" else "cg")
			return
		KEY_U:
			command(trial.last if tab == "unlocks" else "unlocks")
			return
	if tab == "unlocks":
		match key:
			KEY_UP, KEY_DOWN:
				mark = posmod(mark + (-1 if key == KEY_UP else 1), Unlock.HEROES.size())
			KEY_ENTER, KEY_KP_ENTER, KEY_SPACE:
				command("ending:" + Unlock.HEROES[mark])
			KEY_LEFT, KEY_RIGHT:
				command("title:" + Unlock.SCENES[2 * mark + (1 if key == KEY_RIGHT else 0)])
			KEY_G:
				command("title:tl2_bg1")
		_sheet.queue_redraw()
		return
	match key:
		KEY_LEFT: command("face_prev")
		KEY_RIGHT: command("face_next")
		KEY_TAB: command("pose")
		KEY_PAGEUP: command("previous")
		KEY_PAGEDOWN: command("next")
		KEY_UP: command("field:0:-1")
		KEY_DOWN: command("field:0:1")
		KEY_Q, KEY_E:
			if tab == "portraits":
				command("field:1:-1" if key == KEY_Q else "field:1:1")
		KEY_C:
			if tab == "portraits":
				command("field:2:1")
		KEY_A: command("auto")
		KEY_B: command("blink")
		KEY_V: command("voice")
		KEY_T:
			if tab == "portraits":
				command("repeat")
		KEY_R: command("replay")
		KEY_H, KEY_ENTER, KEY_KP_ENTER: command("full")
		KEY_F, KEY_SLASH: command("search")
		KEY_F2: command("original")
		KEY_F3: command("wire")
		KEY_F4, KEY_SPACE: command("pause")
		KEY_PERIOD, KEY_KP_PERIOD: command("step")


func state() -> Dictionary:
	return {
		"tab": tab, "id": book.current if tab != "unlocks" else "", "t": _t,
		"query": book.query, "results": book.matches.size(), "level": book.level,
		"count": book.items.size(), "paused": paused, "original": original, "full": full,
		"auto": automatic, "voice": trial.voice, "stage": stage_info, "audio": audio_info,
		"unlocked": Unlock.unlocked(trial.endings), "endings": trial.endings.duplicate()
	}
