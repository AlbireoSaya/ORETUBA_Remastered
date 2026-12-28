extends SceneTree
## Headless regression for the second choice after s03_03i +40988.
## Run like test_ot_background.gd with matching beta1 runtime inputs.
const Paths := preload("res://formal/data_paths.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Repair := preload("res://formal/chapter_entry/ot_background.gd")
const Portraits := preload("res://formal/chapter_entry/dup26.gd")
const Session := preload("res://formal/session.gd")
const Host := preload("res://formal/presentation.gd")
const Effects := preload("res://formal/ot_effect_reference_context.gd")
const Audio := preload("res://formal/ot_audio_reference_context.gd")
const Settings := preload("res://formal/main_opening_player_settings.gd")
const Age := preload("res://formal/age_rating.gd")
const ID := "OT:s03_03j2.sob"
const STREET := "OT:PIC.LPK/bg16b.elg"
const LINES := [13, 17, 19, 21, 25, 27, 29, 33, 35, 39, 41, 45, 47, 51, 53, 57,
	59, 61, 63, 67, 71, 75, 77, 81, 83, 96, 99, 103]

var menu := Menu.new()
var session := Session.new()
var host := Host.new()
var effects := Effects.new()
var audio := Audio.new()
var settings := Settings.reference_audio(ConfigFile.new(), false)
var rating := Age.new()


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	if DisplayServer.get_name() != "headless" or AudioServer.get_driver_name() != "Dummy" \
			or not Engine.get_write_movie_path().is_empty():
		printerr("Run this check headless with Dummy audio and no recording.")
		quit(1)
		return
	root.add_child(host)
	host.size = Vector2(1440, 1080)
	var ui := Control.new()
	root.add_child(ui)
	var plate := Control.new()
	var text := RichTextLabel.new()
	var content := Control.new()
	ui.add_child(plate)
	ui.add_child(text)
	ui.add_child(content)
	host.bind_source_textbox(ui, plate, text, content)
	var ready := session._prepare() and menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")) \
			and host.configure(Paths.root()) and rating.configure(Paths.root())
	var passed := false
	if ready and _guards():
		effects.configure(Effects.defaults())
		session.set_whole_upgrade_preflight(_preflight)
		session.set_reference_audio_configured(audio.configure(settings))
		session.set_reference_audio_preflight(host.reference_audio_preflight.bind(true))
		session.set_age_rating(rating, true)
		passed = await _chapter()
	host.free()
	ui.free()
	if passed:
		print("PASS ", ID, " guards, ", LINES.size(), " lines, BG16B retained and one Naru")
	else:
		printerr("FAIL ", ID, " background or portrait")
	quit(0 if passed else 1)


func _finalize() -> void:
	preload("res://formal/presentation_catalog.gd").FastArt.release()


func _context() -> Dictionary:
	var ctx := audio.sample(session.reference_audio_words(), false)
	var fx := effects.sample(false, true)
	ctx["effects_reference"] = fx
	Settings.append_audio(ctx, fx, settings)
	return ctx


func _preflight(marker: Dictionary, pin: Dictionary, flags: Dictionary) -> Dictionary:
	return host.whole_upgrade_preflight(marker, pin, flags, effects.sample(false, true))


func _guards() -> bool:
	var row: Dictionary = menu._bookmarks._entries[ID]
	var raw: Dictionary = bytes_to_var(row.data.decompress(row.size, FileAccess.COMPRESSION_ZSTD))
	if not Portraits.prepare(ID, row, raw) or raw.presentation.stage.background.asset != {"solid_color": 0}:
		return false
	for change: String in ["source", "scene", "line", "previous", "step", "edge", "864", "905",
			"pending", "not_line", "owner", "transition", "white", "image", "box", "effect"]:
		var mark := raw.duplicate(true)
		var ctx: Dictionary = mark.runtime.stage_entry_context
		var stage: Dictionary = mark.presentation.stage
		match change:
			"source": mark.runtime.reference.source = "OTR"
			"scene": mark.runtime.reference.scene = "s03_03j1.sob"
			"line": mark.runtime.reference.step = "line-17"
			"previous": ctx.previous.scene = "s03_03h.sob"
			"step": ctx.previous.step = "native-choice-40989"
			"edge": ctx.edge_id = ctx.edge_id.replace("choice_1", "choice_0")
			"864", "905": mark.runtime.state.ot.flags[change] = 1
			"pending": mark.runtime.entry_pending = true
			"not_line": mark.runtime.event.kind = "choice"
			"owner": stage.ot_stage_scope = {}
			"transition": stage.ot_approx_stage = {}
			"white": stage.background.asset.solid_color = 0xffffff
			"image": stage.background.asset = {"asset_key": STREET}
			"box": stage.background.args.rect[0] = 1
			"effect": stage.background.args.source_haze = {}
		var before := var_to_bytes(mark)
		Repair.prepare(mark)
		if var_to_bytes(mark) != before:
			printerr("Unexpected change under ", change)
			return false
	return true


func _chapter() -> bool:
	var mark: Dictionary = menu.selection(ID, null, {}).get("bookmark", {})
	if mark.is_empty():
		return false
	var guard := host.prepare_source_picture_bookmark(mark.runtime, mark.presentation)
	var event := session.restore(mark.runtime, true)
	if event.kind != "line" or not guard.has("presentation"):
		return false
	var ref: Dictionary = event.reference.merged({"epoch": event.epoch, "visit_id": event.visit_id})
	if not host.restore(guard.presentation, false, {}, ref):
		return false
	var count := 0
	for i in 300:
		if event.get("scene") != "s03_03j2.sob":
			return false
		if event.kind == "action":
			var loc: Dictionary = event.reference.merged({"epoch": event.epoch, "visit_id": event.visit_id})
			var result := await host._execute(loc, event.action, _context)
			if not result.get("ok") or (event.action.command == "ot.stage_approx" \
					and result.get("status") != "ot_stage_approx_complete"):
				printerr("Failed action ", loc.step)
				return false
			event = session.complete(event.token, result)
		elif event.kind == "line":
			if event.step != "line-%d" % LINES[count]:
				return false
			var stage = host._stage
			var view = stage._ot_approx_host
			if view != null and view.active() and not view._settle_transition():
				return false
			var bg: Dictionary = stage._background_data.get("asset", {})
			var request: Dictionary = bg.get("image_selection_request", {})
			var actor: Dictionary = stage._sprite_data.get("0", {}).get("asset", {})
			var key: String = actor.get("asset_key", "")
			print(event.step, " background=", bg.get("asset_key", bg.get("solid_color")), " slots=", stage._sprite_nodes.keys(), " key=", key)
			if bg.get("asset_key") != STREET or request.get("site") != 39048 or request.get("use_id") != 31345 \
					or request.get("scene") != "s03_03i.sob" or stage._background.texture == null \
					or stage._background.texture.get_width() < 800 or stage._fade.color.a != 0.0 \
					or stage._sprite_nodes.keys() != ["0"] or not key.begins_with("OT:CHR.LPK/nar01") \
					or not stage._sprite_nodes["0"].visible or stage._sprite_nodes["0"].texture == null:
				return false
			if event.step == "line-45" and (key != "OT:CHR.LPK/nar01i.elg" or actor.image_selection_request.site != 2292):
				return false
			count += 1
			if count == LINES.size():
				return true
			event = session.advance({}, true)
		else:
			printerr("Unexpected event ", event.kind)
			return false
	return false
