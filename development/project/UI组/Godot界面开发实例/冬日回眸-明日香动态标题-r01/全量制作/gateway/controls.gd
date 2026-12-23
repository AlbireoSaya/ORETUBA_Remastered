extends RefCounted
## External, input-driven check for the isolated Windows harness. It has no
## project preload or command line hook in the independent study.

var _probe
var _errors: Array[String] = []
var _checks := 0
var _steps: Array = []


# Fixed phase03 audit. Record actual glyph metrics, mouse routes and search
# membership without adding probes or controls to the distributed project.
const ROSTER := [
	"香田亚衣", "吉川彰", "渡来明日香", "爱丽丝", "日野英里子、千岁鹫介", "春日春惠",
	"玉泉日和子", "望月纪奈子", "羽田小鸠", "山科京", "凤鸣", "高内昌子",
	"林田美咲", "群像", "凤鸣、香田亚衣", "羽田小鸠、吉川彰", "凤凰寺翔", "轻部狩男",
	"针生藏人", "ＬＲ２００１", "伊丹迦楼罗、凤凰寺翔", "成田隼人", "伊丹迦楼罗", "咲夜",
	"约瑟夫（大主教）", "巴尼Ｄ", "成田隼人、森里和马", "森里和马"
]
const QUERIES := {
	"街头": ["cg:cg_ari01", "cg:yy_06"],
	"餐厅": ["cg:cg_kin01", "cg:cg_eri01", "cg:cg_eri01a"],
	"群像": ["cg:mas71", "cg:mas72"],
	"春惠": ["cg:cg_har01"],
	"纪奈子": ["cg:cg_kin01"],
	"日野英里子": ["cg:cg_eri01", "cg:cg_eri01a"],
	"千岁鹫介": ["cg:cg_eri01", "cg:cg_eri01a"],
	"日野英里子 千岁鹫介": ["cg:cg_eri01", "cg:cg_eri01a"],
	"LR2001": ["cg:yy_06", "cg:yy_07"],
	"ＬＲ２００１": ["cg:yy_06", "cg:yy_07"],
	"yy_06": ["cg:yy_06"],
	"cg_eri01": ["cg:cg_eri01", "cg:cg_eri01a"]
}
var _roster := {"clicks": [], "terms": {}, "groups": 0, "font": "", "overflow": []}


