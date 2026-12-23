extends SceneTree

const PlayerScene := preload("res://formal/player.tscn")
const PictureCalls := preload("res://formal/ot_picture_calls.gd")
const FocusScene := "s01_03a.sob"
const SourceActionFile := "presentation-ot-inherited-owner-program-v1.json"
const WatchedPrelude := ["s01_02e.sob", "s01_02f2.sob"]
var player: Control
var target_entered := false
var target_left := false
var next_anchor := false
var extra_count := 0
var previous_action := ""
var target_lines := 0
var verified := {}
var accepted := {}
var missing := []
var negative_passed := 0
const SOURCE := "X:/ZCode Workspace/Galgame/临时/全年龄正式分章录制-20261211/自然前置/common-author-r01/slots/common-010/formal-saves/"
const EXPECTED_SEED := {
	"quick.a.save": "f7f3e2473761899ede918b25ee7466170dbe2ddc5a7b3442af4f12f459c7c112",
	"quick.b.save": "05aaada5f020ea1a94c2190d631a3762ea47d88d40498cc1e1fb285fa0b955b9",
}
const WATCH := [576, 616, 924, 960, 1000, 5284, 5984, 21000, 33740, 33780]


func _initialize() -> void:
	run.call_deferred()


func log_event(kind: String, data: Dictionary) -> void:
	print(JSON.stringify(data.merged({"event": kind})))


func scope() -> Dictionary:
	var presentation: Node = player._presentation
	var stage: Control = presentation._stage
	var host: Variant = stage._ot_approx_host
	var mask: Variant = stage.get_node_or_null("Black")
	return {"scope": stage._ot_visual_scope, "background": stage._background_data.get("asset", {}),
		"sprite_ids": stage._sprite_data.keys(), "black_alpha": mask.modulate.a if mask is CanvasItem else null,
		"approx_owner": host.scope if host != null else {}, "inherited_started": presentation._inherited_started,
		"handoff_previous": presentation._inherited_handoff.get("previous"),
		"whole_admitted": presentation._whole_upgrade_admitted}


func observe_state(state: Dictionary) -> void:
	var reference: Dictionary = player._reference(state)
	if reference.get("source") != "OT":
		return
	var scene: String = reference.get("scene", "")
	if scene != FocusScene:
		if target_entered and scene == "s01_03b.sob" and not target_left:
			target_left = true
			log_event("natural_target_exit", {"reference": reference, "lines": target_lines, "scope": scope()})
		return
	if not target_entered:
		target_entered = true
		log_event("natural_target_entry", {"reference": reference, "scope": scope()})
	var action: Dictionary = state.get("action", {})
	if state.get("kind") == "action" and str(action.get("command", "")).begins_with("ot.stage"):
		var flags: Dictionary = action.get("source_flags", {})
		if str(action.id).ends_with(":960"):
			var receipt: Dictionary = action.get("native_eye_return", {})
			log_event("actual_960", {"eye": receipt, "history": action.get("whole_upgrade_history"),"source":player._session._state.ot.get("native_eyecatch_return")})
			if receipt.size() == 6 and not action.get("whole_upgrade_history"):
				verified["natural"] = true
				var verifier = player._session.get_script().new()
				verifier._epoch = receipt.epoch
				verifier._visit_id = receipt.visit_id
				verifier._reference = reference.duplicate()
				verifier._state = {"ot": {"flags": {"864": 0}, "native_eyecatch_return": receipt.duplicate()}}
				var control: Dictionary = verifier._state.ot
				for field: String in ["epoch","visit_id","scene","request_pc","resume_pc","child_ret_pc","missing"]:
					if field == "missing":
						control.erase("native_eyecatch_return")
					else:
						control.native_eyecatch_return[field] = -1 if field.ends_with("pc") else "stale"
					if verifier._natural_03a_eye().is_empty():
						negative_passed += 1
					control.native_eyecatch_return = receipt.duplicate()
		if int(str(action.id).get_slice(":", 2)) not in WATCH:
			return
		log_event("actual_action", {"reference": reference,
			"flags": {"864": flags.get("864"), "892": flags.get("892"), "905": flags.get("905")},
			"whole": action.get("whole_upgrade_visit"), "command": action.command})
	if state.get("kind") == "line" and previous_action != reference.get("step"):
		previous_action = reference.get("step", "")
		target_lines += 1


