extends RefCounted

const Services := preload("ota_service_control.gd")
const Bgm := preload("res://formal/presentation_audio_ot.gd")
const STAFF_LEAF := "presentation-ota-finale-services.json"
const SOURCE_ROUTE_SHA := "4b34dd1b13bd439ea9a5a6194d9d697b96841616833af2c05af1040a3ee02c9d"
const STAFF_DATA_SHA := "910bf72ca067fc7bd22cbfb4530415de9d1d1624661c672f30b9c8d181a2d82f"


static func voice_stop(host, location: Dictionary, action: Dictionary) -> Dictionary:
	var at := Services.cursor(location, action)
	var args: Dictionary = action.get("args", {})
	if at.get("site") not in [31315, 10201, 10818, 6018] or args.get("physical_slot") != 6:
		return {"ok": false, "status": "ota_h676_wrong_source"}
	# H676 retires the slot's current playback task and leaves its loaded identity.
	var player: AudioStreamPlayer = host._audio.get("voice")
	var tween: Tween = host._sound_fades.get("voice")
	if tween != null and tween.is_valid():
		tween.kill()
	host._sound_fades.erase("voice")
	if is_instance_valid(player):
		player.remove_meta("start_frame")
		player.remove_meta("play_on_resume")
		player.stop()
	return host._identity(action, {}).merged({"ok": true, "status": "stopped", "released": true,
		"site": at.site, "physical_slot": 6, "loaded_slot_retained": true,
		"slot_was_loaded": is_instance_valid(player) and player.stream != null})


static func staff_bgm(host, location: Dictionary, action: Dictionary) -> Dictionary:
	var at := Services.cursor(location, action)
	var args: Dictionary = action.get("args", {})
	var identity: Dictionary = host._identity(action, {})
	if at.get("site") in [10673, 265] and args.get("track") == 0 and args.get("mode") == 1:
		return identity.merged(Bgm._stop(host, {"fade_ms": 0}, int(at.site))).merged(
			{"released": true, "bgm_only": true})
	var story: bool = at.get("scene") == "24_5b" and at.get("site") == 10408
	var gallery: bool = at.get("scene") == "sr" and at.get("site") == 20
	if (not story and not gallery) or args.get("track") != 102 or args.get("mode") != 0:
		return identity.merged({"ok": false, "status": "ota_staff_bgm_wrong_original_site"})
	var field := "staff" if story else "gallery"
	var use := 79718 if story else 84455
	var catalog: Object = host._catalog
	var table := _staff_table(catalog)
	var bundle: Dictionary = table.get(field, {})
	var fields: Array = bundle.get("fields", [])
	var music: Dictionary = fields[26] if fields.size() == 27 else {}
	if (args.get("data_field") != field or args.get("use_id") != use or not _same_parent(music, bundle)
			or music.get("scene") != at.scene or music.get("source") != "OTA" or int(music.get("use_id", -1)) != use
			or music.get("asset_key") != "ota:bgm.lpk:bgm102.ogg" or not _media_valid(catalog, music)):
		return identity.merged({"ok": false, "status": "ota_staff_bgm102_unbound"})
	var result: Dictionary = Bgm._play(host, {"track": 102, "fade_ms": 0, "intro": music.files.main,
		"loop": "", "loop_enabled": false}, int(at.site))
	return identity.merged(result, true).merged({"released": true, "use_id": use, "source_mode": 0}, true)


static func movie_input(player: Control, event: InputEvent) -> bool:
	if not player.active():
		return false
	var args: Dictionary = player.get("_args")
	if args.get("ota_movieplay") != true or not event is InputEventKey:
		return false
	var name := ""
	match event.keycode:
		KEY_ESCAPE: name = "escape"
		KEY_ENTER, KEY_KP_ENTER: name = "confirm"
	if name.is_empty():
		return false
	if event.is_pressed() and not event.is_echo():
		player.skip(name)
	return true


static func staff_input(renderer: Control, event: InputEvent) -> bool:
	if renderer == null or not renderer.active() or not event is InputEventKey or event.keycode != KEY_ESCAPE:
		return false
	if event.is_pressed() and not event.is_echo():
		renderer.skip("escape")
	return true


