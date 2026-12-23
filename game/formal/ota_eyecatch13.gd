extends "res://formal/ota_eyecatch.gd"
## 13_1b@999 uses the same original nine-layer motion class, with chapter-3 art.

const SCENE_SITE := 999
const SCENE_RESUME := 1447
const SCENE_RECORD := "8040ffe0fc6c18dbc90c7695ca94838b29b989ab39beebe88d5657f5713c602d"
const SCENE_RESOURCE_SITE := "tob:999:expr:1225"
const SCENE_STEP := "ota:13_1b:999"
const SCENE_LAYERS := {
	60877: [66431, "ec_back.elg"], 60878: [66432, "ec_bg12.elg"], 60873: [66428, "ec3_bg.elg"],
	60875: [66430, "ec3_name1.elg"], 60879: [66433, "ec_line1.elg"], 60874: [66429, "ec3_chap.elg"],
	60880: [66434, "ec_line2.elg"], 60876: [66427, "ec1_wing1.elg"], 60881: [66435, "ec_pro.elg"],
}


func _bound_parent(location: Dictionary, action: Dictionary) -> bool:
	_parent_site = SCENE_SITE
	_parent_resume = SCENE_RESUME
	var site: Dictionary = action.get("origin", {}).get("site", {})
	var parameters: Variant = action.get("args", {}).get("parameters")
	if not parameters is Dictionary:
		return false
	var args: Variant = parameters.get("args")
	if not args is Array or args.size() != 5:
		return false
	var expected := [3, 0, 12, -1, 0]
	for i in expected.size():
		if args[i] != expected[i]:
			return false
	return location.get("source") == "OTA" and location.get("scene") == "13_1b" \
		and location.get("step") == SCENE_STEP and action.get("id") == SCENE_STEP \
		and action.get("command") == "ota.chapter_visual" and action.get("wait") == "complete" \
		and site.get("coordinate") == "TOB_FILE" and site.get("offset") == SCENE_SITE \
		and site.get("record_sha256") == SCENE_RECORD and parameters.get("mode") == 2 \
		and parameters.get("start") == SCENE_SITE and parameters.get("end") == SCENE_RESUME


func _load_assets(location: Dictionary, catalog, resources: Array) -> Dictionary:
	var exact := {}
	for source: Dictionary in resources:
		if source.get("role") == "system.eye_draw_recipe_image":
			exact[int(source.use_id)] = source.get("asset_key")
	var art := {}
	for role: int in SCENE_LAYERS:
		var row: Array = SCENE_LAYERS[role]
		var asset_key: String = "ota:sys.lpk:" + row[1]
		if exact.get(row[0]) != asset_key:
			return {}
		var wanted := {"use_id": row[0], "asset_key": asset_key, "site": SCENE_RESOURCE_SITE, "role": "system.eye_draw_recipe_image"}
		var binding: Dictionary = catalog.find(location, wanted, "image", true)
		if binding.get("status") != "staged" or binding.get("reason") == "explicit_product_fallback" \
				or binding.get("operation") != "file":
			return {}
		var image: Texture2D = catalog.texture(catalog.descriptor(binding))
		if image == null:
			return {}
		art[role] = image
	return art


func _mount(assets: Dictionary) -> void:
	super._mount(assets)
	for layer: TextureRect in _pictures.values():
		layer.size = layer.texture.get_size()
