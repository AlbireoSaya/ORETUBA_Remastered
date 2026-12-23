extends SceneTree
const Nav := preload("res://formal/navigation.gd")
const Confirm := preload("res://formal/ui/h12_confirm.gd")
const H := preload("res://formal/ui/h12.gd")
var failures: Array[String] = []
var tests := 0
var row := {"id":"test-id", "speaker":"", "text":"检查台词位置。", "step":"test-step", "node_id":"test-node", "bookmark":{"runtime":{"probe":true}, "presentation":{}}}
var restores := []
var rewinds := []
var general := []


func _initialize() -> void:
	run.call_deferred()


func check(value: bool, label: String) -> void:
	tests += 1
	if not value:
		print("FAIL ", label)
		failures.append(label)


func key(code: Key) -> void:
	for down in [true, false]:
		var ev := InputEventKey.new()
		ev.keycode = code
		ev.pressed = down
		root.push_input(ev, true)


func joy(index: JoyButton) -> void:
	for down in [true, false]:
		var ev := InputEventJoypadButton.new()
		ev.button_index = index
		ev.pressed = down
		print("JOY ", index, " ",down, " action=",ev.is_action_pressed("ui_accept"),"/",ev.is_action_pressed("ui_cancel"), " canceled=",ev.is_canceled(), " focus=",root.gui_get_focus_owner())
		root.push_input(ev, true)


func click(target: Control, button := MOUSE_BUTTON_LEFT) -> void:
	var point := target.get_global_rect().get_center()
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	root.push_input(motion, true)
	for down in [true, false]:
		var ev := InputEventMouseButton.new()
		ev.position = point
		ev.global_position = point
		ev.button_index = button
		ev.pressed = down
		root.push_input(ev, true)


func geometry(c: Confirm) -> void:
	var title := c._caption.text
	print("GEOM ",title," / ", c._ok.text, " center=", c._card.get_global_rect().get_center(), " cn=", c._caption.get_rect(), " en=", c._english.get_rect(), " body=", c._body.get_rect(), " action=", c._ok.get_rect(), " back=", c._cancel.get_rect())
	check(c._card.get_global_rect().get_center().distance_to(c.get_global_rect().get_center()) <= 1, title + ":center")
	check(c._caption.get_rect().end.x + 8 <= c._english.position.x and c._english.get_rect().end.x + 6 <= c._close.position.x, title + ":title-fit")
	check(c._body.get_line_count() <= 2 and c._body.get_rect().end.y <= 202, title + ":body-fit")
	check(c._ok.get_rect().end.x <= 557 and c._cancel.get_rect().end.x + 16 <= c._ok.position.x, title + ":button-fit")
	check(c._cancel.has_focus() and c._ok.icon != null and c._cancel.icon != null and c._cancel.text == "取消", title + ":cancel-first")
	check(c._card.material.shader == H.InkPaper and c.material.shader == preload("res://formal/ui/h12_veil.gdshader") and c._card.get_node("Quill").texture != null, title + ":sheet")
	check(c._caption.get_theme_font("font").base_font == H.hui() and c._english.text == "Confirmation", title + ":faces")