static func staff(host, renderer: Control, location: Dictionary, action: Dictionary) -> Dictionary:
	var at := Services.cursor(location, action)
	var args: Dictionary = action.get("args", {})
	var story: bool = at.get("scene") == "24_5b" and at.get("site") == 10467
	var gallery: bool = at.get("scene") == "sr" and at.get("site") == 79
	var identity: Dictionary = host._identity(action, {})
	if not story and not gallery:
		return identity.merged({"ok": false, "status": "ota_staff_wrong_source"})
	var field := "staff" if story else "gallery"
	if args.get("data_field") != field or args.get("resource") != "SYS/SR.DAT":
		return identity.merged({"ok": false, "status": "ota_staff_parent_mismatch"})
	if host.movie_active() or renderer.active():
		return identity.merged({"ok": false, "status": "ota_staff_busy", "busy": true, "released": false})
	if host._muted:
		return identity.merged({"ok": false, "status": "ota_staff_preview_inactive"})
	var catalog: Object = host._catalog
	var binding := _staff_bindings(at, args, catalog)
	if not binding.get("ok"):
		return identity.merged(binding)
	var formal: Dictionary = {"source": "OTA", "scene": at.scene, "coordinate": "TOB_FILE",
		"site": at.site, "child_returned_to_current_parent": true, "released": true, "busy": false}
	if binding.get("missing_datum"):
		return identity.merged(formal).merged({"ok": true, "status": "native_missing_resource_return",
			"outcome": "native_missing_resource_return", "original_load_requested": true,
			"load_result": "null", "start_result": null, "input_intent": null})
	var music: AudioStreamPlayer = host._audio.get("bgm")
	if (not is_instance_valid(music) or music.stream == null or not music.playing
			or not _same_file(catalog, host._audio_paths.get("bgm", ""), binding.bgm)):
		return identity.merged({"ok": false, "status": "ota_staff_parent_bgm_not_prepared"})
	var backdrop := _prepared_background(host, catalog, binding.program.background)
	if backdrop == null:
		return identity.merged({"ok": false, "status": "ota_staff_parent_background_not_prepared"})
	binding.program["prepared_background"] = backdrop
	var generation: int = host._generation
	host._native_credits = true
	var receipt: Dictionary = await renderer.play_borrowed(binding.program, catalog)
	if generation != host._generation:
		return identity.merged({"ok": false, "status": "superseded", "released": true})
	host._native_credits = false
	if not receipt.get("ok"):
		return identity.merged(receipt)
	return identity.merged(formal).merged(receipt).merged({"shared_logo_sha": binding.logo_sha})


