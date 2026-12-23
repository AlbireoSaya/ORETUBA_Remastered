extends RefCounted
var _chapter_sections:Variant
const FastLedger=preload("res://fast/ledger.gd")
const FastArchive := preload("res://fast/archive.gd")
## Read-only corrections for saved presentation at proved first-chapter cues.
## Script state and the persisted bookmark are never passed through a writer.

const MediaAddress := preload("res://formal/media_address.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const TREE := "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
const AUDIO_TABLE := "presentation-audio-chapter01.json"
const VISUAL_TABLE := "presentation-visual-chapter01-media.json"
const VISUAL_TABLE_V2 := "presentation-visual-chapter01-media-v2.json"
const OPENING_SCENE := "s01_01a.sob"
const OPENING_SCENE_SHA := "6892cb6c83f84ab30f26c811258c6e3c5088ac2d43032079de5fe2a6bd887832"
const OPENING_TITLE := "OT:PIC.LPK/ef05a.elg"
const LEGACY_OPENING_TITLE := "res://media/63/6398c6e1d0b40620b95b4550dc729056bbe2f52008e5b397e9b3311a4a4551ae.png"
const HD_OPENING_TITLE_OBJECT := "0a/0a3a5bd54376c7edaec7b440323de8c6ce693f8d070bf098a461711322312069.png"
const OPENING_ELG_BINDINGS := {"elg_bpp": 24, "elg_offset_x": 0, "elg_offset_y": 0, "elg_type": 0}
const VISUAL_SCENE := "s01_02a.sob"
const VISUAL_SCENE_SHA := "88bc936089fdb569d8d879c5c78b49f1cbd99ca7bc688a138955f6cc15b17a68"
const SILENT_ENTRY := ["s01_01a.sob", "s01_02a.sob", "s01_02b.sob", "s01_02c.sob"]
const BG_TRACK := "bgm"
const OUTGOING_TRACK := "bgm:out"
const OPENING_AUDIO_DIGESTS := {
	"intro": "ea09e8203484a06b4268e97e4951ecb8c5d97c317998c8cbed8d41e2255df1f7",
	"loop": "dbf7cdfe993b3fab468be3d05c5aac5d4dd11a1a0efe87a331d25c396ce3d9eb",
}

var _music: Dictionary = {}
var _frames: Dictionary = {}
var _opening_line_ids: Dictionary = {}
var _opening_hd_title: Dictionary = {}
var _data_root := ""
var _include_audio := true
var _deferred := false
var _manifest_loaded := false
var _scene_root := ""
var _manifest_scenes := {}
var _audio_index_loaded := false
var _audio_entries: Array = []
var _audio_prepared := {}
var _visual_prepared := {}


func configure(data_root: String, include_audio := true, defer_until_restore := false) -> void:
	_music.clear()
	_frames.clear()
	_opening_line_ids.clear()
	_opening_hd_title = {}
	_data_root = data_root
	_include_audio = include_audio
	_deferred = defer_until_restore
	_manifest_loaded = false
	_scene_root = ""
	_manifest_scenes.clear()
	_audio_index_loaded = false
	_chapter_sections=null
	_audio_entries.clear()
	_audio_prepared.clear()
	_visual_prepared.clear()
	if not _deferred:
		_prepare_scene("", _include_audio, true)


func _prepare_scene(scene: String, audio: bool, visual: bool) -> void:
	var prepare_audio := audio and not _audio_prepared.has(scene)
	var prepare_visual := visual and not _visual_prepared.has(scene) and scene in ["", OPENING_SCENE, VISUAL_SCENE]
	if not prepare_audio and not prepare_visual:
		return
	if not _manifest_loaded:
		_load_manifest()
	if _scene_root.is_empty():
		return
	if prepare_audio:
		_audio_prepared[scene] = true
		_load_audio(_data_root, _scene_root, _manifest_scenes, scene)
	if prepare_visual:
		_visual_prepared[scene] = true
		_load_visual(_data_root, _scene_root, _manifest_scenes, scene)


func _load_manifest() -> void:
	_manifest_loaded = true
	var manifest_path := _data_root.path_join("执行稿/r07/manifest.json")
	var manifest := _read_object(manifest_path)
	if manifest.get("scene_tree_sha256") != TREE:
		return
	_scene_root = manifest_path.get_base_dir()
	for entry: Dictionary in manifest.get("scenes", []):
		if entry.get("source") == "OT":
			_manifest_scenes[entry["scene"]] = entry


func repair(saved: Dictionary, reference: Dictionary, ot_flags: Dictionary = {}) -> Dictionary:
	if reference.get("source") != "OT":
		return saved
	var scene: String = reference.get("scene", "")
	var step: String = reference.get("step", "")
	if not saved.get("stage") is Dictionary or not saved.get("sounds") is Dictionary:
		return saved

	var changes: Dictionary = {}
	var gate: Variant = ot_flags.get("905")
	var ordinary_mode: bool = (gate is int or gate is float) and gate == 0
	if _deferred and not scene.is_empty():
		_prepare_scene(scene, _include_audio and ordinary_mode, gate == null or ordinary_mode)
	# Muted history frames carry only the reference. An explicit alternate
	# runtime gate takes precedence when restoring a playable bookmark.
	if gate == null or ordinary_mode:
		var visual: Dictionary
		if scene == OPENING_SCENE:
			visual = _legacy_opening_visual_delta(saved["stage"], step)
		else:
			var frame: Dictionary = _frames.get(scene, {}).get(step, {})
			if not frame.is_empty():
				visual = _visual_delta(saved["stage"], frame)
		if not visual.is_empty():
			changes["stage"] = saved["stage"].merged(visual, true)
	if ordinary_mode:
		var expected: Dictionary = _music.get(scene, {}).get(step, {})
		if not expected.is_empty():
			changes.merge(_sound_delta(saved, expected, scene == OPENING_SCENE))
	return saved if changes.is_empty() else saved.merged(changes, true)


func _load_audio(data_root: String, scene_root: String, manifest_scenes: Dictionary, only_scene: String) -> void:
	if not _audio_index_loaded:
		_audio_index_loaded = true
		if not only_scene.is_empty():
			_chapter_sections=preload("res://fast/sections.gd").open(data_root.path_join(AUDIO_TABLE))
		if _chapter_sections==null or _chapter_sections.field("schema")!="wingless-cue-overlay/1" or _chapter_sections.field("scene_tree_sha256")!=TREE:
			_chapter_sections=null
			var table := _read_object(data_root.path_join(AUDIO_TABLE))
			if table.get("schema") == "wingless-cue-overlay/1" and table.get("scene_tree_sha256") == TREE:
				_audio_entries = table.get("scenes", [])
	if _chapter_sections!=null:
		_audio_entries=_chapter_sections.take(only_scene)
		if only_scene.is_empty() or _chapter_sections._available.is_empty():_chapter_sections=null
	for entry: Dictionary in _audio_entries:
		if not only_scene.is_empty() and entry.get("scene") != only_scene:
			continue
		var scene: Dictionary = _pinned_scene(entry, scene_root, manifest_scenes)
		if scene.is_empty():
			continue
		var cues := {}
		for block: Dictionary in entry.get("before", []):
			cues[block["anchor"]] = block["actions"]
		var positions := {}
		var current: Dictionary = {"mode": "silence"} if scene["scene"] in SILENT_ENTRY else {}
		for step: Dictionary in scene["steps"]:
			var id: String = step["id"]
			for action: Dictionary in cues.get(id, []):
				current = _next_track(current, action)
			if not current.is_empty() and current.get("mode") != "fading":
				positions[id] = current
		_music[scene["scene"]] = positions
	if only_scene.is_empty():
		_audio_entries.clear()
	else:
		_audio_entries = _audio_entries.filter(func(entry: Dictionary) -> bool: return entry.get("scene") != only_scene)


func _next_track(current: Dictionary, action: Dictionary) -> Dictionary:
	if action.get("command") != "audio.ot_source_bgm":
		return {}
	var args: Dictionary = action.get("args", {})
	# G864 may be cleared before saved dialogue; reconstructing a static track
	# from current flag would be wrong. Preserve real saved playback instead.
	if args.has("source_gates"):
		return {}
	var guard: Dictionary = args.get("source_gate", {})
	if not guard.is_empty() and (guard.get("flag") != 905 or guard.get("equals") != 0):
		return {}
	match args.get("operation"):
		"play":
			var intro: String = args.get("intro", "")
			var loop: String = args.get("loop", "")
			var track := int(args.get("track", -1))
			var origin: Dictionary = action.get("origin", {}).get("site", {})
			var site := int(origin.get("offset", -1))
			if (not _media_path(intro) or (not loop.is_empty() and not _media_path(loop))
					or track <= 0 or origin.get("coordinate") != "SOB_CODE" or site < 0):
				return {}
			return {"mode": "playing", "intro": intro, "loop": loop,
				"loop_enabled": args.get("loop_enabled", false) == true, "track": track, "site": site}
		"stop":
			return {"mode": "silence" if int(args.get("fade_ms", -1)) == 0 else "fading"}
		"wait":
			if current.get("mode") == "fading":
				return {"mode": "silence"}
			return current
	return {}


func _sound_delta(saved: Dictionary, expected: Dictionary, opening_scene: bool) -> Dictionary:
	var sounds: Dictionary = saved["sounds"]
	var current: Variant = sounds.get(BG_TRACK, {})
	var successor: String = saved.get("bgm_successor", "")
	if expected["mode"] == "silence":
		if not sounds.has(BG_TRACK) and not sounds.has(OUTGOING_TRACK) and successor.is_empty():
			return {}
		var silent := sounds.duplicate()
		silent.erase(BG_TRACK)
		silent.erase(OUTGOING_TRACK)
		return {"sounds": silent, "bgm_successor": ""}
	if not current is Dictionary:
		return {}
	var intro: String = expected["intro"]
	var loop: String = expected["loop"] if expected["loop_enabled"] else ""
	var intro_loops: bool = expected["loop_enabled"] and (loop.is_empty() or loop == intro)
	var path: String = current.get("path", "")
	var admitted_path := path
	if opening_scene and expected["track"] == 53 and expected["site"] == 868:
		# The same admitted part can move between content-addressed layouts.
		# Preserve the saved offset only for the corresponding intro or loop.
		if _matching_legacy_opening_part(path, intro, "intro"):
			admitted_path = intro
		elif _matching_legacy_opening_part(path, loop, "loop"):
			admitted_path = loop
	var already_intro := admitted_path == intro
	var already_loop := not loop.is_empty() and admitted_path == loop
	if already_intro or already_loop:
		var required_successor := loop if already_intro and loop != intro else ""
		var needs_loop := already_loop or (already_intro and intro_loops)
		var correct_track: bool = int(current.get("ot_track", -2)) == expected["track"]
		if path == admitted_path and successor == required_successor and current.get("loop", false) == needs_loop and correct_track:
			return {}
		var tuned := sounds.duplicate()
		var origin_site: int = int(current.get("ot_site", expected["site"]))
		tuned[BG_TRACK] = current.merged({"path": admitted_path, "loop": needs_loop,
			"ot_track": expected["track"], "ot_site": origin_site}, true)
		return {"sounds": tuned, "bgm_successor": required_successor}

	# Old builds captured a different track here, so its playback offset
	# cannot be carried over. Resume the verified track at its beginning.
	var replaced := sounds.duplicate()
	replaced.erase(OUTGOING_TRACK)
	replaced[BG_TRACK] = {
		"path": intro, "position": 0.0,
		"loop": intro_loops, "volume_db": 0.0,
		"ot_track": expected["track"], "ot_site": expected["site"],
	}
	return {"sounds": replaced, "bgm_successor": loop if intro != loop else ""}


func _matching_legacy_opening_part(legacy: String, candidate: String, part: String) -> bool:
	var digest: String = OPENING_AUDIO_DIGESTS[part]
	var object := digest.left(2).path_join(digest + ".ogg")
	return MediaAddress.suffix(legacy) == object and MediaAddress.suffix(candidate) == object


func _load_visual(data_root: String, scene_root: String, manifest_scenes: Dictionary, only_scene: String) -> void:
	var table := _read_object(data_root.path_join(VISUAL_TABLE_V2))
	var has_new_cues: bool = table.get("schema") == "wingless-chapter01-visual-media/1"
	if not has_new_cues:
		table = _read_object(data_root.path_join(VISUAL_TABLE))
	if table.get("schema") != "wingless-chapter01-visual-media/1":
		return
	var assets: Dictionary = table.get("assets", {})
	if only_scene in ["", OPENING_SCENE]:
		_load_opening_visual(assets, scene_root, manifest_scenes)
	if only_scene == OPENING_SCENE:
		return
	var scene := _pinned_scene({"source": "OT", "scene": VISUAL_SCENE, "scene_sha256": VISUAL_SCENE_SHA},
		scene_root, manifest_scenes)
	if scene.is_empty():
		return
	var classroom := _visual_asset(assets, "OT:PIC.LPK/bg41e.elg", 800, 600)
	var grain := _visual_asset(assets, "OT:SYS.LPK/noise.elg", 800, 600)
	var asuka := _visual_asset(assets, "OT:CHR.LPK/asu08d.elg", 473, 541)
	var kazuma := _visual_asset(assets, "OT:CHR.LPK/kaz01b.elg", 321, 585)
	if classroom.is_empty() or asuka.is_empty() or kazuma.is_empty():
		return
	var background := _fullscreen_background(classroom)
	var positions := {}
	for step: Dictionary in scene["steps"]:
		if step.get("kind") != "line":
			continue
		var site: Variant = step.get("origin", {}).get("site", {}).get("source_address")
		if step["id"] == "line-91" and site == 4060:
			var early := background.duplicate(true)
			if not grain.is_empty():
				early["args"]["source_noise"] = {"amount": 96, "asset": grain}
			positions[step["id"]] = _settled_frame(early, {}, {})
	var windows: Array = []
	var catalog := Catalog.open(data_root)
	var late_room := Pictures.bind_at(catalog, VISUAL_SCENE, 38192, classroom, ["background"], 5254)
	var late_asuka := Pictures.bind_at(catalog, VISUAL_SCENE, 40580, asuka, ["portrait_pose"], 5265)
	var late_kazuma := Pictures.bind_at(catalog, VISUAL_SCENE, 40940, kazuma, ["portrait_pose"], 5267)
	if late_room.get("ok") and late_asuka.get("ok") and late_kazuma.get("ok"):
		var late_pair := _settled_frame(_fullscreen_background(late_room["asset"]), {
			"0": _portrait(late_asuka["asset"], [372, 59, 473, 541], 20),
			"1": _portrait(late_kazuma["asset"], [24, 15, 321, 585], 19),
		}, {"0": [600, 0], "1": [200, 0]})
		windows.append([40980, 41348, late_pair])
	if has_new_cues:
		# With the actor removed before +12516, the original classroom
		# remains on screen until the interlude after the last readable line.
		windows.append([12516, 12804, _settled_frame(background, {}, {})])
		_append_vending_windows(windows, assets)
		var central_kazuma := _visual_asset(assets, "OT:CHR.LPK/kaz01a.elg", 398, 585)
		if not central_kazuma.is_empty():
			var solo := _settled_frame(background, {
				"0": _portrait(central_kazuma, [246, 15, 398, 585], 20),
			}, {"0": [400, 0]})
			# +27720 replaces only the expression; +28160 ends this pose.
			windows.append([27720, 28160, solo])
	for step: Dictionary in scene["steps"]:
		if step.get("kind") != "line":
			continue
		var site: Variant = step.get("origin", {}).get("site", {}).get("source_address")
		if not (site is int or site is float):
			continue
		for window: Array in windows:
			if site >= window[0] and site < window[1]:
				positions[step["id"]] = window[2]
				break
	_frames[VISUAL_SCENE] = positions


func _append_vending_windows(windows: Array, assets: Dictionary) -> void:
	var street := _visual_asset(assets, "OT:PIC.LPK/bg43.elg@13028", 800, 600)
	var vending := _visual_asset(assets, "OT:CHR.LPK/cin027.elg", 304, 404)
	var title := _visual_asset(assets, "OT:PIC.LPK/ec28.elg@12868", 800, 600)
	if street.is_empty() or vending.is_empty() or title.is_empty():
		return
	var background := _fullscreen_background(street)
	var title_spare := {"background": _fullscreen_background(title), "layouts": {}, "layers": {}}
	var after_title := _settled_frame(background, {}, {})
	after_title["chapter01"]["pending"] = title_spare
	# The title is displayed between readable steps. The first eligible
	# checkpoint is after +13068's wait, when only BG43 is visible.
	windows.append([13068, 13988, after_title])
	# +13988 enters from the right and +14196 exits to the left. Older
	# bookmarks lack a move receipt and resume at each observed endpoint.
	var origin: Array = vending["geometry"].get("native_origin", [])
	if not _same_numbers(origin, [248, 98]):
		return
	var vending_spare := {"background": background, "layouts": {}, "layers": {}}
	for boundary: Array in [[13988, 14196, 248], [14196, 14976, -304]]:
		var layer := _portrait(vending, [boundary[2], 98, 304, 404], 17)
		var layout_x := float(boundary[2]) - float(origin[0]) + 400.0
		var frame := _settled_frame(background, {"3": layer}, {"3": [layout_x, 0]})
		frame["chapter01"]["pending"] = vending_spare
		windows.append([boundary[0], boundary[1], frame])


func _load_opening_visual(assets: Dictionary, scene_root: String, manifest_scenes: Dictionary) -> void:
	var title := _visual_asset(assets, OPENING_TITLE, 800, 600)
	if title.is_empty():
		return
	var scene := _pinned_scene({"source": "OT", "scene": OPENING_SCENE, "scene_sha256": OPENING_SCENE_SHA},
		scene_root, manifest_scenes)
	var lines := {}
	for step: Dictionary in scene.get("steps", []):
		if step.get("kind") != "line":
			continue
		var operand := int(step.get("origin", {}).get("site", {}).get("source_address", -1))
		if operand >= 908 and operand <= 5600 and (operand - 908) % 92 == 0:
			lines[step["id"]] = operand
	if lines.size() != 52 or lines.get("line-13") != 908 or lines.get("line-115") != 5600:
		return
	_opening_line_ids = lines
	var geometry: Dictionary = title["geometry"]
	if (MediaAddress.suffix(_asset_file({"asset": title})) == HD_OPENING_TITLE_OBJECT
			and _same_numbers(geometry.get("native_origin", []), [0, 0])
			and _same_numbers(geometry.get("raster_size", []), [1920, 1440])):
		_opening_hd_title = title
	# Build10 could lack the opening background completely. Preserve the
	# first-anchor fallback for an empty stage, where no prior frame survived.
	var frame := _settled_frame(_fullscreen_background(title), {}, {})
	frame["chapter01"]["pending"] = {
		"background": _fullscreen_background({"solid_color": 0}), "layers": {}, "layouts": {},
	}
	_frames[OPENING_SCENE] = {"line-13": frame}


func _legacy_opening_visual_delta(stage: Dictionary, step: String) -> Dictionary:
	var chapter: Variant = stage.get("chapter01", {})
	if not _opening_line_ids.has(step) or (chapter is Dictionary and chapter.has("opening")):
		return {}
	var background: Variant = stage.get("background", {})
	if not background is Dictionary:
		return {}
	if background.is_empty() and step == "line-13":
		var first_frame: Dictionary = _frames[OPENING_SCENE][step]
		return first_frame.duplicate(true) if stage.is_empty() else {"background": first_frame["background"].duplicate(true)}
	if _opening_hd_title.is_empty() or background.is_empty():
		return {}
	var asset: Variant = background.get("asset")
	var args: Variant = background.get("args")
	if (not asset is Dictionary or not args is Dictionary or asset.get("asset_key") != OPENING_TITLE
			or asset.get("operation") != "file" or asset.get("files") != {"main": LEGACY_OPENING_TITLE}
			or not _same_numbers(args.get("canvas", []), [800, 600])):
		return {}
	var geometry: Variant = asset.get("geometry")
	if (not geometry is Dictionary
			or not _same_numbers(geometry.get("native_origin", []), [0, 0])
			or not _same_numbers(geometry.get("native_size", []), [800, 600])
			or not _same_numbers(geometry.get("raster_size", []), [800, 600])):
		return {}
	var bindings: Variant = geometry.get("native_bindings")
	if not bindings is Dictionary or bindings.size() != OPENING_ELG_BINDINGS.size():
		return {}
	for name: String in OPENING_ELG_BINDINGS:
		var value: Variant = bindings.get(name)
		if not (value is int or value is float) or value != OPENING_ELG_BINDINGS[name]:
			return {}
	# Legacy captures know their active backdrop but carry no original haze
	# phase. Keep their layers, transition and placement as already captured.
	return {"background": background.merged({"asset": _opening_hd_title.duplicate(true)}, true)}


func _fullscreen_background(asset: Dictionary) -> Dictionary:
	return {"asset": asset, "args": {"canvas": [800, 600], "rect": [0, 0, 800, 600]}}


func _visual_asset(assets: Dictionary, key: String, width: int, height: int) -> Dictionary:
	var asset: Dictionary = assets.get(key, {})
	var geometry: Dictionary = asset.get("geometry", {})
	if asset.get("asset_key") != key.get_slice("@", 0) or not _media_path(asset.get("files", {}).get("main", "")) \
			or not _same_numbers(geometry.get("native_size", []), [width, height]):
		return {}
	return asset


func _portrait(asset: Dictionary, rect: Array, depth: int) -> Dictionary:
	return {"asset": asset, "rect": rect, "canvas": [800, 600], "z": depth,
		"opacity": 1.0, "clip_to_canvas": true}


func _settled_frame(background: Dictionary, layers: Dictionary, layouts: Dictionary) -> Dictionary:
	return {
		"background": background, "previous_background": {}, "pending_background": {},
		"previous_alpha": 0.0, "previous_motion": {}, "black_alpha": 0.0, "fade_motion": {},
		"eye_asset": {}, "eye_amount": 0.0, "eye_motion": {}, "layers": layers,
		"chapter01": {"layouts": layouts},
	}


func _visual_delta(saved: Dictionary, exact: Dictionary) -> Dictionary:
	if _correct_stage(saved, exact):
		return {}
	return exact.duplicate(true)


func _correct_stage(saved: Dictionary, exact: Dictionary) -> bool:
	var background: Dictionary = saved.get("background", {})
	var exact_background: Dictionary = exact["background"]
	if not _same_visual_binding(background, exact_background):
		return false
	var args: Dictionary = background.get("args", {})
	if (not _same_numbers(args.get("canvas", []), exact_background["args"]["canvas"])
			or not _same_numbers(args.get("rect", []), exact_background["args"]["rect"])):
		return false
	var saved_noise := _background_noise(background)
	var exact_noise := _background_noise(exact_background)
	if (_asset_file(saved_noise) != _asset_file(exact_noise)
			or not is_equal_approx(float(saved_noise.get("amount", 0)), float(exact_noise.get("amount", 0)))):
		return false
	var saved_haze: Dictionary = args.get("source_haze", {})
	var exact_haze: Dictionary = exact_background["args"].get("source_haze", {})
	if saved_haze.is_empty() != exact_haze.is_empty():
		return false
	if not exact_haze.is_empty():
		for key: String in ["span", "period_ms", "hold_ms", "rise_ms", "fall_ms", "fill_edge", "priority", "group"]:
			if float(saved_haze.get(key, -1)) != float(exact_haze[key]):
				return false
		if not _same_numbers(saved_haze.get("wave", []), exact_haze["wave"]):
			return false
	var state: Variant = saved.get("chapter01")
	if not state is Dictionary or not state.get("layouts") is Dictionary:
		return false
	var layers: Variant = saved.get("layers")
	var expected: Dictionary = exact["layers"]
	if not layers is Dictionary or layers.size() != expected.size():
		return false
	var layouts: Dictionary = exact["chapter01"]["layouts"]
	for slot: String in expected:
		var current: Dictionary = layers.get(slot, {})
		var layer: Dictionary = expected[slot]
		if (not _same_visual_binding(current, layer)
				or not _same_numbers(current.get("canvas", []), layer["canvas"])
				or int(current.get("z", -1)) != layer["z"]
				or not _same_layer_position(current, layer)):
			return false
		if layouts.has(slot) and not _same_numbers(state["layouts"].get(slot, []), layouts[slot]):
			return false
	return true


func _same_visual_binding(saved: Dictionary, expected: Dictionary) -> bool:
	return (_asset_file(saved) == _asset_file(expected)
		and saved.get("asset", {}).get("image_selection_request") == expected.get("asset", {}).get("image_selection_request"))


func _same_layer_position(current: Dictionary, expected: Dictionary) -> bool:
	var clipped: bool = expected.get("clip_to_canvas", false)
	if current.get("clip_to_canvas", false) != clipped:
		return false
	var rect: Array = current.get("rect", [])
	var target_rect: Array = expected["rect"]
	if _same_numbers(rect, target_rect):
		return true
	if not clipped or rect.size() != 4:
		return false
	var motion: Dictionary = current.get("motion", {})
	var duration := float(motion.get("duration", 0.0))
	return (motion.get("kind") == "move" and duration > 0.0 and duration <= 0.301
		and _same_numbers(motion.get("target", []), target_rect.slice(0, 2))
		and _same_numbers(rect.slice(1, 4), target_rect.slice(1, 4)))


func _background_noise(entry: Dictionary) -> Dictionary:
	return entry.get("args", {}).get("source_noise", {})


func _asset_file(layer: Dictionary) -> String:
	return layer.get("asset", {}).get("files", {}).get("main", "")


func _same_numbers(found: Array, expected: Array) -> bool:
	if found.size() != expected.size():
		return false
	for index in found.size():
		var number: Variant = found[index]
		if not (number is int or number is float) or not is_equal_approx(float(number), expected[index]):
			return false
	return true


func _media_path(path: String) -> bool:
	return path.begins_with("res://media/") and not path.contains("..") and not path.contains("\\")


func _pinned_scene(entry: Dictionary, root: String, manifest_scenes: Dictionary) -> Dictionary:
	if entry.get("source") != "OT" or not entry.get("scene") is String:
		return {}
	var pin: Dictionary = manifest_scenes.get(entry["scene"], {})
	if entry.get("scene_sha256", "").is_empty() or pin.get("sha256") != entry["scene_sha256"]:
		return {}
	var relative: String = pin.get("file", "")
	if not relative.begins_with("scenes/") or relative.contains("..") or relative.contains("\\"):
		return {}
	var path := root.path_join(relative)
	if FastArchive.get_sha256(path) != entry["scene_sha256"]:
		return {}
	var scene := _read_object(path)
	if scene.get("source") != "OT" or scene.get("scene") != entry["scene"] or not scene.get("steps") is Array:
		return {}
	return scene


func _read_object(path: String) -> Dictionary:
	if not FastArchive.file_exists(path):
		return {}
	var parsed: Variant = FastLedger.document(path)
	return parsed if parsed is Dictionary else {}