func _cg_people() -> void:
	var viewer = _probe.main.get_node_or_null("Gallery")
	_verify(viewer != null and _state().tab == "cg", "CG gallery mounted")
	if viewer == null:
		return
	var book = viewer.book
	var sheet = viewer._sheet
	var font: Font = sheet._font
	_roster.font = font.get_font_name()
	_probe.main.gallery_command("replay")
	_probe.main.gallery_command("pause")
	_verify(_state().paused and is_zero_approx(_state().t), "static comparison phase")
	var owners := {}
	var max_width := 0.0
	var summaries := 0
	for id: String in book.ordering.cg:
		var row: Dictionary = book.items[id]
		if owners.has(row.group) and owners[row.group] != row.actor:
			_verify(false, "split group " + str(row.group))
		owners[row.group] = row.actor
		var title: String = book.event_title(row)
		var who: String = book.field(row, "actor") if title.is_empty() else title
		for status: String in ["原画", "动态", "载入中", "加载失败"]:
			var caption := "%s   ·   %s   /   %s" % [status, who, book.code(id)]
			var width := font.get_string_size(caption, HORIZONTAL_ALIGNMENT_LEFT, -1, 22).x
			max_width = maxf(max_width, width)
			summaries += 1
			if width > sheet.CG_STATUS_WIDTH:
				_verify(false, "cropped CG code " + id + " " + status)
	_roster.status = [summaries, max_width, sheet.CG_STATUS_WIDTH]
	_verify(summaries == 968 and max_width <= sheet.CG_STATUS_WIDTH and 380 + sheet.CG_STATUS_WIDTH <= 952, "CG code space")
	_roster.groups = owners.size()
	_verify(owners.size() == 139 and book.ordering.cg.size() == 242, "phase03 groups")
	_verify(_probe.main.gallery_choose("cg:ai_07"), "move to first actor")
	await _click(Vector2(198, 209))
	_verify(book.level == 0 and book.choices.size() == ROSTER.size(), "28 CG actor choices")
	if book.level != 0 or book.choices.size() != ROSTER.size():
		return
	for i in ROSTER.size():
		if i > 0 and i % 6 == 0:
			await _click(Vector2(295, 955))
		var item: Dictionary = book.choices[i]
		var label: String = item.text
		_verify(book.start == i - i % 6 and label == ROSTER[i], "page and name " + str(i))
		await _click(Vector2(168, 517 + 73 * (i % 6)))
		var current: String = _state().id
		_verify(book.field(book.row(), "actor") == ROSTER[i] and current == item.id, "click " + label)
		var natural := 18 if label.length() > 8 else 21
		var points: int = sheet._facet_points("actor", label)
		var width := font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, points).x
		var maximal := points == natural or font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, points + 1).x > 179.0
		_verify(points >= 17 and points <= natural and maximal, "largest fitting name " + label)
		var list_width := font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, 20).x
		_verify(list_width <= 290.0, "list text " + label)
		if width > 179.0:
			_roster.overflow.append(label)
		_roster.clicks.append([i, current, label, book.start, points, width, list_width])
		if i in [4, 20]:
			var deadline := Time.get_ticks_msec() + 3500
			while Time.get_ticks_msec() < deadline and (not _state().stage.get("ready", false) or _state().stage.get("id") != current):
				OS.delay_msec(1)
				await _probe._frames()
			await _probe._frames(2)
			_verify(_state().stage.get("ready", false) and _state().stage.get("id") == current and is_zero_approx(_state().t), "paired picture " + label)
			_probe.shot("gallery-pair-%02d" % i)
	_verify(_roster.overflow.is_empty(), "all 28 actor names fit")
	await _click(Vector2(295, 955))
	_verify(book.start == 0, "CG page wrap")
	await _click(Vector2(75, 955))
	_verify(book.start == 24, "CG previous page wrap")
	await _click(Vector2(198, 209))
	_verify(book.level == -1, "return to CG images")
	for term: String in QUERIES:
		await _probe.key(KEY_F)
		await _type(term)
		var hits: Array = book.matches.duplicate()
		_roster.terms[term] = hits.size()
		_verify(book.query == term.to_lower(), "type " + term)
		for expected: String in QUERIES[term]:
			_verify(expected in hits, "find " + term + " " + expected)
		if term == "餐厅" or term == "yy_06":
			_verify(hits.size() == QUERIES[term].size(), "unique matches " + term)
		await _probe.key(KEY_ESCAPE)
	await _probe.key(KEY_F)
	await _probe.key(KEY_BACKSPACE)
	await _probe.key(KEY_ESCAPE)
	_verify(book.query.is_empty() and book.matches.size() == 242, "leave filtered CG list")
	_probe.main.gallery_command("pause")


func _verify(good: bool, detail: String) -> void:
	_checks += 1
	if not good:
		_errors.append(detail)


func _state() -> Dictionary:
	return _probe.state()


func _click(point: Vector2) -> void:
	var move := InputEventMouseMotion.new()
	move.position = point
	move.global_position = point
	Input.parse_input_event(move)
	await _probe._frames()
	for pressed: bool in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.position = point
		event.global_position = point
		event.pressed = pressed
		Input.parse_input_event(event)
		await _probe._frames(2)


func _type(text: String) -> void:
	for i in text.length():
		for pressed: bool in [true, false]:
			var event := InputEventKey.new()
			event.unicode = text.unicode_at(i)
			event.keycode = text.to_upper().unicode_at(i)
			event.physical_keycode = event.keycode
			event.pressed = pressed
			Input.parse_input_event(event)
			await _probe._frames()


func _result() -> Dictionary:
	return {"ok": _errors.is_empty(), "checks": _checks, "failures": _errors, "cut": _steps, "roster": _roster}


