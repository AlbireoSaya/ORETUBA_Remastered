extends RefCounted

const SCENE := "np-v101-bgi1539:data01100.arc:a06_c0"
const STEP := "g08:np_a06_c0:stage[0]"
const STALE := "res://media/3e/3e178808e262f2193571781dadf7d4b27787f11a5a8166aea2a8fad81676dbaa.png"
const STALE_LAYER := "res://media/fe/fe35c442a6c89a1fc9dfcda466300c45430c3bcff9e4b0f342a94c4795ce72ec.png"
const NATIVE_ID := "rgba8:1280x720:1:fa0b1b01bdef5cfb3b94eaf86d84540fb010686c1c7a6c764cfae8d69d54871b"
const REQUEST := {
	"source": "NP", "scene": SCENE,
	"site": {"coordinate": "CODE", "offset": 408, "CODE": 408, "FILE": 472},
	"use_id": 718286, "asset_key": "np-v101-bgi1539:data02400.arc:7", "role": "draw_bg",
}
const WAVE_REQUEST := {
	"source": "NP", "scene": SCENE,
	"site": {"coordinate": "CODE", "offset": 532, "CODE": 532, "FILE": 596},
	"use_id": 718288, "asset_key": REQUEST.asset_key, "role": "reused_background_motion_source",
}
const ARGS := {"canvas": [1280, 720], "rect": [0, 0, 1280, 720], "np_legacy_wave": true}


static func in_scene(location: Dictionary) -> bool:
	return location.get("source") == "NP" and location.get("scene") == SCENE


static func owns(location: Dictionary, action: Dictionary) -> bool:
	return in_scene(location) and location.get("step") == STEP and action.get("id") == STEP \
		and action.get("command") == "stage.background" and action.get("priority") == "production_fallback" \
		and action.get("origin") == {"locator": "story/scene_np_a06_c0.tjs",
			"site": "stage[0]", "system": "legacy_production"} \
		and action.get("media") == {"product_asset": "legacy_game:story_assets/bg__ef05a.jpg"} \
		and action.get("args", {}).get("if_background_blank") == false


static func _asset(catalog) -> Dictionary:
	var row: Dictionary = catalog.picture_selection(REQUEST, {"original_site_admitted": true})
	var inherited: Dictionary = catalog.picture_selection_record(WAVE_REQUEST)
	if row.get("status") != "admitted_rendition" or row.get("evidence", {}).get("native_identity") != NATIVE_ID \
			or inherited.get("status") != "reuse_active_no_new_load" \
			or inherited.get("evidence", {}).get("native_identity") != NATIVE_ID:
		return {}
	if row.get("rendition", {}).get("operation") != "file":
		return {}
	var parts: Array = row.rendition.get("parts", [])
	if parts.size() != 1 or parts[0].get("role") != "main":
		return {}
	return {"asset_key": REQUEST.asset_key, "image_selection_request": REQUEST,
		"geometry": {"native_size": [1280, 720], "native_origin": [0, 0]}, "operation": "file"}


static func played_background(texture: Texture2D) -> bool:
	return texture != null and texture.get_size() in [Vector2(1280, 720), Vector2(2560, 1440)]


static func prepare(stage: Dictionary, reference: Dictionary, catalog) -> Dictionary:
	var background: Dictionary = stage.get("background", {})
	var saved_asset: Dictionary = background.get("asset", {})
	var saved_args: Dictionary = background.get("args", {})
	var marked: bool = saved_args.get("np_legacy_wave") == true
	var fallback := stage
	if marked:
		fallback = stage.duplicate(true)
		fallback.background.args.erase("np_legacy_wave")
	if not in_scene(reference) or not _proved_legacy_print(str(reference.get("step", ""))):
		return fallback
	var old_path: String = saved_asset.get("files", {}).get("main", "")
	if old_path != STALE and not (marked and saved_asset.get("image_selection_request") == REQUEST):
		return fallback
	var asset := _asset(catalog)
	if asset.is_empty() or not played_background(catalog.texture(asset)):
		return fallback
	var prepared := stage.duplicate(true)
	prepared.background = {"asset": asset, "args": ARGS}
	# The black DrawScene at CODE 192 retires the previous chapter's layer.
	# Older projections kept this confirmed predecessor alongside their stale background.
	var layers: Dictionary = prepared.get("layers", {})
	for slot: String in ["0", "0.0"]:
		var layer: Dictionary = layers.get(slot, {})
		if layer.get("asset", {}).get("files", {}).get("main") == STALE_LAYER:
			layers.erase(slot)
	return prepared


static func _proved_legacy_print(step: String) -> bool:
	var numeral := step.trim_prefix("line-")
	return numeral.is_valid_int() and step == "line-%d" % int(numeral) \
		and int(numeral) >= 1 and int(numeral) <= 10


static func run(host, catalog, stage, muted: bool, generation: int) -> Dictionary:
	var asset := _asset(catalog)
	if asset.is_empty() or not played_background(catalog.texture(asset)):
		return {"ok": false, "status": "np_legacy_a06_background_unverified"}
	stage.settle_transition()
	var active := func() -> bool: return host._generation == generation
	if not muted:
		if not await stage.animate_np_legacy_film(1.0, 500.0, active):
			return {"ok": false, "status": "np_legacy_a06_superseded"}
	await stage.apply("stage.sprite_remove", {"all": true}, {}, catalog, false)
	var picture := {"canvas": ARGS.canvas, "rect": ARGS.rect}
	var installed: Dictionary = await stage.apply("stage.background", picture, asset, catalog, false)
	if not installed.get("ok", false):
		return installed
	if not muted:
		# DrawBG's 300 ms dissolve runs behind the already opaque FilmIn.
		if not await stage.animate_np_legacy_film(1.0, 300.0, active):
			return {"ok": false, "status": "np_legacy_a06_superseded"}
	stage.bind_np_legacy_wave()
	if muted:
		stage.set_np_legacy_film_clear()
	else:
		if not await stage.animate_np_legacy_film(0.0, 1000.0, active):
			return {"ok": false, "status": "np_legacy_a06_superseded"}
	return {"ok": true, "status": "np_legacy_a06_background_complete",
		"original_codes": [192, 280, 408, 532, 580], "background_use_id": 718286,
		"wave_inherits_use_id": 718288, "wave_new_files": 0}
