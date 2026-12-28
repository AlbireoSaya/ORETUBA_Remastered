extends Node
## Private headless profile only. Check the chapter card, original choice and save route.
const CARD := "OTR:s03c_01d2.tob"
const PARENT := "OT:s03c_01d.sob"
const PREFIX := [1393, 1622, 1712, 1792, 1902, 2140]
var p
var at_1622 := {}
var at_2140 := {}
var actions: Array[String] = []
var old := false


func _enter_tree() -> void:
	var out := OS.get_environment("PROBE_OUT")
	if out.is_empty() or OS.get_user_data_dir().replace("\\", "/").simplify_path() != out.path_join("roaming/Wingless/Candidate-20261212-RC02") \
			or DisplayServer.get_name() != "headless" or AudioServer.get_driver_name() != "Dummy" \
			or not Engine.get_write_movie_path().is_empty() or OS.has_environment("WINGLESS_CAPTURE_MANAGED"):
		get_tree().quit(91)
		return
	old = "--expect-old-bank" in OS.get_cmdline_user_args()
	_run.call_deferred()


func _fail(reason: String) -> void:
	printerr("FAIL ", reason)
	get_tree().quit(1)


func _run() -> void:
	var patch := OS.get_environment("AUDIT29_PACK")
	if not patch.is_empty() and not ProjectSettings.load_resource_pack(patch, true):
		_fail("test pack")
		return
	if not patch.is_empty():
		var expected: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(patch.get_base_dir().path_join("required.json")))
		for key: String in expected:
			if FileAccess.get_sha256("res://" + key) != expected[key]:
				_fail("overlay " + key)
				return
			if key in ["formal/otr_refusal.gd", "formal/session.gd"] and load("res://" + key).source_code.sha256_text() != expected[key]:
				_fail("unbound " + key)
				return
	p = load("res://formal/player.tscn").instantiate()
	get_tree().root.add_child(p)
	await p.ready_to_play
	await get_tree().process_frame
	if p.progress_mode_state().active != "cleared":
		p.request_progress_mode("cleared")
		while p.progress_mode_state().busy:
			await get_tree().process_frame
	await get_tree().process_frame
	if p.progress_mode_state().active != "cleared" or not p.all_ages_enabled():
		_fail("expected cleared all-ages profile")
		return
	p.state_changed.connect(_action)
	var row: Dictionary = p._session.cleared_chapter_selection(CARD, "cleared")
	if not row.get("available", false):
		_fail("entry unavailable " + str(row.get("reason")))
		return
	var bank = p._session._cleared_chapters._bookmarks
	var original: Dictionary = bank._entries[CARD]
	var before := var_to_bytes(original)
	var legacy: Dictionary = bytes_to_var(original.data.decompress(original.size, FileAccess.COMPRESSION_ZSTD))
	if legacy.runtime.reference.step != "site-line-2140" or not p._session.validate_snapshot(legacy.runtime):
		_fail("missing valid legacy 2140")
		return
	var ticket: Dictionary = row.bookmark
	if not old and (row.target.step != "site-line-1393" or not ticket.runtime.entry_pending \
			or not ticket.runtime.resume.is_empty() or not ticket.runtime.event.is_empty() \
			or ticket.presentation.sounds.has("voice") or not ticket.presentation.voice.is_empty() \
			or ticket.runtime.state != legacy.runtime.state or ticket.presentation.stage != legacy.presentation.stage):
		_fail("invalid chapter migration")
		return
	var rejected := legacy.duplicate(true)
	rejected.runtime.state.otr.r_01d.row = 0
	if p._session.validate_snapshot(rejected.runtime):
		_fail("accepted a foreign route")
		return
	var direct: String = await _walk(CARD)
	if direct != "ok":
		_fail("direct " + direct)
		return
	if not old and (not _restore(at_1622, 1622) or not _restore(at_2140, 2140)):
		_fail("new save cursor")
		return
	if not _restore(legacy, 2140) or before != var_to_bytes(bank._entries[CARD]):
		_fail("legacy cursor or bank bytes changed")
		return
	p._show_title(false, false)
	await get_tree().process_frame
	await get_tree().process_frame
	var natural: String = await _walk(PARENT)
	if natural != "ok":
		_fail("natural " + natural)
		return
	print("OTR_ENTRY_PASS")
	get_tree().quit(0)


func _restore(mark: Dictionary, pc: int) -> bool:
	if mark.is_empty() or not p._valid_bookmark(mark) or not p._restore_bookmark(mark, true, Callable(), {}, {}, false, true):
		return false
	var state: Dictionary = p.current_state()
	print("restore ", pc, " ", state.get("step"))
	return state.get("kind") == "line" and state.get("step") == "site-line-%d" % pc


