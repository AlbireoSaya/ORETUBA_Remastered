extends SceneTree
## Play real chapter bookmarks and one in-memory gallery visit through the
## next original transition. Full formal data including audio is required.
const Paths := preload("res://formal/data_paths.gd")
const Session := preload("res://formal/session.gd")
const Host := preload("res://formal/presentation.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Effect := preload("res://formal/ot_effect_reference_context.gd")
const Audio := preload("res://formal/ot_audio_reference_context.gd")
const Settings := preload("res://formal/main_opening_player_settings.gd")
const Age := preload("res://formal/age_rating.gd")
const Legacy := preload("res://formal/ot_legacy_background.gd")
const ReplaySlots := preload("res://formal/ot_gallery_replay_table.gd")
const CASES := {
	"s01_15b.sob": {"actions":[18,19], "first":174, "lines":1, "site":6064, "next":8252},
	"s03_12a.sob": {"actions":[98,99], "first":634, "lines":1, "site":24664, "next":27952},
	"s03_21c.sob": {"actions":[5,6], "first":218, "lines":1, "site":9876, "next":10776},
	"s04_03d.sob": {"actions":[60], "first":721, "lines":1, "site":30540, "next":31864},
	"s04_25b.sob": {"actions":[37], "first":397, "lines":34, "site":15604, "next":21712},
	"s04_27a.sob": {"actions":[36,37], "first":443, "lines":1, "site":18716, "next":20312},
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
	host.size = Vector2(1440,1080)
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
	session.set_age_rating(rating, false)
	if not await _check_replay():
		push_error("Legacy background regression in s04_25b replay at " + cursor)
		quit(1)
		return
	print("PASS s04_25b.sob gallery lines=34 retained=1")
	session.abandon_ot_replay_projection()
	session.load_profile({})
	host.clear_presentation()
	for scene: String in CASES:
		if not await _check(scene, CASES[scene]):
			push_error("Legacy background regression in %s at %s" % [scene, cursor])
			quit(1)
			return
		print("PASS ", scene, " lines=", CASES[scene].lines, " retained=", CASES[scene].actions.size())
	host.free()
	ui.free()
	print("PASS legacy backgrounds: 6 chapters, 10 inserts, 39 lines + 1 replay, 34 lines")
	quit(0)


func _check_replay() -> bool:
	cursor = "gallery"
	var slot: Dictionary = {}
	for candidate: Dictionary in ReplaySlots.TABLE:
		if candidate.scene == "s04_25b.sob":
			slot = candidate
	if slot.is_empty() or slot.page != 0 or slot.index != 11 or slot.H699_action != 30:
		return false
	# This fresh Session never opens the player's profile or a save file.
	var gallery: Dictionary = session.open_ot_replay_gallery(0, 7, true)
	if gallery.get("kind") != "gallery" or session.select_ot_replay(11, 7, 30, gallery.token) != gallery:
		return false
	session.load_profile({"ot_flags":{str(slot.G_flag):1}})
	gallery = session.open_ot_replay_gallery(0, 7, true)
	if gallery.get("kind") != "gallery":
		return false
	session.set_age_rating(rating, true)
	var denied: Dictionary = session.select_ot_replay(11, 7, 30, gallery.token)
	session.set_age_rating(rating, false)
	if denied != gallery or session.select_ot_replay(11, 7, 30, "stale") != gallery:
		return false
	var event: Dictionary = session.select_ot_replay(11, 7, 30, gallery.token)
	if event.get("scene") != slot.scene or event.get("kind") != "action":
		return false
	return await _play(slot.scene, CASES[slot.scene], event, true)


func _check(scene: String, test: Dictionary) -> bool:
	cursor = "restore"
	var id := "OT:" + scene
	var directory = menu._directory
	var ticket: Dictionary = menu._bookmarks.resolve(id, directory.chapters[id], directory.picture_sources.get(id, ""))
	if not ticket.has("bookmark") or rating.chapter_locked(id) != (scene == "s04_25b.sob"):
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
	return await _play(scene, test, event, false)


func _play(scene: String, test: Dictionary, event: Dictionary, replay: bool) -> bool:
	var stage = host._stage
	var pending: Array = []
	for index: int in test.actions:
		pending.append("g08:ot_%s:stage[%d]" % [scene.trim_suffix(".sob"), index])
	var checked := 0
	var white_seen := false
	for _step in 1400:
		cursor = event.get("step", event.get("kind", "unknown"))
		if event.get("kind") == "line":
			if event.scene != scene:
				return false
			if pending.is_empty() and checked < test.lines:
				if cursor != "line-%d" % (test.first + 2 * checked):
					return false
				# Rapid advance may still be presenting the incoming page.
				for _frame in 180:
					if not stage._ot_approx_host.transition.is_active():
						break
					await process_frame
				var asset: Dictionary = stage._background_data.get("asset", {})
				var call: Dictionary = asset.get("image_selection_request", {})
				if call.get("scene") != scene or call.get("site") != test.site or stage._background.texture == null \
						or not stage._background.visible or stage._fade.color.a > 0.001 or stage._ot_approx_host.transition.is_active():
					return false
				if scene == "s04_25b.sob" and rating.protected_interval(event.reference).is_empty():
					return false
				checked += 1
			event = session.advance({}, true)
			continue
		if event.get("kind") != "action":
			return false
		var action: Dictionary = event.action
		cursor = action.id
		var loc: Dictionary = event.reference.merged({"epoch":event.epoch, "visit_id":event.visit_id})
		var selected: bool = not pending.is_empty() and pending.front() == cursor
		if selected and (action.has("ot_recall_visit") != replay or not _negative_checks(loc, action)):
			return false
		var result: Dictionary = await host._execute(loc, action, _context)
		if not result.get("ok"):
			return false
		event = session.complete(event.token, result)
		if selected:
			if result.get("status") != "ot_stage_carry_retained":
				return false
			pending.pop_front()
		var current: Dictionary = stage._background_data.get("asset", {})
		if cursor == "ot-approx:s04_27a.sob:20116":
			white_seen = current.get("solid_color") == 0xffffff
		if cursor == "ot-approx:%s:%d" % [scene, test.next]:
			if not pending.is_empty() or checked != test.lines or stage._background.texture == null:
				return false
			if scene == "s04_25b.sob":
				return current.get("image_selection_request", {}).get("site") == 21660
			return current.get("solid_color") == 0 and (scene != "s04_27a.sob" or white_seen)
	return false


func _negative_checks(loc: Dictionary, action: Dictionary) -> bool:
	var stage = host._stage
	var row: Dictionary = host._catalog.find(loc, action.media, "image", false) if action.has("media") else {}
	var other := {"visit_id":"other"}
	if Legacy.keep_source_page(loc.merged(other, true), action.merged(other, true), row, stage) \
			or Legacy.keep_source_page(loc, action.merged({"ot_recall_visit":{}}, true), row, stage) \
			or Legacy.keep_source_page(loc, action.merged({"args":{}}, true), row, stage) \
			or Legacy.keep_source_page(loc, action.merged({"id":"different"}, true), row, stage) \
			or Legacy.keep_source_page(loc.merged({"step":"different"}, true), action, row, stage):
		return false
	if action.has("media") and Legacy.keep_source_page(loc, action, {}, stage):
		return false
	if action.has("ot_recall_visit"):
		for invalid: Dictionary in [{"selection":29}, {"visit_id":"wrong"}, {"epoch":"stale"}, {"G892":0},
				{"source_sha256":"other"}, {"scene_sha256":"other"}, {"prefix":"unexpected"}]:
			var altered: Dictionary = action.ot_recall_visit.merged(invalid, true)
			if Legacy.keep_source_page(loc, action.merged({"ot_recall_visit":altered}, true), row, stage):
				return false
	var wrong_site: Dictionary = Legacy.PAGES[loc.scene].merged({"site":-1}, true)
	if Legacy._owns_page(stage, loc.scene, loc.visit_id, wrong_site):
		return false
	# Probe just the display policy. No protected image is requested or loaded here.
	stage.all_ages = true
	var retained := Legacy.keep_source_page(loc, action, row, stage)
	stage.all_ages = false
	return retained == rating.protected_interval(loc).is_empty()
