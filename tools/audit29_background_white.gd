extends SceneTree
## Execute real chapter bookmark actions, including the old fallback dispatch.
## These observations end before any age intermission. No profile or save I/O.
const Paths := preload("res://formal/data_paths.gd")
const Session := preload("res://formal/session.gd")
const Host := preload("res://formal/presentation.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Effect := preload("res://formal/ot_effect_reference_context.gd")
const Audio := preload("res://formal/ot_audio_reference_context.gd")
const Settings := preload("res://formal/main_opening_player_settings.gd")
const Age := preload("res://formal/age_rating.gd")
const Legacy := preload("res://formal/ot_legacy_background.gd")
# Expected actor keys belong to the visible page. Calls are from the source,
# independent of the legacy fallback table.
const TESTS := {
	"s01_13c1.sob": {"bg":"bg36a", "site":3964, "use":14422, "writes":[9],
		"lines":{96:"miy01m",98:"miy01m",104:"miy01j",110:"miy01k",114:"miy01e",125:"miy01e",138:"miy01e"}},
	"s01_08d4.sob": {"bg":"bg58b", "site":3628, "use":10456, "writes":[18],
		"lines":{151:"miy04g",153:"miy04g",157:"miy04b",503:"miy04l",515:""}},
	"s01_04n.sob": {"bg":"bg73", "site":1012, "use":7680, "writes":[14],
		"lines":{120:"",122:"",124:"",129:""}},
	"s03_21a.sob": {"bg":"bg25", "site":26520, "use":43656, "writes":[101,102,103,104],
		"lines":{959:"nar04e",961:"nar04e"}},
	"s04_06l.sob": {"bg":"bg02", "site":4324, "use":50883, "writes":[25],
		"lines":{112:"",114:""}},
}
var session = Session.new()
var host = Host.new()
var menu = Menu.new()
var rating = Age.new()
var sound = Audio.new()
var effects = Effect.new()
var settings = Settings.reference_audio(ConfigFile.new(), false)
var cursor := ""


func _initialize() -> void:
	call_deferred("_run")


func _context() -> Dictionary:
	var context: Dictionary = sound.sample(session.reference_audio_words(), false)
	context.effects_reference = effects.sample(false, true)
	Settings.append_audio(context, context.effects_reference, settings)
	return context


func _preflight(marker, pin, flags):
	return host.whole_upgrade_preflight(marker, pin, flags, effects.sample(false, true))


func _run() -> void:
	Engine.time_scale = 4.0
	root.add_child(host)
	host.size = Vector2(1280,960)
	var ui := Control.new()
	root.add_child(ui)
	var plate := Control.new()
	var label := RichTextLabel.new()
	var content := Control.new()
	for child in [plate, label, content]:
		ui.add_child(child)
	host.bind_source_textbox(ui, plate, label, content)
	if not session._prepare() or not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")) \
			or not host.configure(Paths.root()) or not rating.configure(Paths.root()):
		push_error("Cannot configure chapter, media or rating data")
		quit(1)
		return
	effects.configure(Effect.defaults())
	session.set_whole_upgrade_preflight(_preflight)
	session.set_reference_audio_configured(sound.configure(settings))
	session.set_reference_audio_preflight(host.reference_audio_preflight.bind(true))
	session.set_age_rating(rating, true)
	host._stage.all_ages = true
	var failures := 0
	for scene: String in TESTS:
		if not await _check(scene, TESTS[scene]):
			printerr("FAIL ", scene, " at ", cursor)
			failures += 1
		else:
			print("PASS ", scene, " lines=",TESTS[scene].lines.size(), " guarded=",TESTS[scene].writes.size())
		host.clear_presentation()
	host.free()
	ui.free()
	print("Checked ", TESTS.size(), " chapters, failures=", failures)
	quit(0 if failures == 0 else 1)


func _check(scene: String, test: Dictionary) -> bool:
	cursor = "restore"
	var id := "OT:" + scene
	var directory = menu._directory
	var ticket: Dictionary = menu._bookmarks.resolve(id, directory.chapters[id], directory.picture_sources.get(id, ""))
	if not ticket.has("bookmark"):
		return false
	var mark: Dictionary = ticket.bookmark
	var guard: Dictionary = host.prepare_source_picture_bookmark(mark.runtime, mark.presentation)
	var event: Dictionary = session.restore(mark.runtime, true)
	if not guard.has("presentation") or event.get("kind") != "line":
		return false
	var ref: Dictionary = event.reference.merged({"epoch":event.epoch, "visit_id":event.visit_id})
	if not host.restore(guard.presentation, false, {}, ref):
		return false
	if mark.presentation.stage.has("ot_approx_stage"):
		session.resume_bookmarked_line(mark.runtime, host.resume_bookmarked_line_stage, true)
	var pending := {}
	for n: int in test.writes:
		pending["g08:ot_%s:stage[%d]" % [scene.trim_suffix(".sob"), n]] = true
	var remaining := {}
	for n: int in test.lines:
		remaining["line-%d" % n] = test.lines[n]
	for _step in 2000:
		cursor = event.get("step", event.get("kind","?"))
		if event.get("kind") == "line":
			if event.scene != scene or not rating.protected_interval(event.reference).is_empty():
				return false
			if remaining.has(cursor):
				var page := test
				if scene == "s01_08d4.sob" and cursor == "line-515":
					page = {"bg":"bg41", "site":22272, "use":10555}
				if not await _page(scene, page, remaining[cursor]):
					return false
				remaining.erase(cursor)
				if remaining.is_empty():
					return pending.is_empty()
			event = session.advance({}, true)
			continue
		if event.get("kind") != "action":
			return false
		var action: Dictionary = event.action
		cursor = action.id
		var loc: Dictionary = event.reference.merged({"epoch":event.epoch, "visit_id":event.visit_id})
		if pending.has(cursor) and not _bound(loc, action):
			cursor += " provenance"
			return false
		var result: Dictionary = await host._execute(loc, action, _context)
		if not result.get("ok"):
			return false
		if pending.has(cursor):
			print("WRITE ", cursor, " ", result.status)
			if result.status != "ot_stage_carry_retained":
				return false
			pending.erase(cursor)
		event = session.complete(event.token, result)
	return false


func _page(scene: String, test: Dictionary, pose: String) -> bool:
	var stage = host._stage
	for _frame in 180:
		if not stage._ot_approx_host.transition.is_active():
			break
		await process_frame
	var asset: Dictionary = stage._background_data.get("asset", {})
	var req: Dictionary = asset.get("image_selection_request", {})
	var actors := []
	for layer in stage._sprite_data.values():
		actors.append(layer.get("asset", {}).get("asset_key", ""))
	print("PAGE ", scene, " ", cursor, " ", req, " ", actors, " fade=", stage._fade.color.a,
		" visible=", stage._background.visible, " active=", stage._ot_approx_host.transition.is_active())
	var wanted := "OT:PIC.LPK/%s.elg" % test.bg
	return Legacy.Transition._same(req, {"source":"OT","scene":scene,"site":test.site,"use_id":test.use,"asset_key":wanted,"role":"background"}) \
		and stage._background.texture != null and stage._background.visible and stage._fade.color.a <= 0.001 \
		and not stage._ot_approx_host.transition.is_active() \
		and actors == ([] if pose.is_empty() else ["OT:CHR.LPK/%s.elg" % pose])


func _bound(loc: Dictionary, action: Dictionary) -> bool:
	var stage = host._stage
	var row: Dictionary = host._catalog.find(loc, action.media, "image", false) if action.has("media") else {}
	var changed := action.duplicate(true)
	if changed.has("media"):
		changed.args.asset_size[0] += 1
		if Legacy.keep_source_page(loc, action, {}, stage) or Legacy.keep_source_page(loc,
				action.merged({"media":{"product_asset":"legacy_game:story_assets/bg__bg_black.jpg"}}, true), row, stage):
			return false
	else:
		changed.args.phase_ms[0] += 1
	var other := {"visit_id":"wrong-visit"}
	return Legacy.keep_source_page(loc, action, row, stage) \
		and not Legacy.keep_source_page(loc, changed, row, stage) \
		and not Legacy.keep_source_page(loc.merged(other,true), action.merged(other,true), row, stage) \
		and not Legacy.keep_source_page(loc.merged({"step":"other"},true), action, row, stage) \
		and not Legacy.keep_source_page(loc, action.merged({"native_dispatched":true},true), row, stage) \
		and not Legacy.keep_source_page(loc, action.merged({"ot_recall_visit":{}},true), row, stage) \
		and not Legacy._owns_page(stage, loc.scene, loc.visit_id, Legacy.PAGES[loc.scene].merged({"site":-1},true))
