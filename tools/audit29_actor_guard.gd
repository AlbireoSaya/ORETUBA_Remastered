extends SceneTree
## Run the released chapter loads in cleared mode, headless and with Dummy
## audio. No recording, synthetic stage writes or saved-profile changes.
const Paths := preload("res://formal/data_paths.gd")
const Session := preload("res://formal/session.gd")
const Host := preload("res://formal/presentation.gd")
const Stage := preload("res://formal/presentation_stage.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Effects := preload("res://formal/ot_effect_reference_context.gd")
const Audio := preload("res://formal/ot_audio_reference_context.gd")
const Settings := preload("res://formal/main_opening_player_settings.gd")
const Age := preload("res://formal/age_rating.gd")
const Transition := preload("res://formal/ot_approx_transition_adapter.gd")
const Guard := preload("res://formal/ot_legacy_actor_guard.gd")
const STOP := {
	"s04_19b.sob":"line-386", "s02_09a.sob":"line-662", "s03_17a.sob":"line-488",
	"s01_02b.sob":"line-438", "s01_02c.sob":"line-290", "s03_19a.sob":"line-202", "s01_04i.sob":"line-278",
	"s04_22b.sob":"line-146", "s04_06l.sob":"line-82",
	"s03_21a.sob":"line-959", "s03_22a.sob":"line-241",
	"s01_04g.sob":"line-106", "s03_03a.sob":"line-210",
	"s01_02e.sob":"line-235",
	"s03_06e1.sob":"line-841", "s03_06e2.sob":"line-891",
	"s03_12b.sob":"line-128", "s03_14d.sob":"line-1002",
	"s04_03a.sob":"line-506", "s04_05a.sob":"line-505",
}
# Values are original 800 x 600 positions after dialogue has settled.
# Include genuine movements in s01_02b and s01_04i and the next poses after
# each stale move. These must not inherit the old 1920 x 1080 coordinates.
const HELD := {
	"s04_19b.sob":{"line-384":["2","ban01a",415,5], "line-386":["2","ban01a",415,5]},
	"s01_02b.sob":{"line-429":["0","asu08h",97,59], "line-438":["0","asu08f",172,59]},
	"s01_04i.sob":{"line-167":["1","mas01b",179,19], "line-175":["1","mas01",-21,19],
		"line-204":["0","asu02i",372,59], "line-210":["0","asu02i",422,59], "line-222":["0","asu02j",172,59]},
	"s01_02c.sob":{"line-205":["0","asu05e",201,35], "line-207":["0","asu05e",201,35],
		"line-222":["0","asu05h",201,35], "line-286":["0","asu05c",201,35]},
	"s03_17a.sob":{"line-219":["0","nar06d",199,66], "line-221":["0","nar06d",199,66],
		"line-327":["0","nar06m",199,66], "line-329":["0","nar06m",199,66],
		"line-335":["0","nar06i",199,66], "line-387":["0","nar06h",199,66], "line-389":["0","nar06h",199,66],
		"line-397":["0","nar06h",199,66], "line-403":["0","nar06d",199,66]},
	"s03_19a.sob":{"line-191":["0","nar06h",199,66], "line-193":["0","nar06h",199,66], "line-202":["0","nar06c",199,66]},
}
var session := Session.new()
var host := Host.new()
var menu := Menu.new()
var fx := Effects.new()
var sound := Audio.new()
var settings := Settings.reference_audio(ConfigFile.new(), false)
var age := Age.new()
var seen := {}
var checked_loads := {}
var held := {}
var repeated := {}
var loop


func _initialize() -> void:
	call_deferred("_start")


func _start() -> void:
	var good := await run(self)
	quit(0 if good else 1)


func _context() -> Dictionary:
	var ctx := sound.sample(session.reference_audio_words(), false)
	var effects := fx.sample(false, true)
	ctx["effects_reference"] = effects
	Settings.append_audio(ctx, effects, settings)
	return ctx


func _preflight(marker: Dictionary, pin: Dictionary, flags: Dictionary) -> Dictionary:
	return host.whole_upgrade_preflight(marker, pin, flags, fx.sample(false, true))


func run(tree) -> bool:
	if DisplayServer.get_name() != "headless" or AudioServer.get_driver_name() != "Dummy" \
			or not Engine.get_write_movie_path().is_empty():
		return false
	loop = tree
	loop.root.add_child(host)
	Engine.time_scale = 24.0
	host.size = Vector2(1440,1080)
	var ui := Control.new()
	var plate := Control.new()
	var text := RichTextLabel.new()
	var content := Control.new()
	loop.root.add_child(ui)
	ui.add_child(plate)
	ui.add_child(text)
	ui.add_child(content)
	host.bind_source_textbox(ui, plate, text, content)
	var good := session._prepare() and menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")) \
			and host.configure(Paths.root()) and age.configure(Paths.root())
	fx.configure(Effects.defaults())
	session.set_whole_upgrade_preflight(_preflight)
	session.set_reference_audio_configured(sound.configure(settings))
	session.set_reference_audio_preflight(host.reference_audio_preflight.bind(true))
	session.set_age_rating(age, true)
	host._stage.all_ages = true
	for scene: String in STOP:
		if not good or not await _chapter(scene):
			printerr("FAIL ", scene)
			good = false
			break
		if HELD.has(scene) and not await _chapter(scene, true):
			printerr("FAIL held ", scene)
			good = false
			break
	host.queue_free()
	await loop.process_frame
	ui.free()
	preload("res://formal/presentation_catalog.gd").FastArt.release()
	print("Checked OT pages ", seen.size(), " writes, ", checked_loads.size(), " loads, ",
		repeated.size(), " repeated writes, ", held.size(), " settled positions")
	return good and seen.size() == 56 and seen.size() == Guard.CALLS.size() and checked_loads.size() == STOP.size() - 1 \
			and held.size() == 25 and repeated.size() == 14


func _position(scene: String, step: String, expected: Array) -> bool:
	var stage = host._stage
	var layer: Dictionary = stage._sprite_data.get(expected[0], {})
	var node: TextureRect = stage._sprite_nodes.get(expected[0])
	var rect: Array = layer.get("rect", [])
	if stage._ot_approx_host == null or not stage._ot_approx_host.active() or rect.size() != 4 \
			or not is_instance_valid(node) or not node.is_visible_in_tree() or node.texture == null \
			or layer.get("asset",{}).get("asset_key") != "OT:CHR.LPK/%s.elg" % expected[1] \
			or not Transition._same(layer.get("canvas"), [800,600]) or absf(rect[0] - expected[2]) > 0.001 or absf(rect[1] - expected[3]) > 0.001:
		printerr("Position ", scene, " ", step, " ", rect, " ", layer.get("asset",{}).get("asset_key"), " expected ", expected)
		return false
	held[scene + step] = true
	return true


func _chapter(scene: String, settle := false) -> bool:
	var id := "OT:" + scene
	var mark: Dictionary = menu.selection(id, null, {}).bookmark
	var guard: Dictionary = host.prepare_source_picture_bookmark(mark.runtime, mark.presentation)
	var event: Dictionary = session.restore(mark.runtime, true)
	var ref: Dictionary = event.get("reference", {}).merged({"epoch":event.get("epoch"), "visit_id":event.get("visit_id")})
	if event.kind != "line" or not guard.has("presentation") or not host.restore(guard.presentation, false, {}, ref):
		return false
	if mark.presentation.stage.has("ot_approx_stage"):
		session.resume_bookmarked_line(mark.runtime, host.resume_bookmarked_line_stage, true)
	for i in 3800:
		if event.kind == "line":
			if event.get("scene") != scene:
				return false
			# Include consecutive fast advances and held dialogue.
			if settle and HELD[scene].has(event.step):
				for tick in 8:
					await loop.process_frame
				# Finish any page whose presentation waits for dialogue return.
				var owner = host._stage._ot_approx_host
				if owner == null or not owner.active() or not owner._settle_transition():
					printerr("Return ", scene, " ", event.step)
					return false
				if not _position(scene, event.step, HELD[scene][event.step]):
					return false
			elif i % 4 == 0:
				await loop.process_frame
			if event.step == STOP[scene]:
				return true
			event = session.advance({}, true)
		elif event.kind == "age_intermission":
			if scene != "s02_09a.sob" or event.step != "line-49" or not event.can_continue or not event.carry_safe_stage:
				return false
			var saved: Dictionary = host.snapshot()
			if age.presentation_locked(saved) or saved.get("stage",{}).is_empty():
				return false
			var bgm: Dictionary = saved.get("sounds",{}).get("bgm",{})
			var safe := {"stage":saved.stage.duplicate(true),"sounds":{"bgm":bgm} if not bgm.is_empty() else {},
				"voice":"","bgm_successor":saved.get("bgm_successor","")}
			host.clear_presentation()
			event = session.confirm_age_intermission(event.token)
			if event.kind != "action" or event.step != "g08:ot_s02_09a:stage[7]":
				return false
			var where: Dictionary = event.reference.merged({"epoch":event.epoch,"visit_id":event.visit_id})
			if not host.restore(safe,false,{},where):
				return false
		elif event.kind == "action":
			var action: Dictionary = event.action
			var loc: Dictionary = event.reference.merged({"epoch":event.epoch, "visit_id":event.visit_id})
			var target := Guard.CALLS.has(action.id)
			var snapshot := {}
			if target:
				snapshot = host._stage.snapshot()
				if seen.has(action.id) != settle or not _checks(loc, action, snapshot, settle):
					printerr("Guard rejected ", action.id)
					return false
			var result: Dictionary = await host._execute(loc, action, _context)
			if not result.get("ok") or target != (result.status == "ot_retained_original_actor_page"):
				printerr("Dispatch ", action.id, " ", result.get("status"))
				return false
			if target:
				if var_to_bytes(snapshot) != var_to_bytes(host._stage.snapshot()):
					return false
				if settle:
					repeated[action.id] = true
				seen[action.id] = true
			event = session.complete(event.token, result)
		else:
			return false
	return false


func _checks(loc: Dictionary, action: Dictionary, saved: Dictionary, settle: bool) -> bool:
	var stage = host._stage
	var catalog = host._catalog
	var changed := action.duplicate(true)
	changed.args.slot = 55
	for rogue: Dictionary in [changed, action.merged({"native_dispatched":true}, true),
			action.merged({"visit_id":"other"}, true), action.merged({"epoch":"other"}, true),
			action.merged({"ot_recall_visit":{}}, true), action.merged({"actions":[]}, true)]:
		if Guard.retain(loc, rogue, stage, catalog):
			return false
	if action.command == "stage.sprite_move":
		changed = action.duplicate(true)
		changed.args.position[1] += 1
		if Guard.retain(loc, changed, stage, catalog):
			return false
		changed = action.duplicate(true)
		changed.args.duration_ms += 1
		if Guard.retain(loc, changed, stage, catalog):
			return false
		var foreign := loc.merged({"visit_id":"other"}, true)
		if Guard.retain(foreign, action.merged({"visit_id":"other"}, true), stage, catalog):
			return false
	for source: String in ["OTA","OTR","OTV","Prelude","NP"]:
		if Guard.retain(loc.merged({"source":source}, true), action, stage, catalog):
			return false
	if not Guard.retain(loc, action, stage, catalog):
		_diagnose(stage, loc, action, "active")
		return false
	if checked_loads.has(loc.scene) and action.command != "stage.sprite_move" and not settle:
		return true
	var copy := Stage.new()
	loop.root.add_child(copy)
	copy.size = stage.size
	copy.all_ages = true
	copy.restore(saved, catalog, loc)
	var ok := Guard.retain(loc, action, copy, catalog)
	# A mid-transition save can explicitly degrade to the old physical
	# frame. Refuse that page. The held run must then pass a genuine
	# save/load of the new BAN01A page at the same instruction.
	if not settle and action.id == "g08:ot_s04_19b:stage[75]" and stage._ot_approx_host.transition.is_active() \
			and not copy._ot_approx_host.transition.is_active() \
			and "unresolved_approx_transition_snapshot_retains_visible_stage" in copy._ot_approx_host.approximation_notes \
			and copy._sprite_data.get("2",{}).get("asset",{}).get("asset_key") == "OT:CHR.LPK/ban01b.elg":
		copy.free()
		print("Rejected retired BAN01B page ", not ok)
		return not ok
	if not ok:
		_diagnose(copy, loc, action, "loaded")
	if ok and not copy._ot_approx_host.transition.is_active():
		var layer: Dictionary = copy._background_data
		var node: TextureRect = copy._background
		if not copy._sprite_nodes.is_empty():
			var slot: String = copy._sprite_nodes.keys()[0]
			node = copy._sprite_nodes[slot]
			layer = copy._sprite_data[slot]
			var left: float = layer.rect[0]
			layer.rect[0] = left + 0.01
			ok = not Guard.retain(loc, action, copy, catalog)
			layer.rect[0] = left
		node.hide()
		ok = ok and not Guard.retain(loc, action, copy, catalog)
		node.show()
		var asset: Dictionary = layer.asset.duplicate(true)
		asset.image_selection_request.site += 4
		layer.asset = asset
		ok = ok and not Guard.retain(loc, action, copy, catalog)
	copy.free()
	if ok:
		checked_loads[loc.scene] = true
	else:
		printerr("Restore or altered page ", action.id)
	return ok


func _diagnose(stage, loc: Dictionary, action: Dictionary, label: String) -> void:
	var live = stage._ot_approx_host
	print(label, " ", action.id, " visit ",loc.visit_id, " stage ",stage._ot_visual_scope," host ",live.scope,
		" active ",live.active()," transition ",live.transition.is_active(), " layers ",stage._sprite_data.keys())
	var pins: Dictionary = Guard.PAGES[Guard.CALLS[action.id][0]]
	for key: String in pins:
		var layer: Dictionary = stage._sprite_data.get(key,{})
		var node: TextureRect = stage._sprite_nodes.get(key)
		print("slot ",key, " match ",Guard._matching_layer(loc.scene,layer,pins[key]), " rect ",layer.get("rect"),
			" z ",layer.get("z"), " req ",layer.get("asset",{}).get("image_selection_request"),
			" visible ",node != null and node.is_visible_in_tree(), " global ",node.get_global_rect() if node != null else null,
			" viewport ",stage.get_global_rect())