func run(probe) -> Dictionary:
	_probe = probe
	# Run after smoke() has exited the original classroom with Esc.
	var start: int = probe.main.probe_state().focus
	if start == 4:
		await probe.key(KEY_UP)
		start = 3
	for i in posmod(4 - start, 7):
		await probe.key(KEY_DOWN)
	var tip: Label = probe.main.get_node_or_null("GalleryGuide")
	_verify(tip != null and tip.is_visible_in_tree(), "menu focus hint")
	probe.shot("gallery-guide")
	await probe.key(KEY_ENTER, 4)
	_verify(_state().get("tab") in ["cg", "portraits"], "keyboard menu entry")
	if _state().is_empty():
		return _result()
	if _state().tab == "cg":
		await _click(Vector2(466, 51))
	_verify(_state().get("tab") == "portraits", "portrait tab")
	await probe.key(KEY_F)
	await _type("asu02j")
	_verify(_state().get("query") == "asu02j", "letters and zero belong to the active search field")
	probe.shot("gallery-search")
	await probe.key(KEY_ENTER)
	_verify(_state().get("id") == "portrait:asu02j", "search submit")
	if _state().is_empty():
		return _result()
	await probe.key(KEY_F)
	await probe.key(KEY_BACKSPACE)
	await probe.key(KEY_ESCAPE)
	_verify(_state().get("query") == "", "clear filter and leave search")
	if _state().is_empty():
		return _result()
	await probe.key(KEY_F4)
	_verify(_state().paused and not _state().audio.playing, "freeze voice")
	if probe.rows.has("portrait:ai_01j") and probe.rows.has("portrait:ari01d"):
		probe.main.gallery_choose("portrait:ai_01d")
		await probe.key(KEY_RIGHT)
		_verify(_state().id == "portrait:ai_01g", "equal labels advance to AI_01G")
		await probe.key(KEY_RIGHT)
		_verify(_state().id == "portrait:ai_01j", "equal labels advance to AI_01J")
		await probe.key(KEY_LEFT)
		_verify(_state().id == "portrait:ai_01g", "equal labels reverse to AI_01G")
		await _click(Vector2(211, 385))
		_verify(_state().level == 4, "face selector expanded")
		probe.shot("gallery-numbered")
		await _click(Vector2(162, 734))
		_verify(_state().id == "portrait:ai_01j", "click third same-name face")
		await _click(Vector2(211, 385))
		probe.main.gallery_choose("portrait:ari01")
		await probe.key(KEY_TAB)
		_verify(_state().stage.pose_pending and probe.rows[_state().id].pose_id == "ari01d", "same-name pose selected")
		probe.shot("gallery-pending")
		await probe.key(KEY_TAB)
		_verify(_state().id == "portrait:ari01" and not _state().stage.pose_pending, "cancel same-name pose")
		probe.main.gallery_choose("portrait:asu02")
		await probe.key(KEY_C)
		_verify(probe.rows[_state().id].camera == "近景" and _state().stage.pose_pending, "close camera")
		await probe.key(KEY_C)
		_verify(probe.rows[_state().id].camera == "特写", "detail camera")
		await probe.key(KEY_C)
		_verify(probe.rows[_state().id].camera == "标准", "standard camera")
		await probe.key(KEY_E)
		_verify(probe.rows[_state().id].outfit != "校服", "next outfit")
		await probe.key(KEY_Q)
		_verify(probe.rows[_state().id].outfit == "校服", "previous outfit")
	probe.main.gallery_choose("portrait:ai_01")
	_verify(_state().audio.character_id == "ai", "other actor")
	probe.main.gallery_choose("portrait:asu02")
	_verify(_state().stage.id == "portrait:asu02" and _state().audio.character_id == "asu", "speaker returns")
	await probe.key(KEY_TAB)
	_verify(_state().stage.pose_pending, "Tab requests a new pose")
	probe.main.gallery_choose("portrait:asu02")
	_verify(not _state().stage.pose_pending, "cancel pending pose")
	probe.main.gallery_choose("portrait:asu02j")
	for i in 9:
		await probe.key(KEY_PERIOD, 1)
		var s := _state()
		_steps.append([i + 1, s.stage.id, s.stage.pose_wait, s.audio.elapsed])
		var expected := "portrait:asu02" if i < 8 else "portrait:asu02j"
		_verify(s.stage.id == expected and s.stage.pose_pending == (i < 8), "single step %d" % (i + 1))
		_verify(not s.audio.playing and absf(s.audio.elapsed - (i + 1) / 60.0) < 0.00001, "silent timing %d" % (i + 1))
	await probe.key(KEY_V)
	_verify(not _state().voice and _state().stage.mouth == 0.0, "voice disabled")
	await probe.key(KEY_V)
	_verify(_state().voice and not _state().audio.playing, "paused re-arm")
	await probe.key(KEY_R)
	_verify(not _state().paused and _state().audio.playing, "replay resumes")
	await probe.key(KEY_H)
	await probe.key(KEY_F2)
	_verify(_state().full and _state().original, "full original")
	probe.shot("gallery-original")
	await probe.key(KEY_F2)
	await _click(Vector2(720, 410))
	_verify(not _state().full, "mouse restores controls")
	await _click(Vector2(813, 1010))
	_verify(_state().paused, "click pause")
	await probe.key(KEY_V)
	await probe.key(KEY_A)
	_verify(_state().auto and not _state().paused, "continuous play")
	var original_id: String = _state().id
	for i in 275:
		await probe._frames()
		if _state().id != original_id:
			break
	_verify(_state().id != original_id, "advance through filtered rows")
	await probe.key(KEY_A)
	await probe.key(KEY_V)
	await _click(Vector2(630, 55))
	_verify(_state().get("tab") == "cg" and not _state().audio.get("playing", false), "CG entry and silence")
	if _state().get("tab") != "cg":
		return _result()
	if probe.rows.get("cg:asu20", {}).get("alias_ids", []).has("cg:e_asu20"):
		_verify(probe.main.gallery_choose("cg:e_asu20") and _state().id == "cg:asu20", "admitted alternate ID")
		await probe.key(KEY_F)
		await _type("e_asu20")
		_verify(_state().query == "e_asu20" and _state().results == 1, "alternate ID search uses one entry")
		await probe.key(KEY_ENTER)
		_verify(_state().id == "cg:asu20", "alias leads to primary event")
		await probe.key(KEY_F)
		await probe.key(KEY_BACKSPACE)
		await probe.key(KEY_ESCAPE)
	_verify(probe.main.gallery_choose("cg:asu21"), "known event")
	await probe.key(KEY_RIGHT)
	# Fixed-60 simulation can render hundreds of frames during one real image
	# decode. The latest request has to be visible before the assertion.
	var deadline := Time.get_ticks_msec() + 3500
	while Time.get_ticks_msec() < deadline and not _state().stage.get("ready"):
		OS.delay_msec(1)
		await probe._frames()
	_verify(_state().stage.get("ready", false) and _state().stage.get("id") == _state().id and _state().id != "cg:asu21", "event variant")
	probe.shot("gallery-cg")
	await _cg_people()
	await _click(Vector2(860, 54))
	_verify(_state().get("tab") == "unlocks", "mouse opens simulation")
	probe.main.gallery_command("none")
	await _click(Vector2(1070, 886))
	_verify(_state().get("tab") == "unlocks", "locked scene blocked in simulation")
	await _click(Vector2(235, 692))
	_verify(_state().get("unlocked", []) == ["kob28a", "kob27", "tl2_bg1"], "click Kobato")
	await probe.key(KEY_G)
	deadline = Time.get_ticks_msec() + 3500
	while Time.get_ticks_msec() < deadline:
		await probe._frames()
		if probe.main.probe_state().scene_id == "tl2_bg1" and not probe.main.probe_state().transition:
			break
		OS.delay_msec(1)
	_verify(_state().is_empty() and probe.main.probe_state().scene_id == "tl2_bg1" and not probe.main.probe_state().transition, "open unlocked title")
	await probe.key(KEY_U)
	_verify(_state().get("unlocked", []).size() == 3, "in-process progress")
	probe.main.gallery_command("none")
	await probe.key(KEY_ESCAPE)
	_verify(_state().is_empty(), "back to title")
	return _result()