func _action(state: Dictionary) -> void:
	if state.get("kind") != "action" or state.get("scene") != "s03c_01d2.tob":
		return
	var step: String = state.get("step", "")
	if step in ["d2:1475", "d2:1533", "d2:1984", "d2:2042"]:
		actions.append(step)


func _walk(id: String) -> String:
	actions.clear()
	if id == CARD:
		p._open_title_flow()
		p._navigation._pending_chapter = id
		p._navigation._begin_restore()
		await get_tree().process_frame
		var result: Dictionary = await p.chapter_requested(id)
		if p._overlay == p._navigation:
			p._navigation.finish_restore(result.ok)
		if not result.get("ok"):
			return str(result)
	else:
		# The generic 01D card has different earlier choices. Resume a real
		# pre-01D slot carrying the three decisions needed by this branch.
		var read: Dictionary = p._read_slot("quick")
		var expected := {"source":"OT", "scene":"s03c_01c.sob", "step":"line-code-16364-index-0"}
		if read.get("payload", {}).get("bookmark", {}).get("runtime", {}).get("reference") != expected \
				or not p._restore_slot("quick", read):
			return "missing pre-01D save"
		print("prior save ", expected.step)
	var seen := 0
	var prior := ""
	var chose := false
	var first := true
	for tick in 16000:
		await get_tree().process_frame
		if not p.all_ages_enabled():
			return "age changed"
		if p._h12_chapter.visible:
			p._h12_chapter.release()
			continue
		var st: Dictionary = p.current_state()
		var pos: Dictionary = p._reference(st)
		var step: String = pos.get("step", "")
		var sc: String = pos.get("scene", "")
		match st.get("kind"):
			"line":
				if sc == "s03c_01d2.tob" and step != prior:
					var stage = p._presentation._stage
					var asset: Dictionary = stage._background_data.get("asset", {})
					var bg: String = asset.get("asset_key", asset.get("reference", {}).get("asset_key", ""))
					var file: String = asset.get("files", {}).get("main", "")
					if file.ends_with("605770aee64b25af7311315d171ae579ce59021a5654d5511e375465b5822f3c.png"):
						bg = "ai_06b.elg"
					elif file.ends_with("96c76296df370ef3c95a7e2745df7afb8f17982cd81777c41c75c64c226ac9f5.png"):
						bg = "ai_06a.elg"
					var flags: Dictionary = p._session._state.otr.flags
					print(id, " ", step, " ", bg, " flags=", flags.get("180"), ",", flags.get("179"), " voice=", not p._presentation._voice_path.is_empty())
					if first and id == CARD and old:
						return "ok" if step == "site-line-2140" and bg.ends_with("ai_06.elg") else "unexpected baseline"
					first = false
					if seen < PREFIX.size():
						var pc: int = PREFIX[seen]
						var target := "ai_06.elg" if seen == 0 else ("ai_06a.elg" if pc == 2140 else "ai_06b.elg")
						if step != "site-line-%d" % pc or not bg.ends_with(target) or stage._background.texture == null:
							return "line or page " + step
						if (seen > 0 and flags.get("180") != 1) or (pc == 2140 and flags.get("179") != 1):
							return "missing CG flags"
						if (pc == 2140) != (not p._presentation._voice_path.is_empty()):
							return "voice timing"
						if id == CARD and pc == 1622:
							at_1622 = p._bookmark()
						if id == CARD and pc == 2140:
							at_2140 = p._bookmark()
						seen += 1
						if pc == 2140 and actions != ["d2:1475", "d2:1533", "d2:1984", "d2:2042"]:
							return "cross order " + str(actions)
					prior = step
				elif sc == "s03c_01e.sob":
					if seen != 6 or p._session._state.otr.flags.get("577") != 1 or (id == PARENT and not chose):
						return "invalid rejoin"
					print("rejoined ", sc, " from ", id)
					return "ok"
				elif sc != "s03c_01d2.tob" and (id != PARENT or sc not in ["s03c_01c.sob", "s03c_01d.sob"]):
					return "unplanned " + sc
				p._advance()
			"choice":
				if p._ui.reader.pending_choice():
					p._advance()
				elif id == PARENT and step == "host-otr.ai_choice_01d" and not chose:
					chose = true
					p._choose("row-1")
				else:
					return "unexpected choice " + step
			"blocked", "error", "title", "end", "age_intermission":
				return str([st.get("kind"), sc, step, st.get("reason")])
	return "timeout " + prior