static func _staff_bindings(at: Dictionary, args: Dictionary, catalog: Object) -> Dictionary:
	var value := _staff_table(catalog)
	if value.is_empty():
		return {"ok": false, "status": "ota_staff_binding_table_unavailable"}
	var row: Dictionary = value.get(args.data_field, {})
	var story: bool = at.scene == "24_5b"
	var first_use := 79720 if story else 84457
	var datum_use := 79744 if story else 84481
	var consumer := 10545 if story else 157
	var next_site := 10673 if story else 265
	var expected_service := "ota-story-credits" if story else "ota-gallery-credits-replay"
	var prefix := "service:OTA:24_5b:10467:" if story else "service:OTA:sr:79:"
	var parent: Dictionary = row.get("original_parent", {})
	var datum: Dictionary = row.get("datum", {})
	var items: Array = row.get("fields", [])
	if (row.get("source") != "OTA" or row.get("scene") != at.scene or row.get("service") != expected_service
			or int(parent.get("entry", {}).get("offset", -1)) != at.site
			or int(parent.get("consumer", {}).get("offset", -1)) != consumer
			or int(parent.get("original_followup_tob_offset", -1)) != next_site
			or parent.get("writes_g0_26_after_helper") != story or items.size() != 27
			or not _same_parent(datum, row) or int(datum.get("use_id", -1)) != datum_use
			or datum.get("binding_key") != prefix + "sr.dat:load" or datum.get("sha256") != STAFF_DATA_SHA):
		return {"ok": false, "status": "ota_staff_binding_parent_mismatch"}
	var data_path := _local(catalog, datum)
	if data_path.is_empty():
		return {"ok": true, "missing_datum": true}
	if FileAccess.get_sha256(data_path) != STAFF_DATA_SHA:
		return {"ok": false, "status": "ota_staff_datum_corrupt"}
	var base: Dictionary = catalog.service("ota-story-credits", "24_5b")
	var program: Dictionary = base.get("original_program", {}).duplicate(true)
	var groups: Array = program.get("groups", [])
	var rows: Array = program.get("rows", [])
	if (program.get("source_sha256") != STAFF_DATA_SHA or groups.size() != 24
			or rows.filter(func(item: Dictionary) -> bool: return item.get("kind") == "gtext").size() != 1):
		return {"ok": false, "status": "ota_staff_original_layout_unavailable"}
	for index in 24:
		var image: Dictionary = items[index]
		var locator: Array = image.get("locator", [])
		if (not _same_parent(image, row) or int(image.get("use_id", -1)) != first_use + index
				or locator.size() != 5 or locator.slice(0, 3) != ["24_5b", "original_program", "groups"]
				or int(locator[3]) != index or locator[4] != "file"):
			return {"ok": false, "status": "ota_staff_group_unavailable_%d" % index}
		var selection := _staff_picture(at, parent, image, groups[index], catalog)
		if not selection.get("ok", false):
			return {"ok": false, "status": "ota_staff_group_unavailable_%d" % index}
		groups[index]["file"] = image.files.main
		if selection.has("picture"):
			groups[index]["picture"] = selection.picture
	var logo: Dictionary = items[24]
	var logo_file := _staff_logo_file(catalog, logo)
	var background: Dictionary = items[25]
	var music: Dictionary = items[26]
	if (not _same_parent(logo, row) or not _same_parent(background, row) or not _same_parent(music, row)
			or logo.get("binding_key") != prefix + "sr.dat:L346:gtext" or logo.get("use_id") != null
			or logo.get("original_call_id") != null or logo_file.is_empty()
			or int(background.get("use_id", -1)) != (79719 if story else 84456)
			or background.get("dispatch_mode") != "reuse_prepared_original_background" or not _media_valid(catalog, background)
			or int(music.get("use_id", -1)) != (79718 if story else 84455)
			or music.get("dispatch_mode") != "reuse_existing_original_audio_request_no_new_play" or not _media_valid(catalog, music)):
		return {"ok": false, "status": "ota_staff_original_logo_or_parent_av_unavailable"}
	for item: Dictionary in rows:
		if item.get("kind") == "gtext":
			if item.get("line") != 346 or item.get("y") != 9372 or item.get("layout") != 0 or item.get("align") != 1:
				return {"ok": false, "status": "ota_staff_original_logo_layout_mismatch"}
			item["file"] = logo_file
	program["background"] = background.files.main
	program.erase("bgm")
	return {"ok": true, "program": program, "bgm": music.files.main, "logo_sha": logo.sha256}