func completed(receipt: Dictionary) -> void:
	var reference: Dictionary = player._reference(player.current_state())
	var scene: String = reference.get("scene", "")
	var step: String = reference.get("step", "")
	if scene != FocusScene and not (scene in WatchedPrelude and step.begins_with("ot-approx:")):
		return
	if scene != FocusScene:
		return
	if receipt.get("status") == "visual_unavailable":
		missing.append(step)
	if step.begins_with("ot-approx:") or step.begins_with("ot-native-eye:"):
		var pc := int(step.get_slice(":", 2))
		if pc in WATCH:
			accepted[pc] = receipt.get("status")
			log_event("actual_receipt", {"reference": reference, "status": receipt.get("status"), "inherited": player._presentation._inherited_started})


func check_catalog() -> void:
	var catalog: Variant = player._presentation._catalog
	var dispatch: Variant = JSON.parse_string(FileAccess.get_file_as_string(catalog.root.path_join(SourceActionFile)))
	if not dispatch is Dictionary:
		return
	for scene: Dictionary in dispatch.get("scenes", []):
		if scene.get("scene") != FocusScene:
			continue
		for action: Dictionary in scene.get("actions", []):
			var site: Dictionary = action.get("origin_site", {})
			if site.get("offset") not in [5984, 21000, 33740]:
				continue
			for operation: Dictionary in action.get("operations", []):
				var binding: Dictionary = PictureCalls.bind_operation(catalog, FocusScene, site, operation)
				var textures := {}
				for key: String in binding.get("bindings", {}):
					var descriptor: Dictionary = binding.bindings[key]
					var texture: Texture2D = PictureCalls.texture(catalog, descriptor)
					textures[key] = {"valid": texture != null, "size": str(texture.get_size()) if texture != null else "",
						"request": descriptor.get("image_selection_request")}
				log_event("catalog_component", {"site": site, "status": catalog.picture_library_status(),
					"bind": binding.get("ok"), "reason": binding.get("status", ""), "textures": textures})