func run() -> void:
	H.reduced = true
	# The production title installs the actual A/B mapping.
	var title_menu := preload("res://formal/ui/title_panel.tscn").instantiate()
	root.add_child(title_menu)
	title_menu.hide()
	var nav := Nav.new()
	root.add_child(nav)
	await process_frame
	nav._open("log")
	nav._history.epoch = "test-epoch"
	nav._history._rows[row.id] = 0
	nav._history._row_archive.append(row)
	nav.restore_requested.connect(func(bookmark: Dictionary, replay: bool) -> void: restores.append([bookmark, replay]))
	nav.prelude_rewind_requested.connect(func(mark: Dictionary, replay: bool) -> void: rewinds.append([mark, replay]))
	var log_page = nav._speech_log
	log_page.open_history(1, func(_index: int) -> Dictionary: return row)
	await process_frame
	await process_frame
	var jump: Control = log_page._rows.get_node("Line0/Jump")
	jump.grab_focus()
	key(KEY_ENTER)
	await process_frame
	var sheet: Confirm = nav.get_node("Confirm/LogJump")
	check(nav.has_confirmation() and sheet.is_visible_in_tree() and not nav._confirm_card.visible, "log open via Enter")
	geometry(sheet)
	check(sheet._body.text.contains("未保存") and sheet._ok.text == "跳转", "log warning & action")
	check(not log_page.is_processing_input(), "scroll disabled")
	click(jump, MOUSE_BUTTON_WHEEL_DOWN)
	click(jump)
	check(nav.has_confirmation() and log_page.visible and restores.is_empty(), "blocked background wheel and click")
	key(KEY_ESCAPE)
	check(not nav.has_confirmation() and log_page.is_processing_input() and jump.has_focus() and nav._history._pending.is_empty(), "Escape restores jump focus")
	click(jump)
	check(nav.has_confirmation(), "log opens on real mouse")
	click(jump, MOUSE_BUTTON_RIGHT)
	check(not nav.has_confirmation() and nav.visible and log_page.visible, "right cancels once")
	nav._choose_line(row.id)
	click(sheet._close)
	check(not nav.has_confirmation(), "close icon")
	nav._choose_line(row.id)
	joy(JOY_BUTTON_DPAD_LEFT)
	check(nav._accept.has_focus(), "dpad to accept")
	joy(JOY_BUTTON_B)
	check(not nav.has_confirmation(), "gamepad cancel")
	
	nav._choose_line(row.id)
	key(KEY_TAB)
	check(nav._accept.has_focus(), "tab to accept")
	key(KEY_ENTER)
	check(nav._restoring and nav.has_confirmation() and nav._accept.disabled and sheet._close.disabled and restores.size() == 1, "pending disabled")
	key(KEY_ESCAPE)
	click(sheet._cancel)
	nav._confirm_jump()
	check(nav._restoring and nav.has_confirmation() and restores.size() == 1 and restores[0][1] and restores[0][0].line.step == row.step, "pending no reentry")
	nav.finish_restore(false)
	check(not nav.has_confirmation() and jump.has_focus() and log_page.notice.text == "书签未能恢复。", "failure focus")
	nav._choose_line(row.id)
	nav._history.epoch = "changed"
	click(sheet._ok)
	check(not nav.has_confirmation() and restores.size() == 1 and log_page.notice.text == "书签已失效。", "invalid bookmark rejected")
	nav._open("flow")
	nav._choose_slot({"locked":false,"title":"测试章节","entry_id":"test-chapter"})
	await process_frame
	check(nav.has_confirmation() and not sheet.visible and nav._confirm_card.get_node("Manuscript").is_visible_in_tree() and nav._confirm_card.size == Vector2(720,345) and nav._cancel.has_focus() and nav._prompt.text.contains("测试章节"), "chapter design")
	click(nav._cancel)
	check(not nav.has_confirmation() and nav._pending_entry.is_empty(), "flow cancel")
	nav._open("log")
	nav._pending_prelude = {"probe":"prelude"}
	nav._pending_prelude_replay = true
	nav._ask()
	joy(JOY_BUTTON_DPAD_RIGHT)
	joy(JOY_BUTTON_A)
	check(nav.has_confirmation() and nav._restoring and rewinds == [[{"probe":"prelude"}, true]], "prelude pending dispatch")
	nav.finish_restore(true)
	check(not nav.visible and not nav.has_confirmation(), "successful restore closes log")
	var shared := Confirm.new()
	shared.hide()
	root.add_child(shared)
	shared.confirmed.connect(func() -> void: general.append(true))
	shared.canceled.connect(func() -> void: general.append(false))
	for pair in [["返回标题？当前未保存的位置会丢失。","返回标题"], ["退出游戏？","退出游戏"], ["覆盖这个存档？","覆盖存档"], ["读取此存档？当前剧情会结束。","读取存档"], ["返回章节选择？","返回选章"]]:
		shared.dialog_text = pair[0]
		shared.popup_centered()
		await process_frame
		geometry(shared)
		check(shared._ok.text == pair[1], "action " + pair[1])
		key(KEY_ENTER)
		check(not shared.visible and general.back() == false, "safe Enter " + pair[1])
	shared.popup_centered()
	click(shared._ok)
	check(not shared.visible and general == [false,false,false,false,false,true], "one accept callback")
	shared.queue_free()
	nav.queue_free()
	title_menu.queue_free()
	await process_frame
	await process_frame
	print("CONFIRM_TOTAL ", tests, " FAILURES ", failures)
	quit(0 if failures.is_empty() else 1)