static func _staff_picture(at: Dictionary, parent: Dictionary, image: Dictionary, spec: Dictionary, catalog: Object) -> Dictionary:
	var geometry: Dictionary = image.get("geometry", {})
	var source_layout: Dictionary = geometry.get("record_layout", {})
	var native: Variant = geometry.get("native_size")
	var recipe: Dictionary = image.get("original_request_and_gate", {})
	var line: Dictionary = recipe.get("native_recipe_line", {})
	var site: Dictionary = image.get("site", {})
	if (not native is Array or native.size() != 2 or native[0] <= 0 or native[1] <= 0
			or native != [spec.width, spec.height] or site.get("coordinate") != "SR_DAT_LINE"
			or site.get("offset") != spec.line or line.get("asset_key") != image.get("asset_key")
			or line.get("line") != spec.line or line.get("command") != "grp"
			or recipe.get("recipe_sha256") != STAFF_DATA_SHA or recipe.get("original_parent") != parent
			or image.get("original_use_id") != image.get("use_id")):
		return {}
	for key: String in ["line", "x", "y", "width", "height", "begin", "end", "fade_in", "fade_out"]:
		if source_layout.get(key) != spec.get(key):
			return {}
	if catalog.picture_library_status() == "absent":
		return {"ok": _media_valid(catalog, image)}
	var request := {"source": "OTA", "scene": at.scene, "use_id": image.use_id, "asset_key": image.asset_key,
		"site": "tob:%d:expr:%d" % [int(at.site), int(parent.consumer.offset)], "role": "system.credits_recipe_image"}
	var selection: Dictionary = catalog.picture_selection(request, {"original_site_admitted": true})
	var identity: String = selection.get("evidence", {}).get("native_identity", "")
	var original_rgba := str(image.get("canonical_id", "")).get_slice("-", 3)
	if identity != "rgba8:%dx%d:1:%s" % [int(native[0]), int(native[1]), original_rgba]:
		return {}
	var rendition: Dictionary = selection.get("rendition", {})
	var parts: Array = rendition.get("parts", [])
	if rendition.get("operation") != "file" or parts.size() != 1 or parts[0].get("role") != "main":
		return {}
	var physical: Variant = parts[0].get("raster_size")
	if (not physical is Array or physical.size() != 2 or physical[0] < native[0] or physical[1] < native[1]
			or int(physical[0]) * int(native[1]) != int(physical[1]) * int(native[0])):
		return {}
	return {"ok": true, "picture": selection}


static func _staff_logo_file(catalog: Object, logo: Dictionary) -> String:
	if logo.get("asset_key") != "ota:sys.lpk:sr_logo.elg":
		return ""
	var uri: String = logo.get("files", {}).get("main", "")
	if _media_valid(catalog, logo):
		return uri
	var sha: String = logo.get("sha256", "")
	if sha.length() != 64 or not sha.is_valid_hex_number() or sha != sha.to_lower():
		return ""
	var suffix := "%s/%s.png" % [sha.left(2), sha]
	if uri != "res://media/r06-services-r02/objects/" + suffix:
		return ""
	var canonical := "res://media/" + suffix
	var path: String = catalog.physical_path(canonical)
	return canonical if not path.is_empty() and FileAccess.get_sha256(path) == sha else ""


static func _staff_table(catalog: Object) -> Dictionary:
	var path: String = catalog.root.path_join(STAFF_LEAF)
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path)) if FileAccess.file_exists(path) else null
	if not data is Dictionary or data.get("schema") != "wingless-ota-finale-services/1" \
			or data.get("source_route_sha256") != SOURCE_ROUTE_SHA:
		return {}
	return data


static func _same_parent(asset: Dictionary, bundle: Dictionary) -> bool:
	return (asset.get("source") == bundle.get("source") and asset.get("scene") == bundle.get("scene")
		and asset.get("service") == bundle.get("service") and asset.get("original_parent") == bundle.get("original_parent"))


static func _local(catalog: Object, asset: Dictionary) -> String:
	return catalog.physical_path(asset.get("files", {}).get("main", ""))


static func _media_valid(catalog: Object, asset: Dictionary) -> bool:
	var path := _local(catalog, asset)
	return not path.is_empty() and FileAccess.get_sha256(path) == asset.get("sha256")


static func _prepared_background(host, catalog: Object, expected: String) -> Texture2D:
	var descriptor: Dictionary
	var stage: Variant = host.get("_ota_original_stage")
	var native: Dictionary = stage.snapshot() if stage != null else {}
	if not native.is_empty():
		descriptor = native.pages[1 - int(native.front)].get("background", {})
	else:
		descriptor = host._stage.snapshot().get("pending_background", {}).get("asset", {})
	var main: String = descriptor.get("files", {}).get("main", "")
	if not _same_file(catalog, main, expected):
		return null
	return catalog.texture(descriptor)


static func _same_file(catalog: Object, live: String, expected: String) -> bool:
	var first: String = catalog.physical_path(live)
	var second: String = catalog.physical_path(expected)
	return not first.is_empty() and not second.is_empty() \
		and (first == second or FileAccess.get_sha256(first) == FileAccess.get_sha256(second))