func run() -> void:
	if DisplayServer.get_name() != "headless" or not ProjectSettings.globalize_path("user://").replace("\\", "/").contains("/翼重制攻坚-20261212/runtime/light/"):
		quit(2)
		return
	var path := ProjectSettings.globalize_path("user://")
	DirAccess.make_dir_recursive_absolute(path.path_join("formal-saves"))
	for name: String in EXPECTED_SEED:
		var seed: String = SOURCE + name
		var to := path.path_join("formal-saves/" + name)
		if FileAccess.get_sha256(seed) != EXPECTED_SEED[name] or FileAccess.file_exists(to) or DirAccess.copy_absolute(seed, to) != OK:
			quit(12)
			return
	var settings := FileAccess.open("user://content-rating.cfg", FileAccess.WRITE)
	settings.store_string("[content]\nall_ages=true\n")
	settings.close()
	player = PlayerScene.instantiate()
	root.add_child(player)
	var deadline := Time.get_ticks_msec() + 65000
	while not player._title_data_initialized and Time.get_ticks_msec() < deadline:
		await process_frame
	if not player._title_data_initialized or not player._available or not player.all_ages_enabled():
		quit(3)
		return
	if "--catalog-only" in OS.get_cmdline_user_args():
		check_catalog()
		quit(0)
		return
	player.state_changed.connect(observe_state)
	player.presentation_completed.connect(completed)
	var saved: Dictionary = player._read_slot("quick")
	if not await player._restore_slot("quick", saved):
		print("RESTORE ERROR ",player._slot_note.text)
		var target: Dictionary = saved.payload.bookmark.runtime
		var book = preload("res://formal/manuscript.gd")
		print("SNAPSHOT ",player._session.validate_snapshot(target)," ",player._session._store.last_error," ",book.last_error)
		var old: Dictionary = target.event
		var row: Dictionary = book.lookup(target.reference)
		print("READ ", target.reference," ",old.get("text","").sha256_text(), " ",old.get("speaker","").sha256_text()," ",row.get("legacy_sha256")," ",row.get("legacy_speaker_sha256")," ",book.last_error)
		print("MATCH ",book.saved_matches(target.reference, old, row))
		quit(4)
		return
	var ref: Dictionary = player._reference(player.current_state())
	if ref.get("scene") != "s01_02e.sob" or ref.get("step") != "line-494":
		quit(5)
		return
	var original: Dictionary = saved.payload.bookmark.runtime
	var bad: Dictionary = original.duplicate(true)
	bad.event.text += "?"
	if player._session.validate_snapshot(bad):
		quit(13)
		return
	bad = original.duplicate(true)
	bad.event.speaker += "?"
	if player._session.validate_snapshot(bad):
		quit(14)
		return
	var genuine: Dictionary=player._session.snapshot()
	var old_menu_checked := false
	var forged := ["speech","request","position","continuation","origin","owner","audio kind","allowed"]
	for key: String in forged:
		var altered: Dictionary=saved.duplicate()
		altered.payload=saved.payload.duplicate()
		altered.payload.bookmark=saved.payload.bookmark.duplicate()
		bad=original.duplicate(true)
		altered.payload.bookmark.runtime=bad
		match key:
			"speech":bad.event.voice={"product_asset":"different"}
			"request":bad.event.voice_request="different"
			"position":bad.event.step="line-495"
			"continuation":bad.resume.step.text="different"
			"origin":bad.resume.origin="after"
			"owner":bad.resume.owner="ot"
			"audio kind":bad.event.voice_gate="different"
			"allowed":bad.event.voice_allowed=false
		if player._valid_bookmark(altered.payload.bookmark) or await player._restore_slot("quick", altered) \
				or player._session.restore(bad).get("kind")!="blocked" or player._session.snapshot()!=genuine:
			print("UNSAFE ", key)
			quit(18)
			return
	log_event("forged_rejected",{"count":forged.size(),"player_unchanged":true})
	var history=player._navigation._history
	var lines: int=history.history_size()
	var checked := 0
	var changed := 0
	for i in lines:
		var old_row: Dictionary=history._row_archive.row(i)
		var entry: Dictionary=history.log_entry(i,false)
		if entry.is_empty() or entry.get("favorite_key","").is_empty():
			if checked==i:
				print("LOG UNMATCHED ",old_row.get("node_id")," ",old_row.get("step"))
			continue
		checked+=1
		if entry.text!=old_row.text or entry.speaker!=old_row.speaker:
			changed+=1
	log_event("old history",{"lines":lines,"checked":checked,"different":changed})
	if checked!=lines:
		quit(15)
		return
	var live: Dictionary = player.current_state()
	log_event("same_public_seed_restored", {"reference": ref, "manuscript":live.get("manuscript_id"), "old_text": original.event.text.sha256_text(), "new_text": live.text.sha256_text(), "tampered_rejected":2})
	Engine.max_fps = 100
	Engine.time_scale = 10.0
	deadline = Time.get_ticks_msec() + 115000
	var next_heartbeat := Time.get_ticks_msec()
	var last_scene: String = ""
	var choice_issued := false
	while Time.get_ticks_msec() < deadline and not next_anchor:
		var state: Dictionary = player.current_state()
		var reference: Dictionary = player._reference(state)
		if Time.get_ticks_msec() >= next_heartbeat or last_scene != reference.get("scene",""):
			last_scene = str(reference.get("scene",""))
			next_heartbeat = Time.get_ticks_msec()+8000
			log_event("status", {"kind":state.get("kind"),"reference":reference,"age_phase":player._age_screen.phase,
				"dialogue":player._dialogue.visible,"overlay":player._overlay!=null,"confirm":player._confirm.visible,
				"playing":player._playing,"chapter":not player._chapter_line.is_empty(),"pending":player._line_pending,
				"action":state.get("action",{}).get("command"),"story_hidden":player._story_ui_hidden,
				"characters":player._message.visible_characters, "paused":player._age_screen._clock_paused,
				"age_visible":player._age_screen.visible,"fade":player._age_screen._texture.modulate.a,
				"age_draw":player._age_screen._awaiting_draw,"age_time":player._age_screen._last_tick_usec,
				"sidebar":player._ui.sidebar._target_open,"sidebar_visible":player._ui.sidebar.is_visible_in_tree(),
				"load":player._quick_load_owner,"busy":player._progress_modes.busy,"pending_load":player._ui.pending_quick_load!=null})
		if player.get("_h12_chapter") != null and player._h12_chapter.visible:
			log_event("chapter_confirm",{"reference":reference,"heading":player._h12_chapter.heading})
			for pressed in [true,false]:
				var event := InputEventKey.new()
				event.keycode = KEY_ENTER
				event.physical_keycode = KEY_ENTER
				event.pressed = pressed
				Input.parse_input_event(event)
				await process_frame
			continue
		match state.get("kind"):
			"line":
				if reference.get("scene")=="s01_03b.sob":
					if reference.step in ["line-9","line-14"] and not verified.has(reference.step):
						var asset: Dictionary = scope().background
						var uri: String = asset.get("files",{}).get("main","")
						var exact := "res://media/70/70c1dcd94e0f179f2b1af933fe83134a3d31145df67a0cd95bcde3dc0e6ad149.jpg"
						var texture: Texture2D = player._presentation._catalog.texture(asset) if not uri.is_empty() else null
						log_event("03b original raster",{"ref":reference,"uri":uri,"key":asset.get("asset_key"),"size":str(texture.get_size()) if texture!=null else "", "solid":asset.get("solid_color")})
						if reference.step=="line-9" and uri==exact and texture!=null and texture.get_size()==Vector2(2560,1440):
							verified[reference.step] = true
						elif reference.step=="line-14" and asset.get("asset_key")=="OT:PIC.LPK/bg21c.elg" and texture!=null:
							verified[reference.step] = true
						else:
							quit(17)
							return
					if reference.step=="ot.source.line:s01_03b.sob:3540":
						if not player._session.validate_snapshot(player._session.snapshot()):
							quit(16)
							return
						if extra_count==0:
							log_event("extra source wait",{"ref":reference,"id":state.get("manuscript_id"),"pin":state.get("source_dialogue",{}).get("source_h462_pc")})
						extra_count+=1
					if reference.step=="line-76":
						next_anchor=true
						break
				if player._chapter_line.is_empty() and player._message.visible_characters >= 0:
					player._reveal_line()
				player._advance()
			"choice":
				if reference.get("scene") != "s01_02e.sob" or reference.get("step") != "native-choice-20960" \
						or not state.get("options", []).any(func(row: Dictionary) -> bool: return row.get("id") == "row-1" and row.get("enabled") == true):
					quit(6)
					return
				if not old_menu_checked:
					var session=player._session
					var current:Dictionary=session.snapshot()
					var base: Dictionary=session._ot_host._choice_menu(current.reference,current.resume.step,current.state,current.epoch)
					var old: Dictionary=current.duplicate(true)
					old.event.options=base.options
					if not session.validate_snapshot(current) or not session.validate_snapshot(old):
						print("INVALID LEGACY CHOICE ",current.event.keys()," ",current.resume.keys())
						quit(19)
						return
					for variation: String in ["label","text","enabled","order","resume"]:
						var edited := current.duplicate(true)
						match variation:
							"label":edited.event.options[0].label+="!"
							"text":edited.event.options[0].text+="!"
							"enabled":edited.event.options[0].enabled=false
							"order":edited.event.options.reverse()
							"resume":edited.resume.step.args.options[1].row=0
						if session.validate_snapshot(edited) or session.restore(edited).get("kind")!="blocked" or session.snapshot()!=current:
							print("UNSAFE CHOICE ",variation)
							quit(20)
							return
					var cold = session.get_script().new()
					for wire: Dictionary in [old,current]:
						var from_disk: Dictionary=bytes_to_var(var_to_bytes(wire))
						var before: Dictionary=cold._flow._epochs.duplicate()
						if not cold.validate_snapshot(from_disk) or cold._flow._epochs!=before:
							quit(21)
							return
						var restored: Dictionary=cold.restore(from_disk)
						if restored.get("kind")!="choice" or restored.get("options")!=current.event.options \
								or restored.epoch==wire.epoch or not cold.validate_snapshot(cold.snapshot()):
							quit(22)
							return
						var reply: Dictionary=cold.choose("row-1")
						if reply.get("kind") in ["choice","blocked"] or reply.get("scene") not in ["s01_02e.sob","s01_02f2.sob"]:
							quit(23)
							return
					log_event("ot_menu_accepted",{"old":true,"latest":true,"rejected":5,"disk_cross_session":2})
					old_menu_checked=true
				if not player._choice.visible:
					player._advance()
				elif not choice_issued:
					log_event("same_source_choice", {"reference": reference, "row": "row-1"})
					player._choose("row-1")
					choice_issued = player.current_state().get("kind")!="choice"
			"age_intermission":
				if reference.get("step") != "ot-approx:s01_02f2.sob:4580" or state.get("can_continue") != true:
					quit(7)
					return
				if player._age_screen.phase == 2:
					player._advance()
			"blocked", "end", "title":
				log_event("unexpected", {"reference": reference, "state": state.get("kind"), "reason": state.get("reason", "")})
				quit(8)
				return
		await process_frame
	log_event("summary", {"next_anchor":next_anchor,"extra_count":extra_count,"target_left":target_left,"target_lines":target_lines, "negative":negative_passed, "verified":verified,"checked":accepted,"unavailable":missing})
	var ok: bool = next_anchor and extra_count==1 and target_left and target_lines == 275 and negative_passed == 7 and verified.has("natural") and verified.has("line-9") and verified.has("line-14") and missing.is_empty()
	for pc in [960, 1000, 33740, 33780]:
		ok = ok and accepted.get(pc) == "ot_stage_approx_complete"
	quit(0 if ok else 9)
